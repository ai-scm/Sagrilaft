"""La cookie de la llave en staging y producción: prefijo __Host- y Secure.

Las pruebas de integración corren por http y no pueden ver esta variante; aquí se revisa
directamente lo que el backend le pide al navegador en los entornos reales.
"""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import Response

from api import sesion_cookie

FORMULARIO = "3f2a9c1e-0000-4000-8000-000000000001"


@pytest.mark.parametrize("entorno, segura", [
    ("production", True), ("staging", True), ("development", False), ("test", False),
])
def test_solo_staging_y_produccion_usan_la_cookie_segura(entorno, segura):
    assert sesion_cookie.es_segura(SimpleNamespace(entorno=entorno)) is segura


def _set_cookie(respuesta: Response) -> str:
    return respuesta.headers["set-cookie"]


def test_en_los_entornos_reales_la_cookie_lleva_host_y_secure():
    respuesta = Response()
    sesion_cookie.poner(respuesta, FORMULARIO, "llave", datetime.now(timezone.utc) + timedelta(minutes=60), True)
    linea = _set_cookie(respuesta)

    assert linea.startswith(f"__Host-sesion-formulario-{FORMULARIO}=llave;")
    atributos = linea.lower()
    # Lo que exige el prefijo __Host-: Secure, Path=/ y sin Domain.
    assert "; secure" in atributos and "; path=/" in atributos and "domain=" not in atributos
    assert "; httponly" in atributos and "samesite=strict" in atributos


def test_en_local_la_cookie_no_lleva_prefijo_ni_secure():
    respuesta = Response()
    sesion_cookie.poner(respuesta, FORMULARIO, "llave", datetime.now(timezone.utc) + timedelta(minutes=60), False)
    linea = _set_cookie(respuesta)
    assert linea.startswith(f"sesion-formulario-{FORMULARIO}=llave;")
    assert "; secure" not in linea.lower()


def test_la_cookie_dura_lo_que_le_queda_a_la_llave():
    respuesta = Response()
    sesion_cookie.poner(respuesta, FORMULARIO, "llave", datetime.now(timezone.utc) + timedelta(minutes=10), True)
    max_age = int(_set_cookie(respuesta).lower().split("max-age=")[1].split(";")[0])
    assert 590 <= max_age <= 600


def test_una_llave_ya_vencida_no_deja_una_cookie_eterna():
    respuesta = Response()
    sesion_cookie.poner(respuesta, FORMULARIO, "llave", datetime.now(timezone.utc) - timedelta(minutes=1), True)
    assert "max-age=1;" in _set_cookie(respuesta).lower()


def test_borrar_usa_el_mismo_nombre_y_atributos_para_que_el_navegador_la_quite():
    respuesta = Response()
    sesion_cookie.borrar(respuesta, FORMULARIO, True)
    linea = _set_cookie(respuesta).lower()
    assert linea.startswith(f"__host-sesion-formulario-{FORMULARIO}=")
    assert "max-age=0" in linea and "; secure" in linea and "; path=/" in linea
