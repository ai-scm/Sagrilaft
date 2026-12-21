"""
Router de formularios — responsabilidades HTTP exclusivamente.

SRP : parsea solicitudes, delega al servicio y devuelve respuestas.
      Toda la lógica de negocio vive en FormularioService.
DIP : depende de api.dependencies, no de infrastructure directamente.
"""

from typing import List, Optional
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from starlette.responses import Response

from api.dependencies import (
    exigir_ia_bajo_demanda,
    obtener_max_upload_mb,
    obtener_servicio_acceso,
    obtener_servicio_formulario,
    AppConfig,
    SesionFormulario,
    exigir_origen_propio,
    obtener_config,
    obtener_servicio_sesion,
    sesion_del_formulario,
)
from api import sesion_cookie
from domain.utils.archivos import (
    ArchivoDemasiadoGrandeError,
    ArchivoDocumentoInvalidoError,
    TipoDocumentoNoPermitidoError,
    leer_archivo_limitado,
    validar_archivo_diligenciamiento,
)
from api.schemas import (
    CredencialesAccesoManual,
    DocumentoResponse,
    DescargaPdfResponse,
    FormularioConSesion,
    FormularioResponse,
    FormularioUpdate,
    FechaServidorResponse,
    ResultadoValidacionEnvio,
    SesionFormularioResponse,
    SolicitudEnvioFormulario,
)
from api.limitador import limitador
from api.transformadores import construir_respuesta_documento
from services.acceso_manual.acceso_manual_service import AccesoManualService
from services.formulario.formulario_service import FormularioService
from services.sesion.sesion_formulario_service import SesionFormularioService
from domain.excepciones import CorreoDestinatarioNoRegistradoError
from domain.auditoria.entidades import ActorTipo

enrutador = APIRouter(prefix="/api/formularios", tags=["formularios"])


@enrutador.get("/fecha-servidor", response_model=FechaServidorResponse)
def obtener_fecha_servidor() -> FechaServidorResponse:
    """Retorna la fecha actual del servidor normalizada a hora de Colombia."""
    ahora = datetime.now(ZoneInfo("America/Bogota"))
    return FechaServidorResponse(
        dia=ahora.day,
        mes=ahora.month,
        year=ahora.year,
        iso=ahora.isoformat(),
    )


# ─── Recuperación de sesión ──────────────────────────────────────────────────
# IMPORTANTE: esta ruta debe declararse ANTES de /{formulario_id} para que
# FastAPI no capture "/sesion/recuperar-por-acceso" como un valor de {formulario_id}.


@enrutador.post(
    "/sesion/recuperar-por-acceso",
    response_model=FormularioConSesion,
    responses={
        401: {"description": "Código de petición o PIN incorrecto"},
        409: {"description": "El formulario ya fue enviado y no está disponible para recuperación"},
        410: {"description": "El acceso ha expirado"},
        403: {"description": "La solicitud no viene del formulario"},
        429: {"description": "Demasiados intentos. Espere un momento antes de reintentar"},
    },
    dependencies=[Depends(exigir_origen_propio)],
)
@limitador.limit("5/minute")
def recuperar_sesion_por_acceso_manual(
    request: Request,
    credenciales: CredencialesAccesoManual,
    response: Response,
    servicio: AccesoManualService = Depends(obtener_servicio_acceso),
    servicio_sesion: SesionFormularioService = Depends(obtener_servicio_sesion),
    config: AppConfig = Depends(obtener_config),
) -> dict:
    """
    Recupera un borrador activo mediante el par (código de petición + PIN).

    Flujo de recuperación soportado para formularios creados a través del
    portal interno de acceso manual.

    Respuestas:
      200 — Formulario encontrado; cuerpo contiene el borrador completo y el vencimiento
            de la sesión. La llave queda en una cookie HttpOnly de este formulario, que
            las demás acciones exigen.
      401 — Código de petición o PIN incorrecto (error intencionalmente genérico).
      409 — El formulario ya fue enviado; no es recuperable como borrador.
    """
    formulario = servicio.buscar_formulario_por_credenciales(
        credenciales.codigo_peticion,
        credenciales.pin,
    )
    sesion = servicio_sesion.emitir(formulario["id"])
    sesion_cookie.poner(response, formulario["id"], sesion.token, sesion.vence, sesion_cookie.es_segura(config))
    return {**formulario, "sesion": {"vence": sesion.vence}}


# ─── La sesión de un formulario abierto ──────────────────────────────────────
# Las tres exigen la llave de ESE formulario (cookie) y no son públicas.

