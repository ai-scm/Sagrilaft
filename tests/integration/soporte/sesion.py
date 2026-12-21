"""Sesiones de las contrapartes en las pruebas.

Como en el navegador, la llave de sesión llega en una cookie HttpOnly propia de cada
formulario, y el cliente de pruebas la guarda y la manda solo. `crear_acceso_manual`
ingresa con código + PIN, así que después de crearlo las rutas del formulario ya funcionan.
Para las pruebas de rechazo hay ayudantes que leen, quitan o reemplazan la cookie.
"""

RUTA_INGRESO = "/api/formularios/sesion/recuperar-por-acceso"
RUTA_ENLACE = "/api/accesos-manuales/enlace/ingresar"


def nombre_cookie(formulario_id: str) -> str:
    # En pruebas (http) la cookie no lleva el prefijo __Host- ni Secure.
    return f"sesion-formulario-{formulario_id}"


def ingresar(cliente_api, acceso: dict) -> dict:
    """Ingresa con código + PIN, como la contraparte. La cookie queda en el cliente."""
    respuesta = cliente_api.post(
        RUTA_INGRESO,
        json={"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]},
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def usar_enlace(cliente_api, token_diligenciamiento: str):
    """Manda el token del enlace en el cuerpo, como lo hace el formulario. Devuelve la respuesta."""
    return cliente_api.post(RUTA_ENLACE, json={"token": token_diligenciamiento})


def ingresar_con_enlace(cliente_api, token_diligenciamiento: str) -> dict:
    """Ingresa con el enlace del correo (por ejemplo, el de corrección)."""
    respuesta = usar_enlace(cliente_api, token_diligenciamiento)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def llave(cliente_api, formulario_id: str) -> str | None:
    """La llave guardada en la cookie del formulario (las pruebas sí pueden leerla)."""
    for cookie in cliente_api.cookies.jar:
        if cookie.name == nombre_cookie(formulario_id):
            return cookie.value
    return None


def quitar_llave(cliente_api, formulario_id: str) -> None:
    for cookie in list(cliente_api.cookies.jar):
        if cookie.name == nombre_cookie(formulario_id):
            cliente_api.cookies.jar.clear(cookie.domain, cookie.path, cookie.name)


def poner_llave(cliente_api, formulario_id: str, valor: str) -> None:
    """Reemplaza la cookie del formulario por otro valor (una llave falsa o de otro formulario)."""
    quitar_llave(cliente_api, formulario_id)
    cliente_api.cookies.set(nombre_cookie(formulario_id), valor, domain="127.0.0.1", path="/")
