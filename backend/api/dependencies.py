"""
Punto de composición de la capa API.

Único lugar donde los routers resuelven sus dependencias. Expone exclusivamente
servicios de aplicación — los routers no importan nada de infrastructure directamente.

Diseño:
  - Las fábricas de repositorios (infraestructura) viven en infrastructure/dependencies.py.
  - Este módulo las consume y las envuelve en servicios de aplicación listos para usar.
  - Los routers dependen solo de api.dependencies, api.schemas y domain.* (tipos).
"""

from fastapi import Depends, HTTPException, Request

from api import sesion_cookie
from typing import Optional

from domain.excepciones import OrigenNoPermitidoError, SesionFormularioInvalidaError
from domain.puertos.extraccion_ia import ExtractorIAImp
from domain.puertos.almacenamiento import IAlmacenamiento
from domain.puertos.auditoria import RepositorioAuditoria
from domain.puertos.alertas_portal import IAlertasPortal
from domain.puertos.notificaciones import INotificador
from domain.puertos.repositorios import (
    RepositorioAccesoManual,
    RepositorioDocumento,
    RepositorioExpediente,
    RepositorioFirma,
    RepositorioFormulario,
    RepositorioValidacion,
)
from infrastructure.config.configuracion import AppConfig
from infrastructure.composicion.dependencies import (
    obtener_config,
    obtener_extractor,
    obtener_repo_acceso,
    obtener_repo_auditoria,
    obtener_repo_documento,
    obtener_repo_expediente,
    obtener_repo_firma,
    obtener_repo_formulario,
    obtener_repo_validacion,
    obtener_storage,
)
from infrastructure.notificaciones.email_service import EmailService
from infrastructure.seguridad.sesion_formulario import SesionFormulario, derivar_llave
from services.acceso_manual.acceso_manual_service import AccesoManualService
from services.auditoria.auditoria_service import AuditoriaService
from services.expedientes.comparacion import ComparadorService
from services.expedientes.configuracion_campos_complejos import (
    ConfiguracionCamposComplejos,
)
from services.expedientes.expediente_service import ExpedienteService
from services.expedientes.handlers import (
    AprobacionRechazoHandler,
    CargaDocumentoHandler,
    DevolucionCorreccionHandler,
    ValidadorCargaDocumento,
)
from services.expedientes.reportes import RendereadorReporteService
from services.firma.firma_service import FirmaService
from services.sesion.sesion_formulario_service import SesionFormularioService
from services.formulario.documento_service import DocumentoService
from services.formulario.formulario_service import FormularioService
from services.formulario.verificacion_sagrilaft import ServicioVerificacionSagrilaft
from infrastructure.servicios_externos.sagrilaft.fabrica import (
    PROVEEDOR_DESHABILITADO,
    obtener_consultor_listas,
)
from services.listas.servicio_listas_cautela import ListaCautelaService
from services.validacion.orquestador import OrquestadorValidacionDocumentos
from services.validacion.validacion_service import ValidacionService


# ── Estado global de la aplicación ──────────────────────────────────────────

def obtener_orquestador(solicitud: Request) -> OrquestadorValidacionDocumentos:
    """Obtiene el orquestador de validación documental registrado en app.state."""
    return solicitud.app.state.orchestrator


def obtener_servicio_lista_cautela(solicitud: Request) -> ListaCautelaService:
    """Obtiene el servicio de listas de cautela registrado en app.state."""
    return solicitud.app.state.servicio_listas_cautela


def obtener_max_upload_mb(config: AppConfig = Depends(obtener_config)) -> int:
    """Límite de tamaño (en MB) para archivos subidos por los routers de documentos."""
    return config.max_upload_mb


# ── Servicios de aplicación ──────────────────────────────────────────────────

def obtener_servicio_email(
    config: AppConfig = Depends(obtener_config),
) -> INotificador:
    return EmailService(config.smtp)


def obtener_servicio_acceso(
    repo: RepositorioAccesoManual = Depends(obtener_repo_acceso),
    config: AppConfig = Depends(obtener_config),
    notificador: INotificador = Depends(obtener_servicio_email),
) -> AccesoManualService:
    return AccesoManualService(repo, config.frontend_urls[0], notificador)


def obtener_servicio_sesion(
    repo: RepositorioAccesoManual = Depends(obtener_repo_acceso),
    config: AppConfig = Depends(obtener_config),
) -> SesionFormularioService:
    return SesionFormularioService(repo, derivar_llave(config.secret_key))


_METODOS_SEGUROS = {"GET", "HEAD", "OPTIONS"}


def exigir_origen_propio(solicitud: Request, config: AppConfig = Depends(obtener_config)) -> None:
    """Las acciones que modifican tienen que venir de la página del formulario.

    El navegador manda el encabezado Origin en toda petición que no es GET. Si falta o es
    de otro sitio, se rechaza con 403: así otra página no puede usar la sesión de la
    contraparte (CSRF). La cookie además es SameSite=Strict.
    """
    if solicitud.method in _METODOS_SEGUROS:
        return
    origen = (solicitud.headers.get("origin") or "").rstrip("/")
    permitidos = {url.rstrip("/") for url in config.frontend_urls}
    if not origen or origen not in permitidos:
        raise OrigenNoPermitidoError()


