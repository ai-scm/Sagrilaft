"""Rutas de IA bajo demanda: apagadas por defecto, sin afectar la lectura al subir.

Ninguna pantalla usa prellenar un documento, prellenar todos ni validar el formulario
contra sus documentos (revisado el 2026-12-20 en el formulario, el portal, los scripts y el
historial). Quedan apagadas con IA_RUTAS_BAJO_DEMANDA=false para no dejar llamadas a
Bedrock abiertas sin uso. La lectura con IA que sí usa el formulario ocurre al subir cada
documento y debe seguir funcionando igual.
"""
import pytest

from api.dependencies import ia_bajo_demanda_habilitada, obtener_servicio_validacion
from domain.contratos.documentos import ResultadoExtraccion
from main import app as aplicacion_sagrilaft
from soporte.accesos import crear_acceso_manual
from soporte.documentos import TIPO_DOCUMENTO_RUT, subir_documento
from soporte.sesion import con_sesion

pytestmark = pytest.mark.integration


def _rutas(formulario_id: str, documento_id: int) -> dict[str, str]:
    return {
        "prellenar un documento": f"/api/formularios/{formulario_id}/documentos/{documento_id}/prefill",
        "prellenar todos": f"/api/formularios/{formulario_id}/prefill-all",
        "validar": f"/api/validar/{formulario_id}",
    }


def _rut_leido_por_ia(dependencias_dobles) -> None:
    dependencias_dobles["extractor_ia"].resultado = ResultadoExtraccion(
        extraido=True,
        datos={"razon_social": "COMERCIAL ANDINA SAS", "nit": "900123456"},
        mensaje="ok",
        confianza=0.95,
    )


def test_subir_un_documento_sigue_leyendolo_con_ia_y_sugiere_campos(cliente_api, dependencias_dobles):
    _rut_leido_por_ia(dependencias_dobles)
    acceso = crear_acceso_manual(cliente_api)

    documento = subir_documento(cliente_api, acceso["formulario_id"])

    assert documento["tipo_documento"] == TIPO_DOCUMENTO_RUT
    assert documento["extraccion_exitosa"] is True
    assert documento["campos_sugeridos"]["razon_social"] == "COMERCIAL ANDINA SAS"
    assert len(dependencias_dobles["extractor_ia"].solicitudes) == 1


def test_rutas_bajo_demanda_apagadas_responden_404_sin_llamar_a_la_ia(cliente_api, dependencias_dobles):
    acceso = crear_acceso_manual(cliente_api)
    documento = subir_documento(cliente_api, acceso["formulario_id"])
    extractor = dependencias_dobles["extractor_ia"]
    llamadas_tras_subir = len(extractor.solicitudes)

    for nombre, ruta in _rutas(acceso["formulario_id"], documento["id"]).items():
        respuesta = cliente_api.post(ruta)
        assert respuesta.status_code == 404, f"{nombre}: {respuesta.text}"

    assert len(extractor.solicitudes) == llamadas_tras_subir


def test_al_reactivarlas_vuelven_a_funcionar(cliente_api, dependencias_dobles):
    _rut_leido_por_ia(dependencias_dobles)
    acceso = crear_acceso_manual(cliente_api)
    documento = subir_documento(cliente_api, acceso["formulario_id"])
    extractor = dependencias_dobles["extractor_ia"]
    llamadas_tras_subir = len(extractor.solicitudes)

    # El harness no simula el orquestador de validación cruzada: se reemplaza el servicio
    # para comprobar que la ruta llega a él y responde bien.
    validaciones_pedidas: list[str] = []

    class ValidacionEnMemoria:
        async def ejecutar_validacion_completa(self, formulario_id: str) -> list:
            validaciones_pedidas.append(formulario_id)
            return []

    aplicacion_sagrilaft.dependency_overrides[ia_bajo_demanda_habilitada] = lambda: True
    aplicacion_sagrilaft.dependency_overrides[obtener_servicio_validacion] = ValidacionEnMemoria
    try:
        rutas = _rutas(acceso["formulario_id"], documento["id"])
        for nombre in ("prellenar un documento", "prellenar todos", "validar"):
            respuesta = cliente_api.post(rutas[nombre], headers=con_sesion(acceso["formulario_id"]))
            assert respuesta.status_code == 200, f"{nombre}: {respuesta.status_code} {respuesta.text}"
    finally:
        aplicacion_sagrilaft.dependency_overrides.pop(ia_bajo_demanda_habilitada, None)
        aplicacion_sagrilaft.dependency_overrides.pop(obtener_servicio_validacion, None)

    # Prellenar uno y prellenar todos vuelven a leer el documento con IA; validar llegó a su servicio.
    assert len(extractor.solicitudes) == llamadas_tras_subir + 2
    assert validaciones_pedidas == [acceso["formulario_id"]]
