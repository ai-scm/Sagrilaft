"""Ejecución por etapas de una consulta externa (Tusdatos), una etapa por pasada del trabajador.

    POR_LANZAR ──(turno de 5 s)──► LANZANDO ──► ESPERANDO ──► DESCARGANDO_PDF ──► TERMINADA
                                     │             │ (sondeo; una recarga gratuita inmediata
                                     │             │  si fallaron fuentes requeridas que siguen
                                     │             │  operativas; si están caídas, no se espera)
                                     └─ si el trabajador cae aquí, la consulta queda
                                        INDETERMINADA y nunca se relanza sola.

- LANZANDO se confirma en la base ANTES de llamar a `launch`, el único paso que gasta crédito.
- Una consulta que completa otra (`manifiesto.recupera`, ver `recuperacion_externa`) no lanza:
  relee el reporte (`RELECTURA`) o pide `/api/retry` (`RECARGA`), los dos gratis.
- Si Tusdatos responde sin jobid (CC en su caché de 6 h), el reporte se busca en el
  historial de la cuenta (`/api/v1/checks`) y se sigue desde ahí sin gastar crédito.
- La última etapa (PDF, capturas y cierre) está en `evidencia_externa`.

`modalidad` es la `ModalidadExterna` que llama: da el cliente de Tusdatos, el ambiente actual y
la salud del proveedor. Este módulo no la importa.
"""
from datetime import timedelta

from services.listas.admision_externa import ambiente_de
from services.listas.evidencia_externa import (
    ESPERA_RED, cerrar, cerrar_con_resultado, cerrar_por_cambio_de_ambiente, terminar_con_fallo,
)
from services.listas.recuperacion_externa import RELECTURA, aviso_recuperacion
from services.listas.salud_proveedor_externo import VIGENCIA_SALUD_RECARGA

PLAZO = timedelta(minutes=15)
INTERVALO_LANZAMIENTOS = 5.0   # Tusdatos exige 5 s entre lanzamientos.
ESPERA_TRAS_LANZAR = 15.0      # Una consulta tarda en promedio un minuto.
ESPERA_SONDEO = 5.0            # Frecuencia de sondeo recomendada por Tusdatos.
CONCESION_PASADA = 300         # Cubre la llamada más lenta (PDF) con sus reintentos.
VENTANA_CACHE = timedelta(hours=6)     # Tusdatos reutiliza una CC consultada en las últimas 6 h.
MENSAJES_NO_ENCONTRADO = {
    "NIT": "Tusdatos no encontró el NIT en el registro mercantil (RUES). Envíe el NIT sin dígito de verificación",
    "CE": "Tusdatos no encontró la cédula de extranjería en el registro de Migración Colombia",
    "CC": "Tusdatos no encontró el documento en la fuente oficial",
    "PP": "Tusdatos no encontró el pasaporte",
}