def sesion_del_formulario(
    formulario_id: str,
    solicitud: Request,
    _origen: None = Depends(exigir_origen_propio),
    config: AppConfig = Depends(obtener_config),
    servicio: SesionFormularioService = Depends(obtener_servicio_sesion),
) -> SesionFormulario:
    """Exige la llave de sesión del formulario de la URL.

    Toda ruta que lee o modifica un formulario de la contraparte pasa por aquí. La llave
    llega en la cookie de ese formulario (ver api.sesion_cookie) y tiene que ser válida,
    del acceso y del PIN vigentes, y de este formulario: la de otro formulario se rechaza
    igual que una falsa (401, mismo mensaje). Las acciones que modifican, además, tienen
    que venir de la página del formulario (Origin). Si el formulario se puede modificar en
    su estado actual lo decide el servicio de cada ruta.
    """
    token = sesion_cookie.leer(solicitud, formulario_id, sesion_cookie.es_segura(config))
    if not token:
        raise SesionFormularioInvalidaError("sin llave")
    sesion = servicio.validar(token)
    if sesion.formulario_id != formulario_id:
        raise SesionFormularioInvalidaError("la llave es de otro formulario")
    return sesion


def obtener_alertas_portal(solicitud: Request) -> Optional[IAlertasPortal]:
    """Obtiene el adaptador de alertas del portal registrado en app.state."""
    return getattr(solicitud.app.state, 'alertas_portal', None)


def obtener_carga_handler(
    repo: RepositorioExpediente = Depends(obtener_repo_expediente),
    repo_doc: RepositorioDocumento = Depends(obtener_repo_documento),
    storage: IAlmacenamiento = Depends(obtener_storage),
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
    alertas_portal: Optional[IAlertasPortal] = Depends(obtener_alertas_portal),
) -> CargaDocumentoHandler:
    """Instancia el handler de carga de documentos."""
    documento_service = DocumentoService(repo_doc, storage)
    validador = ValidadorCargaDocumento()
    return CargaDocumentoHandler(
        repo_expediente=repo,
        documentos_service=documento_service,
        validador=validador,
        auditoria_service=repo_auditoria,
        alertas_service=alertas_portal,
    )


def obtener_configuracion_campos_complejos() -> ConfiguracionCamposComplejos:
    """Instancia la configuración estándar de campos complejos para comparación."""
    return ConfiguracionCamposComplejos.por_defecto()


def obtener_comparador(
    repo: RepositorioExpediente = Depends(obtener_repo_expediente),
    repo_doc: RepositorioDocumento = Depends(obtener_repo_documento),
    storage: IAlmacenamiento = Depends(obtener_storage),
    config: ConfiguracionCamposComplejos = Depends(obtener_configuracion_campos_complejos),
) -> ComparadorService:
    """Instancia el servicio de comparación de versiones."""
    documento_service = DocumentoService(repo_doc, storage)
    rendereador = RendereadorReporteService(configuracion=config)
    return ComparadorService(
        repo_expediente=repo,
        documentos_service=documento_service,
        rendereador=rendereador,
        configuracion=config,
    )


def obtener_aprobacion_rechazo_handler(
    repo: RepositorioExpediente = Depends(obtener_repo_expediente),
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
    alertas_portal: Optional[IAlertasPortal] = Depends(obtener_alertas_portal),
    acceso_service: AccesoManualService = Depends(obtener_servicio_acceso),
    email_service: INotificador = Depends(obtener_servicio_email),
) -> AprobacionRechazoHandler:
    """Instancia el handler de aprobación y rechazo de expedientes."""
    return AprobacionRechazoHandler(
        repo_expediente=repo,
        repo_auditoria=repo_auditoria,
        acceso_service=acceso_service,
        email_service=email_service,
        alertas_service=alertas_portal,
    )


def obtener_devolucion_handler(
    repo: RepositorioExpediente = Depends(obtener_repo_expediente),
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
    alertas_portal: Optional[IAlertasPortal] = Depends(obtener_alertas_portal),
    acceso_service: AccesoManualService = Depends(obtener_servicio_acceso),
    email_service: INotificador = Depends(obtener_servicio_email),
) -> DevolucionCorreccionHandler:
    """Instancia el handler de devolución para corrección de expedientes."""
    return DevolucionCorreccionHandler(
        repo_expediente=repo,
        acceso_service=acceso_service,
        repo_auditoria=repo_auditoria,
        alertas_service=alertas_portal,
        email_service=email_service,
    )


