"""Fase 4: modalidad externa (Tusdatos) de punta a punta sobre PostgreSQL.

HTTP con JWT firmado, admisión, trabajador por etapas con reloj controlado, custodia local
y Tusdatos simulado con las respuestas grabadas del sandbox. Sin red.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from api import dependencias_listas
from api.middleware import autenticacion
from api.routers import consultas_listas
from infrastructure.config.configuracion import KeycloakConfig, SagrilaftListasConfig
from infrastructure.listas.custodia import CustodiaLocalListas
from infrastructure.listas.tusdatos.cliente import ClienteTusdatos
from infrastructure.listas.tusdatos.configuracion import ConfiguracionTusdatos
from infrastructure.persistencia.models import Formulario
from infrastructure.persistencia.modelos_listas import (
    CoincidenciaLista, ConsultaLista, EventoConsulta, EvidenciaConsulta, ProgresoConsultaExterna, TrabajoConsulta,
)
from services.listas import modalidades
from services.listas.modalidad_externa import ModalidadExterna
from services.listas.politica_v2 import PoliticaListasV2
from services.listas.trabajador import TrabajadorListas

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "contracts"))
from soporte_tusdatos import PDF_MINIMO, SimuladorTusdatos  # noqa: E402

JOB_CON_ERROR = "485e9823-df75-4b1e-9f64-58916a82dfd7"
JOB_CON_HALLAZGO = "6460fc34-4154-43db-9438-8c5a059304c0"
REPORTE_CC = "651c2ede72476080772781f5"
REPORTE_CON_ERROR = "d9530d51473cf57e73945088"


@pytest.fixture
def externo(sesiones, tmp_path, monkeypatch):
    configuracion = SagrilaftListasConfig(proveedor=None, implementacion="externo")
    keycloak = KeycloakConfig(url="http://identidad.local", realm="pruebas", client_id="portal")
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(clave.public_key()))
    jwk.update(kid="clave-local", use="sig", alg="RS256")

    async def claves_locales(_):
        return {"keys": [jwk]}
    monkeypatch.setattr(autenticacion, "_obtener_jwks", claves_locales)
    monkeypatch.setattr(autenticacion, "_AUTH_DESHABILITADA", False)
    simulador = SimuladorTusdatos()
    sandbox = ConfiguracionTusdatos(url_base="http://docs.tusdatos.co", usuario="pruebas", clave="password")
    modalidad = ModalidadExterna(fabrica_cliente=lambda _entorno: ClienteTusdatos(
        sandbox, transporte=simulador.transporte, dormir=lambda _s: None, metricas=lambda *_: None))
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", modalidad)
    aplicacion = FastAPI()
    aplicacion.state.config = SimpleNamespace(keycloak=keycloak, listas_cautela=configuracion, entorno="development")
    aplicacion.include_router(consultas_listas.enrutador)
    custodia = CustodiaLocalListas(tmp_path / "custodia")
    aplicacion.dependency_overrides[dependencias_listas.sesiones_listas] = lambda: sesiones
    aplicacion.dependency_overrides[dependencias_listas.custodia_listas] = lambda: custodia
    expediente_id, otro_id = str(uuid4()), str(uuid4())
    with sesiones.begin() as sesion:
        for identificador in (expediente_id, otro_id):
            sesion.add(Formulario(id=identificador, tipo_contraparte="cliente", estado="enviado", tipo_persona="juridica",
                razon_social="EMPRESA DE PRUEBAS S A S", numero_identificacion="900000152", tipo_identificacion="NIT",
                nombre_representante="MIGUEL FERNANDO PEREZ GOMEZ", numero_doc_representante="111", tipo_doc_representante="CC"))

    def token(*roles, acceso=("acceso_clientes",)):
        return jwt.encode({"sub": "persona-local", "iss": keycloak.issuer, "aud": "portal", "azp": "portal",
                           "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
                           "realm_access": {"roles": [*acceso, *(roles or ("listas_revisor",))]}},
                          clave, algorithm="RS256", headers={"kid": "clave-local"})
    cliente = TestClient(aplicacion)
    cliente.headers["Authorization"] = f"Bearer {token()}"
    reloj = [datetime.now(timezone.utc)]
    trabajador = TrabajadorListas(sesiones, PoliticaListasV2(configuracion, "development"), custodia, reloj=lambda: reloj[0])
    yield SimpleNamespace(cliente=cliente, sesiones=sesiones, custodia=custodia, simulador=simulador,
                          expediente=expediente_id, otro=otro_id, trabajador=trabajador, reloj=reloj, token=token)
    cliente.close()


def crear(e, tipo="CC", valor="112", clave=None, expediente=None, forzar=False, roles=None, **criterio):
    cuerpo = {"criterio": {"tipo_sujeto": "PERSONA", "identificadores": [{"tipo": tipo, "valor": valor}], **criterio},
              **({"forzar_actualizacion": True} if forzar else {})}
    encabezados = {"Idempotency-Key": clave or str(uuid4())}
    if roles:
        encabezados["Authorization"] = f"Bearer {e.token(*roles)}"
    respuesta = e.cliente.post(f"/api/expedientes/{expediente or e.expediente}/consultas-listas", json=cuerpo,
                               headers=encabezados)
    alinear_reloj(e)
    return respuesta


def alinear_reloj(e):
    # La admisión usa la hora real; el reloj del trabajador nunca debe quedar por detrás.
    e.reloj[0] = max(e.reloj[0], datetime.now(timezone.utc))


def detalle(e, consulta_id):
    respuesta = e.cliente.get(f"/api/consultas-listas/{consulta_id}")
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["consulta"]


def lanzamientos(e):
    return [p for p in e.simulador.peticiones if p.method == "POST" and p.url.path == "/api/launch"]


def procesar(e, paso=20, maximo=100):
    """Ejecuta el trabajador avanzando el reloj, como lo harían las pasadas reales."""
    for _ in range(maximo):
        if not e.trabajador.ejecutar_uno():
            with e.sesiones() as sesion:
                pendientes = sesion.scalar(select(TrabajoConsulta.id).where(TrabajoConsulta.fase != "FINALIZADA").limit(1))
            if pendientes is None:
                return
            e.reloj[0] += timedelta(seconds=paso)
    pytest.fail("El trabajador no terminó")


def progreso(e, consulta_id):
    with e.sesiones() as sesion:
        return sesion.scalar(select(ProgresoConsultaExterna).where(ProgresoConsultaExterna.consulta_id == UUID(consulta_id)))


def eventos(e, consulta_id):
    with e.sesiones() as sesion:
        return [ev.tipo for ev in sesion.scalars(select(EventoConsulta).where(EventoConsulta.consulta_id == UUID(consulta_id))
                                                  .order_by(EventoConsulta.creado_en))]


def error_trabajo(e, consulta_id):
    with e.sesiones() as sesion:
        return sesion.scalar(select(TrabajoConsulta.error).where(TrabajoConsulta.consulta_id == UUID(consulta_id)))


# ── Flujo normal ─────────────────────────────────────────────────────────────

def test_disponibilidad_anuncia_externo_con_contrato_20(externo):
    datos = externo.cliente.get("/api/listas/disponibilidad").json()
    assert datos["consultar"] and datos["implementacion"] == "externo" and datos["version_contrato"] == "2.0"


def test_cc_con_hallazgos_completa_y_solo_guarda_lo_aprobado(externo):
    respuesta = crear(externo, valor="111", fecha_expedicion="2014-12-01")
    assert respuesta.status_code == 202, respuesta.text
    consulta_id = respuesta.json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "COMPLETADA" and consulta["conclusion_busqueda"] == "CON_CANDIDATOS"
    assert consulta["proveedor"] == "tusdatos" and consulta["version_contrato"] == "tusdatos-1"
    assert len(consulta["fuentes"]) == 12  # 12 fuentes para cédula (con CIDOB desde el 2026-12-01)
    assert {f["codigo"] for f in consulta["fuentes"] if f["estado"] == "CON_REGISTRO"} >= {
        "ofac", "peps", "procuraduria", "peps_funcion_publica", "lista_onu", "policia"}
    with externo.sesiones() as sesion:  # cada registro es una coincidencia revisable, también ONU y Policía
        registros = sum(len(f["registros"]) for f in consulta["fuentes"])
        assert sesion.scalar(select(func.count()).select_from(CoincidenciaLista)
                             .where(CoincidenciaLista.consulta_id == UUID(consulta_id))) == registros
    assert [e["tipo"] for e in consulta["evidencias"]] == ["INFORME_INTERNO"]
    # Un solo lanzamiento, con el documento limpio y la fecha de expedición (opcional en CC).
    assert len(lanzamientos(externo)) == 1
    assert json.loads(lanzamientos(externo)[0].content) == {"doc": "111", "typedoc": "CC", "force": False,
                                                            "fechaE": "01/12/2014", "webhook_reference": consulta_id}
    guardado = progreso(externo, consulta_id)
    assert guardado.etapa == "TERMINADA" and guardado.reporte_id == REPORTE_CC and len(guardado.huella_respuesta) == 64
    texto = json.dumps(guardado.respuesta_filtrada).casefold()
    assert all(f'"{c}"' not in texto for c in ("sisben", "ruaf", "fosyga", "delitos_sexuales", "simit"))
    # El sandbox no entrega PDF reales: se cierra igual y queda constancia.
    assert "PDF_PROVEEDOR_NO_DISPONIBLE" in eventos(externo, consulta_id)


def test_pdf_del_proveedor_se_custodia_como_evidencia(externo):
    externo.simulador.extras[("GET", f"/api/v2/report_pdf/{REPORTE_CC}")] = [
        httpx.Response(202, json={"status": "processing"}, headers={"Retry-After": "10"}),
        httpx.Response(200, content=PDF_MINIMO, headers={"content-type": "application/pdf"})]
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    evidencias = {e["tipo"]: e for e in detalle(externo, consulta_id)["evidencias"]}
    assert set(evidencias) == {"INFORME_INTERNO", "PDF_PROVEEDOR"}
    with externo.sesiones() as sesion:
        pdf = sesion.scalar(select(EvidenciaConsulta).where(EvidenciaConsulta.tipo == "PDF_PROVEEDOR"))
    assert externo.custodia.leer(pdf.clave, pdf.huella, pdf.tamano_bytes) == PDF_MINIMO
    assert "PDF_PROVEEDOR_CUSTODIADO" in eventos(externo, consulta_id)


def test_cc_sin_hallazgos_concluye_sin_candidatos(externo):
    consulta_id = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "COMPLETADA" and consulta["conclusion_busqueda"] == "SIN_CANDIDATOS"


def test_grupo_empresa_y_representante_respeta_turno_de_5_segundos(externo):
    respuesta = externo.cliente.post(f"/api/expedientes/{externo.expediente}/consultas-listas/grupos",
                                     headers={"Idempotency-Key": "grupo-1"})
    assert respuesta.status_code == 202, respuesta.text
    alinear_reloj(externo)
    consultas = {c["sujeto_rol"]: c["consulta_id"] for c in respuesta.json()["consultas"]}
    assert set(consultas) == {"CONTRAPARTE", "REPRESENTANTE"}
    assert externo.trabajador.ejecutar_uno() and externo.trabajador.ejecutar_uno()
    assert len(lanzamientos(externo)) == 1  # el segundo esperó su turno
    externo.reloj[0] += timedelta(seconds=6)
    procesar(externo)
    assert len(lanzamientos(externo)) == 2
    empresa, persona = detalle(externo, consultas["CONTRAPARTE"]), detalle(externo, consultas["REPRESENTANTE"])
    assert empresa["estado_ejecucion"] == "COMPLETADA" and len(empresa["fuentes"]) == 6
    assert persona["conclusion_busqueda"] == "CON_CANDIDATOS"


def test_las_fuentes_con_error_no_se_recargan_durante_la_consulta(externo):
    """Desde el 2026-12-01 no hay recarga inmediata: Tusdatos recarga sola los primeros 3 días y la
    consulta cierra con esas fuentes pendientes, anunciando el seguimiento."""
    externo.simulador.extras[("POST", "/api/launch")] = httpx.Response(200, json={"jobid": JOB_CON_ERROR, "validado": True})
    externo.simulador.extras[("GET", f"/api/retry/{REPORTE_CON_ERROR}")] = httpx.Response(200, json={"jobid": JOB_CON_HALLAZGO})
    consulta_id = crear(externo, valor="113").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "FALLIDA" and consulta["error"]["codigo"] == "FUENTES_NO_CONSULTADAS"
    assert recargas_pedidas(externo) == [] and progreso(externo, consulta_id).recargas == 0
    assert "RECARGA_FUENTES_EXTERNAS" not in eventos(externo, consulta_id) and len(lanzamientos(externo)) == 1
    aviso = next(a["descripcion"] for a in consulta["avisos"] if a["codigo"] == "FUENTES_PENDIENTES_RECARGA")
    assert "Tusdatos las reintenta sola, cada 15 minutos y sin costo, durante las primeras 72 horas" in aviso
    assert "Desde la hora 72 puede pedir una recarga" in aviso and "una cada 30 minutos por persona consultada" in aviso


def test_cada_registro_de_tusdatos_se_revisa_por_separado(externo):
    """ONU y Policía antes quedaban como «hallazgo sin estructura» y no admitían revisión individual."""
    consulta_id = crear(externo, valor="111", fecha_expedicion="2014-12-01").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    onu = next(f for f in consulta["fuentes"] if f["codigo"] == "lista_onu")["registros"][0]
    assert onu["sin_detalle"] is True
    respuesta = externo.cliente.post(f"/api/consultas-listas/{consulta_id}/revisiones", json={
        "resultado": "DESCARTADA", "justificacion": "Homónimo: otra fecha de nacimiento", "coincidencia_id": onu["id"]},
        headers={"Authorization": f"Bearer {externo.token('listas_revisor')}"})
    assert respuesta.status_code == 201, respuesta.text
    revisiones = externo.cliente.get(f"/api/consultas-listas/{consulta_id}").json()["revisiones"]
    assert [r["coincidencia_id"] for r in revisiones] == [onu["id"]]


def test_consulta_pendiente_del_adaptador_anterior_se_cierra_sin_lanzar(externo, monkeypatch):
    from infrastructure.listas.tusdatos import adaptador
    from services.listas import admision_externa
    with monkeypatch.context() as cambio:  # admitida antes del cambio de contrato (la base no deja alterarla después)
        cambio.setattr(adaptador, "ADAPTADOR_VERSION", "tusdatos-v1")
        cambio.setattr(admision_externa, "VERSION_CONTRATO_TUSDATOS", "2.0")
        consulta_id = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    assert lanzamientos(externo) == []
    with externo.sesiones() as sesion:
        trabajo = sesion.scalar(select(TrabajoConsulta).where(TrabajoConsulta.consulta_id == UUID(consulta_id)))
        assert trabajo.error == "ADAPTADOR_RETIRADO"


def test_historial_muestra_el_documento_consultado(externo):
    crear(externo, valor="111", fecha_expedicion="2014-12-01")
    crear(externo, tipo="NIT", valor="900000152")
    historial = externo.cliente.get(f"/api/expedientes/{externo.expediente}/consultas-listas").json()["consultas"]
    assert {c["documento"] for c in historial} == {"CC 111", "NIT 900000152"}


def test_constancia_de_tusdatos_es_auditoria_interna_y_no_el_informe_oficial(externo):
    import io
    from pypdf import PdfReader
    consulta_id = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    constancia = next(e for e in detalle(externo, consulta_id)["evidencias"] if e["tipo"] == "INFORME_INTERNO")
    assert constancia["generador_version"] == "constancia-tusdatos-v3"
    respuesta = externo.cliente.get(f"/api/consultas-listas/{consulta_id}/evidencias/{constancia['id']}")
    assert respuesta.status_code == 200 and respuesta.content.startswith(b"%PDF-")
    texto = " ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(respuesta.content)).pages)
    assert "Constancia técnica del sistema" in texto and "Informe de consulta de listas" not in texto
    assert "No es el informe oficial" in texto and "PDF que entrega Tusdatos" in texto
    # Dos tablas legibles, sin el registro en JSON; con las huellas para cotejar con lo guardado.
    assert "Datos de la consulta" in texto and "Fuentes" in texto and "Registro técnico" not in texto
    assert '"consulta_id"' not in texto and "{" not in texto
    assert "CC 112" in texto and "Sin registro" in texto and "Huella SHA-256 del resultado conservado" in texto
    progreso_externo = progreso(externo, consulta_id)
    assert progreso_externo.reporte_id in texto and progreso_externo.huella_respuesta in texto


# ── Respuestas sin reporte ───────────────────────────────────────────────────

@pytest.mark.parametrize("valor,codigo", [("128", "TITULAR_NO_AUTORIZA"), ("126", "RESULTADO_EN_CACHE_SIN_REFERENCIA")])
def test_respuestas_sin_reporte_cierran_con_constancia(externo, valor, codigo):
    consulta_id = crear(externo, valor=valor).json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "FALLIDA" and consulta["conclusion_busqueda"] == "NO_CONCLUYENTE"
    assert consulta["error"]["codigo"] == codigo
    assert {f["estado"] for f in consulta["fuentes"]} == {"NO_CONSULTADA"}
    assert [e["tipo"] for e in consulta["evidencias"]] == ["INFORME_INTERNO"]


# ── Fallas: nunca se relanza sola una consulta que pudo gastar crédito ───────

def test_sin_respuesta_tras_enviar_queda_indeterminada_sin_relanzar(externo):
    externo.simulador.extras[("POST", "/api/launch")] = httpx.ReadTimeout("sin respuesta")
    consulta_id = crear(externo).json()["consulta_id"]
    procesar(externo)
    assert detalle(externo, consulta_id)["estado_ejecucion"] == "INDETERMINADA"
    assert error_trabajo(externo, consulta_id) == "EFECTO_EXTERNO_DESCONOCIDO" and len(lanzamientos(externo)) == 1


def test_trabajador_que_cae_mientras_lanza_no_relanza(externo):
    def caida(_peticion):
        raise RuntimeError("el proceso murió durante el lanzamiento")
    externo.simulador.extras[("POST", "/api/launch")] = caida
    consulta_id = crear(externo).json()["consulta_id"]
    with pytest.raises(RuntimeError):
        externo.trabajador.ejecutar_uno()
    assert progreso(externo, consulta_id).etapa == "LANZANDO"
    externo.simulador.extras.clear()
    externo.reloj[0] += timedelta(minutes=6)  # vence la concesión de la pasada caída
    procesar(externo)
    assert detalle(externo, consulta_id)["estado_ejecucion"] == "INDETERMINADA"
    assert error_trabajo(externo, consulta_id) == "EFECTO_EXTERNO_DESCONOCIDO" and len(lanzamientos(externo)) == 1


def test_sin_conexion_antes_de_enviar_se_reintenta_mas_tarde(externo):
    externo.simulador.extras[("POST", "/api/launch")] = httpx.ConnectError("sin red")
    consulta_id = crear(externo).json()["consulta_id"]
    assert externo.trabajador.ejecutar_uno()
    assert progreso(externo, consulta_id).etapa == "POR_LANZAR"
    externo.simulador.extras.clear()
    procesar(externo)
    assert detalle(externo, consulta_id)["estado_ejecucion"] == "COMPLETADA"


def test_plazo_de_15_minutos_cierra_no_concluyente(externo):
    externo.simulador.extras[("GET", "/api/results/5c6c80c0-4dd3-41c9-9648-46871a7176ad")] = httpx.Response(
        207, json={"estado": "procesando"})
    consulta_id = crear(externo).json()["consulta_id"]
    procesar(externo, paso=60)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "INDETERMINADA" and consulta["conclusion_busqueda"] == "NO_CONCLUYENTE"
    assert error_trabajo(externo, consulta_id) == "TIEMPO_AGOTADO_PROVEEDOR" and len(lanzamientos(externo)) == 1


# ── Admisión ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cuerpo", [dict(tipo="CE", valor="960696"), dict(tipo="PAS", valor="381310014"),
                                    dict(tipo="TI", valor="123")])
def test_admision_rechaza_lo_que_tusdatos_no_puede_consultar(externo, cuerpo):
    assert crear(externo, **cuerpo).status_code == 422
    assert externo.simulador.peticiones == []
    with externo.sesiones() as sesion:
        assert sesion.scalar(select(ConsultaLista.id).limit(1)) is None


def test_ce_con_fecha_y_pasaporte_con_nombre_se_admiten(externo):
    assert crear(externo, tipo="CE", valor="960696", fecha_expedicion="2001-11-01").status_code == 202
    assert crear(externo, tipo="PAS", valor="381310014", nombre="JUAN PEREZ PEREZ").status_code == 202


# ── Fase 5: bloquear y reutilizar, forzar actualización y PDF del proveedor ──

def test_misma_cedula_en_6_horas_reutiliza_la_consulta_y_no_gasta_credito(externo):
    primera = crear(externo, valor="1.12")  # el documento se compara sin separadores
    assert primera.status_code == 202 and primera.json()["reutilizada"] is False
    segunda = crear(externo, valor="112")
    assert segunda.status_code == 202 and segunda.json() == {**primera.json(), "reutilizada": True}
    procesar(externo)
    assert crear(externo, valor="112").json() == {**primera.json(), "reutilizada": True}  # también ya terminada
    assert len(lanzamientos(externo)) == 1


def test_reintento_con_la_misma_clave_no_se_informa_como_reutilizada(externo):
    primera = crear(externo, clave="clave-fija").json()
    assert crear(externo, clave="clave-fija").json() == primera and primera["reutilizada"] is False


def test_otro_expediente_no_reutiliza_la_consulta(externo):
    primera = crear(externo).json()["consulta_id"]
    otra = crear(externo, expediente=externo.otro).json()
    assert otra["consulta_id"] != primera and otra["reutilizada"] is False


def test_consulta_fallida_o_fuera_de_ventana_no_se_reutiliza(externo, monkeypatch):
    titular = crear(externo, valor="128").json()["consulta_id"]
    procesar(externo)
    assert crear(externo, valor="128").json()["consulta_id"] != titular
    from services.listas import admision_externa
    primera = crear(externo).json()["consulta_id"]
    monkeypatch.setattr(admision_externa, "VENTANA_REUTILIZACION", timedelta(0))
    assert crear(externo).json()["consulta_id"] != primera


def test_grupo_reutiliza_la_consulta_reciente_del_representante(externo):
    individual = crear(externo, valor="111").json()["consulta_id"]
    respuesta = externo.cliente.post(f"/api/expedientes/{externo.expediente}/consultas-listas/grupos",
                                     headers={"Idempotency-Key": "grupo-reutiliza"}).json()
    alinear_reloj(externo)
    por_rol = {c["sujeto_rol"]: c for c in respuesta["consultas"]}
    assert por_rol["REPRESENTANTE"] == {"consulta_id": individual, "sujeto_rol": "REPRESENTANTE", "reutilizada": True}
    assert por_rol["CONTRAPARTE"]["reutilizada"] is False
    procesar(externo)
    assert len(lanzamientos(externo)) == 2  # NIT nuevo + la cédula una sola vez


def test_forzar_actualizacion_lanza_con_force_y_queda_en_el_manifiesto(externo):
    primera = crear(externo).json()["consulta_id"]
    forzada = crear(externo, forzar=True).json()
    assert forzada["consulta_id"] != primera and forzada["reutilizada"] is False
    procesar(externo)
    cuerpos = [json.loads(p.content) for p in lanzamientos(externo)]
    assert [c["force"] for c in cuerpos] == [False, True]  # el expediente de prueba consulta una CC
    with externo.sesiones() as sesion:
        assert sesion.get(ConsultaLista, UUID(forzada["consulta_id"])).manifiesto["forzar"] is True


def test_forzar_un_nit_hace_una_consulta_nueva_sin_enviar_force(externo):
    crear(externo, tipo="NIT", valor="900000152")
    crear(externo, tipo="NIT", valor="900000152", forzar=True)
    procesar(externo)
    cuerpos = [json.loads(p.content) for p in lanzamientos(externo)]
    assert len(cuerpos) == 2 and all("force" not in c for c in cuerpos)


def test_el_acceso_del_portal_basta_para_todas_las_funciones_de_listas(externo):
    """Desde el 2026-11-27 no hacen falta roles de listas: acceso_clientes / acceso_proveedores bastan."""
    sin_acceso = {"Authorization": f"Bearer {externo.token(acceso=())}"}  # sin acceso al portal: nada
    assert externo.cliente.get("/api/listas/disponibilidad", headers=sin_acceso).status_code == 403
    clientes = {"Authorization": f"Bearer {externo.token(acceso=('acceso_clientes',))}"}
    capacidades = externo.cliente.get("/api/listas/disponibilidad", headers=clientes).json()
    assert all(capacidades[c] for c in ("consultar", "historial", "revisar", "forzar", "ver_pdf_proveedor"))


def test_disponibilidad_avisa_si_tusdatos_esta_en_su_sandbox(externo):
    """El fixture `externo` usa el sandbox: el portal debe avisar que los resultados son de ejemplo."""
    assert externo.cliente.get("/api/listas/disponibilidad").json()["sandbox"] is True


def test_disponibilidad_no_marca_sandbox_con_el_servicio_real(produccion):
    assert produccion.cliente.get("/api/listas/disponibilidad").json()["sandbox"] is False


def test_cada_acceso_solo_alcanza_los_expedientes_de_su_tipo(externo):
    """El expediente de prueba es de un cliente: quien solo tiene acceso a proveedores no lo alcanza."""
    proveedores = {"Authorization": f"Bearer {externo.token(acceso=('acceso_proveedores',))}"}
    respuesta = externo.cliente.post(f"/api/expedientes/{externo.expediente}/consultas-listas", headers={
        **proveedores, "Idempotency-Key": "cruzado"}, json={"criterio": {"tipo_sujeto": "PERSONA",
        "identificadores": [{"tipo": "CC", "valor": "112"}]}})
    assert respuesta.status_code in (403, 404)
    assert lanzamientos(externo) == []
    consulta_id = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    assert externo.cliente.get(f"/api/consultas-listas/{consulta_id}", headers=proveedores).status_code in (403, 404)


def test_pdf_del_proveedor_para_el_acceso_del_expediente_y_queda_auditado(externo):
    externo.simulador.extras[("GET", f"/api/v2/report_pdf/{REPORTE_CC}")] = httpx.Response(
        200, content=PDF_MINIMO, headers={"content-type": "application/pdf"})
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    pdf = next(e for e in detalle(externo, consulta_id)["evidencias"] if e["tipo"] == "PDF_PROVEEDOR")
    ruta = f"/api/consultas-listas/{consulta_id}/evidencias/{pdf['id']}"
    respuesta = externo.cliente.get(ruta)
    assert respuesta.status_code == 200 and respuesta.content == PDF_MINIMO
    assert f'filename="proveedor_{consulta_id}.pdf"' in respuesta.headers["content-disposition"]
    # Cualquier persona con acceso a clientes lo descarga; quien solo ve proveedores, no.
    clientes = {"Authorization": f"Bearer {externo.token(acceso=('acceso_clientes',))}"}
    assert externo.cliente.get(ruta, headers=clientes).status_code == 200
    proveedores = {"Authorization": f"Bearer {externo.token(acceso=('acceso_proveedores',))}"}
    assert externo.cliente.get(ruta, headers=proveedores).status_code in (403, 404)
    with externo.sesiones() as sesion:
        lecturas = [ev.detalle for ev in sesion.scalars(select(EventoConsulta).where(
            EventoConsulta.consulta_id == UUID(consulta_id), EventoConsulta.tipo == "EVIDENCIA_LEIDA"))]
    assert lecturas == [{"tipo": "PDF_PROVEEDOR", "evidencia_id": pdf["id"]}] * 2  # cada descarga queda auditada


def test_documento_que_tusdatos_no_valida_queda_advertido(externo):
    externo.simulador.extras[("GET", "/api/results/5c6c80c0-4dd3-41c9-9648-46871a7176ad")] = httpx.Response(200, json={
        "estado": "finalizado", "id": "8188f7e8aa70102bf2053f32", "hallazgo": False, "errores": [], "validado": False})
    consulta_id = crear(externo).json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "COMPLETADA"
    assert "DOCUMENTO_NO_VALIDADO" in {a["codigo"] for a in consulta["avisos"]}


# ── Documento inexistente y revisión previa de fuentes y créditos ────────────

def test_nit_inexistente_se_cierra_con_un_mensaje_claro(externo):
    externo.simulador.extras[("POST", "/api/launch")] = httpx.Response(400, json={"error": "Nit no encontrado"})
    consulta_id = crear(externo, tipo="NIT", valor="900.123.456-7").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "FALLIDA" and consulta["error"]["codigo"] == "DOCUMENTO_NO_ENCONTRADO"
    assert "registro mercantil" in consulta["error"]["mensaje"]
    assert [e["tipo"] for e in consulta["evidencias"]] == ["INFORME_INTERNO"]
    assert json.loads(lanzamientos(externo)[0].content)["doc"] == "900123456"  # sin dígito de verificación


def test_reporte_no_entregado_se_explica_en_lenguaje_claro(externo):
    """El sandbox da por terminadas CE y pasaporte, pero report_json responde 400 «reporte no encontrado»."""
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CC}")] = httpx.Response(
        400, json={"detail": {"estado": "error, reporte no encontrado"}})
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "INDETERMINADA" and consulta["error"]["codigo"] == "REPORTE_NO_ENTREGADO"
    assert consulta["error"]["mensaje"].startswith("Tusdatos no entregó el reporte de esta consulta")
    assert consulta["fuentes"] == []
    assert not any("/report_pdf" in p.url.path for p in externo.simulador.peticiones)


def test_el_sandbox_no_revisa_fuentes_ni_creditos(externo):
    crear(externo)
    procesar(externo)
    rutas = {p.url.path for p in externo.simulador.peticiones}
    assert "/api/v1/sources/status" not in rutas and "/api/plans" not in rutas


def estado_fuentes(**estados):
    return httpx.Response(200, json={"sources": [{"code": c, "status": s} for c, s in estados.items()]})


@pytest.fixture
def produccion(externo, monkeypatch):
    """Misma base y simulador, pero con la configuración de producción: activa la revisión previa."""
    metricas = []
    configuracion = ConfiguracionTusdatos(url_base="https://dash-board.tusdatos.co", token="api_td_pruebas", alerta_creditos=50)
    modalidad = ModalidadExterna(fabrica_cliente=lambda _entorno: ClienteTusdatos(
        configuracion, transporte=externo.simulador.transporte, dormir=lambda _s: None,
        metricas=lambda *argumentos: metricas.append(argumentos)),
        monotonic=lambda: externo.reloj[0].timestamp())  # la caché del estado sigue el reloj de la prueba
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", modalidad)
    externo.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(policia="operational", procuraduria="operational")
    externo.simulador.extras[("GET", "/api/plans")] = httpx.Response(200, json={"amount": 500, "purchase_amount": 1000})
    externo.metricas = metricas
    return externo


def test_fuente_obligatoria_caida_no_impide_consultar(produccion):
    # 2026-11-30: Tusdatos recarga después las fuentes indisponibles; bloquear la consulta no ayuda al usuario.
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(procuraduria="under_maintenance", rut="source_down")
    consulta_id = crear(produccion).json()["consulta_id"]
    procesar(produccion)
    assert detalle(produccion, consulta_id)["estado_ejecucion"] == "COMPLETADA" and len(lanzamientos(produccion)) == 1
    assert "FUENTES_CAIDAS_AL_LANZAR" in eventos(produccion, consulta_id)  # constancia de que ya se sabía


def test_forzar_consulta_aunque_haya_fuentes_caidas(produccion):
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(policia="source_down")
    consulta_id = crear(produccion, forzar=True).json()["consulta_id"]
    procesar(produccion)
    assert detalle(produccion, consulta_id)["estado_ejecucion"] == "COMPLETADA"
    assert len(lanzamientos(produccion)) == 1


@pytest.mark.parametrize("estado", [
    estado_fuentes(peps_funcion_publica="source_down", rut="source_down"),  # no deciden el resultado
    httpx.Response(503),                                                    # sin estado no se bloquea
])
def test_caidas_que_no_bloquean(produccion, estado):
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado
    consulta_id = crear(produccion).json()["consulta_id"]
    procesar(produccion)
    assert detalle(produccion, consulta_id)["estado_ejecucion"] == "COMPLETADA" and len(lanzamientos(produccion)) == 1


def test_empresa_no_se_bloquea_por_fuentes_solo_de_personas(produccion):
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(policia="source_down", interpol="source_down")
    consulta_id = crear(produccion, tipo="NIT", valor="900000152").json()["consulta_id"]
    procesar(produccion)
    assert detalle(produccion, consulta_id)["estado_ejecucion"] == "COMPLETADA"


@pytest.mark.parametrize("restantes,aviso", [(500, False), (12, True)])
def test_creditos_se_publican_y_avisan_cuando_quedan_pocos(produccion, caplog, monkeypatch, restantes, aviso):
    # El fileConfig de Alembic (migración de la sesión de pruebas) desactiva los loggers ya creados.
    import logging
    monkeypatch.setattr(logging.getLogger("services.listas.salud_proveedor_externo"), "disabled", False)
    produccion.simulador.extras[("GET", "/api/plans")] = httpx.Response(200, json={"amount": restantes, "purchase_amount": 1000})
    with caplog.at_level("WARNING", logger="services.listas.salud_proveedor_externo"):
        crear(produccion)
        procesar(produccion)
    assert any(m[2] == {"TusdatosCreditosRestantes": restantes} for m in produccion.metricas)
    assert ("quedan 12 créditos" in caplog.text) is aviso
    assert len(lanzamientos(produccion)) == 1  # los créditos nunca bloquean la consulta



# ── Recarga según el estado de las fuentes ───────────────────────────────────

def recargas_pedidas(e):
    return [p for p in e.simulador.peticiones if p.url.path.startswith("/api/retry")]


def preparar_consulta_con_errores(e, *estados):
    e.simulador.extras[("POST", "/api/launch")] = httpx.Response(200, json={"jobid": JOB_CON_ERROR, "validado": True})
    e.simulador.extras[("GET", f"/api/retry/{REPORTE_CON_ERROR}")] = httpx.Response(200, json={"jobid": JOB_CON_HALLAZGO})
    e.simulador.extras[("GET", "/api/v1/sources/status")] = list(estados)


def test_con_la_fuente_caida_no_se_espera_y_queda_pendiente_de_recarga(produccion):
    caida = estado_fuentes(procuraduria="under_maintenance", policia="operational")
    preparar_consulta_con_errores(produccion, caida)
    inicio = produccion.reloj[0]
    consulta_id = crear(produccion, valor="113").json()["consulta_id"]
    procesar(produccion)
    consulta = detalle(produccion, consulta_id)
    assert len(lanzamientos(produccion)) == 1 and recargas_pedidas(produccion) == []
    assert "FUENTES_CAIDAS_AL_LANZAR" in eventos(produccion, consulta_id)
    assert produccion.reloj[0] - inicio < timedelta(minutes=3)  # no se queda esperando dentro del plazo
    aviso = next(a for a in consulta["avisos"] if a["codigo"] == "FUENTES_PENDIENTES_RECARGA")
    assert "durante 7 días" in aviso["descripcion"]


def test_con_la_fuente_operativa_tampoco_se_recarga_durante_la_consulta(produccion):
    operativa = estado_fuentes(procuraduria="operational", policia="operational")
    preparar_consulta_con_errores(produccion, operativa)
    consulta_id = crear(produccion, valor="113").json()["consulta_id"]
    procesar(produccion)
    assert detalle(produccion, consulta_id)["estado_ejecucion"] == "FALLIDA"
    assert recargas_pedidas(produccion) == [] and len(lanzamientos(produccion)) == 1


def test_la_fuente_caida_al_cerrar_se_explica_a_quien_revisa(produccion):
    preparar_consulta_con_errores(produccion, estado_fuentes(procuraduria="operational"),
                                  estado_fuentes(procuraduria="source_down"))
    consulta_id = crear(produccion, valor="113").json()["consulta_id"]
    procesar(produccion)
    consulta = detalle(produccion, consulta_id)
    # El sandbox con error falla en todas las fuentes: sin ninguna consultada, la consulta queda FALLIDA.
    assert consulta["estado_ejecucion"] == "FALLIDA" and consulta["conclusion_busqueda"] == "NO_CONCLUYENTE"
    procuraduria = next(f for f in consulta["fuentes"] if f["codigo"] == "procuraduria")
    assert "caída o en mantenimiento" in procuraduria["motivo"]
    assert recargas_pedidas(produccion) == []


def test_avisa_una_vez_las_fuentes_que_tusdatos_no_informa(produccion, caplog, monkeypatch):
    import logging
    monkeypatch.setattr(logging.getLogger("services.listas.salud_proveedor_externo"), "disabled", False)
    with caplog.at_level("WARNING", logger="services.listas.salud_proveedor_externo"):
        crear(produccion)
        crear(produccion, valor="111")
        procesar(produccion)
    avisos = [r.getMessage() for r in caplog.records if "no informa" in r.getMessage()]
    assert len(avisos) == 1 and "ofac" in avisos[0] and "procuraduria" not in avisos[0].split(".")[0]


# ── CC en la caché de Tusdatos: recuperación por el historial ────────────────

REPORTE_SIN_HALLAZGO = "8188f7e8aa70102bf2053f32"


def fila_historial(e, reporte_id, hace=timedelta(hours=1), documento="126"):
    creada = (e.reloj[0] - hace).isoformat()
    return {"check_id": reporte_id, "document_type": "CC", "document_number": documento, "created_at": creada,
            "url": f"https://dash-board.tusdatos.co/api/report_json/{reporte_id}"}


def test_cc_en_cache_se_recupera_del_historial_sin_gastar_credito(externo):
    externo.simulador.extras[("GET", "/api/v1/checks")] = lambda _p: httpx.Response(200, json={"data": [
        fila_historial(externo, REPORTE_CC, hace=timedelta(hours=5)),
        fila_historial(externo, REPORTE_SIN_HALLAZGO, hace=timedelta(hours=1))]})
    consulta_id = crear(externo, valor="126").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "COMPLETADA" and consulta["conclusion_busqueda"] == "SIN_CANDIDATOS"
    assert progreso(externo, consulta_id).reporte_id == REPORTE_SIN_HALLAZGO  # la más reciente
    assert "REPORTE_RECUPERADO_DE_HISTORIAL" in eventos(externo, consulta_id) and len(lanzamientos(externo)) == 1
    consulta_historial = next(p for p in externo.simulador.peticiones if p.url.path == "/api/v1/checks")
    assert consulta_historial.url.params["document_number"] == "126"


def test_cc_recuperada_con_fuentes_fallidas_queda_en_seguimiento(externo):
    externo.simulador.extras[("GET", "/api/v1/checks")] = lambda _p: httpx.Response(200, json={"data": [
        fila_historial(externo, REPORTE_CON_ERROR)]})
    externo.simulador.extras[("GET", f"/api/retry/{REPORTE_CON_ERROR}")] = httpx.Response(200, json={"jobid": JOB_CON_HALLAZGO})
    consulta_id = crear(externo, valor="126").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "FALLIDA" and consulta["error"]["codigo"] == "FUENTES_NO_CONSULTADAS"
    assert recargas_pedidas(externo) == [] and len(lanzamientos(externo)) == 1
    assert progreso(externo, consulta_id).reporte_id == REPORTE_CON_ERROR  # el seguimiento lo relee


@pytest.mark.parametrize("filas", [
    lambda e: [fila_historial(e, REPORTE_CC, hace=timedelta(hours=7))],             # fuera de la ventana de 6 h
    lambda e: [fila_historial(e, REPORTE_CC, documento="999")],                    # de otro documento
    lambda e: [{**fila_historial(e, REPORTE_CC), "created_at": "2026-11-13"}],       # sin hora: no se adivina
    lambda e: [],
])
def test_si_el_historial_no_sirve_se_cierra_como_antes(externo, filas):
    externo.simulador.extras[("GET", "/api/v1/checks")] = lambda _p: httpx.Response(200, json={"data": filas(externo)})
    consulta_id = crear(externo, valor="126").json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "FALLIDA"
    assert consulta["error"]["codigo"] == "RESULTADO_EN_CACHE_SIN_REFERENCIA"
    assert not any(p.url.path.startswith("/api/report_json") for p in externo.simulador.peticiones)


# ── Sin verificación previa (verify/nit y verify/ce retirados el 2026-11-25) ──

@pytest.mark.parametrize("tipo,numero,extra", [("NIT", "900000152", {}),
                                               ("CE", "960696", {"fecha_expedicion": "2001-11-01"})])
def test_nit_y_ce_se_lanzan_sin_verificar_antes(externo, tipo, numero, extra):
    respuesta = crear(externo, tipo=tipo, valor=numero, **extra)
    assert respuesta.status_code == 202, respuesta.text
    consulta_id = respuesta.json()["consulta_id"]
    procesar(externo)
    rutas = [p.url.path for p in externo.simulador.peticiones]
    assert not [r for r in rutas if "/verify/" in r]
    assert len(lanzamientos(externo)) == 1
    assert progreso(externo, consulta_id).verificacion_documento is None


def test_cc_envia_la_fecha_de_expedicion_si_se_informa(externo):
    assert crear(externo, valor="111", fecha_expedicion="2014-12-01").status_code == 202
    assert crear(externo, valor="112").status_code == 202
    procesar(externo)
    cuerpos = {c["doc"]: c for c in (json.loads(p.content) for p in lanzamientos(externo))}
    assert cuerpos["111"]["fechaE"] == "01/12/2014" and "fechaE" not in cuerpos["112"]


def test_grupo_usa_la_fecha_del_paso_3_solo_para_el_representante(externo):
    # La fecha del expediente es la del documento del representante legal (paso 3 del formulario).
    with externo.sesiones.begin() as sesion:
        sesion.get(Formulario, externo.expediente).fecha_expedicion = date(2014, 12, 1)
    respuesta = externo.cliente.post(f"/api/expedientes/{externo.expediente}/consultas-listas/grupos",
                                     headers={"Idempotency-Key": "grupo-fecha"})
    assert respuesta.status_code == 202, respuesta.text
    alinear_reloj(externo)
    for _ in range(3):
        procesar(externo)
        externo.reloj[0] += timedelta(seconds=6)
    cuerpos = {c["typedoc"]: c for c in (json.loads(p.content) for p in lanzamientos(externo))}
    assert cuerpos["CC"]["fechaE"] == "01/12/2014"   # representante
    assert "fechaE" not in cuerpos["NIT"]              # la empresa no lleva fecha


# ── Capturas de pantalla por fuente ──────────────────────────────────────────

JPEG = b"\xff\xd8\xff\xe0captura-de-prueba"
DEST_CC = "/static/img/63776b99-4f26-4f11-b426-dcbbb124dfb8"


def capturas(e):
    return [p for p in e.simulador.peticiones if p.url.host == "static.tusdatos.co"]


def test_capturas_de_las_fuentes_quedan_como_evidencia_restringida(externo):
    externo.simulador.extras[("GET", f"{DEST_CC}/ofac.jpg")] = httpx.Response(200, content=JPEG + b"ofac")
    externo.simulador.extras[("GET", f"{DEST_CC}/onu.jpg")] = httpx.Response(200, content=JPEG + b"onu")
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    evidencias = [e for e in detalle(externo, consulta_id)["evidencias"] if e["tipo"] == "CAPTURA_PROVEEDOR"]
    assert sorted(e["fuente_codigo"] for e in evidencias) == ["lista_onu", "ofac"]
    # Se piden solo las fuentes de la consulta que generan captura, sin credenciales.
    pedidas = {p.url.path.rsplit("/", 1)[-1] for p in capturas(externo)}
    assert pedidas == {"ofac.jpg", "ofac_nombre.jpg", "onu.jpg", "interpol.jpg", "europol.jpg", "cidob.jpg",
                       "procuraduria.jpg", "policia.jpg"}
    assert all("authorization" not in p.headers for p in capturas(externo))
    assert "CAPTURAS_PROVEEDOR_CUSTODIADAS" in eventos(externo, consulta_id)
    ofac = next(e for e in evidencias if e["fuente_codigo"] == "ofac")
    ruta = f"/api/consultas-listas/{consulta_id}/evidencias/{ofac['id']}"
    respuesta = externo.cliente.get(ruta)
    assert respuesta.status_code == 200 and respuesta.content == JPEG + b"ofac"
    assert respuesta.headers["content-type"] == "image/jpeg"
    assert f'filename="captura_ofac_{consulta_id}.jpg"' in respuesta.headers["content-disposition"]
    proveedores = {"Authorization": f"Bearer {externo.token(acceso=('acceso_proveedores',))}"}
    assert externo.cliente.get(ruta, headers=proveedores).status_code in (403, 404)


def test_la_misma_imagen_en_dos_consultas_queda_como_evidencia_de_ambas(externo):
    """Antes la segunda consulta se quedaba sin la captura (la clave de custodia era única en la tabla)."""
    externo.simulador.extras[("GET", f"{DEST_CC}/ofac.jpg")] = httpx.Response(200, content=JPEG)
    primera = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    segunda = crear(externo, valor="111", forzar=True).json()["consulta_id"]
    procesar(externo)
    capturas_de = {c: [e for e in detalle(externo, c)["evidencias"] if e["tipo"] == "CAPTURA_PROVEEDOR"] for c in (primera, segunda)}
    assert detalle(externo, segunda)["estado_ejecucion"] == "COMPLETADA"
    assert [e["fuente_codigo"] for e in capturas_de[primera]] == [e["fuente_codigo"] for e in capturas_de[segunda]] == ["ofac"]
    assert "CAPTURAS_PROVEEDOR_CUSTODIADAS" in eventos(externo, segunda)
    for consulta_id, (captura,) in capturas_de.items():
        respuesta = externo.cliente.get(f"/api/consultas-listas/{consulta_id}/evidencias/{captura['id']}")
        assert respuesta.status_code == 200 and respuesta.content == JPEG
    with externo.sesiones() as sesion:  # un solo objeto custodiado, referido por las dos consultas
        claves = sesion.scalars(select(EvidenciaConsulta.clave).where(EvidenciaConsulta.tipo == "CAPTURA_PROVEEDOR")).all()
    assert len(claves) == 2 and len(set(claves)) == 1


def test_sin_capturas_o_apagadas_la_consulta_cierra_igual(externo, monkeypatch):
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    assert detalle(externo, consulta_id)["estado_ejecucion"] == "COMPLETADA"
    assert "CAPTURAS_PROVEEDOR_NO_DISPONIBLES" in eventos(externo, consulta_id)
    apagadas = ConfiguracionTusdatos(url_base="http://docs.tusdatos.co", usuario="pruebas", clave="password", capturas=False)
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", ModalidadExterna(fabrica_cliente=lambda _e: ClienteTusdatos(
        apagadas, transporte=externo.simulador.transporte, dormir=lambda _s: None, metricas=lambda *_: None)))
    antes = len(capturas(externo))
    otra = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    assert len(capturas(externo)) == antes and "CAPTURAS_PROVEEDOR_OMITIDAS" in eventos(externo, otra)


# ── Recuperación después del cierre (gratis) ─────────────────────────────────

def revisar(e, minutos):
    """Avanza el reloj y corre la revisión de consultas cerradas, como la haría el trabajador."""
    e.reloj[0] += timedelta(minutes=minutos)
    e.trabajador.revisar_pendientes()


def recargas_de(e, consulta_id):
    with e.sesiones() as sesion:
        return [str(c) for c in sesion.scalars(select(ConsultaLista.id).where(ConsultaLista.consulta_previa_id == UUID(consulta_id)))]


def cerrar_con_fuentes_fallidas(e, *recargas):
    """Consulta cuyas fuentes fallan todas. Durante la consulta no se recarga nada. `recargas` responde
    las recargas posteriores; por defecto Tusdatos admite cada una y las fuentes siguen fallando."""
    e.simulador.extras[("POST", "/api/launch")] = httpx.Response(200, json={"jobid": JOB_CON_ERROR, "validado": True})
    e.simulador.extras[("GET", f"/api/retry/{REPORTE_CON_ERROR}")] = list(recargas) or [
        httpx.Response(200, json={"jobid": JOB_CON_ERROR})]
    consulta_id = crear(e, valor="113").json()["consulta_id"]
    procesar(e)
    assert detalle(e, consulta_id)["estado_ejecucion"] == "FALLIDA" and recargas_pedidas(e) == []
    return consulta_id


def seguir(e, horas, paso=15, desde=None):
    """El trabajador durante `horas`: revisa las consultas cerradas cada `paso` minutos y ejecuta lo que admita.
    Devuelve, por cada recarga pedida a Tusdatos, cuánto había pasado desde `desde` (por defecto, desde ahora)."""
    inicio, pedidas, momentos = desde or e.reloj[0], len(recargas_pedidas(e)), []
    for _ in range(int(horas * 60 / paso)):
        revisar(e, paso)
        procesar(e)
        if len(recargas_pedidas(e)) > pedidas:
            pedidas = len(recargas_pedidas(e))
            momentos.append(e.reloj[0] - inicio)
    return momentos


def cadena_de(e, consulta_id):
    """La consulta y todas las que la completan después, en orden."""
    cadena = [consulta_id]
    while siguientes := recargas_de(e, cadena[-1]):
        cadena.append(siguientes[-1])
    return cadena


def reporte_grabado(e, reporte_id):
    return httpx.Response(200, json=e.simulador.lecturas[f"/api/report_json/{reporte_id}"]["json"])


def lecturas_de_reporte(e, reporte_id):
    return len([p for p in e.simulador.peticiones if p.url.path == f"/api/report_json/{reporte_id}"])


def test_fuentes_que_tusdatos_completa_en_su_reporte_se_actualizan_sin_gastar_credito(externo):
    original = cerrar_con_fuentes_fallidas(externo)
    # Tusdatos recarga por su cuenta las fuentes pendientes y completa el MISMO reporte.
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CON_ERROR}")] = reporte_grabado(externo, REPORTE_CC)
    revisar(externo, 30)
    assert recargas_de(externo, original) == []  # el primer turno es a la hora
    revisar(externo, 31)
    [actualizacion] = recargas_de(externo, original)
    procesar(externo)
    consulta = detalle(externo, actualizacion)
    assert consulta["estado_ejecucion"] == "COMPLETADA" and consulta["conclusion_busqueda"] == "CON_CANDIDATOS"
    avisos = {a["codigo"]: a["descripcion"] for a in consulta["avisos"]}
    assert avisos["RECUPERACION_AUTOMATICA"].startswith(f"Actualización de la consulta {original}")
    assert "requiere revisión" in avisos["HALLAZGO_NUEVO_POR_RECARGA"]
    assert "REPORTE_RELEIDO_PROVEEDOR" in eventos(externo, actualizacion)
    # Sin crédito ni recarga: solo el lanzamiento original.
    assert len(lanzamientos(externo)) == 1 and recargas_pedidas(externo) == []
    # La original no cambia; el historial enlaza las dos y marca el hallazgo nuevo.
    assert detalle(externo, original)["estado_ejecucion"] == "FALLIDA"
    historial = externo.cliente.get(f"/api/expedientes/{externo.expediente}/consultas-listas").json()["consultas"]
    filas = {c["consulta_id"]: c for c in historial}
    assert filas[actualizacion]["recupera"] == original and filas[original]["recupera"] is None
    assert filas[actualizacion]["actualizacion"] == "relectura" and filas[actualizacion]["hallazgo_nuevo"] is True
    assert filas[original]["hallazgo_nuevo"] is False
    leidas = lecturas_de_reporte(externo, REPORTE_CON_ERROR)
    revisar(externo, 3 * 24 * 60)
    assert recargas_de(externo, actualizacion) == []  # completa: no hay nada más que seguir
    assert lecturas_de_reporte(externo, REPORTE_CON_ERROR) == leidas


def test_sin_novedades_el_sistema_solo_relee_y_nunca_pide_recargas(externo):
    """Desde el 2026-12-02 el sistema no recarga por su cuenta: las primeras 72 horas reintenta Tusdatos
    (cada 15 minutos) y después decide el equipo con el botón. Solo se relee el reporte hasta el día 7."""
    original = cerrar_con_fuentes_fallidas(externo)  # Tusdatos sigue respondiendo con error
    assert seguir(externo, 7 * 24 + 2, paso=60) == []
    assert recargas_pedidas(externo) == [] and recargas_de(externo, original) == [] and len(lanzamientos(externo)) == 1
    # 1 h, 6 h, 24 h y luego una por día hasta el día 7, inclusive (la ventana tiene una hora de margen).
    assert eventos(externo, original).count("SEGUIMIENTO_FUENTES_REVISADO") == 9
    leidas = lecturas_de_reporte(externo, REPORTE_CON_ERROR)
    seguir(externo, 3 * 24, paso=60)
    assert lecturas_de_reporte(externo, REPORTE_CON_ERROR) == leidas  # terminado el seguimiento, nada más


def test_el_seguimiento_termina_a_los_dias_configurados(produccion):
    original = cerrar_con_fuentes_fallidas(produccion)
    # Fuentes caídas todo el tiempo: no se recarga, solo se lee el reporte.
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(
        procuraduria="source_down", policia="source_down", ofac="source_down")
    for _ in range(4 * 7 + 1):  # 7 días y 6 horas, de 6 en 6 horas
        revisar(produccion, 6 * 60)
    leidas = lecturas_de_reporte(produccion, REPORTE_CON_ERROR)
    assert leidas >= 1 + 6  # la lectura del cierre y una por turno
    for _ in range(12):
        revisar(produccion, 6 * 60)
    assert lecturas_de_reporte(produccion, REPORTE_CON_ERROR) == leidas
    assert recargas_de(produccion, original) == [] and recargas_pedidas(produccion) == []
    assert eventos(produccion, original).count("SEGUIMIENTO_FUENTES_REVISADO") == leidas - 1


def test_no_se_sigue_si_el_usuario_ya_volvio_a_consultar(externo):
    original = cerrar_con_fuentes_fallidas(externo)
    externo.simulador.extras[("POST", "/api/launch")] = httpx.Response(200, json={"jobid": JOB_CON_HALLAZGO, "validado": True})
    crear(externo, valor="113", forzar=True)
    procesar(externo)
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CON_ERROR}")] = reporte_grabado(externo, REPORTE_CC)
    revisar(externo, 61)
    assert recargas_de(externo, original) == []


def test_si_tusdatos_no_admite_la_recarga_se_explica_y_se_puede_volver_a_pedir(externo, monkeypatch):
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    original = cerrar_con_fuentes_fallidas(externo, httpx.Response(400, json={"Error": "Message"}))
    pasar_las_72_horas(externo)
    recarga = reintentar(externo, original).json()["consulta_id"]
    procesar(externo)
    error = detalle(externo, recarga)["error"]
    assert error["codigo"] == "RECARGA_NO_ADMITIDA_PROVEEDOR" and "Tusdatos no admitió la recarga" in error["mensaje"]
    # No se bloquea para siempre: pasada la espera, se puede volver a pedir (desde la original, que sigue vigente).
    assert "podrá pedir otra desde" in estado_reintento(externo, original)["motivo"]
    externo.reloj[0] += timedelta(minutes=30)
    assert reintentar(externo, original).status_code == 202 and len(recargas_pedidas(externo)) == 1  # la 2.ª aún no corre


def test_si_tusdatos_informa_caidas_todas_las_fuentes_pendientes_no_se_pide_la_recarga(produccion, monkeypatch):
    api_con_el_reloj_de_la_prueba(produccion, monkeypatch)
    original = cerrar_con_fuentes_fallidas(produccion, httpx.Response(200, json={"jobid": JOB_CON_HALLAZGO}))
    pasar_las_72_horas(produccion)
    pendientes = [f["codigo"] for f in detalle(produccion, original)["fuentes"] if f["estado"] == "NO_CONSULTADA"]
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(**{c: "source_down" for c in pendientes})
    respuesta = reintentar(produccion, original)
    assert respuesta.status_code == 409 and "siguen caídas o en mantenimiento" in respuesta.json()["detail"]
    assert recargas_pedidas(produccion) == [] and recargas_de(produccion, original) == []
    # No empezó la espera: en cuanto vuelve alguna fuente, se puede pedir de inmediato.
    produccion.reloj[0] += timedelta(seconds=11)  # el estado de las fuentes se vuelve a preguntar (vigencia de 10 s)
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(procuraduria="operational")
    assert reintentar(produccion, original).status_code == 202
    procesar(produccion)
    assert len(recargas_pedidas(produccion)) == 1


def test_las_recargas_anteriores_al_cambio_se_cuentan_pero_no_limitan(externo, monkeypatch):
    """Las recargas de versiones anteriores (sin `modo` ni `origen`) cuentan como pedidas y para la espera."""
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    original = cerrar_con_fuentes_fallidas(externo)
    previa = original
    for intento in (1, 2, 3):
        anterior = {**manifiesto(externo, original), "forzar": False,
                    "recupera": {"consulta_id": previa, "reporte_id": REPORTE_CON_ERROR, "intento": intento}}
        previa = str(externo.trabajador.repositorio.admitir_recuperacion(UUID(previa), anterior, version_resultado="tusdatos-1"))
        procesar(externo)
    assert len(recargas_pedidas(externo)) == 3
    pasar_las_72_horas(externo)
    estado = estado_reintento(externo, previa)
    assert estado["recargas_pedidas"] == 3 and estado["disponible"] is True  # sin máximo
    assert reintentar(externo, previa).status_code == 202


def test_recuperacion_apagada_no_hace_nada(externo, monkeypatch):
    original = cerrar_con_fuentes_fallidas(externo)
    apagada = ConfiguracionTusdatos(url_base="http://docs.tusdatos.co", usuario="pruebas", clave="password", recuperar=False)
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", ModalidadExterna(fabrica_cliente=lambda _e: ClienteTusdatos(
        apagada, transporte=externo.simulador.transporte, dormir=lambda _s: None, metricas=lambda *_: None)))
    antes = len(externo.simulador.peticiones)
    revisar(externo, 61)
    assert recargas_de(externo, original) == [] and len(externo.simulador.peticiones) == antes


def test_el_pdf_que_no_llego_se_suma_despues_a_la_misma_consulta(externo):
    ruta_pdf = f"/api/v2/report_pdf/{REPORTE_CC}"
    externo.simulador.extras[("GET", ruta_pdf)] = [
        httpx.Response(404), httpx.Response(404),
        httpx.Response(200, content=PDF_MINIMO, headers={"content-type": "application/pdf"})]
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    assert "PDF_PROVEEDOR_NO_DISPONIBLE" in eventos(externo, consulta_id)
    revisar(externo, 11)  # sigue sin llegar
    assert "PDF_PROVEEDOR" not in {e["tipo"] for e in detalle(externo, consulta_id)["evidencias"]}
    revisar(externo, 30)
    assert "PDF_PROVEEDOR" not in {e["tipo"] for e in detalle(externo, consulta_id)["evidencias"]}  # aún no toca
    revisar(externo, 30)
    assert "PDF_PROVEEDOR" in {e["tipo"] for e in detalle(externo, consulta_id)["evidencias"]}
    assert "EVIDENCIA_PROVEEDOR_RECUPERADA" in eventos(externo, consulta_id)
    assert detalle(externo, consulta_id)["estado_ejecucion"] == "COMPLETADA"
    pedidas = len([p for p in externo.simulador.peticiones if p.url.path == ruta_pdf])
    revisar(externo, 5 * 60)
    assert len([p for p in externo.simulador.peticiones if p.url.path == ruta_pdf]) == pedidas  # ya está


def test_el_pdf_se_pide_como_maximo_tres_veces_despues_del_cierre(externo):
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    ruta_pdf = f"/api/v2/report_pdf/{REPORTE_CC}"
    antes = len([p for p in externo.simulador.peticiones if p.url.path == ruta_pdf])
    for _ in range(5):
        revisar(externo, 5 * 60)
    assert len([p for p in externo.simulador.peticiones if p.url.path == ruta_pdf]) == antes + 3
    assert eventos(externo, consulta_id).count("EVIDENCIA_PROVEEDOR_REINTENTADA") == 3


def test_capturas_que_no_alcanzaron_a_pedirse_se_recuperan(externo):
    listo = {"pdf": False}

    def pdf(_peticion):
        if listo["pdf"]:
            return httpx.Response(200, content=PDF_MINIMO, headers={"content-type": "application/pdf"})
        return httpx.Response(202, json={"status": "processing"}, headers={"Retry-After": "10"})
    externo.simulador.extras[("GET", f"/api/v2/report_pdf/{REPORTE_CC}")] = pdf
    externo.simulador.extras[("GET", f"{DEST_CC}/ofac.jpg")] = httpx.Response(200, content=JPEG + b"ofac")
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)  # el PDF no termina antes del plazo: no hay tiempo para las capturas
    assert "CAPTURAS_PROVEEDOR_OMITIDAS" in eventos(externo, consulta_id) and capturas(externo) == []
    listo["pdf"] = True
    revisar(externo, 11)
    evidencias = detalle(externo, consulta_id)["evidencias"]
    assert {e["tipo"] for e in evidencias} == {"INFORME_INTERNO", "PDF_PROVEEDOR", "CAPTURA_PROVEEDOR"}
    assert [e["fuente_codigo"] for e in evidencias if e["tipo"] == "CAPTURA_PROVEEDOR"] == ["ofac"]


# ── Sandbox y servicio real nunca se mezclan ─────────────────────────────────

def pasar_a_servicio_real(e, monkeypatch):
    """Cambia la configuración de Tusdatos del sandbox al servicio real, como al contratar el plan.

    Misma base y mismo simulador: lo único que cambia es el ambiente al que apunta el sistema."""
    real = ConfiguracionTusdatos(url_base="https://dash-board.tusdatos.co", token="api_td_pruebas")
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", ModalidadExterna(fabrica_cliente=lambda _e: ClienteTusdatos(
        real, transporte=e.simulador.transporte, dormir=lambda _s: None, metricas=lambda *_: None)))
    e.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(policia="operational", procuraduria="operational")
    e.simulador.extras[("GET", "/api/plans")] = httpx.Response(200, json={"amount": 500, "purchase_amount": 1000})


def manifiesto(e, consulta_id):
    with e.sesiones() as sesion:
        return sesion.get(ConsultaLista, UUID(consulta_id)).manifiesto


def test_cada_consulta_guarda_y_muestra_el_ambiente_en_que_se_hizo(externo, monkeypatch):
    prueba = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    pasar_a_servicio_real(externo, monkeypatch)
    real = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    assert manifiesto(externo, prueba)["ambiente"] == "sandbox" and manifiesto(externo, real)["ambiente"] == "produccion"
    assert detalle(externo, prueba)["ambiente_proveedor"] == "sandbox"
    assert detalle(externo, real)["ambiente_proveedor"] == "produccion"
    historial = externo.cliente.get(f"/api/expedientes/{externo.expediente}/consultas-listas").json()["consultas"]
    assert {c["consulta_id"]: c["ambiente_proveedor"] for c in historial} == {prueba: "sandbox", real: "produccion"}
    # La disponibilidad sigue la configuración actual; la marca de cada consulta, no.
    assert externo.cliente.get("/api/listas/disponibilidad").json()["sandbox"] is False


def test_la_consulta_del_sandbox_no_se_reutiliza_con_el_servicio_real(externo, monkeypatch):
    prueba = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    assert crear(externo, valor="112").json()["reutilizada"] is True  # mismo ambiente: se reutiliza
    pasar_a_servicio_real(externo, monkeypatch)
    nueva = crear(externo, valor="112").json()
    assert nueva["consulta_id"] != prueba and nueva["reutilizada"] is False
    procesar(externo)
    assert len(lanzamientos(externo)) == 2  # la del sandbox y una nueva en el servicio real


def test_la_consulta_real_no_se_reutiliza_si_se_vuelve_al_sandbox(externo, monkeypatch):
    pasar_a_servicio_real(externo, monkeypatch)
    real = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    sandbox = ConfiguracionTusdatos(url_base="http://docs.tusdatos.co", usuario="pruebas", clave="password")
    monkeypatch.setitem(modalidades.MODALIDADES, "externo", ModalidadExterna(fabrica_cliente=lambda _e: ClienteTusdatos(
        sandbox, transporte=externo.simulador.transporte, dormir=lambda _s: None, metricas=lambda *_: None)))
    otra = crear(externo, valor="112").json()
    assert otra["consulta_id"] != real and otra["reutilizada"] is False


def test_el_grupo_no_reutiliza_consultas_de_otro_ambiente(externo, monkeypatch):
    individual = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    pasar_a_servicio_real(externo, monkeypatch)
    respuesta = externo.cliente.post(f"/api/expedientes/{externo.expediente}/consultas-listas/grupos",
                                     headers={"Idempotency-Key": "grupo-otro-ambiente"}).json()
    representante = next(c for c in respuesta["consultas"] if c["sujeto_rol"] == "REPRESENTANTE")
    assert representante["consulta_id"] != individual and representante["reutilizada"] is False


def test_consulta_del_sandbox_sin_lanzar_no_se_envia_al_servicio_real(externo, monkeypatch):
    consulta_id = crear(externo, valor="112").json()["consulta_id"]
    pasar_a_servicio_real(externo, monkeypatch)  # el cambio llega antes de que el trabajador la tome
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "FALLIDA" and consulta["error"]["codigo"] == "AMBIENTE_PROVEEDOR_CAMBIADO"
    assert consulta["error"]["mensaje"].startswith("La consulta se pidió con Tusdatos en otro ambiente")
    assert consulta["ambiente_proveedor"] == "sandbox"
    assert lanzamientos(externo) == []  # no se gastó crédito en el servicio real


def test_consulta_del_sandbox_ya_lanzada_queda_indeterminada_sin_preguntar_al_servicio_real(externo, monkeypatch):
    consulta_id = crear(externo, valor="112").json()["consulta_id"]
    externo.trabajador.ejecutar_uno()  # lanza en el sandbox y queda esperando el resultado
    assert progreso(externo, consulta_id).etapa == "ESPERANDO" and len(lanzamientos(externo)) == 1
    pasar_a_servicio_real(externo, monkeypatch)
    antes = len(externo.simulador.peticiones)
    procesar(externo)
    consulta = detalle(externo, consulta_id)
    assert consulta["estado_ejecucion"] == "INDETERMINADA" and consulta["error"]["codigo"] == "AMBIENTE_PROVEEDOR_CAMBIADO"
    assert externo.simulador.peticiones[antes:] == []  # su jobid no existe en el servicio real


def test_la_recuperacion_no_pide_al_servicio_real_lo_que_falto_en_el_sandbox(externo, monkeypatch):
    externo.simulador.extras[("GET", f"/api/v2/report_pdf/{REPORTE_CC}")] = httpx.Response(404)
    consulta_id = crear(externo, valor="111").json()["consulta_id"]
    procesar(externo)
    assert "PDF_PROVEEDOR_NO_DISPONIBLE" in eventos(externo, consulta_id)
    pasar_a_servicio_real(externo, monkeypatch)
    antes = len(externo.simulador.peticiones)
    for minutos in (11, 60, 4 * 60):
        revisar(externo, minutos)
    assert externo.simulador.peticiones[antes:] == []
    assert "PDF_PROVEEDOR" not in {e["tipo"] for e in detalle(externo, consulta_id)["evidencias"]}


def texto_constancia(e, consulta_id):
    import io
    from pypdf import PdfReader
    constancia = next(ev for ev in detalle(e, consulta_id)["evidencias"] if ev["tipo"] == "INFORME_INTERNO")
    contenido = e.cliente.get(f"/api/consultas-listas/{consulta_id}/evidencias/{constancia['id']}").content
    return " ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(contenido)).pages)


def test_la_constancia_del_sandbox_dice_que_es_una_consulta_de_prueba(externo):
    consulta_id = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    texto = texto_constancia(externo, consulta_id)
    assert "CONSULTA DE PRUEBA" in texto and "no sirve como evidencia de cumplimiento" in texto
    assert "Ambiente de Tusdatos Pruebas (sandbox): resultado de ejemplo" in texto


def test_la_constancia_del_servicio_real_no_lleva_el_aviso_de_prueba(produccion):
    consulta_id = crear(produccion, valor="112").json()["consulta_id"]
    procesar(produccion)
    texto = texto_constancia(produccion, consulta_id)
    assert "CONSULTA DE PRUEBA" not in texto and "Ambiente de Tusdatos Servicio real" in texto


# ── Validación de la recuperación: sin duplicados, sin crédito y con el historial intacto ──

def consultas_en_base(e):
    with e.sesiones() as sesion:
        return sesion.scalar(select(func.count()).select_from(ConsultaLista))


def peticiones_que_cobran(e):
    """Lo único que gasta crédito en Tusdatos es lanzar una consulta."""
    return [p for p in e.simulador.peticiones if p.url.path.rstrip("/") == "/api/launch"]


def cerrar_parcial_con_registros(e):
    """CC 111 con Procuraduría pendiente: el resto de fuentes ya trae registros revisables."""
    completo = e.simulador.lecturas[f"/api/report_json/{REPORTE_CC}"]["json"]
    parcial = {**json.loads(json.dumps(completo)), "errores": ["procuraduria"]}
    e.simulador.extras[("GET", f"/api/report_json/{REPORTE_CC}")] = httpx.Response(200, json=parcial)
    consulta_id = crear(e, valor="111").json()["consulta_id"]
    procesar(e)
    assert detalle(e, consulta_id)["estado_ejecucion"] == "PARCIAL"
    return consulta_id, completo


def test_validacion_dos_trabajadores_a_la_vez_admiten_una_sola_actualizacion(externo):
    import threading
    original = cerrar_con_fuentes_fallidas(externo)
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CON_ERROR}")] = reporte_grabado(externo, REPORTE_CC)
    externo.reloj[0] += timedelta(minutes=61)
    trabajadores = [externo.trabajador] + [TrabajadorListas(externo.sesiones, externo.trabajador.politica, externo.custodia,
                                                            reloj=lambda: externo.reloj[0]) for _ in range(3)]
    barrera = threading.Barrier(len(trabajadores))

    def revisar_a_la_vez(t):
        barrera.wait()
        t.revisar_pendientes()
    hilos = [threading.Thread(target=revisar_a_la_vez, args=(t,)) for t in trabajadores]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    for t in trabajadores:  # y otra vuelta de cada uno con el mismo reloj
        t.revisar_pendientes()
    assert len(recargas_de(externo, original)) == 1 and consultas_en_base(externo) == 2
    assert eventos(externo, original).count("SEGUIMIENTO_FUENTES_REVISADO") == 1


def test_validacion_turnos_sin_novedades_no_crean_consultas(produccion):
    original = cerrar_con_fuentes_fallidas(produccion)
    produccion.simulador.extras[("GET", "/api/v1/sources/status")] = estado_fuentes(
        procuraduria="source_down", policia="source_down", ofac="source_down")
    antes = consultas_en_base(produccion)
    for _ in range(8 * 24):  # 8 días, revisando cada hora
        revisar(produccion, 60)
    assert consultas_en_base(produccion) == antes and recargas_de(produccion, original) == []


def test_validacion_todo_el_ciclo_gasta_un_solo_credito(externo):
    original, completo = cerrar_parcial_con_registros(externo)
    # Quien consulta de nuevo mientras está pendiente recibe la misma consulta, sin lanzar.
    assert crear(externo, valor="111").json() == {**crear(externo, valor="111").json(), "consulta_id": original}
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CC}")] = httpx.Response(200, json=completo)
    revisar(externo, 61)
    [actualizacion] = recargas_de(externo, original)
    # Mientras la actualización está en curso o ya cerró, también se entrega esa, sin lanzar.
    assert crear(externo, valor="111").json()["consulta_id"] == actualizacion
    procesar(externo)
    assert crear(externo, valor="111").json()["consulta_id"] == actualizacion
    for _ in range(8):
        revisar(externo, 24 * 60)
        procesar(externo)
    assert len(peticiones_que_cobran(externo)) == 1


def test_validacion_la_consulta_fallida_en_seguimiento_se_reutiliza_sin_cobrar(externo):
    # Todas las fuentes pendientes: Tusdatos las recargará; otra consulta del usuario gastaría otro crédito.
    original = cerrar_con_fuentes_fallidas(externo)
    respuesta = crear(externo, valor="113").json()
    assert respuesta["consulta_id"] == original and respuesta["reutilizada"] is True
    assert len(peticiones_que_cobran(externo)) == 1


def test_validacion_el_historial_de_la_consulta_original_no_cambia(externo):
    original, completo = cerrar_parcial_con_registros(externo)
    registro = next(r for f in detalle(externo, original)["fuentes"] for r in f["registros"])
    revision = externo.cliente.post(f"/api/consultas-listas/{original}/revisiones", json={
        "resultado": "DESCARTADA", "justificacion": "Homónimo", "coincidencia_id": registro["id"]},
        headers={"Authorization": f"Bearer {externo.token('listas_revisor')}"})
    assert revision.status_code == 201, revision.text
    antes = externo.cliente.get(f"/api/consultas-listas/{original}").json()
    constancia = next(e for e in antes["consulta"]["evidencias"] if e["tipo"] == "INFORME_INTERNO")
    pdf_antes = externo.cliente.get(f"/api/consultas-listas/{original}/evidencias/{constancia['id']}").content
    eventos_antes = eventos(externo, original)
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CC}")] = httpx.Response(200, json=completo)
    revisar(externo, 61)
    [actualizacion] = recargas_de(externo, original)
    procesar(externo)
    despues = externo.cliente.get(f"/api/consultas-listas/{original}").json()
    assert despues["consulta"] == antes["consulta"] and despues["revisiones"] == antes["revisiones"]
    assert externo.cliente.get(f"/api/consultas-listas/{original}/evidencias/{constancia['id']}").content == pdf_antes
    nueva = externo.cliente.get(f"/api/consultas-listas/{actualizacion}").json()
    assert nueva["revisiones"] == []  # lo nuevo se revisa en la actualización
    assert "HALLAZGO_NUEVO_POR_RECARGA" in {a["codigo"] for a in nueva["consulta"]["avisos"]}
    historial = externo.cliente.get(f"/api/expedientes/{externo.expediente}/consultas-listas").json()["consultas"]
    assert [(c["consulta_id"], c["recupera"]) for c in historial] == [(actualizacion, original), (original, None)]
    # Los eventos son solo de inserción: lo anterior queda igual y solo se suma la constancia del
    # enlace y de cada turno (EVIDENCIA_LEIDA es la segunda descarga de la constancia, hecha por la prueba).
    eventos_despues = eventos(externo, original)
    assert eventos_despues[:len(eventos_antes)] == eventos_antes
    assert set(eventos_despues[len(eventos_antes):]) <= {
        "SEGUIMIENTO_FUENTES_REVISADO", "RECUPERACION_PROGRAMADA", "EVIDENCIA_PROVEEDOR_REINTENTADA", "EVIDENCIA_LEIDA"}


def test_validacion_si_la_recarga_falla_se_sigue_leyendo_el_reporte(externo, monkeypatch):
    # /api/retry rechazado (el sandbox responde 404) no debe impedir ver lo que Tusdatos completa después solo.
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    original = cerrar_con_fuentes_fallidas(externo, httpx.Response(404, json={"detail": "Not Found"}))
    cierre = externo.reloj[0]
    pasar_las_72_horas(externo)
    [recarga] = [reintentar(externo, original).json()["consulta_id"]]
    procesar(externo)
    assert detalle(externo, recarga)["error"]["codigo"] == "RECARGA_NO_ADMITIDA_PROVEEDOR"
    externo.simulador.extras[("GET", f"/api/report_json/{REPORTE_CON_ERROR}")] = reporte_grabado(externo, REPORTE_CC)
    seguir(externo, 2 * 24, paso=60, desde=cierre)
    todas = recargas_de(externo, original) + [c for r in recargas_de(externo, original) for c in recargas_de(externo, r)]
    completadas = [c for c in todas if detalle(externo, c)["estado_ejecucion"] == "COMPLETADA"]
    assert len(completadas) == 1 and len(peticiones_que_cobran(externo)) == 1
    assert len(recargas_pedidas(externo)) == 1  # la del botón; el sistema no pidió otra


# ── «Reintentar fuentes pendientes» desde el portal ──────────────────────────

def reintentar(e, consulta_id, clave=None, token=None):
    encabezados = {"Idempotency-Key": clave or str(uuid4()), **({"Authorization": f"Bearer {token}"} if token else {})}
    respuesta = e.cliente.post(f"/api/consultas-listas/{consulta_id}/reintento-fuentes", headers=encabezados)
    alinear_reloj(e)
    return respuesta


def estado_reintento(e, consulta_id):
    return e.cliente.get(f"/api/consultas-listas/{consulta_id}").json()["reintento_fuentes"]


def api_con_el_reloj_de_la_prueba(e, monkeypatch):
    """La API usa la hora real; para simular el paso de las horas, que use el mismo reloj que el trabajador."""
    from infrastructure.persistencia.repositorios.consultas_listas import RepositorioConsultasListas
    from services.listas.servicio_comun import ServicioComunListas
    monkeypatch.setattr(ServicioComunListas, "_repositorio", lambda self, sesiones: RepositorioConsultasListas(
        sesiones, self.politica, self.custodia, self.puede_acceder_expediente, self.puede_acceder_consulta,
        self._sin_archivos, reloj=lambda: e.reloj[0]))


def pasar_las_72_horas(e):
    """Sin correr el seguimiento: así no hay recargas automáticas que se crucen con la prueba."""
    e.reloj[0] += timedelta(hours=72, minutes=1)


def test_durante_las_primeras_72_horas_no_se_puede_reintentar(externo, monkeypatch):
    """Tusdatos recarga sola las primeras 72 horas: el botón aparece deshabilitado y el servidor
    rechaza la petición (decisión del 2026-12-02)."""
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    original = cerrar_con_fuentes_fallidas(externo)
    estado = estado_reintento(externo, original)
    assert estado["disponible"] is False and "está reintentando estas fuentes por su cuenta cada 15 minutos" in estado["motivo"]
    with externo.sesiones() as sesion:
        cierre = sesion.get(ConsultaLista, UUID(original)).finalizada_en
    assert datetime.fromisoformat(estado["recarga_proveedor_hasta"]) == cierre + timedelta(hours=72)
    externo.reloj[0] = cierre + timedelta(hours=71, minutes=59)
    respuesta = reintentar(externo, original)
    assert respuesta.status_code == 409 and "cada 15 minutos" in respuesta.json()["detail"]
    assert recargas_de(externo, original) == [] and recargas_pedidas(externo) == []
    externo.reloj[0] = cierre + timedelta(hours=72)
    assert estado_reintento(externo, original)["disponible"] is True


def test_reintentar_fuentes_pendientes_recarga_sin_consulta_nueva_desde_la_hora_72(externo, monkeypatch):
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    original = cerrar_con_fuentes_fallidas(externo, httpx.Response(200, json={"jobid": JOB_CON_HALLAZGO}))
    assert externo.cliente.get("/api/listas/disponibilidad").json()["reintentar_fuentes"] is True
    pasar_las_72_horas(externo)
    estado = estado_reintento(externo, original)
    assert estado["disponible"] is True and estado["motivo"] is None
    assert estado["recargas_pedidas"] == 0 and estado["recarga_disponible_desde"] is not None
    assert "Procuraduría" in " ".join(estado["fuentes_pendientes"])
    respuesta = reintentar(externo, original)
    assert respuesta.status_code == 202, respuesta.text
    recarga = respuesta.json()["consulta_id"]
    procesar(externo)
    consulta = detalle(externo, recarga)
    assert consulta["estado_ejecucion"] == "COMPLETADA" and consulta["conclusion_busqueda"] == "CON_CANDIDATOS"
    aviso = next(a["descripcion"] for a in consulta["avisos"] if a["codigo"] == "RECUPERACION_AUTOMATICA")
    assert aviso.startswith(f"Recarga pedida desde el portal de la consulta {original}: se pidió")
    # Sin crédito: /api/retry sobre el mismo reporte, ningún lanzamiento nuevo.
    assert len(lanzamientos(externo)) == 1 and len(recargas_pedidas(externo)) == 1
    assert recargas_pedidas(externo)[0].url.path == f"/api/retry/{REPORTE_CON_ERROR}"
    # Queda a nombre de quien la pidió; la original no cambia.
    with externo.sesiones() as sesion:
        fila = sesion.get(ConsultaLista, UUID(recarga))
        assert fila.actor_sujeto == "persona-local" and str(fila.consulta_previa_id) == original
    assert detalle(externo, original)["estado_ejecucion"] == "FALLIDA"
    historial = {c["consulta_id"]: c for c in externo.cliente.get(
        f"/api/expedientes/{externo.expediente}/consultas-listas").json()["consultas"]}
    assert historial[recarga]["actualizacion"] == "recarga" and historial[recarga]["recarga_pedida_en_portal"] is True
    assert historial[original]["recarga_pedida_en_portal"] is False
    # Completa: ya no hay nada que reintentar; en la original se indica que siga la más reciente.
    assert estado_reintento(externo, recarga) is None
    assert estado_reintento(externo, original)["disponible"] is False
    assert reintentar(externo, original).status_code == 409


def test_reintentar_con_la_misma_clave_devuelve_la_misma_recarga(externo, monkeypatch):
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    original = cerrar_con_fuentes_fallidas(externo)
    pasar_las_72_horas(externo)
    primera = reintentar(externo, original, clave="reintento-1")
    assert primera.status_code == 202, primera.text
    assert reintentar(externo, original, clave="reintento-1").json()["consulta_id"] == primera.json()["consulta_id"]
    # Otra petición mientras la recarga sigue en curso: no se admite una segunda.
    otra = reintentar(externo, original, clave="reintento-2")
    assert otra.status_code == 409 and "en curso" in otra.json()["detail"]
    assert recargas_de(externo, original) == [primera.json()["consulta_id"]]


def test_sin_maximo_pero_con_30_minutos_entre_recargas_de_la_misma_persona(externo, monkeypatch):
    """Decisión del 2026-12-02: sin máximo de recargas; entre dos de la misma persona consultada, 30
    minutos. Una persona no bloquea a otra del mismo expediente."""
    api_con_el_reloj_de_la_prueba(externo, monkeypatch)
    ana = cerrar_con_fuentes_fallidas(externo)                       # CC 113
    otra = crear(externo, valor="114").json()["consulta_id"]          # otra persona, también con fuentes pendientes
    procesar(externo)
    assert detalle(externo, otra)["estado_ejecucion"] == "FALLIDA"
    pasar_las_72_horas(externo)
    for numero in range(1, 6):  # cinco recargas de Ana, cada 30 minutos: ninguna se rechaza por cantidad
        assert reintentar(externo, cadena_de(externo, ana)[-1]).status_code == 202, numero
        procesar(externo)
        rechazada = reintentar(externo, cadena_de(externo, ana)[-1])  # enseguida: debe esperar
        assert rechazada.status_code == 409 and "podrá pedir otra desde" in rechazada.json()["detail"]
        if numero == 1:  # la otra persona no espera por Ana
            assert reintentar(externo, otra).status_code == 202
            procesar(externo)
        externo.reloj[0] += timedelta(minutes=30)
    assert estado_reintento(externo, cadena_de(externo, ana)[-1])["recargas_pedidas"] == 5
    assert len(recargas_pedidas(externo)) == 6 and len(lanzamientos(externo)) == 2
    origenes = {manifiesto(externo, c)["recupera"]["origen"] for c in cadena_de(externo, ana)[1:]}
    assert origenes == {"portal"}


def test_sin_fuentes_pendientes_o_sin_permiso_no_se_reintenta(externo):
    completa = crear(externo, valor="112").json()["consulta_id"]
    procesar(externo)
    assert estado_reintento(externo, completa) is None
    assert reintentar(externo, completa).status_code == 409
    pendiente = cerrar_con_fuentes_fallidas(externo)
    # Solo consulta y ver resultados (rol heredado de operador): no puede pedir recargas.
    operador = externo.token("listas_operador", acceso=())
    assert reintentar(externo, pendiente, token=operador).status_code == 403
    # Acceso del otro tipo de contraparte: la consulta no existe para esa persona.
    proveedores = externo.token("listas_revisor", acceso=("acceso_proveedores",))
    assert reintentar(externo, pendiente, token=proveedores).status_code == 404
    assert recargas_de(externo, pendiente) == [] and recargas_pedidas(externo) == []


def test_no_se_reintenta_una_consulta_hecha_en_otro_ambiente(externo, monkeypatch):
    prueba = cerrar_con_fuentes_fallidas(externo)
    pasar_a_servicio_real(externo, monkeypatch)
    estado = estado_reintento(externo, prueba)
    assert estado["disponible"] is False and "otro ambiente" in estado["motivo"]
    assert reintentar(externo, prueba).status_code == 409 and recargas_pedidas(externo) == []


# ── El mismo NIT escrito de distintas formas ─────────────────────────────────

def test_el_nit_con_o_sin_digito_de_verificacion_reutiliza_la_misma_consulta(externo):
    """Caso visto en staging el 2026-12-01: «900000152-1» y luego «900000152» en el mismo expediente
    lanzaron dos consultas (con el servicio real, dos créditos). Ahora es el mismo documento."""
    primera = crear(externo, tipo="NIT", valor="900000152-1").json()
    procesar(externo)
    for forma in ("900000152", "900.000.152", "900.000.152-1"):
        otra = crear(externo, tipo="NIT", valor=forma).json()
        assert otra["consulta_id"] == primera["consulta_id"] and otra["reutilizada"] is True, forma
    assert len(lanzamientos(externo)) == 1
    assert json.loads(lanzamientos(externo)[0].content)["doc"] == "900000152"
    # El historial muestra el número como se envió, no como se escribió.
    historial = externo.cliente.get(f"/api/expedientes/{externo.expediente}/consultas-listas").json()["consultas"]
    assert [c["documento"] for c in historial] == ["NIT 900000152"]


# ── Historial de eventos en las consultas indeterminadas ─────────────────────

def test_la_consulta_indeterminada_muestra_su_historial_de_eventos(externo):
    """Sin resultado ni constancia, el historial es lo que cuenta qué pasó: si alcanzó a enviarse a
    Tusdatos (y gastar un crédito) y con qué código terminó."""
    consulta_id = crear(externo, tipo="CE", valor="960696", fecha_expedicion="2001-11-01").json()["consulta_id"]
    procesar(externo)
    detalle_completo = externo.cliente.get(f"/api/consultas-listas/{consulta_id}").json()
    assert detalle_completo["consulta"]["estado_ejecucion"] == "INDETERMINADA"
    eventos = detalle_completo["eventos"]
    assert [e["tipo"] for e in eventos] == ["ADMITIDA", "LANZAMIENTO_EXTERNO", "FALLO_TECNICO"]
    # El mismo código con que terminó la consulta (con estas respuestas grabadas, el trabajo vence en Tusdatos).
    codigo = detalle_completo["consulta"]["error"]["codigo"]
    assert codigo and eventos[-1]["datos"] == [f"Código: {codigo}"] and "consume el crédito" in eventos[1]["descripcion"]
    assert [e["creado_en"] for e in eventos] == sorted(e["creado_en"] for e in eventos)


def test_las_consultas_que_no_son_indeterminadas_no_cambian(externo):
    completa = crear(externo, valor="112").json()["consulta_id"]
    sin_autorizacion = crear(externo, valor="128").json()["consulta_id"]
    procesar(externo)
    for consulta_id, estado in ((completa, "COMPLETADA"), (sin_autorizacion, "FALLIDA")):
        respuesta = externo.cliente.get(f"/api/consultas-listas/{consulta_id}").json()
        assert respuesta["consulta"]["estado_ejecucion"] == estado and respuesta["eventos"] is None
