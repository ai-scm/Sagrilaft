"""Durante el traslado conviven dos juegos de herramientas que no deben mezclarse.

- scripts/cuenta_anterior: copia temporal, SOLO para el staging de la cuenta anterior.
- scripts/despliegue y scripts/aws: cuenta nueva; nunca deben actuar sobre la anterior.

Las pruebas corren los scripts como los corre una persona (proceso aparte), porque los dos
juegos tienen módulos con el mismo nombre. Todas se detienen antes de llamar a AWS.
Ver docs/produccion/despliegue/TRANSICION_CUENTA_ANTERIOR.md
"""
from pathlib import Path
import json
import subprocess
import sys

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ANTERIOR_DIR = RAIZ / "scripts" / "cuenta_anterior"
CUENTA_ANTERIOR = "874641912777"
# Número inventado, no es la cuenta nueva real: representa cualquier cuenta distinta de la
# anterior, que la copia tiene que rechazar.
CUENTA_NUEVA = "111111111111"

sys.path.insert(0, str(ANTERIOR_DIR))
import cuenta_anterior  # noqa: E402

sys.path.remove(str(ANTERIOR_DIR))


def correr(script: Path, *args: str) -> subprocess.CompletedProcess:
    # Sin credenciales: si algo llegara a llamar a AWS, fallaría en vez de actuar.
    env = {"PATH": "/usr/bin:/bin", "AWS_CONFIG_FILE": "/dev/null", "AWS_SHARED_CREDENTIALS_FILE": "/dev/null"}
    return subprocess.run([sys.executable, str(script), *args], cwd=RAIZ, env=env,
                          capture_output=True, text=True, timeout=60)


def plan(tmp_path: Path, environment: str, account: str) -> Path:
    ruta = tmp_path / "plan.json"
    ruta.write_text(json.dumps({"environment": environment, "account": account}))
    return ruta


# --- Copia de la cuenta anterior: solo staging, solo la 874 ---

def test_alcance_acepta_solo_staging_de_la_cuenta_anterior():
    cuenta_anterior.exigir_alcance("staging", CUENTA_ANTERIOR)
    for ambiente, cuenta in (("prod", CUENTA_ANTERIOR), ("staging", CUENTA_NUEVA), ("staging", None)):
        with pytest.raises(cuenta_anterior.FueraDeAlcance):
            cuenta_anterior.exigir_alcance(ambiente, cuenta)


@pytest.mark.parametrize("environment,account,mensaje", [
    ("prod", CUENTA_ANTERIOR, "solo manejan staging"),
    ("staging", CUENTA_NUEVA, "Cuenta bloqueada"),
])
def test_despliegue_anterior_rechaza_prod_y_cuenta_nueva(tmp_path, environment, account, mensaje):
    r = correr(ANTERIOR_DIR / "deploy_release.py", "--plan", str(plan(tmp_path, environment, account)),
               "--environment", "staging", "--evidence-dir", str(tmp_path / "evidencia"))
    assert r.returncode == 1
    assert mensaje in r.stdout


def test_despliegue_anterior_no_ofrece_prod(tmp_path):
    r = correr(ANTERIOR_DIR / "deploy_release.py", "--plan", str(plan(tmp_path, "prod", CUENTA_ANTERIOR)),
               "--environment", "prod", "--evidence-dir", str(tmp_path / "evidencia"))
    assert r.returncode == 2 and "invalid choice" in r.stderr


def test_publicador_anterior_rechaza_cuenta_nueva(tmp_path):
    r = correr(ANTERIOR_DIR / "build_and_push_ecr_images.py", "--environment", "staging",
               "--account", CUENTA_NUEVA, "--manifest", str(tmp_path / "m.json"))
    assert r.returncode == 1 and "Cuenta bloqueada" in r.stderr


def test_publicador_anterior_no_ofrece_prod(tmp_path):
    r = correr(ANTERIOR_DIR / "build_and_push_ecr_images.py", "--environment", "prod",
               "--account", CUENTA_ANTERIOR, "--manifest", str(tmp_path / "m.json"))
    assert r.returncode == 2 and "invalid choice" in r.stderr


def test_secretos_anterior_rechaza_cuenta_nueva():
    r = correr(ANTERIOR_DIR / "sync_aws_runtime_assets.py", "--apply", "--expected-account", CUENTA_NUEVA)
    assert r.returncode != 0 and "Cuenta bloqueada" in r.stderr


def test_encendido_anterior_revisa_la_cuenta():
    texto = (ANTERIOR_DIR / "staging_encendido.sh").read_text()
    assert "CUENTA_ANTERIOR=874641912777" in texto
    assert '[ "$CUENTA_ACTIVA" != "$CUENTA_ANTERIOR" ]' in texto
    assert "CLUSTER=sagrilaft-staging" in texto