def obtener_servicio_firma(
    request: Request,
    repo: RepositorioFirma = Depends(obtener_repo_firma),
    storage: IAlmacenamiento = Depends(obtener_storage),
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
    alertas_portal: Optional[IAlertasPortal] = Depends(obtener_alertas_portal),
) -> FirmaService:
    config = request.app.state.config
    return FirmaService(
        repo=repo,
        zoho=request.app.state.zoho_sign,
        storage=storage,
        webhook_secret=config.zoho_sign.webhook_secret,
        repo_auditoria=repo_auditoria,
        alertas_portal=alertas_portal,
    )


def obtener_servicio_formulario(
    solicitud: Request,
    repo: RepositorioFormulario = Depends(obtener_repo_formulario),
    repo_doc: RepositorioDocumento = Depends(obtener_repo_documento),
    extractor: ExtractorIAImp = Depends(obtener_extractor),
    storage: IAlmacenamiento = Depends(obtener_storage),
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
) -> FormularioService:
    return FormularioService(
        repo=repo,
        repo_doc=repo_doc,
        extractor=extractor,
        storage=storage,
        repo_auditoria=repo_auditoria,
        alertas_portal=obtener_alertas_portal(solicitud),
    )


def obtener_servicio_expediente(
    solicitud: Request,
    repo: RepositorioExpediente = Depends(obtener_repo_expediente),
    storage: IAlmacenamiento = Depends(obtener_storage),
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
    acceso_service: AccesoManualService = Depends(obtener_servicio_acceso),
    email_service: INotificador = Depends(obtener_servicio_email),
    carga_handler: CargaDocumentoHandler = Depends(obtener_carga_handler),
    comparador: ComparadorService = Depends(obtener_comparador),
    aprobacion_rechazo: AprobacionRechazoHandler = Depends(obtener_aprobacion_rechazo_handler),
    devolucion: DevolucionCorreccionHandler = Depends(obtener_devolucion_handler),
) -> ExpedienteService:
    return ExpedienteService(
        repo=repo,
        storage=storage,
        carga_handler=carga_handler,
        comparador=comparador,
        aprobacion_rechazo_handler=aprobacion_rechazo,
        devolucion_handler=devolucion,
        repo_auditoria=repo_auditoria,
        acceso_service=acceso_service,
        email_service=email_service,
    )


def obtener_servicio_auditoria(
    request: Request,
    repo_auditoria: RepositorioAuditoria = Depends(obtener_repo_auditoria),
    repo_expediente: RepositorioExpediente = Depends(obtener_repo_expediente),
    config: AppConfig = Depends(obtener_config),
) -> AuditoriaService:
    return AuditoriaService(repo_auditoria, repo_expediente, config.secret_key)


def obtener_servicio_validacion(
    repo: RepositorioValidacion = Depends(obtener_repo_validacion),
    orquestador: OrquestadorValidacionDocumentos = Depends(obtener_orquestador),
) -> ValidacionService:
    return ValidacionService(repo, orquestador)


def obtener_servicio_verificacion_sagrilaft(
    repo: RepositorioExpediente = Depends(obtener_repo_expediente),
    config: AppConfig = Depends(obtener_config),
) -> ServicioVerificacionSagrilaft:
    consultor = obtener_consultor_listas(config.listas_cautela)
    return ServicioVerificacionSagrilaft(consultor, repo)


def ia_bajo_demanda_habilitada(config: AppConfig = Depends(obtener_config)) -> bool:
    """Estado de IA_RUTAS_BAJO_DEMANDA (única fuente: AppConfig.aws)."""
    return config.aws.rutas_bajo_demanda_habilitadas


def exigir_ia_bajo_demanda(habilitada: bool = Depends(ia_bajo_demanda_habilitada)) -> None:
    """Corta las rutas de IA bajo demanda cuando están apagadas, antes de llamar a Bedrock.

    Responde 404, como si la ruta no existiera, para no anunciar funciones apagadas. La
    lectura con IA al subir un documento no pasa por aquí y sigue funcionando.
    """
    if not habilitada:
        raise HTTPException(status_code=404, detail="Not Found")


def sagrilaft_habilitado(config: AppConfig = Depends(obtener_config)) -> bool:
    """Estado del feature flag PROVEEDOR_LISTAS_CAUTELA (única fuente: AppConfig)."""
    return config.listas_cautela.proveedor != PROVEEDOR_DESHABILITADO


def exigir_sagrilaft_habilitado(habilitado: bool = Depends(sagrilaft_habilitado)) -> None:
    """Corta la petición HTTP antes de llegar al servicio si el flag está apagado.

    El adaptador Deshabilitado (Null Object) sigue existiendo para quien lo
    inyecte directamente, pero los endpoints HTTP de verificación/descarga no
    deben ejecutar una consulta que en realidad no verifica nada.
    """
    if not habilitado:
        raise HTTPException(
            status_code=409,
            detail=(
                "La verificación SAGRILAFT está deshabilitada por configuración "
                "(PROVEEDOR_LISTAS_CAUTELA=deshabilitado)."
            ),
        )
