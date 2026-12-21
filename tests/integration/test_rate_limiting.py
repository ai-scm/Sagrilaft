import pytest

from soporte.accesos import crear_acceso_manual
from soporte.sesion import con_sesion


pytestmark = pytest.mark.integration


def test_rate_limit_bloquea_recuperacion_por_codigo_pin_tras_intentos_invalidos(
    cliente_api,
):
    # Sin ingresar antes: el ingreso mismo es lo que se limita.
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)

    for _ in range(5):
        respuesta = cliente_api.post(
            "/api/formularios/sesion/recuperar-por-acceso",
            json={
                "codigo_peticion": acceso["codigo_peticion"],
                "pin": "000000",
            },
        )
        assert respuesta.status_code == 401, respuesta.text

    respuesta_limitada = cliente_api.post(
        "/api/formularios/sesion/recuperar-por-acceso",
        json={
            "codigo_peticion": acceso["codigo_peticion"],
            "pin": "000000",
        },
    )

    assert respuesta_limitada.status_code == 429, respuesta_limitada.text
    assert respuesta_limitada.json() == {
        "detail": "Demasiadas solicitudes. Intente más tarde."
    }


def test_enviar_con_llave_invalida_siempre_responde_401(cliente_api):
    # Enviar ya no recibe código ni PIN, así que no sirve para adivinarlos. Una llave falsa se
    # rechaza antes de llegar a la ruta (por eso no suma al límite de envíos).
    acceso = crear_acceso_manual(cliente_api)
    for _ in range(12):
        respuesta = cliente_api.post(
            f"/api/formularios/{acceso['formulario_id']}/enviar",
            headers={"Authorization": "Bearer llave-invalida"},
        )
        assert respuesta.status_code == 401, respuesta.text


def test_rate_limit_de_envios_sigue_con_la_llave_valida(cliente_api):
    acceso = crear_acceso_manual(cliente_api)

    # El formulario está incompleto: cada envío responde 200 con sus errores, sin enviarse.
    for _ in range(10):
        respuesta = cliente_api.post(
            f"/api/formularios/{acceso['formulario_id']}/enviar",
            headers=con_sesion(acceso["formulario_id"]),
        )
        assert respuesta.status_code == 200, respuesta.text

    respuesta_limitada = cliente_api.post(
        f"/api/formularios/{acceso['formulario_id']}/enviar",
        headers=con_sesion(acceso["formulario_id"]),
    )

    assert respuesta_limitada.status_code == 429, respuesta_limitada.text
    assert respuesta_limitada.json() == {
        "detail": "Demasiadas solicitudes. Intente más tarde."
    }
