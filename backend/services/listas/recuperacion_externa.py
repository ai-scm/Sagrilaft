"""Recuperación, después del cierre y sin gastar créditos, de lo que una consulta externa no trajo.

`revisar_pendientes` la llama el trabajador de listas cada minuto. Mira las consultas
externas cerradas dentro de los días de seguimiento que tienen reporte de Tusdatos, solo del
ambiente actual, y en cada una:

- Evidencia tardía: vuelve a pedir el PDF y las capturas que no llegaron antes del cierre,
  10 min, 1 h y 4 h después, y las suma a la misma consulta.
- Seguimiento de fuentes pendientes: con el plan Cumplimiento 360 Tusdatos recarga solo las
  fuentes indisponibles «a lo largo de los días» y completa el mismo reporte, sin cobrar
  («Recarga de fuentes indisponibles»,
  https://tusdatos-ayuda.freshdesk.com/support/solutions/articles/151000031728). A 1 h, 6 h,
  24 h y luego una vez al día se relee el reporte:
  - si alguna fuente pendiente ya llegó, se admite una actualización (`RELECTURA`);
  - si no, y las fuentes están operativas, una recarga manual (`RECARGA`, `/api/retry`),
    como máximo `MAX_RECARGAS` por consulta original.

Cada actualización o recarga es una consulta nueva enlazada a la anterior
(`consulta_previa_id`): la cerrada no se toca. Este módulo es el dueño del formato de
`manifiesto.recupera`, que la ejecución lee (modo y aviso al revisor).
"""
import logging
from dataclasses import dataclass
from datetime import timedelta

from domain.listas.contratos_tusdatos import VERSION_CONTRATO_TUSDATOS
from services.listas.admision_externa import ambiente_de, bloquear_documento, documento_de
from services.listas.evidencia_externa import capturas_disponibles
from services.listas.salud_proveedor_externo import VIGENCIA_SALUD_RECARGA

# PDF y capturas que no llegaron antes del cierre: se vuelven a pedir estas veces.
ESPERAS_RECUPERACION = (timedelta(minutes=10), timedelta(hours=1), timedelta(hours=4))
MAX_RECARGAS = 3               # Recargas manuales (/api/retry) por consulta original, después del cierre.
RELECTURA, RECARGA = "relectura", "recarga"  # Modos de una consulta que completa otra (manifiesto.recupera.modo).
EVENTO_SEGUIMIENTO = "SEGUIMIENTO_FUENTES_REVISADO"
registro = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConsultaCerrada:
    """Lo necesario para recuperar, después del cierre, lo que una consulta no alcanzó a traer."""
    id: object
    estado: str
    expediente_id: str | None
    creado_en: object
    finalizada_en: object
    criterio: dict
    manifiesto: dict
    resultado: dict | None
    reporte_id: str
    dest: str | None
    evidencias: frozenset
    eventos: frozenset


# ── Formato de `manifiesto.recupera` ────────────────────────────────────────

def fuentes_no_consultadas(resultado: dict) -> list[str]:
    """Fuentes que no se pudieron consultar, en el contrato propio o en el anterior (2.0)."""
    if resultado.get("version_contrato") == VERSION_CONTRATO_TUSDATOS:
        return [f["codigo"] for f in resultado.get("fuentes") or () if f.get("estado") == "NO_CONSULTADA" and f.get("codigo")]
    return [c.get("fuente_codigo") for c in resultado.get("cobertura") or ()
            if c.get("estado") == "FALLIDA" and c.get("fuente_codigo")]


def aviso_recuperacion(consulta) -> str | None:
    """Texto del aviso al revisor si la consulta completa otra (relectura del reporte o recarga)."""
    recupera = (consulta.manifiesto or {}).get("recupera") or {}
    if not recupera:
        return None
    if recupera.get("modo") == RELECTURA:
        return (f"Actualización de la consulta {recupera.get('consulta_id')}: Tusdatos completó en su reporte "
                "fuentes que estaban pendientes. No se volvió a consultar ni se gastó crédito")
    return (f"Recarga automática de la consulta {recupera.get('consulta_id')} (recarga {recupera.get('recargas') or recupera.get('intento')} "
            f"de {MAX_RECARGAS}): se pidió a Tusdatos volver a consultar las fuentes pendientes. "
            "No se gastó crédito")


