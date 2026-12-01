"""Historial de eventos de una consulta, en palabras de quien revisa.

Solo presentación: los eventos ya los guarda el repositorio (`evento_consulta`, de solo inserción)
mientras la consulta avanza. Aquí se traduce cada tipo a una frase y se muestran solo los datos del
detalle que le sirven a una persona (código, estado, evidencia…), nunca identificadores internos
del trabajador. Un tipo sin frase se muestra con su propio nombre, para no ocultar nada.
"""
from sqlalchemy import select

DESCRIPCIONES = {
    "ADMITIDA": "Consulta registrada",
    "ADMISION_FALLIDA": "No se pudo registrar la consulta",
    "LANZAMIENTO_EXTERNO": "Enviada al proveedor (con el servicio real de Tusdatos, aquí se consume el crédito)",
    "FUENTES_CAIDAS_AL_LANZAR": "Al enviarla, el proveedor informaba fuentes caídas o en mantenimiento",
    "REPORTE_RECUPERADO_DE_HISTORIAL": "El reporte se tomó del historial del proveedor (consulta reciente, sin costo)",
    "REPORTE_RELEIDO_PROVEEDOR": "Se volvió a leer el reporte del proveedor (sin costo)",
    "RECARGA_FUENTES_EXTERNAS": "Se pidió al proveedor recargar las fuentes pendientes (sin costo)",
    "PDF_PROVEEDOR_CUSTODIADO": "PDF oficial del proveedor guardado",
    "PDF_PROVEEDOR_NO_DISPONIBLE": "El proveedor no entregó el PDF oficial",
    "CAPTURAS_PROVEEDOR_CUSTODIADAS": "Capturas de las fuentes guardadas",
    "CAPTURAS_PROVEEDOR_NO_DISPONIBLES": "El proveedor no entregó las capturas de las fuentes",
    "CAPTURAS_PROVEEDOR_OMITIDAS": "Las capturas de las fuentes no se pidieron",
    "EVIDENCIA_PROVEEDOR_REINTENTADA": "Se volvió a pedir al proveedor la evidencia que faltaba",
    "EVIDENCIA_PROVEEDOR_RECUPERADA": "Llegó evidencia del proveedor que faltaba",
    "SEGUIMIENTO_FUENTES_REVISADO": "Seguimiento: se revisó el reporte por fuentes pendientes",
    "RECUPERACION_PROGRAMADA": "Se creó una consulta enlazada que completa esta",
    "EFECTO_EXTERNO_DESCONOCIDO": "El proceso se interrumpió después de enviarla: no se sabe si el proveedor la recibió",
    "FALLO_TECNICO": "Terminó sin resultado",
    "FINALIZADA": "Terminó con resultado",
    "EVIDENCIA_LEIDA": "Se descargó una evidencia",
    "EVIDENCIA_NO_INTEGRA": "Una evidencia no pasó la verificación de integridad",
}

# Datos del detalle que se muestran, con su etiqueta. Lo demás (número de control, etapa, ids de
# evidencia…) es interno del trabajador.
DATOS_VISIBLES = {"codigo": "Código", "estado": "Estado", "tipo": "Evidencia", "intento": "Intento",
                  "fuente": "Fuente", "consulta_id": "Consulta", "recupera": "Completa la consulta"}


def presentar_evento(tipo: str, detalle: dict | None, creado_en) -> dict:
    datos = [f"{etiqueta}: {detalle[clave]}" for clave, etiqueta in DATOS_VISIBLES.items()
             if (detalle or {}).get(clave) not in (None, "")]
    return {"tipo": tipo, "descripcion": DESCRIPCIONES.get(tipo, tipo.replace("_", " ").capitalize()),
            "datos": datos, "creado_en": creado_en.isoformat()}


def historial_eventos(sesion, consulta_id) -> list[dict]:
    """Eventos de la consulta en el orden en que ocurrieron."""
    from infrastructure.persistencia.modelos_listas import EventoConsulta
    eventos = sesion.scalars(select(EventoConsulta).where(EventoConsulta.consulta_id == consulta_id)
                             .order_by(EventoConsulta.creado_en, EventoConsulta.id))
    return [presentar_evento(e.tipo, e.detalle, e.creado_en) for e in eventos]
