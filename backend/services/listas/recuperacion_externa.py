"""Recuperación, después del cierre y sin gastar créditos, de lo que una consulta externa no trajo.

`revisar_pendientes` la llama el trabajador de listas cada minuto. Mira las consultas
externas cerradas dentro de los días de seguimiento que tienen reporte de Tusdatos, solo del
ambiente actual, y en cada una:

- Evidencia tardía: vuelve a pedir el PDF y las capturas que no llegaron antes del cierre,
  10 min, 1 h y 4 h después, y las suma a la misma consulta.
- Seguimiento de fuentes pendientes. Tusdatos reintenta sola y sin costo las fuentes indisponibles
  cada 15 minutos durante las primeras 72 horas (`dias_recarga_proveedor`), también en consultas
  por API, y completa el mismo reporte, PDF incluido («Recarga de fuentes indisponibles»,
  https://tusdatos-ayuda.freshdesk.com/support/solutions/articles/151000031728, y respuestas de
  Tusdatos del 2026-12-01 y 2026-12-02). A 1 h, 6 h, 24 h y luego una vez al día se relee el
  reporte; si alguna fuente pendiente ya llegó, se admite una actualización (`RELECTURA`). El
  sistema no pide recargas por su cuenta (decisión del 2026-12-02).

Después de esas 72 horas, quien revisa pide las recargas desde el portal («Reintentar fuentes
pendientes», `solicitar_reintento`, `/api/retry`): sin máximo, con `ESPERA_ENTRE_RECARGAS` entre una
y otra para cada persona consultada (el mismo documento en el expediente), y sin enviarla si
Tusdatos informa caídas todas las fuentes pendientes.

Cada actualización o recarga es una consulta nueva enlazada a la anterior
(`consulta_previa_id`): la cerrada no se toca. Este módulo es el dueño del formato de
`manifiesto.recupera`, que la ejecución lee (modo y aviso al revisor).
"""
import logging
from dataclasses import dataclass
from datetime import timedelta

from domain.listas.contratos_tusdatos import VERSION_CONTRATO_TUSDATOS
from domain.listas.errores import ConflictoListas
from services.listas.admision_externa import ambiente_de, bloquear_documento, documento_de
from services.listas.evidencia_externa import capturas_disponibles
from services.listas.modalidad_base import Admision
from services.listas.salud_proveedor_externo import VIGENCIA_SALUD_RECARGA

# PDF y capturas que no llegaron antes del cierre: se vuelven a pedir estas veces.
ESPERAS_RECUPERACION = (timedelta(minutes=10), timedelta(hours=1), timedelta(hours=4))
# Entre dos recargas (/api/retry) pedidas desde el portal para la misma persona consultada. Evita pedidos
# repetidos sin limitar la recuperación: no hay máximo de recargas (decisión del 2026-12-02).
ESPERA_ENTRE_RECARGAS = timedelta(minutes=30)
# Cada cuánto reintenta Tusdatos, por su cuenta, las fuentes pendientes durante sus días de recarga
# (confirmado por Tusdatos el 2026-12-02, también para consultas por API). Solo se usa para explicarlo.
MINUTOS_REINTENTO_PROVEEDOR = 15
# Margen de la ventana de seguimiento: la lectura diaria que cae justo al cumplirse los días (la del
# día 7) llega unos minutos tarde y sin él nunca se haría.
MARGEN_ULTIMA_LECTURA = timedelta(hours=1)
RELECTURA, RECARGA = "relectura", "recarga"  # Modos de una consulta que completa otra (manifiesto.recupera.modo).
# Quién la pidió (manifiesto.recupera.origen): el seguimiento (relecturas, y recargas hasta el 2026-12-02) o el portal.
SEGUIMIENTO, PORTAL = "seguimiento", "portal"
EVENTO_SEGUIMIENTO = "SEGUIMIENTO_FUENTES_REVISADO"
SIN_FUENTES_PENDIENTES = "Esta consulta no tiene fuentes pendientes que Tusdatos pueda recargar"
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

    @property
    def inicio_seguimiento(self):
        """El seguimiento se cuenta desde el cierre de la consulta original, no desde cada actualización."""
        return _fecha(((self.manifiesto or {}).get("recupera") or {}).get("desde")) or self.finalizada_en

    @property
    def fuentes_pendientes(self) -> frozenset[str]:
        """Fuentes que Tusdatos no pudo consultar, si la consulta cerró incompleta por ellas."""
        if self.estado not in {"PARCIAL", "FALLIDA"} or not self.resultado:
            return frozenset()
        return frozenset(fuentes_no_consultadas(self.resultado))


