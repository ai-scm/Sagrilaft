from soporte.sesion import ingresar


def solicitud_acceso_manual(**sobrescrituras):
    """Payload valido para crear un acceso manual desde el portal interno."""

    datos = {
        "tipo_contraparte": "proveedor",
        "razon_social": "Proveedor Integracion SAS",
        "area_responsable": "legal",
        "correo_destinatario": "representante@proveedor.com",
    }
    datos.update(sobrescrituras)
    return datos


def crear_acceso_manual(cliente_api, *, ingresar_con_pin: bool = True, **sobrescrituras):
    """Crea un acceso manual valido y retorna la respuesta JSON.

    Por defecto la contraparte ingresa enseguida con su código + PIN, y la llave queda
    disponible con `con_sesion(formulario_id)`. Las pruebas del ingreso mismo (límite de
    intentos, credenciales inválidas) pasan `ingresar_con_pin=False`.
    """

    respuesta = cliente_api.post(
        "/api/accesos-manuales/",
        json=solicitud_acceso_manual(**sobrescrituras),
    )

    assert respuesta.status_code == 201, respuesta.text
    acceso = respuesta.json()
    if ingresar_con_pin:
        ingresar(cliente_api, acceso)
    return acceso
