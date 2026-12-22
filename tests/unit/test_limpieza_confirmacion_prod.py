"""La limpieza de datos de prueba no debe poder borrar producción por accidente.

Dos barreras, cada una suficiente por sí sola:
- ecs_exec.py no abre sesión en un clúster que no sea de staging sin --confirmo-prod.
- limpieza.py, dentro del contenedor, no borra fuera de staging sin --confirmo-prod.
En staging todo sigue igual que antes. Ninguna prueba llama a AWS ni a una base.
"""
from pathlib import Path
import importlib.util
import subprocess
import sys

import pytest

CARPETA = Path(__file__).resolve().parents[2] / "scripts/aws/limpieza_datos_prueba"

_spec = importlib.util.spec_from_file_location("ecs_exec_limpieza", CARPETA / "ecs_exec.py")
ecs_exec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ecs_exec)

COMANDO = ["BackendService", "backend", "python /tmp/lp.py ejecutar"]


@pytest.mark.parametrize("cluster", ["sagrilaft-staging", "bld-stag-sagrilaft-ecs"])
def test_staging_abre_sesion_sin_confirmar(cluster):
    assert ecs_exec.revisar([cluster, *COMANDO]) == (cluster, *COMANDO)


@pytest.mark.parametrize("cluster", ["sagrilaft-prod", "bld-prod-sagrilaft-ecs", "sagrilaft-produccion", "otro"])
def test_produccion_o_desconocido_exige_confirmar(cluster):
    with pytest.raises(SystemExit) as salida:
        ecs_exec.revisar([cluster, *COMANDO])
    assert "DETENIDO" in str(salida.value)


def test_produccion_confirmada_abre_sesion():
    assert ecs_exec.revisar(["bld-prod-sagrilaft-ecs", *COMANDO, "--confirmo-prod"])[0] == "bld-prod-sagrilaft-ecs"


def test_argumentos_incompletos():
    with pytest.raises(SystemExit) as salida:
        ecs_exec.revisar(["sagrilaft-staging", "BackendService"])
    assert "Uso:" in str(salida.value)


def limpiar(app_env: str | None, *args: str) -> subprocess.CompletedProcess:
    # Sin variables de la base: si el script pasa la confirmación, falla al buscarlas (KeyError)
    # antes de conectarse. Eso prueba que pasó, sin tocar nada.
    env = {"PATH": "/usr/bin:/bin"}
    if app_env is not None:
        env["APP_ENV"] = app_env
    return subprocess.run([sys.executable, str(CARPETA / "limpieza.py"), *args],
                          env=env, capture_output=True, text=True, timeout=60)


@pytest.mark.parametrize("app_env", ["production", "", None])
def test_borrar_fuera_de_staging_sin_confirmar_se_detiene(app_env):
    r = limpiar(app_env, "ejecutar")
    assert r.returncode != 0 and "DETENIDO" in r.stderr
    assert "KeyError" not in r.stderr  # se detuvo antes de leer credenciales


@pytest.mark.parametrize("app_env,args", [
    ("staging", ["ejecutar"]),                     # staging: igual que siempre
    ("staging", ["ensayo"]),
    ("production", ["ensayo"]),                    # el ensayo deshace todo
    ("production", ["ejecutar", "--confirmo-prod"]),
])
def test_pasa_la_confirmacion(app_env, args):
    r = limpiar(app_env, *args)
    assert "DETENIDO" not in r.stderr
    assert "KeyError" in r.stderr and "DB_USER" in r.stderr


def test_modo_invalido():
    r = limpiar("staging", "borrar")
    assert r.returncode != 0 and "Uso:" in r.stderr
