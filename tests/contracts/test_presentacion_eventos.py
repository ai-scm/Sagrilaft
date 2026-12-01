"""Historial de eventos de una consulta en palabras de quien revisa (sin base de datos)."""
from datetime import datetime, timezone

from services.listas.presentacion_eventos import presentar_evento

AHORA = datetime(2026, 12, 1, 19, 45, 40, tzinfo=timezone.utc)


def test_cada_evento_conocido_tiene_su_frase_y_solo_los_datos_utiles():
    evento = presentar_evento("FALLO_TECNICO", {"codigo": "REPORTE_NO_ENTREGADO"}, AHORA)
    assert evento == {"tipo": "FALLO_TECNICO", "descripcion": "Terminó sin resultado",
                      "datos": ["Código: REPORTE_NO_ENTREGADO"], "creado_en": "2026-12-01T19:45:40+00:00"}
    lanzado = presentar_evento("LANZAMIENTO_EXTERNO", {"etapa": "LANZANDO"}, AHORA)
    assert "consume el crédito" in lanzado["descripcion"] and lanzado["datos"] == []  # la etapa es interna


def test_los_datos_internos_del_trabajador_no_se_muestran():
    evento = presentar_evento("EFECTO_EXTERNO_DESCONOCIDO", {"numero_control": 4, "evidencia_id": "x"}, AHORA)
    assert evento["datos"] == [] and "no se sabe si el proveedor la recibió" in evento["descripcion"]


def test_un_evento_sin_frase_se_muestra_con_su_nombre():
    assert presentar_evento("EVENTO_NUEVO_RARO", {}, AHORA)["descripcion"] == "Evento nuevo raro"
    assert presentar_evento("ADMITIDA", None, AHORA)["datos"] == []
