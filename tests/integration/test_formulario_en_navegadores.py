"""El formulario público en navegadores reales, contra el backend real.

Recorre en cada navegador: ingreso con código y PIN, cookie HttpOnly, subida de un
documento desde la pantalla, recarga, dos formularios a la vez, salir, enlace de un solo
uso, renovación por actividad, aviso de vencimiento, envío y descarga del PDF. Además
comprueba que el navegador manda Origin en cada petición que cambia algo y que ninguna
recibe 403 (que la revisión de Origin no bloquea a usuarios legítimos).

Necesita Node y los navegadores de Playwright, por eso no corre por defecto. Ejemplo:

    SAGRILAFT_NAVEGADORES=chromium,chrome,firefox,webkit,iphone pytest tests/integration/test_formulario_en_navegadores.py

Valores: chromium, chrome (Google Chrome instalado), msedge (Microsoft Edge instalado),
firefox, webkit (el motor de Safari) e iphone (WebKit con pantalla y agente de iPhone).

Si el equipo no tiene las bibliotecas de WebKit, se puede usar la imagen oficial de
Playwright (misma versión que frontend/package.json) y apuntar a ella:

    docker run --rm --network host --init mcr.microsoft.com/playwright:v1.63.0-noble \\
        npx -y playwright@1.63.0 run-server --port 3123 --host 127.0.0.1
    PLAYWRIGHT_SERVIDOR=ws://127.0.0.1:3123/ SAGRILAFT_NAVEGADORES=webkit,iphone pytest ...
"""
import dataclasses
import json
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path

import pytest

from infrastructure.persistencia.models import DocumentoAdjunto, Formulario
from main import app as aplicacion_sagrilaft
from soporte.accesos import crear_acceso_manual
from soporte.base_datos import usar_una_sesion_por_peticion
from soporte.documentos import subir_documentos_requeridos
from soporte.formularios import formulario_minimo_juridica_para_envio

pytestmark = pytest.mark.integration

RAIZ = Path(__file__).resolve().parents[2]
NAVEGADORES = [n.strip() for n in os.getenv("SAGRILAFT_NAVEGADORES", "").split(",") if n.strip()]


def _puerto_libre() -> int:
    with socket.socket() as conexion:
        conexion.bind(("127.0.0.1", 0))
        return conexion.getsockname()[1]


def _preparar_accesos(cliente_api) -> dict:
    """a y b: para ingresar con código y PIN; c: para el enlace; d: listo para enviar."""
    a = crear_acceso_manual(cliente_api, ingresar_con_pin=False)
    b = crear_acceso_manual(cliente_api, ingresar_con_pin=False,
                            correo_destinatario="otra@contraparte.com", razon_social="Otra SAS")
    c = crear_acceso_manual(cliente_api, ingresar_con_pin=False,
                            correo_destinatario="tercera@contraparte.com", razon_social="Tercera SAS")
    d = crear_acceso_manual(cliente_api, correo_destinatario="cuarta@contraparte.com", razon_social="Cuarta SAS")
    guardado = cliente_api.put(f"/api/formularios/{d['formulario_id']}", json=formulario_minimo_juridica_para_envio())
    assert guardado.status_code == 200, guardado.text
    subir_documentos_requeridos(cliente_api, d["formulario_id"])
    campos = ("formulario_id", "codigo_peticion", "pin", "token_diligenciamiento")
    return {nombre: {k: acceso[k] for k in campos} for nombre, acceso in zip("abcd", (a, b, c, d))}


@pytest.mark.skipif(not NAVEGADORES, reason="Defina SAGRILAFT_NAVEGADORES (p. ej. chromium,firefox,webkit) para probar en navegadores reales.")
@pytest.mark.parametrize("navegador", NAVEGADORES or ["ninguno"])
def test_formulario_en_navegador_real(cliente_api, tmp_path, navegador):
    # El navegador manda peticiones a la vez: una sesión de base de datos por petición.
    motor, Sesiones = usar_una_sesion_por_peticion(tmp_path)
    puerto = _puerto_libre()
    origen = f"http://127.0.0.1:{puerto}"
    config = aplicacion_sagrilaft.state.config
    # El formulario corre en Vite (otro puerto): ese es el Origin que manda el navegador.
    aplicacion_sagrilaft.state.config = dataclasses.replace(config, frontend_urls=[*config.frontend_urls, origen])

    accesos = _preparar_accesos(cliente_api)
    entorno = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(Path.home()),
               "VITE_BACKEND_URL": str(cliente_api.base_url).rstrip("/")}
    with (tmp_path / "vite.log").open("w") as salida_vite:
        vite = subprocess.Popen(
            ["node", str(RAIZ / "frontend/node_modules/vite/bin/vite.js"), "--host", "127.0.0.1",
             "--port", str(puerto), "--strictPort"],
            cwd=RAIZ / "frontend/apps/formulario-publico", env=entorno, stdout=salida_vite, stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(200):
                try:
                    with urllib.request.urlopen(origen, timeout=0.3):
                        break
                except OSError:
                    time.sleep(0.1)
            parametros = tmp_path / "navegador.json"
            resultado = tmp_path / "resultado.json"
            parametros.write_text(json.dumps({"url": origen, "navegador": navegador, "accesos": accesos,
                                              "resultado": str(resultado)}))
            parametros.chmod(0o600)
            ejecucion = subprocess.run(["node", str(RAIZ / "tests/navegador_formulario/flujo.mjs"), str(parametros)],
                                       capture_output=True, text=True, timeout=240)
            if resultado.exists() and os.getenv("SAGRILAFT_NAVEGADORES_RESULTADOS"):
                destino = Path(os.environ["SAGRILAFT_NAVEGADORES_RESULTADOS"])
                destino.mkdir(parents=True, exist_ok=True)
                (destino / f"{navegador}.json").write_text(resultado.read_text())
            assert ejecucion.returncode == 0, ejecucion.stdout + ejecucion.stderr
        finally:
            vite.terminate()
            vite.wait(timeout=10)

    # Lo que hizo el navegador quedó en el backend.
    with Sesiones() as sesion:
        assert sesion.query(DocumentoAdjunto).filter_by(formulario_id=accesos["a"]["formulario_id"]).count() >= 1
        assert sesion.get(Formulario, accesos["d"]["formulario_id"]).estado == "enviado"
    motor.dispose()
