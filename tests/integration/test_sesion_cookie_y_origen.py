"""La llave viaja en una cookie HttpOnly por formulario, y solo el propio formulario puede usarla.

- La cookie no la puede leer la página (HttpOnly), no sale a otros sitios (SameSite=Strict)
  y dura lo mismo que la llave.
- Las peticiones que cambian algo (POST, PUT, DELETE) tienen que venir del formulario
  (cabecera Origin); si no, 403 aunque la cookie sea válida.
- Dos formularios abiertos en el mismo navegador no se pisan.
- Recargar la página recupera el formulario sin pedir el PIN mientras la llave esté vigente.
- Cerrar la sesión borra la cookie.
"""
import pytest

from soporte.accesos import crear_acceso_manual
from soporte.sesion import RUTA_ENLACE, RUTA_INGRESO, llave, nombre_cookie

pytestmark = pytest.mark.integration

ORIGEN_AJENO = "https://sitio-ajeno.example"


def _sin_origin(cliente_api, metodo: str, ruta: str, **extras):
    """Manda la petición sin cabecera Origin (el cliente de pruebas la pone por defecto)."""
    peticion = cliente_api.build_request(metodo, ruta, **extras)
    del peticion.headers["origin"]
    return cliente_api.send(peticion)


def _cookie_de_la_respuesta(respuesta, formulario_id: str) -> str:
    nombre = nombre_cookie(formulario_id)
    for linea in respuesta.headers.get_list("set-cookie"):
        if linea.startswith(f"{nombre}="):
            return linea
    raise AssertionError(f"La respuesta no puso la cookie {nombre}")


def _atributos(linea_cookie: str) -> dict[str, str]:
    partes = [p.strip() for p in linea_cookie.split(";")[1:]]
    return {p.split("=", 1)[0].lower(): (p.split("=", 1)[1] if "=" in p else "") for p in partes}


# --- La cookie ---

