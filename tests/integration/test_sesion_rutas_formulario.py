"""Las rutas del formulario exigen la llave de sesión de ESE formulario.

Para cada ruta: sin llave, con una llave falsa, con la llave de otro formulario o con una
llave de un PIN ya regenerado, responde 401 con el mismo mensaje. Con su llave funciona.
Además: crear formularios y leerlos por código ya no existen, y el flujo completo
(guardar, subir con IA, enviar, descargar el PDF) funciona con la misma llave.
"""
import pytest

from domain.contratos.documentos import ResultadoExtraccion
from domain.puertos.almacenamiento import InfoDescarga
from infrastructure.persistencia.models import AccesoManual, Formulario
from soporte.accesos import crear_acceso_manual
from soporte.documentos import subir_documento, subir_documentos_requeridos
from soporte.formularios import formulario_minimo_juridica_para_envio
from soporte.sesion import con_sesion

pytestmark = pytest.mark.integration

MENSAJE_401 = "La sesión no es válida o venció. Vuelva a ingresar con su código y PIN."


def _peticiones(formulario_id: str, documento_id: int):
    """Una petición por cada ruta del formulario, lista para mandar con cualquier cabecera."""
    base = f"/api/formularios/{formulario_id}"
    return {
        "guardar": ("put", base, {"json": {"razon_social": "Cambio"}}),
        "listar documentos": ("get", f"{base}/documentos", {}),
        "subir documento": ("post", f"{base}/documentos",
                            {"data": {"tipo_documento": "rut"},
                             "files": {"archivo": ("rut.pdf", b"%PDF-1.4\nx\n", "application/pdf")}}),
        "borrar documento": ("delete", f"{base}/documentos/{documento_id}", {}),
        "enviar": ("post", f"{base}/enviar", {}),
        "descargar PDF": ("get", f"{base}/pdf", {}),
    }


def _mandar(cliente_api, peticion, cabeceras):
    metodo, ruta, extras = peticion
    return getattr(cliente_api, metodo)(ruta, headers=cabeceras, **extras)


@pytest.fixture
def dos_formularios(cliente_api):
    """El formulario de Ana (con un documento) y el de otra contraparte."""
    ana = crear_acceso_manual(cliente_api)
    documento = subir_documento(cliente_api, ana["formulario_id"])
    otra = crear_acceso_manual(cliente_api, correo_destinatario="otra@contraparte.com", razon_social="Otra SAS")
    return ana, documento, otra


CASOS_SIN_PERMISO = ["sin llave", "llave falsa", "llave de otro formulario"]


@pytest.mark.parametrize("caso", CASOS_SIN_PERMISO)
@pytest.mark.parametrize("ruta", list(_peticiones("x", 0)))
def test_cada_ruta_rechaza_sin_su_llave(cliente_api, dos_formularios, caso, ruta):
    ana, documento, otra = dos_formularios
    cabeceras = {
        "sin llave": {},
        "llave falsa": {"Authorization": "Bearer llave-falsa"},
        "llave de otro formulario": con_sesion(otra["formulario_id"]),
    }[caso]

    respuesta = _mandar(cliente_api, _peticiones(ana["formulario_id"], documento["id"])[ruta], cabeceras)

    assert respuesta.status_code == 401, f"{ruta} / {caso}: {respuesta.status_code} {respuesta.text}"
    assert respuesta.json()["detail"] == MENSAJE_401  # mismo mensaje: no revela si el formulario existe


@pytest.mark.parametrize("ruta", ["guardar", "listar documentos", "subir documento", "borrar documento"])
def test_cada_ruta_funciona_con_su_llave(cliente_api, dos_formularios, ruta):
    ana, documento, _ = dos_formularios
    respuesta = _mandar(cliente_api, _peticiones(ana["formulario_id"], documento["id"])[ruta],
                        con_sesion(ana["formulario_id"]))
    assert respuesta.status_code in (200, 204), f"{ruta}: {respuesta.status_code} {respuesta.text}"


def test_si_se_regenera_el_pin_la_llave_anterior_deja_de_servir(cliente_api, sesion_bd, dos_formularios):
    ana, _, _ = dos_formularios
    acceso = sesion_bd.query(AccesoManual).filter_by(formulario_id=ana["formulario_id"]).one()
    acceso.pin_hash = acceso.pin_hash + "-regenerado"
    sesion_bd.commit()

    respuesta = cliente_api.put(f"/api/formularios/{ana['formulario_id']}", json={"razon_social": "X"},
                                headers=con_sesion(ana["formulario_id"]))
    assert respuesta.status_code == 401


