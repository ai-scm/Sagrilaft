"""Llave de sesión de la contraparte: emisión, validación y los ataques comunes.

Todas las fechas se pasan explícitas: ninguna prueba depende del reloj.
"""
import base64
import json
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from infrastructure.seguridad import sesion_formulario as s

LLAVE = s.derivar_llave("secreto-de-pruebas")
AHORA = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)
ACCESO_VENCE = AHORA + timedelta(days=15)
DATOS = {"formulario_id": "form-1", "acceso_id": "acceso-1", "pin_hash": "$argon2id$hash-del-pin"}


def emitir(**cambios):
    datos = {**DATOS, "acceso_vence": ACCESO_VENCE, "ahora": AHORA, **cambios}
    return s.emitir(LLAVE, **datos)


def firmar(contenido: dict, llave: bytes = LLAVE, algoritmo: str = "HS256") -> str:
    return jwt.encode(contenido, llave, algorithm=algoritmo)


def contenido_valido(**cambios) -> dict:
    base = {"iss": s.EMISOR, "aud": s.AUDIENCIA, "sub": "form-1", "acc": "acceso-1",
            "hpin": s.huella_pin(LLAVE, DATOS["pin_hash"]),
            "iat": int(AHORA.timestamp()), "exp": int((AHORA + timedelta(minutes=60)).timestamp())}
    return {**base, **cambios}


# --- Emisión y validación normales ---

def test_ida_y_vuelta():
    token, vence = emitir()
    sesion = s.validar(LLAVE, token, ahora=AHORA + timedelta(minutes=1))
    assert (sesion.formulario_id, sesion.acceso_id) == ("form-1", "acceso-1")
    assert vence == AHORA + timedelta(minutes=60) == sesion.vence
    assert s.corresponde_a(LLAVE, sesion, **DATOS)


def test_dura_60_minutos():
    token, _ = emitir()
    s.validar(LLAVE, token, ahora=AHORA + timedelta(minutes=59, seconds=59))
    with pytest.raises(s.SesionInvalida, match="vencida"):
        s.validar(LLAVE, token, ahora=AHORA + timedelta(minutes=60))


def test_nunca_vence_despues_que_el_acceso():
    _, vence = emitir(acceso_vence=AHORA + timedelta(minutes=10))
    assert vence == AHORA + timedelta(minutes=10)


def test_no_emite_si_el_acceso_ya_vencio():
    with pytest.raises(s.SesionInvalida, match="acceso ya venció"):
        emitir(acceso_vence=AHORA)


def test_fechas_sin_zona_se_toman_como_utc():
    _, vence = emitir(acceso_vence=(AHORA + timedelta(minutes=5)).replace(tzinfo=None))
    assert vence == AHORA + timedelta(minutes=5)


def test_cada_llave_es_distinta_aunque_sea_el_mismo_instante():
    assert emitir()[0] != emitir()[0]


# --- Llaves que no son nuestras o fueron alteradas ---

def test_firma_con_otra_llave():
    token = firmar(contenido_valido(), llave=s.derivar_llave("otro-secreto"))
    with pytest.raises(s.SesionInvalida, match="InvalidSignature"):
        s.validar(LLAVE, token, ahora=AHORA)


def test_contenido_alterado_rompe_la_firma():
    token, _ = emitir()
    cabecera, contenido, firma = token.split(".")
    datos = json.loads(base64.urlsafe_b64decode(contenido + "=="))
    datos["sub"] = "form-de-otra-persona"
    alterado = base64.urlsafe_b64encode(json.dumps(datos).encode()).rstrip(b"=").decode()
    with pytest.raises(s.SesionInvalida):
        s.validar(LLAVE, f"{cabecera}.{alterado}.{firma}", ahora=AHORA)


def test_rechaza_algoritmo_none():
    sin_firma = jwt.encode(contenido_valido(), key=None, algorithm="none")
    with pytest.raises(s.SesionInvalida):
        s.validar(LLAVE, sin_firma, ahora=AHORA)