def ejecutar(modalidad, trabajador, concesion, consulta):
    from domain.listas.contratos import Criterio
    from infrastructure.listas.tusdatos.adaptador import ADAPTADORES_ANTERIORES, traducir_criterio
    repositorio = trabajador.repositorio
    repositorio.renovar(concesion, CONCESION_PASADA)
    if consulta.manifiesto.get("adaptador") in ADAPTADORES_ANTERIORES:
        # Admitida con el contrato anterior (2.0): no se puede cerrar con el resultado nuevo.
        # No se relanza sola: se cierra para que quien consulta la repita.
        return terminar_con_fallo(repositorio, concesion, "ADAPTADOR_RETIRADO")
    if ambiente_de(consulta.manifiesto) != modalidad.ambiente_actual(trabajador.politica.entorno):
        # Admitida en otro ambiente de Tusdatos (sandbox ↔ real): sus identificadores no existen en el
        # ambiente actual y su resultado no debe mezclarse con él. No se contacta al proveedor.
        return cerrar_por_cambio_de_ambiente(repositorio, concesion, consulta)
    try:
        criterio = Criterio.model_validate(consulta.criterio)
        solicitud = traducir_criterio(criterio)
    except ValueError:
        return terminar_con_fallo(repositorio, concesion, "DATOS_ADMITIDOS_NO_INTERPRETABLES")
    if consulta.tiene_borrador:
        return cerrar(modalidad.cliente(trabajador.politica.entorno), trabajador, concesion, consulta, solicitud)
    progreso = repositorio.progreso_externo(consulta.id)
    if progreso is None:
        repositorio.guardar_progreso(concesion, etapa="POR_LANZAR", vence_en=consulta.admitida_en + PLAZO)
        progreso = repositorio.progreso_externo(consulta.id)
    if progreso.etapa == "TERMINADA":
        return repositorio.fallar(concesion, "EJECUCION_INTERRUMPIDA")
    if repositorio.reloj() >= progreso.vence_en:
        if progreso.etapa == "POR_LANZAR":
            return terminar_con_fallo(repositorio, concesion, "TIEMPO_AGOTADO_SIN_LANZAR")
        return terminar_con_fallo(repositorio, concesion, "TIEMPO_AGOTADO_PROVEEDOR", indeterminada=True)
    if progreso.etapa == "POR_LANZAR":
        recupera = consulta.manifiesto.get("recupera")
        if recupera and recupera.get("modo") == RELECTURA:
            return _releer_reporte(modalidad, trabajador, concesion, consulta, criterio, solicitud)
        if recupera:
            return _recargar_previa(modalidad, trabajador, concesion, consulta, solicitud)
        return _lanzar(modalidad, trabajador, concesion, consulta, solicitud)
    if progreso.etapa == "ESPERANDO":
        return _esperar(modalidad, trabajador, concesion, consulta, criterio, solicitud, progreso)
    # LANZANDO sin borrador no debería llegar aquí: `reclamar` ya la deja indeterminada.
    return repositorio.fallar(concesion, "EFECTO_EXTERNO_DESCONOCIDO", indeterminada=True)


def _lanzar(modalidad, trabajador, concesion, consulta, solicitud):
    from infrastructure.listas.tusdatos.adaptador import PROVEEDOR, resultado_sin_reporte
    from infrastructure.listas.tusdatos.errores import (
        AccesoDenegado, CredencialesRechazadas, DocumentoNoEncontrado, EfectoDesconocido,
        ProveedorNoDisponible, RespuestaInesperada, SolicitudRechazada, TitularNoAutoriza,
    )
    repositorio = trabajador.repositorio
    forzar = bool(consulta.manifiesto.get("forzar"))
    modalidad.salud.vigilar_creditos(trabajador.politica.entorno)
    espera = repositorio.reservar_turno(PROVEEDOR, INTERVALO_LANZAMIENTOS)
    if espera > 0:
        return repositorio.posponer(concesion, max(espera, 1.0))
    if modalidad.salud.fuentes_caidas(trabajador.politica.entorno, consulta):
        # No impide consultar: lo que no responda queda pendiente y se recupera después del cierre.
        # Queda constancia de que ya se sabía al lanzar.
        repositorio.guardar_progreso(concesion, evento="FUENTES_CAIDAS_AL_LANZAR")
    repositorio.guardar_progreso(concesion, etapa="LANZANDO", evento="LANZAMIENTO_EXTERNO")
    try:
        lanzado = modalidad.cliente(trabajador.politica.entorno).lanzar(
            solicitud.tipo_documento, solicitud.numero, nombre=solicitud.nombre,
            fecha_expedicion=solicitud.fecha_expedicion, forzar=forzar,
            referencia=str(consulta.id))
    except ProveedorNoDisponible:
        # No llegó al proveedor: es seguro volver a intentarlo más tarde.
        repositorio.guardar_progreso(concesion, etapa="POR_LANZAR")
        return repositorio.posponer(concesion, ESPERA_RED)
    except TitularNoAutoriza:
        repositorio.guardar_progreso(concesion, etapa="TERMINADA")
        return cerrar_con_resultado(trabajador, concesion, resultado_sin_reporte(
            consulta_id=consulta.id, sujeto=solicitud.sujeto, codigo="TITULAR_NO_AUTORIZA",
            mensaje="El titular de los datos no autoriza la consulta (protección de datos personales)",
            fecha_inicio=consulta.admitida_en, fecha_fin=repositorio.reloj()))
    except DocumentoNoEncontrado:
        repositorio.guardar_progreso(concesion, etapa="TERMINADA")
        return cerrar_con_resultado(trabajador, concesion, resultado_sin_reporte(
            consulta_id=consulta.id, sujeto=solicitud.sujeto, codigo="DOCUMENTO_NO_ENCONTRADO",
            mensaje=MENSAJES_NO_ENCONTRADO.get(solicitud.tipo_documento, MENSAJES_NO_ENCONTRADO["CC"]),
            advertencia="Revise el número y el tipo de documento antes de repetir la consulta",
            fecha_inicio=consulta.admitida_en, fecha_fin=repositorio.reloj()))
    except (CredencialesRechazadas, AccesoDenegado, SolicitudRechazada) as error:
        return terminar_con_fallo(repositorio, concesion, error.codigo)
    except ValueError:
        return terminar_con_fallo(repositorio, concesion, "DATOS_ADMITIDOS_NO_INTERPRETABLES")
    except (EfectoDesconocido, RespuestaInesperada):
        # El progreso queda en LANZANDO: nadie relanzará esta consulta automáticamente.
        return repositorio.fallar(concesion, "EFECTO_EXTERNO_DESCONOCIDO", indeterminada=True)
    if lanzado.en_cache:
        return _desde_cache(modalidad, trabajador, concesion, consulta, solicitud)
    repositorio.guardar_progreso(concesion, etapa="ESPERANDO", jobid=lanzado.jobid)
    return repositorio.posponer(concesion, ESPERA_TRAS_LANZAR)


