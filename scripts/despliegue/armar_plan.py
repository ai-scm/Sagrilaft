#!/usr/bin/env python3
"""Arma el plan que recibe deploy_release.py, a partir del manifiesto de imágenes.

Lo usa la fase «construir» del pipeline (buildspec.yml). Toma del manifiesto el commit
candidato, la cuenta, la región y los digests; consulta en ECS el tag que corre hoy
(previous_tag); calcula el head de Alembic sin tocar AWS (expected_head); y completa el
contexto CDK de producción. Modo producción: smoke_mode=automatic con smoke_readonly.py.

No usa AWS más que para leer el servicio del backend y, si hace falta, un marcador del
último head en el bucket de almacenamiento. No modifica nada.

NOTA: este script todavía no se ha ejecutado contra la cuenta nueva; necesita una prueba
en seco real (previous_tag y previous_revisions salen de AWS).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
COMPONENTS = ("backend", "formulario-publico", "portal-interno", "keycloak")

# Dominios fijos de producción (los mismos del comando synth:prod de infra/sagrilaft).
DOMINIOS_PROD = {
    "hostedZoneName": "ia.blend360.com",
    "domainName": "forms-sagrilaft.ia.blend360.com",
    "portalDomainName": "sagrilaft.ia.blend360.com",
    "keycloakDomainName": "login-sagrilaft.ia.blend360.com",
}


def fallar(mensaje: str) -> None:
    print(f"ERROR: {mensaje}", file=sys.stderr)
    raise SystemExit(1)


def aws_json(service: str, operation: str, *args: str, region: str):
    salida = subprocess.run(
        ["aws", service, operation, *args, "--region", region, "--output", "json", "--no-cli-pager"],
        cwd=ROOT, text=True, capture_output=True,
    )
    if salida.returncode:
        fallar(f"AWS {service}/{operation} falló: {salida.stderr.strip()}")
    return json.loads(salida.stdout)


def salidas_stack(nombre_stack: str, region: str) -> dict:
    datos = aws_json("cloudformation", "describe-stacks", "--stack-name", nombre_stack, region=region)
    pares = datos["Stacks"][0].get("Outputs", [])
    return {p["OutputKey"]: p["OutputValue"] for p in pares}


def tag_actual_backend(region: str) -> str:
    """Lee en ECS el tag de imagen que corre hoy el backend: es el previous_tag."""
    salidas = salidas_stack("bld-prod-sagrilaft", region)
    cluster = salidas["EcsClusterName"]
    servicio = salidas["EcsBackendServiceName"]
    datos = aws_json("ecs", "describe-services", "--cluster", cluster, "--services", servicio, region=region)
    servicios = datos.get("services", [])
    if len(servicios) != 1:
        fallar("No se pudo leer el servicio del backend en ECS")
    task_def = servicios[0]["taskDefinition"]
    definicion = aws_json("ecs", "describe-task-definition", "--task-definition", task_def, region=region)
    imagen = definicion["taskDefinition"]["containerDefinitions"][0]["image"]
    tag = imagen.rsplit(":", 1)[-1]
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", tag):
        fallar(f"Tag actual del backend inválido: {tag}")
    return tag


def head_alembic() -> str:
    """Head de las migraciones del código candidato. No toca la base de datos."""
    salida = subprocess.run(
        ["alembic", "-c", "alembic.ini", "heads"],
        cwd=BACKEND, text=True, capture_output=True,
    )
    if salida.returncode:
        fallar(f"No se pudo leer el head de Alembic: {salida.stderr.strip()}")
    heads = [linea.split()[0] for linea in salida.stdout.splitlines() if linea.strip()]
    if len(heads) != 1 or not re.fullmatch(r"[A-Za-z0-9_]+", heads[0]):
        fallar(f"Se esperaba un único head de Alembic; se obtuvo: {heads}")
    return heads[0]


def revisiones_previas(args, region: str) -> list[str]:
    """Revisión que tiene hoy la base de datos (previous_revisions).

    En producción la deja escrita el despliegue anterior en un marcador del bucket de
    almacenamiento. Se puede forzar con --previous-revisions (p. ej. en el primer despliegue).
    """
    if args.previous_revisions is not None:
        valor = args.previous_revisions.strip()
        return [valor] if valor else []
    bucket = f"bld-prod-sagrilaft-storage"
    objeto = subprocess.run(
        ["aws", "s3", "cp", f"s3://{bucket}/_deployment/ultimo-head", "-", "--region", region],
        cwd=ROOT, text=True, capture_output=True,
    )
    if objeto.returncode:
        fallar("No hay marcador de head previo en el bucket; pasar --previous-revisions en el primer despliegue")
    valor = objeto.stdout.strip()
    if not re.fullmatch(r"[A-Za-z0-9_]+", valor):
        fallar(f"Marcador de head previo inválido: {valor}")
    return [valor]


def main() -> None:
    parser = argparse.ArgumentParser(description="Arma el plan de despliegue para deploy_release.py")
    parser.add_argument("--manifest", required=True, help="Manifiesto de build_and_push_ecr_images.py")
    parser.add_argument("--environment", choices=("prod",), required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--out", required=True, help="Ruta del plan a escribir (no sobrescribe)")
    parser.add_argument("--sns-alertas", required=True, help="Correo del canal de la aplicación (ALERTAS_CORTE)")
    parser.add_argument("--previous-revisions", default=None, help="Forzar la revisión previa de la base de datos")
    args = parser.parse_args()

    manifiesto = json.loads(Path(args.manifest).read_text())
    if not manifiesto.get("complete"):
        fallar("El manifiesto no está completo; revisar el build de imágenes")
    account = manifiesto["account"]
    tag = manifiesto["tag"]
    digests = {nombre: manifiesto["images"][nombre]["digest"] for nombre in COMPONENTS}

    # El stack solo usa el certificado (listener del ALB). No usa el ID de la zona: crea
    # cero registros en Route 53. Por eso aquí solo se exige CERTIFICATE_ARN.
    certificado = os.environ.get("CERTIFICATE_ARN", "").strip()
    if not certificado:
        fallar("Definir CERTIFICATE_ARN en el entorno del build (lo emite Cloud en la cuenta nueva)")

    plan = {
        "environment": "prod",
        "account": account,
        "region": args.region,
        "mode": "compatible",
        "previous_tag": tag_actual_backend(args.region),
        "candidate_tag": tag,
        "desired_count": 1,
        "expected_head": head_alembic(),
        "previous_revisions": revisiones_previas(args, args.region),
        "digests": digests,
        "context": {
            **DOMINIOS_PROD,
            "certificateArn": certificado,
            "bedrockModelId": "amazon.nova-pro-v1:0",
            "zohoSecretYaExiste": False,
            "proveedorListasCautela": "deshabilitado",
            "habilitarNatEgress": True,
            "snsAlertasSub": args.sns_alertas,
        },
        "smoke_command": [
            "python3", "scripts/despliegue/smoke_readonly.py",
            "--environment", "prod", "--sha", tag,
            "--forms-domain", DOMINIOS_PROD["domainName"],
            "--portal-domain", DOMINIOS_PROD["portalDomainName"],
            "--keycloak-domain", DOMINIOS_PROD["keycloakDomainName"],
        ],
    }

    destino = Path(args.out)
    with destino.open("x") as flujo:  # Nunca sobrescribir un plan previo.
        json.dump(plan, flujo, indent=2)
        flujo.write("\n")
    print(f"Plan escrito en {destino}")


if __name__ == "__main__":
    main()