def _fecha(valor):
    from datetime import datetime
    try:
        return datetime.fromisoformat(valor) if isinstance(valor, str) else None
    except ValueError:
        return None


def esperas_seguimiento(dias: int) -> tuple[timedelta, ...]:
    """Esperas entre lecturas del reporte: 1 h, 6 h y 24 h después del cierre, y luego una vez al día."""
    return (timedelta(hours=1), timedelta(hours=5), timedelta(hours=18)) + (timedelta(days=1),) * max(dias - 1, 0)


# ── Revisión de consultas cerradas ──────────────────────────────────────────

def revisar_pendientes(modalidad, trabajador):
    """Recupera sin gastar créditos lo que quedó incompleto en consultas ya cerradas."""
    entorno = trabajador.politica.entorno
    if not modalidad.disponible(entorno):
        return
    configuracion = modalidad.cliente(entorno).configuracion
    if not getattr(configuracion, "recuperar", False):
        return
    for cerrada in _cerradas_recientes(modalidad, trabajador, timedelta(days=configuracion.dias_seguimiento)):
        for paso in (_recuperar_evidencia, _seguir_pendientes):
            try:
                paso(modalidad, trabajador, cerrada)
            except Exception as error:  # Una consulta con problemas no frena la revisión de las demás.
                registro.error("Tusdatos: no se pudo revisar la consulta cerrada %s: %s", cerrada.id, type(error).__name__)


def _cerradas_recientes(modalidad, trabajador, ventana):
    """Consultas externas cerradas dentro de `ventana` que tienen reporte de Tusdatos."""
    from sqlalchemy import select
    from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION, PROVEEDOR
    from infrastructure.persistencia.modelos_listas import (
        ConsultaLista, EventoConsulta, EvidenciaConsulta, ProgresoConsultaExterna,
    )
    desde = trabajador.repositorio.reloj() - max(ventana, ESPERAS_RECUPERACION[-1] * 2)
    with trabajador.sesiones() as sesion:
        filas = sesion.execute(select(ConsultaLista, ProgresoConsultaExterna.reporte_id, ProgresoConsultaExterna.respuesta_filtrada)
            .join(ProgresoConsultaExterna, ProgresoConsultaExterna.consulta_id == ConsultaLista.id)
            .where(ConsultaLista.implementacion == modalidad.implementacion, ConsultaLista.proveedor == PROVEEDOR,
                   ConsultaLista.estado.in_(("COMPLETADA", "PARCIAL", "FALLIDA")), ConsultaLista.finalizada_en >= desde,
                   ProgresoConsultaExterna.reporte_id.is_not(None))
            .order_by(ConsultaLista.finalizada_en, ConsultaLista.id)).all()
        # Solo las del ambiente actual: el reporte de una consulta del sandbox no existe en el servicio
        # real (y al revés), así que pedirle PDF, capturas o recargas sería inútil o mezclaría datos.
        ambiente = modalidad.ambiente_actual(trabajador.politica.entorno)
        filas = [f for f in filas if (f[0].manifiesto or {}).get("adaptador") == ADAPTADOR_VERSION
                 and ambiente_de(f[0].manifiesto) == ambiente]
        ids = [f[0].id for f in filas]
        evidencias, eventos = {}, {}
        if ids:
            for consulta_id, tipo in sesion.execute(select(EvidenciaConsulta.consulta_id, EvidenciaConsulta.tipo)
                                                     .where(EvidenciaConsulta.consulta_id.in_(ids))):
                evidencias.setdefault(consulta_id, set()).add(tipo)
            for consulta_id, tipo in sesion.execute(select(EventoConsulta.consulta_id, EventoConsulta.tipo)
                                                     .where(EventoConsulta.consulta_id.in_(ids))):
                eventos.setdefault(consulta_id, set()).add(tipo)
        return [ConsultaCerrada(id=c.id, estado=c.estado, expediente_id=c.expediente_id, creado_en=c.creado_en,
                                finalizada_en=c.finalizada_en, criterio=c.criterio_original, manifiesto=c.manifiesto,
                                resultado=c.resultado, reporte_id=reporte_id, dest=(filtrada or {}).get("dest"),
                                evidencias=frozenset(evidencias.get(c.id, ())), eventos=frozenset(eventos.get(c.id, ())))
                for c, reporte_id, filtrada in filas]