def test_la_cookie_es_httponly_strict_para_todo_el_sitio_y_dura_lo_que_la_llave(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    respuesta = cliente_api.post(RUTA_INGRESO, json={"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]})
    assert respuesta.status_code == 200, respuesta.text

    atributos = _atributos(_cookie_de_la_respuesta(respuesta, acceso["formulario_id"]))
    assert "httponly" in atributos  # la página (y cualquier script) no puede leerla
    assert atributos["samesite"].lower() == "strict"  # no viaja en peticiones que nacen en otro sitio
    assert atributos["path"] == "/"
    assert 3500 <= int(atributos["max-age"]) <= 3600  # unos 60 minutos, como la llave
    assert "secure" not in atributos  # en pruebas es http; en staging y producción sí va (prueba unitaria)
    assert "domain" not in atributos  # queda solo en el dominio del formulario


def test_la_cookie_de_la_renovacion_tambien_es_httponly_y_strict(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    respuesta = cliente_api.post(f"/api/formularios/{acceso['formulario_id']}/sesion/renovar")
    assert respuesta.status_code == 200, respuesta.text
    atributos = _atributos(_cookie_de_la_respuesta(respuesta, acceso["formulario_id"]))
    assert "httponly" in atributos and atributos["samesite"].lower() == "strict"


# --- El origen de la petición ---

def _peticiones_que_cambian_algo(formulario_id: str):
    base = f"/api/formularios/{formulario_id}"
    return {
        "guardar": ("PUT", base, {"json": {"razon_social": "Cambio"}}),
        "subir documento": ("POST", f"{base}/documentos",
                            {"data": {"tipo_documento": "rut"},
                             "files": {"archivo": ("rut.pdf", b"%PDF-1.4\nx\n", "application/pdf")}}),
        "enviar": ("POST", f"{base}/enviar", {}),
        "renovar": ("POST", f"{base}/sesion/renovar", {}),
        "cerrar sesión": ("DELETE", f"{base}/sesion", {}),
    }


@pytest.mark.parametrize("caso", ["sin Origin", "Origin ajeno"])
@pytest.mark.parametrize("ruta", list(_peticiones_que_cambian_algo("x")))
def test_con_la_cookie_valida_pero_desde_otro_sitio_responde_403(cliente_api, caso, ruta):
    acceso = crear_acceso_manual(cliente_api)
    metodo, url, extras = _peticiones_que_cambian_algo(acceso["formulario_id"])[ruta]

    if caso == "sin Origin":
        respuesta = _sin_origin(cliente_api, metodo, url, **extras)
    else:
        respuesta = cliente_api.request(metodo, url, headers={"Origin": ORIGEN_AJENO}, **extras)

    assert respuesta.status_code == 403, f"{ruta} / {caso}: {respuesta.status_code} {respuesta.text}"
    assert llave(cliente_api, acceso["formulario_id"])  # la cookie sigue ahí: no se cerró la sesión


@pytest.mark.parametrize("caso", ["sin Origin", "Origin ajeno"])
def test_el_ingreso_desde_otro_sitio_responde_403_y_no_entrega_cookie(cliente_api, caso):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    cuerpo = {"json": {"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]}}
    if caso == "sin Origin":
        respuesta = _sin_origin(cliente_api, "POST", RUTA_INGRESO, **cuerpo)
    else:
        respuesta = cliente_api.post(RUTA_INGRESO, headers={"Origin": ORIGEN_AJENO}, **cuerpo)
    assert respuesta.status_code == 403
    assert llave(cliente_api, acceso["formulario_id"]) is None


def test_el_enlace_usado_desde_otro_sitio_responde_403_y_no_se_gasta(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    token = acceso["token_diligenciamiento"]

    ajeno = cliente_api.post(RUTA_ENLACE, headers={"Origin": ORIGEN_AJENO}, json={"token": token})
    assert ajeno.status_code == 403
    assert llave(cliente_api, acceso["formulario_id"]) is None

    propio = cliente_api.post(RUTA_ENLACE, json={"token": token})  # desde el formulario sí sirve
    assert propio.status_code == 200, propio.text


def test_las_lecturas_no_exigen_origin(cliente_api):
    # Los navegadores no siempre mandan Origin en un GET; leer no cambia nada.
    acceso = crear_acceso_manual(cliente_api)
    respuesta = _sin_origin(cliente_api, "GET", f"/api/formularios/{acceso['formulario_id']}/documentos")
    assert respuesta.status_code == 200, respuesta.text


# --- Dos formularios en el mismo navegador ---

def test_dos_formularios_en_el_mismo_navegador_no_se_pisan(cliente_api):
    ana = crear_acceso_manual(cliente_api)
    otra = crear_acceso_manual(cliente_api, correo_destinatario="otra@contraparte.com", razon_social="Otra SAS")
    llave_ana = llave(cliente_api, ana["formulario_id"])

    # Entrar al segundo formulario no reemplaza la llave del primero: cada uno tiene su cookie.
    assert llave_ana and llave(cliente_api, otra["formulario_id"])
    assert llave_ana != llave(cliente_api, otra["formulario_id"])

    for acceso in (ana, otra):
        guardado = cliente_api.put(f"/api/formularios/{acceso['formulario_id']}", json={"razon_social": "Cambio"})
        assert guardado.status_code == 200, guardado.text

    # Cerrar uno no cierra el otro.
    assert cliente_api.delete(f"/api/formularios/{otra['formulario_id']}/sesion").status_code == 204
    assert cliente_api.put(f"/api/formularios/{ana['formulario_id']}", json={"razon_social": "X"}).status_code == 200
    assert cliente_api.put(f"/api/formularios/{otra['formulario_id']}", json={"razon_social": "X"}).status_code == 401


# --- Recargar la página ---

def test_al_recargar_la_pagina_recupera_el_formulario_sin_pedir_el_pin(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    fid = acceso["formulario_id"]
    cliente_api.put(f"/api/formularios/{fid}", json={"razon_social": "Guardado antes de recargar"})
    anterior = llave(cliente_api, fid)

    respuesta = cliente_api.get(f"/api/formularios/{fid}/sesion")

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["id"] == fid
    assert cuerpo["razon_social"] == "Guardado antes de recargar"
    assert set(cuerpo["sesion"]) == {"vence"}  # la llave no va en el cuerpo
    assert llave(cliente_api, fid) != anterior  # recargar cuenta como actividad: la llave se renueva


def test_al_recargar_sin_llave_vigente_pide_volver_a_ingresar(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    fid = acceso["formulario_id"]
    assert cliente_api.delete(f"/api/formularios/{fid}/sesion").status_code == 204
    assert cliente_api.get(f"/api/formularios/{fid}/sesion").status_code == 401


# --- Cerrar la sesión ---

def test_cerrar_la_sesion_borra_la_cookie_y_lo_siguiente_responde_401(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    fid = acceso["formulario_id"]

    respuesta = cliente_api.delete(f"/api/formularios/{fid}/sesion")

    assert respuesta.status_code == 204
    atributos = _atributos(_cookie_de_la_respuesta(respuesta, fid))
    assert atributos["max-age"] == "0"
    assert llave(cliente_api, fid) is None
    assert cliente_api.put(f"/api/formularios/{fid}", json={"razon_social": "X"}).status_code == 401
