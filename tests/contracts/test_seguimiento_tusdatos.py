"""Calendario del seguimiento de fuentes pendientes de Tusdatos (sin base de datos).

Tusdatos recarga sola, sin costo, las fuentes indisponibles durante 3 días (respuesta del
2026-12-01); después las recargas las pide el sistema, una por día en las horas 72, 96 y 120 (el
inicio de los días 4, 5 y 6), como máximo 3 por reporte, sumando las del seguimiento y las pedidas
en el portal, que solo se pueden pedir desde la hora 72 (decisión del 2026-12-02).
"""
from dataclasses import dataclass
from datetime import timedelta
from types import SimpleNamespace

import pytest

from domain.listas.puertos import ListasNoDisponibles
from infrastructure.listas.tusdatos.configuracion import ConfiguracionTusdatos
from services.listas.recuperacion_externa import (
    MARGEN_ULTIMA_LECTURA, MAX_RECARGAS, PORTAL, SEGUIMIENTO, aviso_recuperacion, dias_de_recarga,
    esperas_seguimiento, explicar_seguimiento, recargas_permitidas, ventana_seguimiento,
)


@dataclass(frozen=True)
class Configuracion:
    dias_seguimiento: int = 7
    dias_recarga_proveedor: int = 3
    recuperar: bool = True


def test_por_defecto_tusdatos_recarga_72_horas_y_el_sistema_a_las_72_96_y_120():
    assert MAX_RECARGAS == 3
    assert ConfiguracionTusdatos(url_base="https://dash-board.tusdatos.co", token="x").dias_recarga_proveedor == 3
    assert dias_de_recarga(3, 7) == (3, 4, 5)  # días cumplidos desde el cierre: horas 72, 96 y 120


@pytest.mark.parametrize("dia_inicial, dias, esperado", [
    (0, 7, (0, 1, 2)),     # Si Tusdatos no recargara sola por API: desde el cierre, una por día.
    (3, 5, (3, 4)),        # Ventana corta: no se pasa del penúltimo día.
    (3, 3, ()),            # Tusdatos recarga durante todo el seguimiento: el sistema no pide ninguna.
    (3, 30, (3, 4, 5)),
])
def test_las_recargas_son_una_por_dia_desde_que_termina_tusdatos(dia_inicial, dias, esperado):
    assert dias_de_recarga(dia_inicial, dias) == esperado


def test_antes_de_las_72_horas_no_se_permite_ninguna_recarga_automatica():
    configuracion = Configuracion()
    permitidas = {dia: recargas_permitidas(configuracion, timedelta(days=dia)) for dia in (0, 1, 2.9, 3, 4, 5, 6, 7)}
    assert permitidas == {0: 0, 1: 0, 2.9: 0, 3: 1, 4: 2, 5: 3, 6: 3, 7: 3}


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
    # Hay lectura en cada día de recarga (horas 72, 96 y 120), para pedirla ese mismo día.
    assert {timedelta(days=d) for d in (3, 4, 5)} <= set(lecturas)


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
    assert "durante 7 días" in texto and "los días 4, 5 y 6 (a las 72, 96 y 120 horas del cierre)" in texto
    assert "Desde la hora 72 también puede pedirla con «Reintentar fuentes pendientes»" in texto
    assert "máximo 3 recargas por reporte" in texto
    sin_propios = explicar_seguimiento(Configuracion(dias_recarga_proveedor=0))
    assert "Tusdatos las reintenta sola" not in sin_propios and "los días 1, 2 y 3 (a las 0, 24 y 48 horas" in sin_propios
    assert "También puede pedirla" in sin_propios
    assert "pedirá a Tusdatos" not in explicar_seguimiento(Configuracion(dias_seguimiento=3))
    assert explicar_seguimiento(Configuracion(recuperar=False)) is None


def test_el_aviso_de_la_recarga_dice_quien_la_pidio():
    def consulta(origen):
        return SimpleNamespace(manifiesto={"recupera": {"consulta_id": "c-1", "modo": "recarga", "origen": origen,
                                                        "recargas": 2}})
    assert aviso_recuperacion(consulta(PORTAL)).startswith("Recarga pedida desde el portal de la consulta c-1 (recarga 2 de 3")
    assert aviso_recuperacion(consulta(SEGUIMIENTO)).startswith("Recarga automática de la consulta c-1")
    # Las recargas anteriores al 2026-12-01 no tienen origen: las pidió el seguimiento.
    assert aviso_recuperacion(consulta(None)).startswith("Recarga automática")