def _recargar_previa(modalidad, trabajador, concesion, consulta, solicitud):
    """Primera etapa de una recarga automática: `/api/retry` sobre el reporte anterior, sin crédito."""
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos, ProveedorNoDisponible
    repositorio = trabajador.repositorio
    reporte_id = consulta.manifiesto["recupera"]["reporte_id"]
    try:
        nuevo = modalidad.cliente(trabajador.politica.entorno).reintentar_fuentes(reporte_id, solicitud.tipo_documento)
    except ProveedorNoDisponible:
        return repositorio.posponer(concesion, ESPERA_RED)  # Recargar es gratis: repetirlo no cuesta.
    except (ErrorTusdatos, ValueError):
        # Tusdatos no admitió la recarga (por ejemplo, un reporte que ya no acepta reintentos):
        # se deja de insistir y la consulta anterior conserva su resultado.
        return terminar_con_fallo(repositorio, concesion, "RECARGA_NO_ADMITIDA_PROVEEDOR")
    repositorio.guardar_progreso(concesion, etapa="ESPERANDO", jobid=nuevo, recargas=1, reporte_id=reporte_id,
                                 evento="RECARGA_FUENTES_EXTERNAS")
    return repositorio.posponer(concesion, ESPERA_TRAS_LANZAR)


def _releer_reporte(modalidad, trabajador, concesion, consulta, criterio, solicitud):
    """Actualización: Tusdatos completó fuentes pendientes en el mismo reporte. Se lee de nuevo, sin crédito."""
    from infrastructure.listas.tusdatos.cliente import EstadoTrabajo
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos, ProveedorNoDisponible
    repositorio = trabajador.repositorio
    recupera = consulta.manifiesto["recupera"]
    reporte_id = recupera["reporte_id"]
    try:
        documento = modalidad.cliente(trabajador.politica.entorno).reporte(reporte_id)
    except ProveedorNoDisponible:
        return repositorio.posponer(concesion, ESPERA_RED)  # Leer es gratis: repetirlo no cuesta.
    except (ErrorTusdatos, ValueError):
        return terminar_con_fallo(repositorio, concesion, "REPORTE_NO_RELEIDO_PROVEEDOR")
    # recargas=1: no se pide /api/retry dentro de esta pasada; lo pendiente lo sigue el seguimiento.
    repositorio.guardar_progreso(concesion, recargas=1, reporte_id=reporte_id, evento="REPORTE_RELEIDO_PROVEEDOR")
    errores = tuple(e for e in (documento.datos.get("errores") or []) if isinstance(e, str))
    validado = recupera.get("validado")
    estado = EstadoTrabajo(finalizado=True, reporte_id=reporte_id, errores=errores,
                           validado=validado if isinstance(validado, bool) else None)
    return _procesar_finalizado(modalidad, trabajador, concesion, consulta, criterio, solicitud,
                                repositorio.progreso_externo(consulta.id), estado, reporte=documento)


