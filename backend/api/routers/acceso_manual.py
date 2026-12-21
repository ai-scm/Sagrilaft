"""
Router de accesos manuales — portal interno SAGRILAFT.

Expone endpoints para que equipos de Ventas, Legal y Finanzas generen
y consulten accesos manuales al formulario SAGRILAFT.

SRP: parsea solicitudes HTTP y delega toda la lógica al AccesoManualService.
"""

from typing import List

from fastapi import APIRouter, Depends, Request, Response, status

from api import sesion_cookie
from api.dependencies import (
    AppConfig,
    exigir_origen_propio,
    obtener_config,
    obtener_servicio_acceso,
    obtener_servicio_sesion,
)
from api.limitador import limitador
from api.middleware.autenticacion import UsuarioPortalInterno, portal_interno
from api.rbac import contrapartes_permitidas
from api.schemas import (
    AccesoManualCreado,
    AccesoManualResumen,
    FormularioConSesion,
    IngresoConEnlace,
    SolicitudAccesoManual,
)
from domain.contratos import SolicitudCreacionAcceso
from services.acceso_manual.acceso_manual_service import AccesoManualService
from services.sesion.sesion_formulario_service import SesionFormularioService

enrutador = APIRouter(prefix="/api/accesos-manuales", tags=["accesos-manuales"])

_RATE_LIMIT_INGRESO_ENLACE = "30/minute"


# ─── 1. Creación ──────────────────────────────────────────────────────────────

@enrutador.post(
    "/",
    response_model=AccesoManualCreado,
    status_code=status.HTTP_201_CREATED,
    summary="Crear acceso manual",
    description=(
        "Genera credenciales únicas (código de petición + PIN) para que un cliente "
        "o proveedor acceda al formulario SAGRILAFT. El PIN se devuelve UNA SOLA VEZ "
        "y nunca se vuelve a exponer desde el backend."
    ),
)
def crear_acceso_manual_contraparte(
    solicitud_acceso_manual: SolicitudAccesoManual,
    usuario: UsuarioPortalInterno = Depends(portal_interno),
    servicio_acceso_manual: AccesoManualService = Depends(obtener_servicio_acceso),
) -> AccesoManualCreado:
    solicitud_dominio = SolicitudCreacionAcceso(
        tipo_contraparte=solicitud_acceso_manual.tipo_contraparte.value,
        razon_social=solicitud_acceso_manual.razon_social,
        correo_destinatario=str(solicitud_acceso_manual.correo_destinatario),
        area_responsable=solicitud_acceso_manual.area_responsable.value,
    )
    return servicio_acceso_manual.crear_acceso(
        solicitud_dominio,
        contrapartes_permitidas(usuario),
    )

@enrutador.post(
    "/{acceso_id}/reenviar",
    response_model=AccesoManualCreado,
    status_code=status.HTTP_200_OK,
    summary="Reenviar acceso manual",
    description="Regenera el PIN y reenvía el correo de acceso manual.",
)
def reenviar_acceso_manual_contraparte(
    acceso_id: str,
    usuario: UsuarioPortalInterno = Depends(portal_interno),
    servicio_acceso_manual: AccesoManualService = Depends(obtener_servicio_acceso),
) -> AccesoManualCreado:
    return servicio_acceso_manual.reenviar_acceso(
        acceso_id,
        contrapartes_permitidas(usuario),
    )


# ─── 2. Listado ───────────────────────────────────────────────────────────────

@enrutador.get(
    "/",
    response_model=List[AccesoManualResumen],
    summary="Listar accesos manuales",
    description="Devuelve todos los accesos creados ordenados del más reciente al más antiguo, con su estado calculado (activo, consumido o expirado).",
)
def obtener_accesos_manuales_creados(
    usuario: UsuarioPortalInterno = Depends(portal_interno),
    servicio: AccesoManualService = Depends(obtener_servicio_acceso),
) -> List[AccesoManualResumen]:
    return servicio.listar_accesos(contrapartes_permitidas(usuario))


# ─── 3. Ingreso con el enlace del correo ──────────────────────────────────────

@enrutador.post(
    "/enlace/ingresar",
    response_model=FormularioConSesion,
    summary="Ingresar con el enlace del correo",
    description=(
        "Cambia el token del enlace que recibe la contraparte por su formulario y su llave "
        "de sesión. El token viaja en el cuerpo, nunca en la URL, y sirve una sola vez: "
        "después se ingresa con código y PIN, que vienen en el mismo correo."
    ),
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Enlace inválido o ya usado"},
        status.HTTP_410_GONE: {"description": "El acceso expiró o el formulario ya fue enviado"},
        status.HTTP_403_FORBIDDEN: {"description": "La solicitud no viene del formulario"},
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "Demasiadas solicitudes. Espere un momento antes de reintentar"},
    },
    dependencies=[Depends(exigir_origen_propio)],
)
@limitador.limit(_RATE_LIMIT_INGRESO_ENLACE)
def ingresar_con_enlace(
    request: Request,
    solicitud: IngresoConEnlace,
    response: Response,
    servicio: AccesoManualService = Depends(obtener_servicio_acceso),
    servicio_sesion: SesionFormularioService = Depends(obtener_servicio_sesion),
    config: AppConfig = Depends(obtener_config),
) -> dict:
    formulario = servicio.ingresar_con_enlace(solicitud.token)
    sesion = servicio_sesion.emitir(formulario["id"])
    sesion_cookie.poner(response, formulario["id"], sesion.token, sesion.vence, sesion_cookie.es_segura(config))
    return {**formulario, "sesion": {"vence": sesion.vence}}
