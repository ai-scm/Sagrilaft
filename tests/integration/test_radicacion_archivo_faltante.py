"""
Radicar no debe aceptar documentos registrados cuyo archivo ya no existe.

Pasa en AWS cuando S3 borra tmp/ al vencer el plazo de conservación: antes, el envío
seguía, el archivo se omitía al moverlo y el expediente llegaba al portal incompleto.
"""

import pytest

from domain.formulario.tipos import EstadoFormulario
from infrastructure.persistencia.models import DocumentoAdjunto, Formulario
from soporte.accesos import crear_acceso_manual
from soporte.documentos import TIPO_DOCUMENTO_RUT, subir_documento, subir_documentos_requeridos
from soporte.formularios import formulario_minimo_juridica_para_envio
from soporte.sesion import con_sesion


pytestmark = pytest.mark.integration


def _enviar(cliente_api, acceso):
    respuesta = cliente_api.post(
        f"/api/formularios/{acceso['formulario_id']}/enviar",
        headers=con_sesion(acceso["formulario_id"]),
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def _rut_activo(sesion_bd, formulario_id):
    sesion_bd.expire_all()
    return (
        sesion_bd.query(DocumentoAdjunto)
        .filter_by(formulario_id=formulario_id, tipo_documento=TIPO_DOCUMENTO_RUT, deleted_at=None)
        .one()
    )


def test_no_radica_si_falta_el_archivo_y_radica_al_volver_a_cargarlo(
    cliente_api,
    sesion_bd,
    dependencias_dobles,
):
    storage = dependencias_dobles["storage"]
    acceso = crear_acceso_manual(cliente_api)
    formulario_id = acceso["formulario_id"]
    respuesta = cliente_api.put(
        f"/api/formularios/{formulario_id}", json=formulario_minimo_juridica_para_envio(),
        headers=con_sesion(formulario_id),
    )
    assert respuesta.status_code == 200, respuesta.text
    subir_documentos_requeridos(cliente_api, formulario_id)

    # Simula el borrado de S3: el registro sigue activo, el archivo ya no está.
    storage.eliminar(_rut_activo(sesion_bd, formulario_id).ruta_archivo)

    resultado = _enviar(cliente_api, acceso)

    assert resultado["valido"] is False
    assert [error["campo"] for error in resultado["errores"]] == ["documentos.rut"]
    assert "Vuelva a cargarlo" in resultado["errores"][0]["mensaje"]
    sesion_bd.expire_all()
    formulario = sesion_bd.query(Formulario).filter_by(id=formulario_id).one()
    assert formulario.estado == EstadoFormulario.BORRADOR.value

    subir_documento(cliente_api, formulario_id)
    resultado = _enviar(cliente_api, acceso)

    assert resultado["valido"] is True, resultado["errores"]
    assert storage.existe(_rut_activo(sesion_bd, formulario_id).ruta_archivo)
