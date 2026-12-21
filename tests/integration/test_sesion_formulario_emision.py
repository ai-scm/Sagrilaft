"""El ingreso entrega la llave de sesión, y la llave se puede renovar.

Ingreso con código + PIN y con el enlace del correo; renovación con la llave vigente; y los
casos en que la renovación se niega: sin llave, llave falsa, PIN regenerado o acceso
vencido. Todavía ninguna ruta del formulario exige la llave (eso viene después).
"""
import logging
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from infrastructure.persistencia.models import AccesoManual
from infrastructure.seguridad import sesion_formulario as llave_sesion
from main import app as aplicacion_sagrilaft
from soporte.accesos import crear_acceso_manual
from soporte.sesion import usar_enlace

pytestmark = pytest.mark.integration

RUTA_INGRESO = "/api/formularios/sesion/recuperar-por-acceso"
RUTA_RENOVAR = "/api/formularios/sesion/renovar"


def _llave_del_backend() -> bytes:
    return llave_sesion.derivar_llave(aplicacion_sagrilaft.state.config.secret_key)


def _ingresar(cliente_api, acceso) -> dict:
    respuesta = cliente_api.post(RUTA_INGRESO, json={"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _renovar(cliente_api, token: str | None):
    cabeceras = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return cliente_api.post(RUTA_RENOVAR, headers=cabeceras)


def _acceso_en_bd(sesion_bd, formulario_id: str) -> AccesoManual:
    sesion_bd.expire_all()
    return sesion_bd.query(AccesoManual).filter(AccesoManual.formulario_id == formulario_id).one()


# --- El ingreso entrega la llave ---

def test_ingreso_con_codigo_y_pin_entrega_la_llave_del_formulario(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    cuerpo = _ingresar(cliente_api, acceso)

    assert cuerpo["id"] == acceso["formulario_id"]  # el formulario sigue llegando igual
    sesion = llave_sesion.validar(_llave_del_backend(), cuerpo["sesion"]["token"])
    assert sesion.formulario_id == acceso["formulario_id"]
    assert sesion.acceso_id == _acceso_en_bd(sesion_bd, acceso["formulario_id"]).id
    vence = datetime.fromisoformat(cuerpo["sesion"]["vence"].replace("Z", "+00:00"))
    assert timedelta(minutes=59) < vence - datetime.now(timezone.utc) <= timedelta(minutes=60)


def test_enlace_del_correo_entrega_la_llave(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    respuesta = usar_enlace(cliente_api, acceso['token_diligenciamiento'])
    assert respuesta.status_code == 200, respuesta.text
    sesion = llave_sesion.validar(_llave_del_backend(), respuesta.json()["sesion"]["token"])
    assert sesion.formulario_id == acceso["formulario_id"]


def test_ingreso_con_pin_incorrecto_no_entrega_llave(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    respuesta = cliente_api.post(RUTA_INGRESO, json={"codigo_peticion": acceso["codigo_peticion"], "pin": "XXXXXXXX"})
    assert respuesta.status_code == 401
    assert "sesion" not in respuesta.json()


def test_la_llave_nunca_vence_despues_que_el_acceso(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    fila.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    sesion_bd.commit()

    vence = datetime.fromisoformat(_ingresar(cliente_api, acceso)["sesion"]["vence"].replace("Z", "+00:00"))
    assert vence - datetime.now(timezone.utc) <= timedelta(minutes=10)


# --- Renovación ---

def test_renovar_entrega_otra_llave_valida(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    token = _ingresar(cliente_api, acceso)["sesion"]["token"]

    respuesta = _renovar(cliente_api, token)
    assert respuesta.status_code == 200, respuesta.text
    nueva = respuesta.json()["token"]
    assert nueva != token
    assert llave_sesion.validar(_llave_del_backend(), nueva).formulario_id == acceso["formulario_id"]


@pytest.mark.parametrize("token", [None, "basura", "a.b.c"])
def test_renovar_sin_llave_o_con_texto_cualquiera_responde_401(cliente_api, token):
    assert _renovar(cliente_api, token).status_code == 401


@pytest.mark.parametrize("cabecera", ["Bearer", "Basic dXN1YXJpbzpjbGF2ZQ=="])
def test_renovar_con_cabecera_sin_llave_o_de_otro_tipo_responde_401(cliente_api, cabecera):
    assert cliente_api.post(RUTA_RENOVAR, headers={"Authorization": cabecera}).status_code == 401


def test_renovar_con_llave_firmada_por_otro_responde_401(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    falsa, _ = llave_sesion.emitir(
        llave_sesion.derivar_llave("secreto-de-un-atacante"),
        formulario_id=fila.formulario_id, acceso_id=fila.id, pin_hash=fila.pin_hash,
        acceso_vence=fila.expires_at,
    )
    assert _renovar(cliente_api, falsa).status_code == 401


def test_si_se_regenera_el_pin_la_llave_anterior_no_se_renueva(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    token = _ingresar(cliente_api, acceso)["sesion"]["token"]

    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    fila.pin_hash = fila.pin_hash + "-regenerado"  # el equipo interno reenvió el acceso con PIN nuevo
    sesion_bd.commit()

    assert _renovar(cliente_api, token).status_code == 401


def test_si_el_acceso_vence_la_llave_no_se_renueva(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    token = _ingresar(cliente_api, acceso)["sesion"]["token"]

    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    fila.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    sesion_bd.commit()

    assert _renovar(cliente_api, token).status_code == 401


def test_la_renovacion_no_pasa_de_12_horas_desde_el_ingreso(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    ahora = datetime.now(timezone.utc)
    ingreso = ahora - timedelta(hours=11, minutes=50)  # entró hace casi 12 horas
    token, _ = llave_sesion.emitir(
        _llave_del_backend(), formulario_id=fila.formulario_id, acceso_id=fila.id,
        pin_hash=fila.pin_hash, acceso_vence=fila.expires_at,
        ahora=ahora - timedelta(minutes=1), iniciada=ingreso,
    )

    respuesta = _renovar(cliente_api, token)
    assert respuesta.status_code == 200, respuesta.text
    nueva = llave_sesion.validar(_llave_del_backend(), respuesta.json()["token"])
    assert nueva.iniciada == ingreso.replace(microsecond=0)
    assert nueva.vence <= ingreso + llave_sesion.SESION_MAXIMA  # unos 10 minutos más, no 60


def test_pasadas_12_horas_del_ingreso_la_renovacion_se_niega(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    ahora = datetime.now(timezone.utc)
    # Una llave bien firmada, pero de un ingreso de hace más de 12 horas.
    contenido = {
        "iss": llave_sesion.EMISOR, "aud": llave_sesion.AUDIENCIA, "sub": fila.formulario_id, "acc": fila.id,
        "hpin": llave_sesion.huella_pin(_llave_del_backend(), fila.pin_hash),
        "iat": int((ahora - timedelta(minutes=2)).timestamp()),
        "exp": int((ahora + timedelta(minutes=30)).timestamp()),
        "ini": int((ahora - timedelta(hours=12, minutes=1)).timestamp()),
    }
    token = jwt.encode(contenido, _llave_del_backend(), algorithm="HS256")
    assert _renovar(cliente_api, token).status_code == 401


def test_la_respuesta_401_no_dice_por_que_y_queda_registrada(cliente_api, caplog):
    with caplog.at_level(logging.WARNING):
        respuesta = _renovar(cliente_api, "a.b.c")
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"] == "La sesión no es válida o venció. Vuelva a ingresar con su código y PIN."
    assert "SECURITY event=SESSION_INVALID" in caplog.text
    assert "a.b.c" not in caplog.text  # la llave nunca se escribe en los registros