@dataclass(frozen=True)
class Posteriores:
    """Consultas más nuevas del mismo documento en el expediente."""
    vigente: bool   # Alguna sigue el caso (actualización, recarga o una consulta del usuario).
    en_curso: bool  # Alguna todavía no termina.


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
    # Las recargas sin origen o del seguimiento son anteriores al 2026-12-02, cuando el sistema también las pedía.
    quien = "pedida desde el portal" if recupera.get("origen") == PORTAL else "automática"
    return (f"Recarga {quien} de la consulta {recupera.get('consulta_id')}: se pidió a Tusdatos volver a consultar "
            "las fuentes pendientes. No se gastó crédito")


def _manifiesto_recuperacion(cerrada: ConsultaCerrada, modo: str, origen: str) -> dict:
    """Manifiesto de la consulta que completa a `cerrada` (una relectura o una recarga)."""
    recupera = cerrada.manifiesto.get("recupera") or {}
    validado = (cerrada.resultado or {}).get("documento_validado")
    return {**cerrada.manifiesto, "forzar": False, "recupera": {
        "consulta_id": str(cerrada.id), "reporte_id": cerrada.reporte_id,
        "intento": int(recupera.get("intento") or 0) + 1, "modo": modo, "origen": origen,
        "desde": cerrada.inicio_seguimiento.isoformat(), "pendientes": sorted(cerrada.fuentes_pendientes),
        "validado": validado if isinstance(validado, bool) else None}}


def _fecha(valor):
    from datetime import datetime
    try:
        return datetime.fromisoformat(valor) if isinstance(valor, str) else None
    except ValueError:
        return None


# ── Calendario del seguimiento ──────────────────────────────────────────────

def esperas_seguimiento(dias: int) -> tuple[timedelta, ...]:
    """Esperas entre lecturas del reporte: 1 h, 6 h y 24 h después del cierre, y luego una vez al día."""
    return (timedelta(hours=1), timedelta(hours=5), timedelta(hours=18)) + (timedelta(days=1),) * max(dias - 1, 0)


def ventana_seguimiento(configuracion) -> timedelta:
    """Cuánto dura el seguimiento desde el cierre de la consulta original, con el margen de la última lectura."""
    return timedelta(days=configuracion.dias_seguimiento) + MARGEN_ULTIMA_LECTURA


