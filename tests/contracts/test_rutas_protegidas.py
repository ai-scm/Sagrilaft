"""Ninguna ruta de la API queda abierta por olvido.

Cada ruta /api tiene que estar en uno de tres grupos:
- portal interno: exige el inicio de sesión de Keycloak (portal_interno);
- formulario de la contraparte: exige la llave de sesión del formulario (sesion_del_formulario);
- pública: está en la lista cerrada de abajo, con el motivo escrito.

Si alguien agrega una ruta y olvida protegerla, esta prueba falla y dice cuál es.
"""
import logging

import pytest

PUBLICAS = {
    ("GET", "/api/formularios/fecha-servidor"): "solo devuelve la fecha del servidor",
    ("POST", "/api/formularios/sesion/recuperar-por-acceso"): "es el ingreso con código + PIN: aquí se obtiene la llave",
    ("POST", "/api/formularios/sesion/renovar"): "revisa la llave por su cuenta (obtener_token_sesion + validar)",
    ("POST", "/api/accesos-manuales/enlace/ingresar"): "es el ingreso con el enlace del correo (un solo uso): aquí se obtiene la llave",
    ("POST", "/api/webhooks/zoho-sign"): "avisos de Zoho Sign, firmados con HMAC",
}


@pytest.fixture(scope="module")
def rutas_api():
    logging.disable(logging.CRITICAL)
    try:
        from main import app
    finally:
        logging.disable(logging.NOTSET)
    return [r for r in app.routes if hasattr(r, "dependant") and r.path.startswith("/api")]


def _dependencias(dependant):
    for d in dependant.dependencies:
        yield d.call
        yield from _dependencias(d)


def _grupo(ruta) -> str | None:
    from api.dependencies import sesion_del_formulario
    from api.middleware.autenticacion import portal_interno

    llamadas = set(_dependencias(ruta.dependant))
    if portal_interno in llamadas:
        return "portal"
    if sesion_del_formulario in llamadas:
        return "formulario"
    return None


def test_toda_ruta_esta_protegida_o_es_publica_a_proposito(rutas_api):
    abiertas = [
        f"{metodo} {ruta.path}"
        for ruta in rutas_api
        for metodo in sorted(ruta.methods)
        if _grupo(ruta) is None and (metodo, ruta.path) not in PUBLICAS
    ]
    assert abiertas == [], f"Rutas sin protección y fuera de la lista pública: {abiertas}"


def test_la_lista_publica_no_tiene_rutas_que_ya_no_existen(rutas_api):
    existentes = {(m, r.path) for r in rutas_api for m in r.methods}
    sobrantes = sorted(set(PUBLICAS) - existentes)
    assert sobrantes == [], f"La lista pública menciona rutas que ya no existen: {sobrantes}"


def test_las_rutas_publicas_no_exigen_llave_por_error(rutas_api):
    # Si una ruta de la lista pública empezara a exigir la llave, sobra en la lista.
    protegidas = [f"{m} {r.path}" for r in rutas_api for m in r.methods if (m, r.path) in PUBLICAS and _grupo(r)]
    assert protegidas == []


def test_todas_las_rutas_del_formulario_con_id_exigen_la_llave(rutas_api):
    sin_llave = [
        f"{m} {r.path}" for r in rutas_api for m in r.methods
        if "{formulario_id}" in r.path and r.path.startswith(("/api/formularios/", "/api/validar/"))
        and _grupo(r) != "formulario"
    ]
    assert sin_llave == []


def test_ninguna_ruta_lleva_el_token_del_enlace_en_la_url(rutas_api):
    # El token del enlace va en el cuerpo: en una URL quedaría en los registros del balanceador.
    con_token = [r.path for r in rutas_api if "{token}" in r.path]
    assert con_token == []


def test_no_existen_crear_formulario_ni_leer_por_codigo(rutas_api):
    existentes = {(m, r.path) for r in rutas_api for m in r.methods}
    assert ("POST", "/api/formularios/") not in existentes
    assert ("GET", "/api/formularios/{formulario_id}") not in existentes
