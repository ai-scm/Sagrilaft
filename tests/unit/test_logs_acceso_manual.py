"""Registros de creación y reenvío de accesos: ids para rastrear, correo enmascarado y nada secreto.

SQLite en memoria con el repositorio real; sin Alembic, sin AWS y sin correo (sin notificador).
"""
import logging
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from domain.contratos import SolicitudCreacionAcceso
from domain.formulario.tipos import AreaResponsable
from infrastructure.persistencia.models import Base
from infrastructure.persistencia.repositorios.acceso_manual import RepositorioAccesoManualSQLAlchemy
from services.acceso_manual.acceso_manual_service import AccesoManualService, _enmascarar_correo

CORREO = "bryan.pruebas@empresa-ejemplo.com"
REGISTRO = "services.acceso_manual.acceso_manual_service"


@pytest.fixture()
def servicio():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as sesion:
        yield AccesoManualService(RepositorioAccesoManualSQLAlchemy(sesion), url_base="https://formulario.ejemplo")
    engine.dispose()


def _solicitud():
    return SolicitudCreacionAcceso(tipo_contraparte="proveedor", razon_social="Empresa Prueba",
        area_responsable=next(iter(AreaResponsable)).value, correo_destinatario=CORREO)


def _mensajes(caplog):
    return [r.getMessage() for r in caplog.records if r.name == REGISTRO]


def _sin_secretos(texto, acceso):
    assert CORREO not in texto
    assert acceso["pin"] not in texto
    assert acceso["token_diligenciamiento"] not in texto
    assert acceso["enlace_diligenciamiento"] not in texto


@pytest.mark.parametrize("correo, esperado", [
    ("bryan@empresa.com", "b***@empresa.com"),
    ("a@b.co", "a***@b.co"),
    ("", "***"),
    ("sin-arroba", "***"),
    ("@empresa.com", "***"),
])
def test_enmascarar_correo(correo, esperado):
    assert _enmascarar_correo(correo) == esperado


def test_crear_registra_formulario_id_y_correo_enmascarado(servicio, caplog):
    with caplog.at_level(logging.INFO, logger=REGISTRO):
        acceso = servicio.crear_acceso(_solicitud())
    creado = [m for m in _mensajes(caplog) if m.startswith("Acceso manual creado")]
    assert len(creado) == 1
    assert f"formulario_id: {acceso['formulario_id']}" in creado[0]
    assert "destinatario: b***@empresa-ejemplo.com" in creado[0]
    assert f"código: {acceso['codigo_peticion']}" in creado[0]
    _sin_secretos(caplog.text, acceso)


def test_reenviar_registra_acceso_id_formulario_id_y_correo_enmascarado(servicio, caplog):
    creado = servicio.crear_acceso(_solicitud())
    acceso_id = next(a.id for a in servicio._repo.listar_accesos() if a.formulario_id == creado["formulario_id"])
    # Sin esperar los 2 minutos entre reenvíos: el último envío queda en el pasado.
    with caplog.at_level(logging.INFO, logger=REGISTRO):
        with patch("services.acceso_manual.acceso_manual_service._verificar_cooldown_reenvio"):
            reenviado = servicio.reenviar_acceso(acceso_id)
    mensajes = [m for m in _mensajes(caplog) if m.startswith("Acceso manual reenviado")]
    assert len(mensajes) == 1
    assert f"acceso_id: {acceso_id}" in mensajes[0]
    assert f"formulario_id: {creado['formulario_id']}" in mensajes[0]
    assert "destinatario: b***@empresa-ejemplo.com" in mensajes[0]
    _sin_secretos(caplog.text, reenviado)