def _recuperar_evidencia(modalidad, trabajador, cerrada):
    """Vuelve a pedir el PDF y las capturas que no llegaron antes del cierre."""
    from domain.listas.contratos import Criterio
    from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION, FUENTES_POR_CODIGO, traducir_criterio
    from infrastructure.listas.tusdatos.cliente import PdfPendiente
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos
    cliente = modalidad.cliente(trabajador.politica.entorno)
    capturables = [c for c in cerrada.manifiesto.get("fuentes") or () if c in FUENTES_POR_CODIGO and FUENTES_POR_CODIGO[c].captura]
    falta_pdf = "PDF_PROVEEDOR" not in cerrada.evidencias
    # Solo si no se alcanzaron a pedir: si Tusdatos respondió que no hay, no hay.
    faltan_capturas = bool(getattr(cliente.configuracion, "capturas", False) and cerrada.dest and capturables
                           and "CAPTURA_PROVEEDOR" not in cerrada.evidencias
                           and "CAPTURAS_PROVEEDOR_OMITIDAS" in cerrada.eventos)
    if not (falta_pdf or faltan_capturas):
        return
    repositorio = trabajador.repositorio
    if repositorio.reclamar_reintento_evidencia(cerrada.id, ESPERAS_RECUPERACION) is None:
        return
    if falta_pdf:
        solicitud = traducir_criterio(Criterio.model_validate(cerrada.criterio))
        try:
            documento = cliente.pdf(cerrada.reporte_id, es_nit=solicitud.es_nit)
        except ErrorTusdatos:
            documento = None
        if documento is not None and not isinstance(documento, PdfPendiente):
            repositorio.agregar_evidencia_tardia(cerrada.id, "PDF_PROVEEDOR", trabajador.custodia.guardar(documento.contenido),
                                                 "application/pdf", ADAPTADOR_VERSION)
    if faltan_capturas:
        for codigo, captura in capturas_disponibles(cliente, cerrada.dest, capturables):
            repositorio.agregar_evidencia_tardia(cerrada.id, "CAPTURA_PROVEEDOR", trabajador.custodia.guardar(captura.contenido),
                                                 "image/jpeg", ADAPTADOR_VERSION, fuente_codigo=codigo)


