"""El enlace del correo sirve una sola vez y su token nunca va en la URL.

Se ingresa con POST y el token en el cuerpo. Al usarlo, el backend lo reemplaza: el mismo
enlace no vuelve a abrir el formulario, y la contraparte entra después con código y PIN.
"""
import pytest

from infrastructure.persistencia.models import AccesoManual
from infrastructure.persistencia.repositorios.acceso_manual import RepositorioAccesoManualSQLAlchemy
from soporte.accesos import crear_acceso_manual
from soporte.sesion import RUTA_INGRESO, llave, usar_enlace

pytestmark = pytest.mark.integration


def test_el_enlace_sirve_una_sola_vez(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)

    primera = usar_enlace(cliente_api, acceso["token_diligenciamiento"])
    assert primera.status_code == 200, primera.text
    assert primera.json()["id"] == acceso["formulario_id"]
    assert primera.json()["sesion"]["vence"]
    assert llave(cliente_api, acceso["formulario_id"])  # la llave queda en la cookie del formulario

    segunda = usar_enlace(cliente_api, acceso["token_diligenciamiento"])  # un correo reenviado, un enlace copiado
    assert segunda.status_code == 404
    assert segunda.json()["detail"] == "El enlace de diligenciamiento no es válido."


def test_despues_de_usar_el_enlace_se_entra_con_codigo_y_pin(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    assert usar_enlace(cliente_api, acceso["token_diligenciamiento"]).status_code == 200

    respuesta = cliente_api.post(RUTA_INGRESO, json={"codigo_peticion": acceso["codigo_peticion"], "pin": acceso["pin"]})
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["sesion"]["vence"]


def test_al_usarse_el_token_se_reemplaza_por_uno_nuevo(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    usar_enlace(cliente_api, acceso["token_diligenciamiento"])

    sesion_bd.expire_all()
    fila = sesion_bd.query(AccesoManual).filter_by(formulario_id=acceso["formulario_id"]).one()
    assert fila.token_diligenciamiento != acceso["token_diligenciamiento"]
    assert len(fila.token_diligenciamiento) >= 40  # el nuevo es tan largo y aleatorio como el original


def test_si_dos_pestanas_usan_el_enlace_a_la_vez_solo_una_gana(cliente_api, sesion_bd):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    fila = sesion_bd.query(AccesoManual).filter_by(formulario_id=acceso["formulario_id"]).one()
    repo = RepositorioAccesoManualSQLAlchemy(sesion_bd)
    token = acceso["token_diligenciamiento"]

    assert repo.reemplazar_token_diligenciamiento(fila.id, token, "nuevo-token-de-la-primera-pestana-000000000") is True
    # La segunda pestaña llega con el mismo token viejo: ya no coincide y no cambia nada.
    assert repo.reemplazar_token_diligenciamiento(fila.id, token, "nuevo-token-de-la-segunda-pestana-11111111") is False
    sesion_bd.expire_all()
    assert sesion_bd.get(AccesoManual, fila.id).token_diligenciamiento == "nuevo-token-de-la-primera-pestana-000000000"


def test_las_rutas_viejas_con_el_token_en_la_url_ya_no_existen(cliente_api):
    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    token = acceso["token_diligenciamiento"]
    assert cliente_api.get(f"/api/accesos-manuales/token/{token}").status_code in (404, 405)
    assert cliente_api.get(f"/api/accesos-manuales/token/{token}/estado-correo").status_code in (404, 405)
    assert cliente_api.patch(f"/api/accesos-manuales/token/{token}/correo",
                             json={"correo_destinatario": "x@ejemplo.com"}).status_code in (404, 405)
    # Y el token no se gastó con esos intentos: el enlace sigue sirviendo por la ruta correcta.
    assert usar_enlace(cliente_api, token).status_code == 200


@pytest.mark.parametrize("cuerpo", [{}, {"token": ""}, {"token": "corto"}, {"token": "x" * 500}])
def test_rechaza_cuerpos_que_no_son_un_token(cliente_api, cuerpo):
    assert cliente_api.post("/api/accesos-manuales/enlace/ingresar", json=cuerpo).status_code == 422


def test_un_enlace_vencido_o_de_un_formulario_enviado_no_se_gasta(cliente_api, sesion_bd):
    from datetime import timedelta
    from domain.utils.fechas import ahora_utc

    acceso = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    fila = sesion_bd.query(AccesoManual).filter_by(formulario_id=acceso["formulario_id"]).one()
    fila.expires_at = ahora_utc() - timedelta(minutes=1)
    sesion_bd.commit()

    assert usar_enlace(cliente_api, acceso["token_diligenciamiento"]).status_code == 410
    sesion_bd.expire_all()
    assert sesion_bd.get(AccesoManual, fila.id).token_diligenciamiento == acceso["token_diligenciamiento"]