# ── CC en caché de Tusdatos: recuperación por el historial ──────────────

def _desde_cache(modalidad, trabajador, concesion, consulta, solicitud):
    """`launch` respondió sin jobid: se busca el reporte de esa consulta en el historial."""
    from domain.listas.contratos import Criterio
    from infrastructure.listas.tusdatos.adaptador import resultado_sin_reporte
    from infrastructure.listas.tusdatos.cliente import EstadoTrabajo
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos
    repositorio = trabajador.repositorio
    cliente = modalidad.cliente(trabajador.politica.entorno)
    ahora = repositorio.reloj()
    reporte = None
    try:
        reporte_id = _reporte_en_historial(cliente, solicitud, ahora)
        if reporte_id:
            reporte = (reporte_id, cliente.reporte(reporte_id))
    except ErrorTusdatos:
        reporte = None  # El historial no existe en el sandbox; tampoco se adivina si falla.
    if reporte is None:
        repositorio.guardar_progreso(concesion, etapa="TERMINADA")
        return cerrar_con_resultado(trabajador, concesion, resultado_sin_reporte(
            consulta_id=consulta.id, sujeto=solicitud.sujeto, codigo="RESULTADO_EN_CACHE_SIN_REFERENCIA",
            mensaje="Tusdatos devolvió una consulta anterior (últimas 6 horas) sin referencia a su reporte, "
                    "y no se encontró en el historial de la cuenta",
            advertencia="Use «Forzar actualización» para obtener un reporte nuevo",
            fecha_inicio=consulta.admitida_en, fecha_fin=ahora))
    reporte_id, documento = reporte
    repositorio.guardar_progreso(concesion, reporte_id=reporte_id, evento="REPORTE_RECUPERADO_DE_HISTORIAL")
    errores = tuple(e for e in (documento.datos.get("errores") or []) if isinstance(e, str))
    estado = EstadoTrabajo(finalizado=True, reporte_id=reporte_id, errores=errores)
    # Aún en LANZANDO: no se puede posponer (se tomaría como lanzamiento interrumpido).
    return _procesar_finalizado(modalidad, trabajador, concesion, consulta, Criterio.model_validate(consulta.criterio),
                                solicitud, repositorio.progreso_externo(consulta.id), estado, reporte=documento)


def _reporte_en_historial(cliente, solicitud, ahora) -> str | None:
    """Id del reporte más reciente de ese documento dentro de la ventana de caché de 6 h.

    Una consulta sin fecha y hora legibles no se usa: no se puede saber si es la de la caché.
    """
    from infrastructure.listas.tusdatos.cliente import HORA_COLOMBIA, limpiar_documento
    desde = ahora - VENTANA_CACHE
    previas = cliente.historial(solicitud.tipo_documento, solicitud.numero, desde.astimezone(HORA_COLOMBIA).date())
    documento = limpiar_documento(solicitud.numero)
    vigentes = [p for p in previas if p.creada_en is not None and desde <= p.creada_en <= ahora + timedelta(minutes=5)
                and (not p.documento or p.documento == documento)]
    return max(vigentes, key=lambda p: p.creada_en).reporte_id if vigentes else None


def _esperar(modalidad, trabajador, concesion, consulta, criterio, solicitud, progreso):
    from infrastructure.listas.tusdatos.errores import (
        ConsultaFallida, ErrorTusdatos, ProveedorNoDisponible, TrabajoVencido,
    )
    repositorio = trabajador.repositorio
    cliente = modalidad.cliente(trabajador.politica.entorno)
    try:
        estado = cliente.estado(progreso.jobid)
    except ProveedorNoDisponible:
        return repositorio.posponer(concesion, ESPERA_RED)
    except TrabajoVencido:
        return terminar_con_fallo(repositorio, concesion, "TRABAJO_PROVEEDOR_VENCIDO", indeterminada=True)
    except ConsultaFallida:
        return terminar_con_fallo(repositorio, concesion, "CONSULTA_FALLIDA_PROVEEDOR")
    except ErrorTusdatos as error:
        return terminar_con_fallo(repositorio, concesion, error.codigo, indeterminada=True)
    if not estado.finalizado:
        return repositorio.posponer(concesion, ESPERA_SONDEO)
    return _procesar_finalizado(modalidad, trabajador, concesion, consulta, criterio, solicitud, progreso, estado)


