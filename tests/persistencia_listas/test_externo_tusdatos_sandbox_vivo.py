"""Pruebas de punta a punta contra el sandbox público de Tusdatos (red real, sin créditos).

Mismo recorrido que el portal: HTTP con JWT firmado → admisión → trabajador → Tusdatos sandbox →
resultado, historial, evidencias y constancia. A diferencia de `test_externo_tusdatos.py`, aquí no
hay respuestas grabadas: cada llamada va a http://docs.tusdatos.co y a https://static.tusdatos.co.

Solo corren si se pide de forma explícita (`probar_listas_postgres.py --tusdatos-sandbox-vivo`).
Usan las credenciales de prueba que Tusdatos publica en su documentación; nunca el servicio real.
Cada escenario deja en `e2e_sandbox_vivo.jsonl` (directorio de resultados del arnés) lo que se
envió, lo que se esperaba y lo que se obtuvo.
"""
import json
import os
import time
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import select

from infrastructure.listas.tusdatos.cliente import ClienteTusdatos
from infrastructure.listas.tusdatos.configuracion import ConfiguracionTusdatos
from infrastructure.persistencia.modelos_listas import ConsultaLista
from services.listas import modalidades
from services.listas.modalidad_externa import ModalidadExterna
from .test_externo_tusdatos import crear, detalle, error_trabajo, eventos, externo, procesar  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LISTAS_TUSDATOS_SANDBOX_VIVO") != "1",
                                reason="Red real: se pide con probar_listas_postgres.py --tusdatos-sandbox-vivo")


@pytest.fixture
def vivo(externo, monkeypatch):
    sandbox = ConfiguracionTusdatos(url_base="http://docs.tusdatos.co", usuario="pruebas", clave="password")
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", ModalidadExterna(fabrica_cliente=lambda _e: ClienteTusdatos(
        sandbox, dormir=lambda s: time.sleep(min(s, 2)), metricas=lambda *_: None)))
    return externo


def registrar(escenario, entrada, esperado, consulta, extra=None):
    """Deja la evidencia del escenario, pase o no, antes de comprobar nada."""
    directorio = os.getenv("LISTAS_EVIDENCIAS_DIRECTORIO")
    obtenido = {"estado": consulta.get("estado_ejecucion"), "conclusion": consulta.get("conclusion_busqueda"),
                "ambiente": consulta.get("ambiente_proveedor"), "error": (consulta.get("error") or {}).get("codigo"),
                "fuentes_con_registro": sorted(f["codigo"] for f in consulta.get("fuentes") or () if f["estado"] == "CON_REGISTRO"),
                "fuentes_no_consultadas": sorted(f["codigo"] for f in consulta.get("fuentes") or () if f["estado"] == "NO_CONSULTADA"),
                "evidencias": sorted(e["tipo"] + (f":{e['fuente_codigo']}" if e.get("fuente_codigo") else "")
                                     for e in consulta.get("evidencias") or ()),
                "titular": consulta.get("titular_nombre"), **(extra or {})}
    if directorio:
        with (Path(directorio) / "e2e_sandbox_vivo.jsonl").open("a", encoding="utf-8") as archivo:
            archivo.write(json.dumps({"escenario": escenario, "entrada": entrada, "esperado": esperado,
                                      "obtenido": obtenido}, ensure_ascii=False) + "\n")
    return obtenido


def consultar(e, escenario, esperado, **entrada):
    respuesta = crear(e, **entrada)
    assert respuesta.status_code == 202, respuesta.text
    consulta_id = respuesta.json()["consulta_id"]
    procesar(e)
    consulta = detalle(e, consulta_id)
    return consulta_id, consulta, registrar(escenario, entrada, esperado, consulta)


def tipos(consulta):
    return {e["tipo"] for e in consulta["evidencias"]}


def test_e2e_cc_con_registros(vivo):
    _, consulta, obtenido = consultar(vivo, "CC con registros", "COMPLETADA, CON_CANDIDATOS, sandbox, constancia y capturas",
                                      valor="111", fecha_expedicion="2014-12-01")
    assert obtenido["estado"] == "COMPLETADA" and obtenido["conclusion"] == "CON_CANDIDATOS"
    assert obtenido["ambiente"] == "sandbox" and obtenido["fuentes_con_registro"]
    assert {"INFORME_INTERNO", "CAPTURA_PROVEEDOR"} <= tipos(consulta)
    assert "PDF_PROVEEDOR" not in tipos(consulta)  # el sandbox no entrega PDF


def test_e2e_cc_sin_registros(vivo):
    _, _, obtenido = consultar(vivo, "CC sin registros", "COMPLETADA, SIN_CANDIDATOS, sandbox", valor="112")
    assert obtenido["estado"] == "COMPLETADA" and obtenido["conclusion"] == "SIN_CANDIDATOS"
    assert obtenido["ambiente"] == "sandbox"


def test_e2e_cc_con_fuentes_en_error(vivo):
    consulta_id, _, obtenido = consultar(vivo, "CC con fuentes en error", "Cierra NO_CONCLUYENTE con fuentes no consultadas",
                                         valor="113")
    assert obtenido["conclusion"] == "NO_CONCLUYENTE" and obtenido["fuentes_no_consultadas"]
    assert "RECARGA_FUENTES_EXTERNAS" in eventos(vivo, consulta_id) or obtenido["estado"] in {"PARCIAL", "FALLIDA"}


