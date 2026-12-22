"""El backend llama a Bedrock con el rol de Bedrock si BEDROCK_ROLE_ARN está configurado.

Se prueba la forma oficial de boto3 (perfil con role_arn y credential_source = EcsContainer)
contra un servidor local que hace de dos cosas:
  - el contenedor de ECS, que entrega los permisos propios del backend;
  - STS, que entrega los permisos temporales del rol.

Sin esa variable (cuenta anterior y desarrollo local) sigue usando sus propios permisos.
El número de cuenta es ficticio (111111111111): el real no se publica en el repositorio.
"""

import json
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import pytest

from infrastructure.config.configuracion import AWSConfig
from infrastructure.ia.bedrock_extractor import ExtractorBedrock

ROL_FICTICIO = "arn:aws:iam::111111111111:role/bld-prod-sagrilaft-bedrock"
RUTA_PERMISOS_CONTENEDOR = "/permisos-contenedor"


def _fecha(vence_en: timedelta) -> str:
    return (datetime.now(timezone.utc) + vence_en).strftime("%Y-%m-%dT%H:%M:%SZ")


class _AwsLocal(BaseHTTPRequestHandler):
    """Contenedor de ECS (GET) y STS AssumeRole (POST)."""

    pedidos_sts: list = []
    respuestas_sts: list = []

    def do_GET(self):
        assert self.path == RUTA_PERMISOS_CONTENEDOR
        self._responder("application/json", json.dumps({
            "AccessKeyId": "clave-contenedor",
            "SecretAccessKey": "secreto-contenedor",
            "Token": "token-contenedor",
            "Expiration": _fecha(timedelta(hours=6)),
        }))

    def do_POST(self):
        cuerpo = self.rfile.read(int(self.headers["Content-Length"])).decode()
        pedido = {k: v[0] for k, v in parse_qs(cuerpo).items()}
        pedido["firmado_con"] = self.headers["Authorization"]
        self.pedidos_sts.append(pedido)
        clave, vence_en = self.respuestas_sts.pop(0)
        self._responder("text/xml", f"""<AssumeRoleResponse xmlns="https://sts.amazonaws.com/doc/2011-06-15/">
  <AssumeRoleResult>
    <Credentials>
      <AccessKeyId>{clave}</AccessKeyId>
      <SecretAccessKey>secreto-{clave}</SecretAccessKey>
      <SessionToken>token-{clave}</SessionToken>
      <Expiration>{_fecha(vence_en)}</Expiration>
    </Credentials>
    <AssumedRoleUser>
      <Arn>arn:aws:sts::111111111111:assumed-role/bld-prod-sagrilaft-bedrock/sagrilaft-backend</Arn>
      <AssumedRoleId>AROAFICTICIO:sagrilaft-backend</AssumedRoleId>
    </AssumedRoleUser>
  </AssumeRoleResult>
  <ResponseMetadata><RequestId>ficticio</RequestId></ResponseMetadata>
</AssumeRoleResponse>""")

    def _responder(self, tipo: str, cuerpo: str):
        datos = cuerpo.encode()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *args):
        pass


@pytest.fixture
def aws_local(monkeypatch):
    _AwsLocal.pedidos_sts = []
    _AwsLocal.respuestas_sts = []
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), _AwsLocal)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{servidor.server_address[1]}"

    for variable in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN",
                     "AWS_PROFILE", "AWS_CONTAINER_CREDENTIALS_RELATIVE_URI",
                     "AWS_CONTAINER_AUTHORIZATION_TOKEN"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", "/dev/null")
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", "/dev/null")
    monkeypatch.setenv("AWS_CONTAINER_CREDENTIALS_FULL_URI", url + RUTA_PERMISOS_CONTENEDOR)
    monkeypatch.setenv("AWS_ENDPOINT_URL_STS", url)
    yield _AwsLocal
    servidor.shutdown()
    servidor.server_close()


def _crear_extractor(**opciones) -> ExtractorBedrock:
    return ExtractorBedrock(region="us-east-1", modelo_id="amazon.nova-pro-v1:0", **opciones)


def _credenciales_de_bedrock(extractor: ExtractorBedrock):
    return extractor._cliente._request_signer._credentials.get_frozen_credentials()


def test_con_rol_llama_a_bedrock_con_los_permisos_del_rol(aws_local):
    aws_local.respuestas_sts.append(("clave-rol", timedelta(hours=1)))

    extractor = _crear_extractor(rol_arn=ROL_FICTICIO)
    assert aws_local.pedidos_sts == []  # no pide el rol al arrancar

    credenciales = _credenciales_de_bedrock(extractor)
    assert credenciales.access_key == "clave-rol"
    assert credenciales.token == "token-clave-rol"

    [pedido] = aws_local.pedidos_sts
    assert pedido["Action"] == "AssumeRole"
    assert pedido["RoleArn"] == ROL_FICTICIO
    assert pedido["RoleSessionName"] == "sagrilaft-backend"
    assert pedido["DurationSeconds"] == "3600"
    # El rol se pide con los permisos del contenedor (credential_source = EcsContainer).
    assert "Credential=clave-contenedor/" in pedido["firmado_con"]
    assert "/us-east-1/sts/" in pedido["firmado_con"]


def test_con_rol_renueva_los_permisos_antes_de_vencer(aws_local):
    aws_local.respuestas_sts += [("clave-por-vencer", timedelta(minutes=5)),
                                 ("clave-renovada", timedelta(hours=1))]
    extractor = _crear_extractor(rol_arn=ROL_FICTICIO)

    assert _credenciales_de_bedrock(extractor).access_key == "clave-por-vencer"
    assert _credenciales_de_bedrock(extractor).access_key == "clave-renovada"
    assert len(aws_local.pedidos_sts) == 2


def test_sin_rol_usa_los_permisos_propios_del_backend(aws_local):
    extractor = _crear_extractor()

    assert _credenciales_de_bedrock(extractor).access_key == "clave-contenedor"
    assert aws_local.pedidos_sts == []


def test_el_rol_no_cambia_los_permisos_de_los_demas_clientes(aws_local):
    import boto3

    aws_local.respuestas_sts.append(("clave-rol", timedelta(hours=1)))
    _crear_extractor(rol_arn=ROL_FICTICIO)

    otro_cliente = boto3.Session().client("s3", region_name="us-east-1")
    assert otro_cliente._request_signer._credentials.get_frozen_credentials().access_key == "clave-contenedor"


@pytest.mark.parametrize("valor", ["no-es-un-arn", ROL_FICTICIO + "\ncredential_source = Environment"])
def test_rechaza_un_rol_mal_escrito(aws_local, valor):
    with pytest.raises(ValueError, match="BEDROCK_ROLE_ARN"):
        _crear_extractor(rol_arn=valor)


def test_la_configuracion_lee_bedrock_role_arn(monkeypatch):
    monkeypatch.setenv("BEDROCK_ROLE_ARN", ROL_FICTICIO)
    assert AWSConfig().rol_arn == ROL_FICTICIO

    monkeypatch.delenv("BEDROCK_ROLE_ARN")
    assert AWSConfig().rol_arn == ""
