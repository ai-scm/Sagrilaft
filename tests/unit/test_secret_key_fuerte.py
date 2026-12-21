"""SECRET_KEY firma las sesiones de las contrapartes: en staging y producción tiene que ser fuerte."""
import logging

import pytest

from infrastructure.config.configuracion import validar_secret_key

FUERTE = "Kq7x2Vb9Lm4Np8Rt1Wz6Yc3Hd5Jf0Gs2Ae9Bu"  # 38 caracteres aleatorios


@pytest.mark.parametrize("entorno", ["staging", "production"])
def test_acepta_una_clave_fuerte(entorno):
    validar_secret_key(FUERTE, entorno)


@pytest.mark.parametrize("entorno", ["staging", "production"])
@pytest.mark.parametrize("clave,motivo", [
    ("corta-123", "menos de 32"),
    ("REPLACE_PROD_SECRET_KEY_______________________", "ejemplo"),
    ("changeme-genera-una-clave-aleatoria-larga", "ejemplo"),
    ("test-secret-key-de-pruebas-larga-1234567890", "ejemplo"),
])
def test_rechaza_claves_debiles_en_staging_y_produccion(entorno, clave, motivo):
    with pytest.raises(RuntimeError, match=motivo):
        validar_secret_key(clave, entorno)


@pytest.mark.parametrize("entorno", ["development", "test", "local"])
def test_en_local_solo_avisa(entorno, caplog):
    with caplog.at_level(logging.WARNING):
        validar_secret_key("changeme", entorno)
    assert "SECRET_KEY" in caplog.text


def test_el_aviso_no_muestra_la_clave(caplog):
    with caplog.at_level(logging.WARNING):
        validar_secret_key("changeme-valor-secreto", "development")
    assert "changeme-valor-secreto" not in caplog.text