@pytest.mark.filterwarnings("ignore:The HMAC key")  # el atacante usa una llave corta para HS512
def test_rechaza_otro_algoritmo_aunque_la_firma_sea_correcta():
    with pytest.raises(s.SesionInvalida):
        s.validar(LLAVE, firmar(contenido_valido(), algoritmo="HS512"), ahora=AHORA)


@pytest.mark.parametrize("campo,valor", [("aud", "account"), ("iss", "keycloak")])
def test_rechaza_llaves_emitidas_para_otro_uso(campo, valor):
    # Por ejemplo, un token del portal (Keycloak) no abre un formulario.
    with pytest.raises(s.SesionInvalida):
        s.validar(LLAVE, firmar(contenido_valido(**{campo: valor})), ahora=AHORA)


@pytest.mark.parametrize("faltante", ["sub", "acc", "hpin", "exp", "iat", "aud", "iss"])
def test_rechaza_si_falta_un_campo(faltante):
    contenido = contenido_valido()
    del contenido[faltante]
    with pytest.raises(s.SesionInvalida):
        s.validar(LLAVE, firmar(contenido), ahora=AHORA)


@pytest.mark.parametrize("campo", ["sub", "acc", "hpin"])
def test_rechaza_campos_vacios_o_que_no_son_texto(campo):
    for valor in ("", 123):
        with pytest.raises(s.SesionInvalida):
            s.validar(LLAVE, firmar(contenido_valido(**{campo: valor})), ahora=AHORA)


@pytest.mark.parametrize("token", ["", "basura", "a.b.c", None])
def test_rechaza_texto_que_no_es_una_llave(token):
    with pytest.raises(s.SesionInvalida):
        s.validar(LLAVE, token, ahora=AHORA)


def test_rechaza_llave_emitida_en_el_futuro():
    futura = AHORA + timedelta(minutes=5)
    token = firmar(contenido_valido(iat=int(futura.timestamp()), exp=int((futura + timedelta(minutes=30)).timestamp())))
    with pytest.raises(s.SesionInvalida, match="futuro"):
        s.validar(LLAVE, token, ahora=AHORA)


def test_tolera_poca_diferencia_de_reloj_entre_copias():
    casi = AHORA + timedelta(seconds=20)
    token = firmar(contenido_valido(iat=int(casi.timestamp())))
    s.validar(LLAVE, token, ahora=AHORA)


def test_rechaza_llave_con_duracion_mayor_a_la_permitida():
    # Aunque estuviera bien firmada (por ejemplo, con la llave filtrada), no se acepta una de días.
    token = firmar(contenido_valido(exp=int((AHORA + timedelta(days=2)).timestamp())))
    with pytest.raises(s.SesionInvalida, match="duración"):
        s.validar(LLAVE, token, ahora=AHORA + timedelta(minutes=1))


# --- La llave corresponde al formulario, al acceso y al PIN vigentes ---

@pytest.mark.parametrize("cambio", [
    {"formulario_id": "form-2"},
    {"acceso_id": "acceso-2"},
    {"pin_hash": "$argon2id$pin-regenerado"},
])
def test_no_corresponde_a_otro_formulario_acceso_o_pin(cambio):
    token, _ = emitir()
    sesion = s.validar(LLAVE, token, ahora=AHORA)
    assert not s.corresponde_a(LLAVE, sesion, **{**DATOS, **cambio})


def test_la_huella_no_revela_el_hash_del_pin():
    token, _ = emitir()
    assert DATOS["pin_hash"] not in token
    contenido = jwt.decode(token, options={"verify_signature": False})
    assert DATOS["pin_hash"] not in json.dumps(contenido)


# --- La llave de firma ---

def test_llave_derivada_estable_y_distinta_de_otros_secretos_y_usos():
    assert s.derivar_llave("secreto-de-pruebas") == LLAVE
    assert s.derivar_llave("otro") != LLAVE
    assert LLAVE != b"secreto-de-pruebas"


def test_no_deriva_llave_sin_secreto():
    with pytest.raises(ValueError):
        s.derivar_llave("")