def _procesar_finalizado(modalidad, trabajador, concesion, consulta, criterio, solicitud, progreso, estado,
                         reporte=None):
    """Recarga si hace falta, interpreta el reporte y pasa a descargar el PDF.

    Una sola recarga inmediata (gratis) si fallaron fuentes que Tusdatos da por operativas: suele
    ser una falla pasajera. Si están caídas no se espera dentro del plazo: la consulta cierra con
    esas fuentes pendientes y el seguimiento posterior las recupera."""
    from infrastructure.listas.tusdatos.adaptador import FUENTES_POR_CODIGO, interpretar_reporte
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos, ProveedorNoDisponible, SolicitudRechazada
    repositorio = trabajador.repositorio
    entorno = trabajador.politica.entorno
    cliente = modalidad.cliente(entorno)
    fuentes = tuple(consulta.manifiesto.get("fuentes") or ())
    fallidas = [f for f in fuentes if f in FUENTES_POR_CODIGO and set(FUENTES_POR_CODIGO[f].errores) & set(estado.errores)]
    caidas = modalidad.salud.codigos_caidos(entorno, fallidas, VIGENCIA_SALUD_RECARGA) if fallidas else set()
    if fallidas and progreso.recargas == 0:
        if caidas:
            # Tusdatos: recargar con la fuente caída no sirve. Se cierra con ella pendiente.
            repositorio.guardar_progreso(concesion, recargas=1, evento="RECARGA_OMITIDA_FUENTES_CAIDAS")
        else:
            # Recarga gratuita de las fuentes con error, una sola vez.
            try:
                nuevo = cliente.reintentar_fuentes(estado.reporte_id, solicitud.tipo_documento)
            except ErrorTusdatos:
                nuevo = None
            if nuevo:
                repositorio.guardar_progreso(concesion, etapa="ESPERANDO", jobid=nuevo, recargas=1,
                                             reporte_id=estado.reporte_id, evento="RECARGA_FUENTES_EXTERNAS")
                return repositorio.posponer(concesion, ESPERA_TRAS_LANZAR)
            repositorio.guardar_progreso(concesion, recargas=1)
    if reporte is None:
        try:
            reporte = cliente.reporte(estado.reporte_id)
        except ProveedorNoDisponible:
            return repositorio.posponer(concesion, ESPERA_RED)
        except SolicitudRechazada:
            # Tusdatos dio la consulta por terminada pero no entrega su reporte («reporte no encontrado»).
            return terminar_con_fallo(repositorio, concesion, "REPORTE_NO_ENTREGADO", indeterminada=True)
        except ErrorTusdatos as error:
            return terminar_con_fallo(repositorio, concesion, error.codigo, indeterminada=True)
    interpretacion = interpretar_reporte(reporte.datos, consulta_id=consulta.id, solicitud=solicitud, criterio=criterio,
        fuentes=fuentes or None, errores_estado=estado.errores, fecha_inicio=consulta.admitida_en,
        fecha_fin=repositorio.reloj(), validado=estado.validado, fuentes_caidas=frozenset(caidas),
        recuperacion=aviso_recuperacion(consulta), reporte_id=estado.reporte_id, huella_respuesta=reporte.sha256,
        dias_seguimiento=getattr(cliente.configuracion, "dias_seguimiento", None)
        if getattr(cliente.configuracion, "recuperar", False) else None,
        fuentes_recuperadas=frozenset((consulta.manifiesto.get("recupera") or {}).get("pendientes") or ()))
    # Solo el subconjunto aprobado y la huella de la respuesta completa llegan a PostgreSQL.
    repositorio.guardar_progreso(concesion, etapa="DESCARGANDO_PDF", reporte_id=estado.reporte_id,
                                 huella_respuesta=reporte.sha256, respuesta_filtrada=interpretacion.respuesta_filtrada)
    repositorio.guardar_borrador(concesion, interpretacion.resultado)
    return cerrar(modalidad.cliente(trabajador.politica.entorno), trabajador, concesion, consulta, solicitud)