@enrutador.get(
    "/{formulario_id}/sesion",
    response_model=FormularioConSesion,
    responses={401: {"description": "Sin llave, o la llave no es válida, venció o es de otro formulario"}},
)
def recuperar_sesion(
    formulario_id: str,
    response: Response,
    sesion: SesionFormulario = Depends(sesion_del_formulario),
    servicio: AccesoManualService = Depends(obtener_servicio_acceso),
    servicio_sesion: SesionFormularioService = Depends(obtener_servicio_sesion),
    config: AppConfig = Depends(obtener_config),
) -> dict:
    """Al recargar la página: devuelve el formulario de la sesión vigente y la renueva."""
    nueva = servicio_sesion.renovar(sesion)
    sesion_cookie.poner(response, formulario_id, nueva.token, nueva.vence, sesion_cookie.es_segura(config))
    return {**servicio.formulario_de_la_sesion(formulario_id), "sesion": {"vence": nueva.vence}}


@enrutador.post(
    "/{formulario_id}/sesion/renovar",
    response_model=SesionFormularioResponse,
    responses={
        401: {"description": "Sin llave, o la llave no es válida, venció o es de otro formulario"},
        403: {"description": "La solicitud no viene del formulario"},
        429: {"description": "Demasiadas solicitudes. Espere un momento antes de reintentar"},
    },
)
@limitador.limit("30/minute")
def renovar_sesion(
    request: Request,
    formulario_id: str,
    response: Response,
    sesion: SesionFormulario = Depends(sesion_del_formulario),
    servicio_sesion: SesionFormularioService = Depends(obtener_servicio_sesion),
    config: AppConfig = Depends(obtener_config),
) -> SesionFormularioResponse:
    """Cambia la llave vigente por una nueva. El formulario la pide solo con actividad."""
    nueva = servicio_sesion.renovar(sesion)
    sesion_cookie.poner(response, formulario_id, nueva.token, nueva.vence, sesion_cookie.es_segura(config))
    return SesionFormularioResponse(vence=nueva.vence)


@enrutador.delete(
    "/{formulario_id}/sesion",
    status_code=204,
    responses={401: {"description": "Sin llave, o la llave no es válida, venció o es de otro formulario"}},
    dependencies=[Depends(sesion_del_formulario)],
)
def cerrar_sesion(formulario_id: str, config: AppConfig = Depends(obtener_config)) -> Response:
    """Cierra la sesión: borra la cookie de este formulario. Lo usan "salir" y el cierre por inactividad."""
    respuesta = Response(status_code=204)
    sesion_cookie.borrar(respuesta, formulario_id, sesion_cookie.es_segura(config))
    return respuesta


# ─── Endpoints de formulario ─────────────────────────────────────────────────

# Todo formulario nace con un acceso (lo crea el portal interno) y la contraparte lo abre
# con código + PIN o con el enlace del correo. Por eso no hay ruta pública para crear
# formularios ni para leerlos por código: el ingreso ya devuelve el formulario.
# Todas las rutas de abajo exigen la llave de sesión de ese formulario.