def explicar_seguimiento(configuracion) -> str | None:
    """Qué pasará con las fuentes pendientes de una consulta, para avisarlo a quien revisa; None sin seguimiento."""
    if not getattr(configuracion, "recuperar", False):
        return None
    horas = getattr(configuracion, "dias_recarga_proveedor", 0) * 24
    espera = int(ESPERA_ENTRE_RECARGAS.total_seconds() // 60)
    partes = [f"Tusdatos las reintenta sola, cada {MINUTOS_REINTENTO_PROVEEDOR} minutos y sin costo, durante las "
              f"primeras {horas} horas." if horas else "",
              f"El sistema revisará el reporte durante {configuracion.dias_seguimiento} días y, si se completan, "
              "creará una actualización enlazada a esta consulta.",
              (f"Desde la hora {horas} puede" if horas else "Puede") + " pedir una recarga, también sin costo, con "
              f"«Reintentar fuentes pendientes» (una cada {espera} minutos por persona consultada)."]
    return " ".join(p for p in partes if p)


# ── Revisión de consultas cerradas ──────────────────────────────────────────

def revisar_pendientes(modalidad, trabajador):
    """Recupera sin gastar créditos lo que quedó incompleto en consultas ya cerradas."""
    entorno = trabajador.politica.entorno
    if not modalidad.disponible(entorno):
        return
    configuracion = modalidad.cliente(entorno).configuracion
    if not getattr(configuracion, "recuperar", False):
        return
    for cerrada in _cerradas_recientes(modalidad, trabajador, ventana_seguimiento(configuracion)):
        for paso in (_recuperar_evidencia, _seguir_pendientes):
            try:
                paso(modalidad, trabajador, cerrada)
            except Exception as error:  # Una consulta con problemas no frena la revisión de las demás.
                registro.error("Tusdatos: no se pudo revisar la consulta cerrada %s: %s", cerrada.id, type(error).__name__)


def _cargar_cerradas(sesion, implementacion, *condiciones) -> list[ConsultaCerrada]:
    """Consultas externas cerradas, con reporte de Tusdatos y del adaptador vigente, que cumplen `condiciones`."""
    from sqlalchemy import select
    from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION, PROVEEDOR
    from infrastructure.persistencia.modelos_listas import (
        ConsultaLista, EventoConsulta, EvidenciaConsulta, ProgresoConsultaExterna,
    )
    filas = sesion.execute(select(ConsultaLista, ProgresoConsultaExterna.reporte_id, ProgresoConsultaExterna.respuesta_filtrada)
        .join(ProgresoConsultaExterna, ProgresoConsultaExterna.consulta_id == ConsultaLista.id)
        .where(ConsultaLista.implementacion == implementacion, ConsultaLista.proveedor == PROVEEDOR,
               ConsultaLista.estado.in_(("COMPLETADA", "PARCIAL", "FALLIDA")),
               ProgresoConsultaExterna.reporte_id.is_not(None), *condiciones)
        .order_by(ConsultaLista.finalizada_en, ConsultaLista.id)).all()
    filas = [f for f in filas if (f[0].manifiesto or {}).get("adaptador") == ADAPTADOR_VERSION]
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


def _cerradas_recientes(modalidad, trabajador, ventana):
    """Consultas externas cerradas dentro de `ventana` que tienen reporte de Tusdatos, del ambiente actual."""
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    desde = trabajador.repositorio.reloj() - max(ventana, ESPERAS_RECUPERACION[-1] * 2)
    with trabajador.sesiones() as sesion:
        cerradas = _cargar_cerradas(sesion, modalidad.implementacion, ConsultaLista.finalizada_en >= desde)
    # Solo las del ambiente actual: el reporte de una consulta del sandbox no existe en el servicio
    # real (y al revés), así que pedirle PDF, capturas o recargas sería inútil o mezclaría datos.
    ambiente = modalidad.ambiente_actual(trabajador.politica.entorno)
    return [c for c in cerradas if ambiente_de(c.manifiesto) == ambiente]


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
    """Relee el reporte de una consulta que cerró con fuentes pendientes, si ya toca.

    Leer el reporte es gratis. Si alguna fuente pendiente ya llegó (porque Tusdatos la reintentó o
    por una recarga pedida desde el portal), se admite una actualización que relee el reporte. Si
    no, se espera al próximo turno: el sistema no pide recargas por su cuenta.
    """
    from infrastructure.listas.tusdatos.adaptador import fuentes_con_error
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos
    pendientes = cerrada.fuentes_pendientes
    if not pendientes:
        return
    entorno = trabajador.politica.entorno
    configuracion = modalidad.cliente(entorno).configuracion
    repositorio = trabajador.repositorio
    if repositorio.reloj() > cerrada.inicio_seguimiento + ventana_seguimiento(configuracion):
        return
    documento = documento_de(cerrada.criterio)
    with trabajador.sesiones() as sesion:
        if _posteriores(modalidad, sesion, cerrada, documento).vigente:
            return  # La sigue la consulta más nueva de ese documento (su actualización o una del usuario).
    turno = repositorio.reclamar_reintento_evidencia(cerrada.id, esperas_seguimiento(configuracion.dias_seguimiento),
                                                     evento=EVENTO_SEGUIMIENTO)
    if turno is None:
        return
    try:
        reporte = modalidad.cliente(entorno).reporte(cerrada.reporte_id)
    except ErrorTusdatos:
        return  # Se vuelve a intentar en el próximo turno.
    if not pendientes - fuentes_con_error(reporte.datos, pendientes):
        return  # Siguen pendientes: se mira en el próximo turno.
    with trabajador.sesiones.begin() as sesion:
        bloquear_documento(sesion, cerrada.expediente_id, documento)
        if _posteriores(modalidad, sesion, cerrada, documento).vigente:
            return  # Ya hay una consulta más nueva de ese documento (otra actualización o una del usuario).
        nueva = repositorio.admitir_recuperacion(
            cerrada.id, _manifiesto_recuperacion(cerrada, RELECTURA, SEGUIMIENTO),
            sesion_actual=sesion, version_resultado=VERSION_CONTRATO_TUSDATOS, turno=turno)
    if nueva:
        registro.info("Tusdatos: actualización %s de la consulta %s", nueva, cerrada.id)


def _posteriores(modalidad, sesion, cerrada, documento) -> Posteriores:
    """Consultas más nuevas del mismo documento en el expediente.

    Una recuperación que terminó sin resultado (Tusdatos rechazó la recarga, o no se pudo releer
    el reporte) no reemplaza a la consulta que intentaba completar: el seguimiento sigue con esta."""
    from sqlalchemy import select
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    filas = sesion.execute(select(ConsultaLista.criterio_original, ConsultaLista.consulta_previa_id, ConsultaLista.estado,
                                  ConsultaLista.resultado).where(
        ConsultaLista.expediente_id == cerrada.expediente_id, ConsultaLista.implementacion == modalidad.implementacion,
        ConsultaLista.creado_en > cerrada.creado_en, ConsultaLista.id != cerrada.id))
    vigente = en_curso = False
    for fila in filas:
        if documento_de(fila.criterio_original) != documento:
            continue
        if not (fila.consulta_previa_id and fila.resultado is None and fila.estado in {"FALLIDA", "INDETERMINADA"}):
            vigente = True
            en_curso = en_curso or fila.estado in {"PENDIENTE", "EN_CURSO"}
    return Posteriores(vigente=vigente, en_curso=en_curso)


def recargas_pedidas(modalidad, sesion, cerrada) -> list:
    """Cuándo se pidieron recargas para esta persona consultada (el mismo documento en el expediente),
    de la más antigua a la más reciente. Cuentan todas las enviadas, terminen como terminen; las
    relecturas no (no le piden nada a Tusdatos). Las anteriores al 2026-11-30, sin `modo`, son recargas."""
    from sqlalchemy import select
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    documento = documento_de(cerrada.criterio)
    filas = sesion.execute(select(ConsultaLista.creado_en, ConsultaLista.criterio_original, ConsultaLista.manifiesto).where(
        ConsultaLista.expediente_id == cerrada.expediente_id, ConsultaLista.implementacion == modalidad.implementacion,
        ConsultaLista.consulta_previa_id.is_not(None)))
    return sorted(f.creado_en for f in filas if documento_de(f.criterio_original) == documento
                  and ((f.manifiesto or {}).get("recupera") or {}).get("modo") != RELECTURA)


# ── «Reintentar fuentes pendientes» desde el portal ─────────────────────────

def _cerrada(sesion, modalidad, consulta_id) -> ConsultaCerrada | None:
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    return next(iter(_cargar_cerradas(sesion, modalidad.implementacion, ConsultaLista.id == consulta_id)), None)


def recarga_proveedor_hasta(configuracion, cerrada):
    """Hasta cuándo recarga Tusdatos sola las fuentes pendientes; None si no se cuentan días para Tusdatos."""
    propios = getattr(configuracion, "dias_recarga_proveedor", 0)
    return cerrada.inicio_seguimiento + timedelta(days=propios) if propios else None


def _nombres(cerrada, codigos) -> list[str]:
    return [f.get("nombre") or f.get("codigo") for f in (cerrada.resultado or {}).get("fuentes") or ()
            if f.get("codigo") in codigos]


def _disponible_desde(modalidad, servicio, sesion, cerrada):
    """Desde cuándo se puede pedir una recarga: al terminar el plazo de Tusdatos y, si ya se pidió una
    para esta persona, `ESPERA_ENTRE_RECARGAS` después de la última. None si no hay que esperar nada."""
    limites = [recarga_proveedor_hasta(modalidad.cliente(servicio.entorno).configuracion, cerrada)]
    pedidas = recargas_pedidas(modalidad, sesion, cerrada)
    if pedidas:
        limites.append(pedidas[-1] + ESPERA_ENTRE_RECARGAS)
    return max((l for l in limites if l), default=None)


def _motivo_sin_reintento(modalidad, servicio, sesion, cerrada) -> str | None:
    """Por qué no se puede pedir ahora una recarga de esta consulta; None si se puede."""
    from infrastructure.listas.tusdatos.cliente import HORA_COLOMBIA
    if ambiente_de(cerrada.manifiesto) != modalidad.ambiente_actual(servicio.entorno):
        return "La consulta se hizo con Tusdatos en otro ambiente (pruebas o servicio real): repítala"
    posteriores = _posteriores(modalidad, sesion, cerrada, documento_de(cerrada.criterio))
    if posteriores.en_curso:
        return "Hay otra consulta de este documento en curso: espere a que termine"
    if posteriores.vigente:
        return "Hay una consulta más reciente de este documento: reintente desde esa"
    hasta = recarga_proveedor_hasta(modalidad.cliente(servicio.entorno).configuracion, cerrada)
    ahora = servicio.repositorio.reloj()
    if hasta and ahora < hasta:
        return (f"Tusdatos está reintentando estas fuentes por su cuenta cada {MINUTOS_REINTENTO_PROVEEDOR} minutos: "
                "podrá pedir una recarga cuando termine ese plazo")
    desde = _disponible_desde(modalidad, servicio, sesion, cerrada)
    if desde and ahora < desde:
        return (f"Ya se pidió una recarga para esta persona: podrá pedir otra desde las "
                f"{desde.astimezone(HORA_COLOMBIA).strftime('%H:%M')}")
    return None


def estado_reintento(modalidad, servicio, consulta_id) -> dict | None:
    """Lo que el portal necesita para ofrecer «Reintentar fuentes pendientes»; None si la consulta no
    tiene fuentes pendientes (entonces no se ofrece)."""
    with servicio.sesiones() as sesion:
        cerrada = _cerrada(sesion, modalidad, consulta_id)
        if cerrada is None or not cerrada.fuentes_pendientes:
            return None
        motivo = _motivo_sin_reintento(modalidad, servicio, sesion, cerrada)
        pedidas = recargas_pedidas(modalidad, sesion, cerrada)
        desde = _disponible_desde(modalidad, servicio, sesion, cerrada)
    hasta = recarga_proveedor_hasta(modalidad.cliente(servicio.entorno).configuracion, cerrada)
    return {"disponible": motivo is None, "motivo": motivo,
            "fuentes_pendientes": _nombres(cerrada, cerrada.fuentes_pendientes), "recargas_pedidas": len(pedidas),
            "recarga_proveedor_hasta": hasta.isoformat() if hasta else None,
            "recarga_disponible_desde": desde.isoformat() if desde else None}


def solicitar_reintento(modalidad, servicio, consulta_id, clave: str) -> Admision:
    """Recarga de las fuentes pendientes pedida por quien revisa: `/api/retry`, sin consulta nueva ni crédito.

    Queda como una consulta enlazada a la anterior, a nombre de quien la pidió. Un reintento con la
    misma clave devuelve la misma recarga. Si Tusdatos informa caídas todas las fuentes pendientes,
    no se envía: recargar no serviría, y así tampoco empieza la espera para la siguiente."""
    from sqlalchemy import select
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    with servicio.sesiones.begin() as sesion:
        cerrada = _cerrada(sesion, modalidad, consulta_id)
        if cerrada is None or not cerrada.fuentes_pendientes:
            raise ConflictoListas(SIN_FUENTES_PENDIENTES)
        bloquear_documento(sesion, cerrada.expediente_id, documento_de(cerrada.criterio))
        clave_reintento = f"reintento-fuentes:{cerrada.id}:{clave}"
        anterior = sesion.scalar(select(ConsultaLista.id).where(
            ConsultaLista.consulta_previa_id == cerrada.id, ConsultaLista.clave_idempotencia == clave_reintento,
            ConsultaLista.actor_emisor == servicio.actor.issuer, ConsultaLista.actor_sujeto == servicio.actor.sub))
        if anterior:
            return Admision(anterior)
        motivo = _motivo_sin_reintento(modalidad, servicio, sesion, cerrada)
        if motivo:
            raise ConflictoListas(motivo)
        caidas = modalidad.salud.codigos_caidos(servicio.entorno, cerrada.fuentes_pendientes, VIGENCIA_SALUD_RECARGA)
        if caidas >= cerrada.fuentes_pendientes:
            raise ConflictoListas("Tusdatos informa que siguen caídas o en mantenimiento: "
                                  f"{', '.join(_nombres(cerrada, caidas))}. No se pidió la recarga; intente más tarde")
        nueva = servicio.repositorio.admitir_recuperacion(
            cerrada.id, _manifiesto_recuperacion(cerrada, RECARGA, PORTAL), sesion_actual=sesion,
            version_resultado=VERSION_CONTRATO_TUSDATOS, solicitante=servicio.actor, clave=clave_reintento)
    registro.info("Tusdatos: recarga %s pedida desde el portal para la consulta %s", nueva, cerrada.id)
    return Admision(nueva)