def test_crear_formulario_y_leer_por_codigo_ya_no_existen(cliente_api, sesion_bd):
    ana = crear_acceso_manual(cliente_api)
    formularios_antes = sesion_bd.query(Formulario).count()

    assert cliente_api.post("/api/formularios/", json={}).status_code in (404, 405)
    assert cliente_api.get(f"/api/formularios/{ana['codigo_peticion']}").status_code in (404, 405)
    assert cliente_api.get(f"/api/formularios/{ana['formulario_id']}",
                           headers=con_sesion(ana["formulario_id"])).status_code in (404, 405)
    assert sesion_bd.query(Formulario).count() == formularios_antes  # no se creó nada


def test_flujo_completo_con_la_misma_llave(cliente_api, dependencias_dobles):
    dependencias_dobles["extractor_ia"].resultado = ResultadoExtraccion(
        extraido=True, datos={"razon_social": "PROVEEDOR INTEGRACION SAS", "nit": "900123456"},
        mensaje="ok", confianza=0.95)
    ana = crear_acceso_manual(cliente_api)  # el equipo crea el acceso y Ana ingresa con código + PIN
    fid = ana["formulario_id"]
    llave = con_sesion(fid)

    guardado = cliente_api.put(f"/api/formularios/{fid}", json=formulario_minimo_juridica_para_envio(), headers=llave)
    assert guardado.status_code == 200, guardado.text

    # Subir un documento: la IA lo lee y sugiere campos (el flujo principal sigue igual).
    rut = subir_documento(cliente_api, fid)
    assert rut["extraccion_exitosa"] is True
    assert rut["campos_sugeridos"]["razon_social"] == "PROVEEDOR INTEGRACION SAS"
    subir_documentos_requeridos(cliente_api, fid)

    envio = cliente_api.post(f"/api/formularios/{fid}/enviar", headers=llave)
    assert envio.status_code == 200, envio.text
    assert envio.json() == {"valido": True, "errores": []}

    # Después de enviar: ya no se puede modificar (lo decide el servicio)...
    assert cliente_api.put(f"/api/formularios/{fid}", json={"razon_social": "X"}, headers=llave).status_code in (400, 409)
    # ...pero la llave sigue sirviendo para descargar el PDF.
    pdf = cliente_api.get(f"/api/formularios/{fid}/pdf", headers=llave)
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"] == "application/pdf"


def test_el_pdf_no_se_descarga_con_el_codigo_en_la_url(cliente_api):
    ana = crear_acceso_manual(cliente_api)
    respuesta = cliente_api.get(f"/api/formularios/{ana['codigo_peticion']}/pdf", headers=con_sesion(ana["formulario_id"]))
    # La llave es del formulario (su id), no del código: con el código en la URL se rechaza.
    assert respuesta.status_code == 401


def _radicar(cliente_api) -> tuple[str, dict]:
    ana = crear_acceso_manual(cliente_api)
    fid = ana["formulario_id"]
    cliente_api.put(f"/api/formularios/{fid}", json=formulario_minimo_juridica_para_envio(), headers=con_sesion(fid))
    subir_documentos_requeridos(cliente_api, fid)
    assert cliente_api.post(f"/api/formularios/{fid}/enviar", headers=con_sesion(fid)).json()["valido"] is True
    return fid, con_sesion(fid)


def test_pdf_con_s3_responde_un_enlace_temporal_en_json_sin_la_llave(cliente_api, dependencias_dobles, monkeypatch):
    fid, llave = _radicar(cliente_api)
    enlace_s3 = "https://bucket.s3.amazonaws.com/formulario.pdf?X-Amz-Expires=300&X-Amz-Signature=firma-de-s3"
    monkeypatch.setattr(
        dependencias_dobles["storage"], "info_descarga",
        lambda key, nombre, tipo: InfoDescarga(es_url=True, valor=enlace_s3, nombre_archivo=nombre, content_type=tipo),
    )

    respuesta = cliente_api.get(f"/api/formularios/{fid}/pdf", headers=llave, follow_redirects=False)

    assert respuesta.status_code == 200  # JSON, no una redirección
    assert respuesta.headers["cache-control"] == "no-store"
    cuerpo = respuesta.json()
    assert cuerpo["url"] == enlace_s3
    assert cuerpo["nombre_archivo"].endswith(".pdf")
    llave_texto = llave["Authorization"].split(" ", 1)[1]
    assert llave_texto not in cuerpo["url"]  # el enlace de S3 no lleva la llave de sesión


def test_pdf_sin_enviar_responde_que_no_existe(cliente_api):
    ana = crear_acceso_manual(cliente_api)
    respuesta = cliente_api.get(f"/api/formularios/{ana['formulario_id']}/pdf", headers=con_sesion(ana["formulario_id"]))
    assert respuesta.status_code == 404