def test_e2e_nit(vivo):
    _, consulta, obtenido = consultar(vivo, "NIT de empresa", "COMPLETADA, sin PDF (el sandbox no lo entrega)",
                                      tipo="NIT", valor="900.000.152-1", tipo_sujeto="ENTIDAD")
    assert obtenido["estado"] == "COMPLETADA" and obtenido["ambiente"] == "sandbox"
    assert "PDF_PROVEEDOR" not in tipos(consulta)


@pytest.mark.parametrize("entrada", [dict(tipo="CE", valor="960696", fecha_expedicion="2001-11-01"),
                                     dict(tipo="PAS", valor="381310014", nombre="JUAN PEREZ PEREZ")])
def test_e2e_ce_y_pasaporte_sin_reporte(vivo, entrada):
    _, consulta, obtenido = consultar(vivo, f"{entrada['tipo']} sin reporte en el sandbox",
                                      "INDETERMINADA, REPORTE_NO_ENTREGADO, sin fuentes", **entrada)
    assert obtenido["estado"] == "INDETERMINADA" and obtenido["error"] == "REPORTE_NO_ENTREGADO"
    assert consulta["fuentes"] == []


def test_e2e_titular_no_autoriza(vivo):
    _, _, obtenido = consultar(vivo, "Titular que no autoriza", "FALLIDA, TITULAR_NO_AUTORIZA", valor="128")
    assert obtenido["estado"] == "FALLIDA" and obtenido["error"] == "TITULAR_NO_AUTORIZA"


def test_e2e_cc_en_cache_sin_historial(vivo):
    _, _, obtenido = consultar(vivo, "CC en caché de Tusdatos", "FALLIDA, RESULTADO_EN_CACHE_SIN_REFERENCIA (el sandbox no tiene historial)",
                               valor="126")
    assert obtenido["estado"] == "FALLIDA" and obtenido["error"] == "RESULTADO_EN_CACHE_SIN_REFERENCIA"


def test_e2e_documento_real_no_existe_en_el_sandbox(vivo):
    consulta_id, _, obtenido = consultar(vivo, "Documento fuera de los de prueba",
                                         "El sandbox no tiene datos reales: no debe concluir SIN_CANDIDATOS", valor="79123456")
    registrar("Documento fuera de los de prueba (eventos)", {"valor": "79123456"}, "-", {}, {"eventos": eventos(vivo, consulta_id),
              "error_trabajo": error_trabajo(vivo, consulta_id)})
    assert obtenido["conclusion"] != "SIN_CANDIDATOS"


def test_e2e_misma_cedula_se_reutiliza_sin_lanzar_otra(vivo):
    primera = crear(vivo, valor="112").json()
    procesar(vivo)
    segunda = crear(vivo, valor="112").json()
    registrar("Reutilización 6 h", {"valor": "112", "veces": 2}, "La segunda devuelve la misma consulta, reutilizada=True",
              detalle(vivo, primera["consulta_id"]), {"segunda": segunda})
    assert segunda == {**primera, "reutilizada": True}
    with vivo.sesiones() as sesion:
        assert sesion.scalar(select(ConsultaLista.id).where(ConsultaLista.id != UUID(primera["consulta_id"]))) is None


def test_e2e_grupo_contraparte_y_representante(vivo):
    respuesta = vivo.cliente.post(f"/api/expedientes/{vivo.expediente}/consultas-listas/grupos",
                                  headers={"Idempotency-Key": "grupo-vivo"})
    assert respuesta.status_code == 202, respuesta.text
    procesar(vivo)
    por_rol = {c["sujeto_rol"]: detalle(vivo, c["consulta_id"]) for c in respuesta.json()["consultas"]}
    for rol, consulta in por_rol.items():
        registrar(f"Grupo: {rol}", {"expediente": "NIT 900000152 + representante CC 111"}, "Ambas completan en sandbox", consulta)
    assert set(por_rol) == {"CONTRAPARTE", "REPRESENTANTE"}
    assert all(c["estado_ejecucion"] == "COMPLETADA" and c["ambiente_proveedor"] == "sandbox" for c in por_rol.values())


def test_e2e_constancia_marca_la_consulta_de_prueba(vivo):
    import io
    from pypdf import PdfReader
    consulta_id, consulta, _ = consultar(vivo, "Constancia de una consulta sandbox", "PDF con «CONSULTA DE PRUEBA»", valor="112")
    constancia = next(e for e in consulta["evidencias"] if e["tipo"] == "INFORME_INTERNO")
    contenido = vivo.cliente.get(f"/api/consultas-listas/{consulta_id}/evidencias/{constancia['id']}").content
    texto = " ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(contenido)).pages)
    registrar("Constancia (texto)", {"consulta": consulta_id}, "Aviso de prueba y ambiente", consulta,
              {"generador": constancia["generador_version"], "aviso_prueba": "CONSULTA DE PRUEBA" in texto})
    assert constancia["generador_version"] == "constancia-tusdatos-v3" and "CONSULTA DE PRUEBA" in texto
