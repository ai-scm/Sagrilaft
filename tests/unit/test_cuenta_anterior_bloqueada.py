"""El código nuevo nunca debe actuar sobre la cuenta anterior de AWS (874641912777).

Usa los nombres de Blend: si corriera allá, crearía un segundo staging o producción al lado
de los que siguen en esa cuenta. El staging que sigue allá se opera con el código de la
etiqueta git cuenta-anterior. Las pruebas corren los scripts en un proceso aparte, sin
credenciales, y todas se detienen antes de llamar a AWS.
"""
from pathlib import Path
import importlib.util
import json
import subprocess
import sys

RAIZ = Path(__file__).resolve().parents[2]
CUENTA_ANTERIOR = "874641912777"


def correr(script: Path, *args: str, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = {"PATH": "/usr/bin:/bin", "AWS_CONFIG_FILE": "/dev/null", "AWS_SHARED_CREDENTIALS_FILE": "/dev/null",
           **(env_extra or {})}
    return subprocess.run([sys.executable, str(script), *args], cwd=RAIZ, env=env,
                          capture_output=True, text=True, timeout=60)


def test_despliegue_rechaza_cuenta_anterior(tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"environment": "staging", "account": CUENTA_ANTERIOR}))
    r = correr(RAIZ / "scripts/despliegue/deploy_release.py", "--plan", str(plan),
               "--environment", "staging", "--evidence-dir", str(tmp_path / "evidencia"))
    assert r.returncode == 1 and "es la anterior" in r.stdout


def test_publicador_rechaza_cuenta_anterior(tmp_path):
    r = correr(RAIZ / "scripts/despliegue/build_and_push_ecr_images.py", "--environment", "staging",
               "--account", CUENTA_ANTERIOR, "--manifest", str(tmp_path / "m.json"))
    assert r.returncode == 1 and "es la anterior" in r.stderr


def test_secretos_rechaza_cuenta_anterior():
    r = correr(RAIZ / "scripts/aws/sync_aws_runtime_assets.py", "--apply", "--expected-account", CUENTA_ANTERIOR)
    assert r.returncode == 2 and "es la anterior" in r.stderr


def test_migraciones_rechazan_cuenta_anterior():
    cuenta = CUENTA_ANTERIOR
    variables = {
        "AWS_ACCOUNT_ID": cuenta, "AWS_REGION": "us-east-1", "ECS_CLUSTER_NAME": "c",
        "ECS_MIGRATION_TASK_DEFINITION_ARN": f"arn:aws:ecs:us-east-1:{cuenta}:task-definition/m:1",
        "ECS_SECURITY_GROUP_ID": "sg-1", "ECS_PRIVATE_SUBNET_IDS": "subnet-1",
        "ECS_MIGRATION_EXPECTED_IMAGE": f"{cuenta}.dkr.ecr.us-east-1.amazonaws.com/r:t",
        "ECS_MIGRATION_EXPECTED_DIGEST": "sha256:" + "0" * 64, "ECS_MIGRATION_CLIENT_TOKEN": "t",
    }
    r = correr(RAIZ / "scripts/despliegue/run_ecs_migration.py", env_extra=variables)
    assert r.returncode == 1 and "es la anterior" in r.stderr


def test_etiquetado_y_encendido_revisan_la_cuenta():
    # Los dos piden la cuenta a AWS antes de actuar; aquí se revisa que comparen contra la anterior.
    assert "if cuenta == CUENTA_ANTERIOR:" in (RAIZ / "scripts/aws/etiquetar_fuera_de_cdk.py").read_text()
    texto = (RAIZ / "scripts/aws/staging_encendido.sh").read_text()
    assert "CUENTA_ANTERIOR=874641912777" in texto
    assert '= "$CUENTA_ANTERIOR" ]' in texto


def test_misma_cuenta_anterior_en_python_y_en_la_infraestructura():
    spec = importlib.util.spec_from_file_location("nomenclatura_blend_t", RAIZ / "scripts/despliegue/nomenclatura_blend.py")
    nb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nb)
    assert nb.CUENTA_ANTERIOR == CUENTA_ANTERIOR
    assert f"CUENTA_ANTERIOR = '{CUENTA_ANTERIOR}'" in (RAIZ / "infra/sagrilaft/lib/deployment-constants.ts").read_text()
