"""Seguimiento de fuentes pendientes de Tusdatos (sin base de datos).

Tusdatos reintenta sola, sin costo, las fuentes indisponibles cada 15 minutos durante las primeras
72 horas, también en consultas por API (respuestas del 2026-12-01 y 2026-12-02). El sistema solo
relee el reporte; las recargas las pide el equipo desde el portal después de esas 72 horas, sin
máximo y con 30 minutos de espera por persona consultada (decisión del 2026-12-02).
"""
from dataclasses import dataclass
from datetime import timedelta
from types import SimpleNamespace

import pytest

from domain.listas.puertos import ListasNoDisponibles
from infrastructure.listas.tusdatos.configuracion import ConfiguracionTusdatos
from services.listas.recuperacion_externa import (
    ESPERA_ENTRE_RECARGAS, MARGEN_ULTIMA_LECTURA, PORTAL, SEGUIMIENTO, aviso_recuperacion, esperas_seguimiento,
    explicar_seguimiento, ventana_seguimiento,
)


@dataclass(frozen=True)
class Configuracion:
    dias_seguimiento: int = 7
    dias_recarga_proveedor: int = 3
    recuperar: bool = True


def test_tusdatos_reintenta_72_horas_y_entre_recargas_del_portal_se_esperan_30_minutos():
    assert ConfiguracionTusdatos(url_base="https://dash-board.tusdatos.co", token="x").dias_recarga_proveedor == 3
    assert ESPERA_ENTRE_RECARGAS == timedelta(minutes=30)


def test_la_ultima_lectura_cae_dentro_de_los_dias_de_seguimiento():
    """Antes, la lectura del día 7 caía justo en el borde de la ventana y, por unos minutos de atraso
    del trabajador, nunca se hacía. La ventana tiene ahora una hora de margen."""
    configuracion = Configuracion()
    lecturas = []
    for espera in esperas_seguimiento(7):
        lecturas.append((lecturas[-1] if lecturas else timedelta()) + espera)
    assert lecturas[:3] == [timedelta(hours=1), timedelta(hours=6), timedelta(hours=24)]
    assert lecturas[-1] == timedelta(days=7)
    atraso = timedelta(minutes=10)
    assert lecturas[-1] + atraso <= ventana_seguimiento(configuracion) == timedelta(days=7) + MARGEN_ULTIMA_LECTURA
    # Después de las 72 horas de Tusdatos se sigue leyendo una vez al día.
    assert {timedelta(days=d) for d in (3, 4, 5, 6)} <= set(lecturas)


def test_dias_de_recarga_del_proveedor_configurables(monkeypatch):
    monkeypatch.setenv("LISTAS_TUSDATOS_URL", "https://dash-board.tusdatos.co")
    monkeypatch.setenv("LISTAS_TUSDATOS_TOKEN", "api_td_x")
    assert ConfiguracionTusdatos.desde_entorno("staging").dias_recarga_proveedor == 3
    monkeypatch.setenv("LISTAS_TUSDATOS_DIAS_RECARGA_PROVEEDOR", "0")
    assert ConfiguracionTusdatos.desde_entorno("staging").dias_recarga_proveedor == 0
    for dias in (-1, 31):
        with pytest.raises(ListasNoDisponibles):
            ConfiguracionTusdatos(url_base="https://dash-board.tusdatos.co", token="x", dias_recarga_proveedor=dias)


def test_el_aviso_de_fuentes_pendientes_explica_quien_recarga_y_cuando():
    texto = explicar_seguimiento(Configuracion())
    assert "Tusdatos las reintenta sola, cada 15 minutos y sin costo, durante las primeras 72 horas" in texto
    assert "durante 7 días" in texto and "creará una actualización" in texto
    assert ("Desde la hora 72 puede pedir una recarga, también sin costo, con «Reintentar fuentes pendientes» "
            "(una cada 30 minutos por persona consultada)") in texto
    assert "pedirá" not in texto and "máximo" not in texto  # el sistema ya no recarga solo ni hay tope
    sin_propios = explicar_seguimiento(Configuracion(dias_recarga_proveedor=0))
    assert "Tusdatos las reintenta sola" not in sin_propios and "Puede pedir una recarga" in sin_propios
    assert explicar_seguimiento(Configuracion(recuperar=False)) is None


def test_el_aviso_de_la_recarga_dice_quien_la_pidio():
    def consulta(origen):
        return SimpleNamespace(manifiesto={"recupera": {"consulta_id": "c-1", "modo": "recarga", "origen": origen,
                                                        "recargas": 2}})
    assert aviso_recuperacion(consulta(PORTAL)).startswith("Recarga pedida desde el portal de la consulta c-1: se pidió")
    # Las recargas del seguimiento (hasta el 2026-12-02) o sin origen (antes del 2026-12-01) fueron automáticas.
    assert aviso_recuperacion(consulta(SEGUIMIENTO)).startswith("Recarga automática de la consulta c-1")
    assert aviso_recuperacion(consulta(None)).startswith("Recarga automática")
