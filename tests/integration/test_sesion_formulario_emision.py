"""El ingreso entrega la llave de sesión en una cookie, y la llave se puede renovar.

Ingreso con código + PIN y con el enlace del correo; renovación con la llave vigente; y los
casos en que la renovación se niega: sin llave, llave falsa, PIN regenerado, acceso vencido
o más de 12 horas desde el ingreso.
"""
import logging
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from infrastructure.persistencia.models import AccesoManual
from infrastructure.seguridad import sesion_formulario as llave_sesion
from main import app as aplicacion_sagrilaft
from soporte.accesos import crear_acceso_manual
from soporte.sesion import RUTA_INGRESO, llave, nombre_cookie, poner_llave, quitar_llave, usar_enlace

pytestmark = pytest.mark.integration

MENSAJE_401 = "La sesión no es válida o venció. Vuelva a ingresar con su código y PIN."


def _llave_del_backend() -> bytes:
    return llave_sesion.derivar_llave(aplicacion_sagrilaft.state.config.secret_key)


def _ingresar(cliente_api, acceso) -> dict:
    respuesta = cliente_api.post(RUTA_INGRESO, json={"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _renovar(cliente_api, formulario_id: str):
    return cliente_api.post(f"/api/formularios/{formulario_id}/sesion/renovar")


def _acceso_en_bd(sesion_bd, formulario_id: str) -> AccesoManual:
    sesion_bd.expire_all()
    return sesion_bd.query(AccesoManual).filter(AccesoManual.formulario_id == formulario_id).one()


def _vence(cuerpo: dict) -> datetime:
    return datetime.fromisoformat(cuerpo["sesion"]["vence"].replace("Z", "+00:00"))


# --- El ingreso entrega la llave ---

def test_ingreso_con_codigo_y_pin_deja_la_llave_del_formulario_en_su_cookie(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    cuerpo = _ingresar(cliente_api, acceso)

    assert cuerpo["id"] == acceso["formulario_id"]  # el formulario sigue llegando igual
    assert "token" not in cuerpo["sesion"]  # la llave no va en el cuerpo: la página no la ve
    sesion = llave_sesion.validar(_llave_del_backend(), llave(cliente_api, acceso["formulario_id"]))
    assert sesion.formulario_id == acceso["formulario_id"]
    assert sesion.acceso_id == _acceso_en_bd(sesion_bd, acceso["formulario_id"]).id
    assert timedelta(minutes=59) < _vence(cuerpo) - datetime.now(timezone.utc) <= timedelta(minutes=60)


def test_enlace_del_correo_deja_la_llave_en_la_cookie(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    respuesta = usar_enlace(cliente_api, acceso["token_diligenciamiento"])
    assert respuesta.status_code == 200, respuesta.text
    sesion = llave_sesion.validar(_llave_del_backend(), llave(cliente_api, acceso["formulario_id"]))
    assert sesion.formulario_id == acceso["formulario_id"]


def test_ingreso_con_pin_incorrecto_no_entrega_llave(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    respuesta = cliente_api.post(RUTA_INGRESO, json={"codigo_peticion": acceso["codigo_peticion"], "pin": "XXXXXXXX"})
    assert respuesta.status_code == 401
    assert "sesion" not in respuesta.json()
    assert llave(cliente_api, acceso["formulario_id"]) is None


def test_la_llave_nunca_vence_despues_que_el_acceso(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    fila.expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    sesion_bd.commit()

    assert _vence(_ingresar(cliente_api, acceso)) - datetime.now(timezone.utc) <= timedelta(minutes=10)


# --- Renovación ---

def test_renovar_cambia_la_cookie_por_otra_llave_valida(cliente_api):
    acceso = crear_acceso_manual(cliente_api)
    fid = acceso["formulario_id"]
    anterior = llave(cliente_api, fid)

    respuesta = _renovar(cliente_api, fid)
    assert respuesta.status_code == 200, respuesta.text
    assert set(respuesta.json()) == {"vence"}
    nueva = llave(cliente_api, fid)
    assert nueva != anterior
    assert llave_sesion.validar(_llave_del_backend(), nueva).formulario_id == fid


@pytest.mark.parametrize("caso", ["sin llave", "llave falsa"])
def test_renovar_sin_llave_o_con_una_falsa_responde_401(cliente_api, caso):
    acceso = crear_acceso_manual(cliente_api)
    fid = acceso["formulario_id"]
    if caso == "sin llave":
        quitar_llave(cliente_api, fid)
    else:
        poner_llave(cliente_api, fid, "a.b.c")
    assert _renovar(cliente_api, fid).status_code == 401


def test_la_llave_en_la_cabecera_authorization_ya_no_sirve(cliente_api):
    # La llave solo se acepta en la cookie del formulario, nunca en una cabecera.
    acceso = crear_acceso_manual(cliente_api)
    fid = acceso["formulario_id"]
    token = llave(cliente_api, fid)
    quitar_llave(cliente_api, fid)
    respuesta = cliente_api.post(f"/api/formularios/{fid}/sesion/renovar", headers={"Authorization": f"Bearer {token}"})
    assert respuesta.status_code == 401


def test_renovar_con_llave_firmada_por_otro_responde_401(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    falsa, _ = llave_sesion.emitir(
        llave_sesion.derivar_llave("secreto-de-un-atacante"),
        formulario_id=fila.formulario_id, acceso_id=fila.id, pin_hash=fila.pin_hash,
        acceso_vence=fila.expires_at,
    )
    poner_llave(cliente_api, acceso["formulario_id"], falsa)
    assert _renovar(cliente_api, acceso["formulario_id"]).status_code == 401


def test_si_se_regenera_el_pin_la_llave_anterior_no_se_renueva(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    fila.pin_hash = fila.pin_hash + "-regenerado"  # el equipo interno reenvió el acceso con PIN nuevo
    sesion_bd.commit()

    assert _renovar(cliente_api, acceso["formulario_id"]).status_code == 401


def test_si_el_acceso_vence_la_llave_no_se_renueva(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    fila.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    sesion_bd.commit()

    assert _renovar(cliente_api, acceso["formulario_id"]).status_code == 401


def _recargar(cliente_api, formulario_id: str):
    return cliente_api.get(f"/api/formularios/{formulario_id}/sesion")


def _max_age(respuesta, formulario_id: str) -> int:
    for linea in respuesta.headers.get_list("set-cookie"):
        if linea.startswith(f"{nombre_cookie(formulario_id)}="):
            return int(linea.lower().split("max-age=")[1].split(";")[0])
    raise AssertionError("la respuesta no puso la cookie")


# Renovar y recargar la página cambian la llave igual: las dos respetan el tope de 12 horas.
RENOVAR_O_RECARGAR = pytest.mark.parametrize("cambiar_llave", [_renovar, _recargar], ids=["renovar", "recargar"])


@RENOVAR_O_RECARGAR
def test_la_renovacion_no_pasa_de_12_horas_desde_el_ingreso(cliente_api, sesion_bd, cambiar_llave):
    acceso = crear_acceso_manual(cliente_api)
    fila = _acceso_en_bd(sesion_bd, acceso["formulario_id"])
    ahora = datetime.now(timezone.utc)
    ingreso = ahora - timedelta(hours=11, minutes=50)  # entró hace casi 12 horas
    token, _ = llave_sesion.emitir(
        _llave_del_backend(), formulario_id=fila.formulario_id, acceso_id=fila.id,
        pin_hash=fila.pin_hash, acceso_vence=fila.expires_at,
        ahora=ahora - timedelta(minutes=1), iniciada=ingreso,
    )
    poner_llave(cliente_api, acceso["formulario_id"], token)

    respuesta = cambiar_llave(cliente_api, acceso["formulario_id"])
    assert respuesta.status_code == 200, respuesta.text
    nueva = llave_sesion.validar(_llave_del_backend(), llave(cliente_api, acceso["formulario_id"]))
    assert nueva.iniciada == ingreso.replace(microsecond=0)
    assert nueva.vence <= ingreso + llave_sesion.SESION_MAXIMA  # unos 10 minutos más, no 60
    assert _max_age(respuesta, acceso["formulario_id"]) <= 600  # y la cookie se acorta igual


@RENOVAR_O_RECARGAR
def test_pasadas_12_horas_del_ingreso_la_renovacion_se_niega(cliente_api, sesion_bd, cambiar_llave):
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
    poner_llave(cliente_api, acceso["formulario_id"], jwt.encode(contenido, _llave_del_backend(), algorithm="HS256"))
    assert cambiar_llave(cliente_api, acceso["formulario_id"]).status_code == 401


def test_la_respuesta_401_no_dice_por_que_y_queda_registrada(cliente_api, caplog):
    acceso = crear_acceso_manual(cliente_api)
    poner_llave(cliente_api, acceso["formulario_id"], "llave-que-no-sirve")
    with caplog.at_level(logging.WARNING):
        respuesta = _renovar(cliente_api, acceso["formulario_id"])
    assert respuesta.status_code == 401
    assert respuesta.json()["detail"] == MENSAJE_401
    assert "SECURITY event=SESSION_INVALID" in caplog.text
    assert "llave-que-no-sirve" not in caplog.text  # la llave nunca se escribe en los registros
