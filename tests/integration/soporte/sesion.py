"""Llaves de sesión de las contrapartes en las pruebas.

Las rutas del formulario exigen la llave de sesión, como en la aplicación real. Al crear un
acceso, `crear_acceso_manual` ingresa con su código + PIN y guarda aquí la llave del
formulario; las pruebas la usan con `con_sesion(formulario_id)`.
"""

RUTA_INGRESO = "/api/formularios/sesion/recuperar-por-acceso"

_llaves: dict[str, str] = {}


def ingresar(cliente_api, acceso: dict) -> str:
    """Ingresa con código + PIN, como la contraparte, y guarda la llave del formulario."""
    respuesta = cliente_api.post(
        RUTA_INGRESO,
        json={"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]},
    )
    assert respuesta.status_code == 200, respuesta.text
    token = respuesta.json()["sesion"]["token"]
    _llaves[acceso["formulario_id"]] = token
    return token


def con_sesion(formulario_id: str) -> dict[str, str]:
    """Cabecera con la llave de sesión del formulario."""
    return {"Authorization": f"Bearer {_llaves[formulario_id]}"}


RUTA_ENLACE = "/api/accesos-manuales/enlace/ingresar"


def usar_enlace(cliente_api, token_diligenciamiento: str):
    """Manda el token del enlace en el cuerpo, como lo hace el formulario. Devuelve la respuesta."""
    return cliente_api.post(RUTA_ENLACE, json={"token": token_diligenciamiento})


def ingresar_con_enlace(cliente_api, token_diligenciamiento: str) -> dict:
    """Ingresa con el enlace del correo (por ejemplo, el de corrección) y guarda la llave."""
    respuesta = usar_enlace(cliente_api, token_diligenciamiento)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    _llaves[cuerpo["id"]] = cuerpo["sesion"]["token"]
    return cuerpo