def _seguir_pendientes(modalidad, trabajador, cerrada):
    """Sigue el reporte de una consulta que cerró con fuentes pendientes, si ya toca.

    Tusdatos (plan Cumplimiento 360) recarga esas fuentes por su cuenta y completa el mismo
    reporte; leerlo es gratis. Si alguna ya llegó, se admite una actualización que relee el
    reporte. Si no, y las fuentes están operativas, se pide la recarga manual (`/api/retry`).
    """
    from infrastructure.listas.tusdatos.adaptador import fuentes_con_error
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos
    if cerrada.estado not in {"PARCIAL", "FALLIDA"} or not cerrada.resultado:
        return
    pendientes = set(fuentes_no_consultadas(cerrada.resultado))
    if not pendientes:
        return
    entorno = trabajador.politica.entorno
    configuracion = modalidad.cliente(entorno).configuracion
    repositorio = trabajador.repositorio
    recupera = cerrada.manifiesto.get("recupera") or {}
    # El seguimiento se cuenta desde el cierre de la consulta original, no desde cada actualización.
    desde = _fecha(recupera.get("desde")) or cerrada.finalizada_en
    if repositorio.reloj() > desde + timedelta(days=configuracion.dias_seguimiento):
        return
    documento = documento_de(cerrada.criterio)
    with trabajador.sesiones() as sesion:
        if _posteriores(modalidad, sesion, cerrada, documento)[0]:
            return  # La sigue la consulta más nueva de ese documento (su actualización o una del usuario).
    turno = repositorio.reclamar_reintento_evidencia(cerrada.id, esperas_seguimiento(configuracion.dias_seguimiento),
                                                     evento=EVENTO_SEGUIMIENTO)
    if turno is None:
        return
    cliente = modalidad.cliente(entorno)
    try:
        reporte = cliente.reporte(cerrada.reporte_id)
    except ErrorTusdatos:
        return  # Se vuelve a intentar en el próximo turno.
    siguen = fuentes_con_error(reporte.datos, pendientes)
    # Las recargas admitidas antes de este cambio no llevan `modo`: cada una contaba como intento.
    recargas = int(recupera.get("recargas") or (recupera.get("intento") if recupera and "modo" not in recupera else 0) or 0)
    with trabajador.sesiones() as sesion:
        if _posteriores(modalidad, sesion, cerrada, documento)[1]:
            recargas = MAX_RECARGAS  # Tusdatos ya rechazó una recarga de este reporte: no se insiste.
    if pendientes - siguen:
        modo = RELECTURA
    elif recargas < MAX_RECARGAS and not modalidad.salud.codigos_caidos(entorno, pendientes, VIGENCIA_SALUD_RECARGA):
        modo, recargas = RECARGA, recargas + 1
    else:
        return  # Siguen pendientes (o caídas): Tusdatos sigue recargando; se mira en el próximo turno.
    validado = (cerrada.resultado or {}).get("documento_validado")
    manifiesto = {**cerrada.manifiesto, "forzar": False, "recupera": {
        "consulta_id": str(cerrada.id), "reporte_id": cerrada.reporte_id,
        "intento": int(recupera.get("intento") or 0) + 1, "modo": modo, "recargas": recargas,
        "desde": desde.isoformat(), "pendientes": sorted(pendientes),
        "validado": validado if isinstance(validado, bool) else None}}
    with trabajador.sesiones.begin() as sesion:
        bloquear_documento(sesion, cerrada.expediente_id, documento)
        if _posteriores(modalidad, sesion, cerrada, documento)[0]:
            return  # Ya hay una consulta más nueva de ese documento (otra actualización o una del usuario).
        nueva = repositorio.admitir_recuperacion(cerrada.id, manifiesto, sesion_actual=sesion,
                                                 version_resultado=VERSION_CONTRATO_TUSDATOS, turno=turno)
    if nueva:
        registro.info("Tusdatos: %s %s de la consulta %s", "actualización" if modo == RELECTURA else "recarga",
                      nueva, cerrada.id)


def _posteriores(modalidad, sesion, cerrada, documento) -> tuple[bool, bool]:
    """Consultas más nuevas del mismo documento en el expediente: (hay una vigente, hubo una recarga rechazada).

    Una recuperación que terminó sin resultado (Tusdatos rechazó la recarga, o no se pudo releer
    el reporte) no reemplaza a la consulta que intentaba completar: el seguimiento sigue con esta.
    Si fue una recarga, no se vuelve a pedir."""
    from sqlalchemy import select
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    filas = sesion.execute(select(ConsultaLista.criterio_original, ConsultaLista.consulta_previa_id, ConsultaLista.estado,
                                  ConsultaLista.resultado, ConsultaLista.manifiesto).where(
        ConsultaLista.expediente_id == cerrada.expediente_id, ConsultaLista.implementacion == modalidad.implementacion,
        ConsultaLista.creado_en > cerrada.creado_en, ConsultaLista.id != cerrada.id))
    vigente = rechazada = False
    for fila in filas:
        if documento_de(fila.criterio_original) != documento:
            continue
        if fila.consulta_previa_id and fila.resultado is None and fila.estado in {"FALLIDA", "INDETERMINADA"}:
            rechazada = rechazada or ((fila.manifiesto or {}).get("recupera") or {}).get("modo") != RELECTURA
        else:
            vigente = True
    return vigente, rechazada