@enrutador.put(
    "/{formulario_id}",
    response_model=FormularioResponse,
    dependencies=[Depends(sesion_del_formulario)],
)
def actualizar_formulario(
    formulario_id: str,
    datos: FormularioUpdate,
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> FormularioResponse:
    """Actualiza un formulario en estado borrador (guardado parcial)."""
    return servicio.actualizar(formulario_id, datos.model_dump(exclude_unset=True))


@enrutador.post(
    "/{formulario_id}/enviar",
    response_model=ResultadoValidacionEnvio,
    responses={
        400: {"description": "El formulario no puede modificarse en su estado actual"},
        401: {"description": "Sin llave de sesión, o la llave no es válida o es de otro formulario"},
        409: {"description": "El formulario ya fue enviado anteriormente"},
        429: {"description": "Demasiados intentos. Espere un momento antes de reintentar"},
    },
    dependencies=[Depends(sesion_del_formulario)],
)
@limitador.limit("10/minute")
def enviar_formulario(
    request: Request,
    formulario_id: str,
    solicitud: Optional[SolicitudEnvioFormulario] = Body(None),
    servicio_acceso: AccesoManualService = Depends(obtener_servicio_acceso),
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> ResultadoValidacionEnvio:
    """
    Envío final del formulario. Valida campos requeridos y bloquea edición posterior.

    La autorización la da la llave de sesión (ver sesion_del_formulario): ya no se
    mandan código, PIN ni token del enlace en el cuerpo.

    Requisito: el destinatario debe haber registrado su correo electrónico.
    """
    alertas = solicitud.alertas_ignoradas if solicitud else []

    # Validación crítica: correo destinatario DEBE estar registrado
    actor_id = servicio_acceso.obtener_correo_destinatario(formulario_id)
    if not actor_id or not actor_id.strip():
        raise CorreoDestinatarioNoRegistradoError(formulario_id)
    
    resultado_dominio = servicio.enviar(formulario_id, actor_id=actor_id, alertas=alertas)
    if resultado_dominio.valido:
        # Deja constancia de que el acceso se usó para enviar.
        servicio_acceso.marcar_consumido_al_enviar(formulario_id)
    return ResultadoValidacionEnvio(
        valido=resultado_dominio.valido,
        errores=[
            {"campo": e.campo, "mensaje": e.mensaje} for e in resultado_dominio.errores
        ],
    )


@enrutador.get(
    "/{formulario_id}/pdf",
    summary="Descargar PDF oficial del formulario",
    description=(
        "Con almacenamiento en S3 responde un enlace temporal (5 minutos) en JSON; el "
        "formulario lo abre para descargar. En local entrega el archivo."
    ),
    response_model=None,
    responses={200: {"model": DescargaPdfResponse, "description": "Enlace temporal de S3, o el PDF en local"}},
    dependencies=[Depends(sesion_del_formulario)],
)
def descargar_pdf_oficial(
    formulario_id: str,
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> Response:
    """PDF del formulario enviado, solo por id y con la llave de sesión.

    Un enlace del navegador no puede llevar la llave, y la llave nunca va en una URL. Por
    eso el formulario pide esta ruta con la llave en la cabecera y recibe un enlace
    temporal de S3, que sí puede abrir (y que no lleva la llave).
    """
    info = servicio.descargar_pdf_oficial(formulario_id)
    if info.es_url:
        return JSONResponse(
            DescargaPdfResponse(url=info.valor, nombre_archivo=info.nombre_archivo).model_dump(),
            headers={"Cache-Control": "no-store"},
        )
    return FileResponse(
        path=info.valor,
        filename=info.nombre_archivo,
        media_type=info.content_type,
    )


# ─── Endpoints de documentos adjuntos ────────────────────────────────────────

@enrutador.post(
    "/{formulario_id}/documentos",
    response_model=DocumentoResponse,
    dependencies=[Depends(sesion_del_formulario)],
)
@limitador.limit("60/minute")
async def subir_documento(
    request: Request,
    formulario_id: str,
    tipo_documento: str = Form(...),
    archivo: UploadFile = File(...),
    servicio: FormularioService = Depends(obtener_servicio_formulario),
    max_upload_mb: int = Depends(obtener_max_upload_mb),
) -> DocumentoResponse:
    """
    Sube un documento y extrae sus datos con IA de forma inmediata.

    Flujo event-driven: cada carga dispara UNA sola llamada a Bedrock
    para el tipo_documento recibido, sin iterar sobre otros documentos.
    """
    try:
        validar_archivo_diligenciamiento(
            tipo_documento=tipo_documento,
            nombre_archivo=archivo.filename or "",
            content_type=archivo.content_type,
        )
    except TipoDocumentoNoPermitidoError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except ArchivoDocumentoInvalidoError as e:
        raise HTTPException(status_code=415, detail=str(e))

    try:
        contenido = await leer_archivo_limitado(archivo, max_upload_mb)
    except ArchivoDemasiadoGrandeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    resultado = await servicio.guardar_documento(
        formulario_id=formulario_id,
        tipo_documento=tipo_documento,
        contenido_bytes=contenido,
        nombre_archivo=archivo.filename,
        content_type=archivo.content_type,
        subido_por=ActorTipo.CONTRAPARTE,
    )
    return construir_respuesta_documento(resultado)


@enrutador.delete("/{formulario_id}/documentos/{doc_id}", dependencies=[Depends(sesion_del_formulario)])
def eliminar_documento(
    formulario_id: str,
    doc_id: str,
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> dict:
    """Elimina un documento adjunto del formulario."""
    servicio.eliminar_documento(formulario_id, doc_id)
    return {"mensaje": "Documento eliminado"}


@enrutador.get(
    "/{formulario_id}/documentos",
    response_model=List[DocumentoResponse],
    dependencies=[Depends(sesion_del_formulario)],
)
def listar_documentos(
    formulario_id: str,
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> List[DocumentoResponse]:
    """Lista todos los documentos adjuntos de un formulario."""
    return servicio.listar_documentos(formulario_id)


# ─── Endpoints de pre-llenado con IA ─────────────────────────────────────────
# Apagados por defecto (IA_RUTAS_BAJO_DEMANDA): ninguna pantalla los usa. El prellenado
# real ocurre al subir cada documento (subir_documento devuelve campos_sugeridos).

@enrutador.post(
    "/{formulario_id}/documentos/{doc_id}/prefill",
    dependencies=[Depends(exigir_ia_bajo_demanda), Depends(sesion_del_formulario)],
)
async def prellenar_desde_documento(
    formulario_id: str,
    doc_id: str,
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> dict:
    """
    Escanea un documento con IA y retorna campos sugeridos para pre-llenado.

    El sistema procesa el adjunto y sugiere valores para el formulario
    con base en la información extraída.
    """
    return await servicio.prellenar_documento(formulario_id, doc_id)


@enrutador.post(
    "/{formulario_id}/prefill-all",
    dependencies=[Depends(exigir_ia_bajo_demanda), Depends(sesion_del_formulario)],
)
async def prellenar_todos_documentos(
    formulario_id: str,
    servicio: FormularioService = Depends(obtener_servicio_formulario),
) -> dict:
    """
    Escanea todos los documentos adjuntos con IA y retorna campos
    consolidados para pre-llenado completo del formulario.
    """
    return await servicio.prellenar_todos(formulario_id)