def test_copia_anterior_usa_su_propia_infraestructura():
    texto = (ANTERIOR_DIR / "deploy_release.py").read_text()
    assert 'INFRA = ROOT / "infra/sagrilaft-cuenta-anterior"' in texto
    assert '"SagrilaftStack-" + plan["environment"]' in texto
    assert "scripts/despliegue/" not in texto


# --- Herramientas nuevas: nunca la cuenta anterior ---

def test_despliegue_nuevo_rechaza_cuenta_anterior(tmp_path):
    r = correr(RAIZ / "scripts/despliegue/deploy_release.py", "--plan",
               str(plan(tmp_path, "staging", CUENTA_ANTERIOR)), "--environment", "staging",
               "--evidence-dir", str(tmp_path / "evidencia"))
    assert r.returncode == 1 and "es la anterior" in r.stdout


def test_publicador_nuevo_rechaza_cuenta_anterior(tmp_path):
    r = correr(RAIZ / "scripts/despliegue/build_and_push_ecr_images.py", "--environment", "staging",
               "--account", CUENTA_ANTERIOR, "--manifest", str(tmp_path / "m.json"))
    assert r.returncode == 1 and "es la anterior" in r.stderr


def test_secretos_nuevo_rechaza_cuenta_anterior():
    r = correr(RAIZ / "scripts/aws/sync_aws_runtime_assets.py", "--apply", "--expected-account", CUENTA_ANTERIOR)
    assert r.returncode == 2 and "es la anterior" in r.stderr


def test_etiquetado_y_encendido_nuevos_rechazan_cuenta_anterior():
    assert "if cuenta == CUENTA_ANTERIOR:" in (RAIZ / "scripts/aws/etiquetar_fuera_de_cdk.py").read_text()
    texto = (RAIZ / "scripts/aws/staging_encendido.sh").read_text()
    assert "CUENTA_ANTERIOR=874641912777" in texto and "CLUSTER=\"$PREFIJO-ecs\"" in texto


def test_misma_cuenta_anterior_en_todas_partes():
    import importlib.util
    spec = importlib.util.spec_from_file_location("nomenclatura_blend_t", RAIZ / "scripts/despliegue/nomenclatura_blend.py")
    nb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nb)
    assert nb.CUENTA_ANTERIOR == cuenta_anterior.CUENTA_ANTERIOR == CUENTA_ANTERIOR
    assert f"CUENTA_ANTERIOR = '{CUENTA_ANTERIOR}'" in (RAIZ / "infra/sagrilaft/lib/deployment-constants.ts").read_text()
    assert f"CUENTA_ANTERIOR = '{CUENTA_ANTERIOR}'" in (RAIZ / "infra/sagrilaft-cuenta-anterior/bin/app.ts").read_text()


# --- Migraciones: se pueden lanzar sueltas, así que también revisan la cuenta ---

def _variables_migracion(cuenta: str) -> dict[str, str]:
    return {
        "AWS_ACCOUNT_ID": cuenta, "AWS_REGION": "us-east-1", "ECS_CLUSTER_NAME": "c",
        "ECS_MIGRATION_TASK_DEFINITION_ARN": f"arn:aws:ecs:us-east-1:{cuenta}:task-definition/m:1",
        "ECS_SECURITY_GROUP_ID": "sg-1", "ECS_PRIVATE_SUBNET_IDS": "subnet-1",
        "ECS_MIGRATION_EXPECTED_IMAGE": f"{cuenta}.dkr.ecr.us-east-1.amazonaws.com/r:t",
        "ECS_MIGRATION_EXPECTED_DIGEST": "sha256:" + "0" * 64, "ECS_MIGRATION_CLIENT_TOKEN": "t",
    }


def _migrar(script: Path, cuenta: str) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin", "AWS_CONFIG_FILE": "/dev/null",
           "AWS_SHARED_CREDENTIALS_FILE": "/dev/null", **_variables_migracion(cuenta)}
    return subprocess.run([sys.executable, str(script)], cwd=RAIZ, env=env,
                          capture_output=True, text=True, timeout=60)


def test_migracion_anterior_rechaza_cuenta_nueva():
    r = _migrar(ANTERIOR_DIR / "run_ecs_migration.py", CUENTA_NUEVA)
    assert r.returncode == 1 and "Cuenta bloqueada" in r.stderr


def test_migracion_nueva_rechaza_cuenta_anterior():
    r = _migrar(RAIZ / "scripts/despliegue/run_ecs_migration.py", CUENTA_ANTERIOR)
    assert r.returncode == 1 and "es la anterior" in r.stderr
