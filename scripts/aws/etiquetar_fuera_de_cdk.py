#!/usr/bin/env python3
"""Etiqueta los recursos de SAGRILAFT que no crea CDK.

Aplica la política de etiquetado de Blend (docs/produccion/configuracion/ETIQUETADO_AWS.md)
a lo que el despliegue no puede etiquetar porque lo crea AWS por su cuenta o una persona:

  - alarmas TargetTracking-* del escalado automático del backend  -> api / autoescalado
  - zona privada <clúster>.local de Cloud Map                       -> ecs
  - copias manuales de la base del ambiente                         -> db / manual

El grupo de logs de Container Insights ya no está aquí: lo crea el código antes que el
clúster, con sus etiquetas (infra/sagrilaft/lib/constructs/ecs-fargate.ts).

Es para la cuenta nueva (nombres bld-<ambiente>-sagrilaft-*). Los recursos de la cuenta
anterior conservan sus etiquetas viejas hasta que se retiren y este script no los toca.

Qué hace y qué no:
  - Solo AGREGA o corrige las etiquetas de Blend. No borra etiquetas, no modifica ni
    elimina recursos.
  - Nunca toca recursos que crea CloudFormation (esos los etiqueta CDK).
  - Se puede repetir: lo que ya está bien se salta. Conviene correrlo después de cada
    despliegue, porque AWS vuelve a crear las alarmas del escalado.

Modo por defecto: simulación (solo lee AWS y muestra qué haría).
Para escribir: --apply --expected-account <cuenta>. En prod además --confirmo-prod.

Ejemplo:
  python3 scripts/aws/etiquetar_fuera_de_cdk.py --env prod --profile <perfil> \\
    --proyecto <código del Maestro de proyecto>
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

from pathlib import Path

import boto3

# Mismas reglas de nombres que el despliegue (scripts/despliegue/nomenclatura_blend.py).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "despliegue"))
from nomenclatura_blend import (  # noqa: E402
    APLICACION, CLIENTE, CUENTA_ANTERIOR, MENSAJE_CUENTA_ANTERIOR, SIGLAS_AMBIENTE, nombre)

REGION = "us-east-1"
MARCA_CFN = "aws:cloudformation:stack-name"
PROYECTO_PENDIENTE = "PENDIENTE"
CLAVES = ("Name", "Env", "Client", "App", "Component", "BLEND:ProjectId", "ManagedBy")


@dataclass
class Recurso:
    tipo: str
    nombre: str
    actuales: dict[str, str]
    deseadas: dict[str, str]
    aplicar: Callable[[dict[str, str]], None] = field(repr=False)

    def faltantes(self) -> dict[str, str]:
        return {k: v for k, v in self.deseadas.items() if self.actuales.get(k) != v}


def etiquetas(env: str, proyecto: str, componente: str, nombre_recurso: str,
              administrado: str | None) -> dict[str, str]:
    t = {
        "Name": nombre_recurso,
        "Env": SIGLAS_AMBIENTE[env],
        "Client": CLIENTE.upper(),
        "App": APLICACION.upper(),
        "Component": componente,
        "BLEND:ProjectId": proyecto,
    }
    if administrado:
        t["ManagedBy"] = administrado
    return t


def a_lista(t: dict[str, str]) -> list[dict[str, str]]:
    return [{"Key": k, "Value": v} for k, v in t.items()]


def de_lista(tags: list[dict[str, str]]) -> dict[str, str]:
    return {x["Key"]: x["Value"] for x in tags}


def alarmas(s, env: str, proyecto: str) -> list[Recurso]:
    cw = s.client("cloudwatch")
    # Las alarmas de CDK del backend ya usan api-1, api-2...: estas siguen la numeración
    # después de la última, para que ningún Name se repita entre alarmas.
    usados = [
        int(a["AlarmName"].rsplit("-", 1)[1])
        for pagina in cw.get_paginator("describe_alarms").paginate(AlarmNamePrefix=f"{nombre(env, 'api')}-")
        for a in pagina["MetricAlarms"]
        if a["AlarmName"].rsplit("-", 1)[1].isdigit()
    ]
    siguiente = max(usados, default=0) + 1
    prefijo = f"TargetTracking-service/{nombre(env, 'ecs')}/{nombre(env, 'api')}"
    encontradas = sorted(
        (a for pagina in cw.get_paginator("describe_alarms").paginate(AlarmNamePrefix=prefijo)
         for a in pagina["MetricAlarms"]),
        key=lambda a: a["AlarmName"],
    )
    salida = []
    for i, a in enumerate(encontradas):
        arn = a["AlarmArn"]
        actuales = de_lista(cw.list_tags_for_resource(ResourceARN=arn)["Tags"])
        # Si ya tiene un Name de SAGRILAFT, se conserva: no se renumera en cada corrida.
        nombre_alarma = actuales.get("Name") if actuales.get("Name", "").startswith(nombre(env, "api")) \
            else nombre(env, "api", siguiente + i)
        salida.append(Recurso(
            "alarma del escalado", a["AlarmName"], actuales,
            etiquetas(env, proyecto, "api", nombre_alarma, "autoescalado"),
            lambda t, arn=arn: cw.tag_resource(ResourceARN=arn, Tags=a_lista(t)),
        ))
    return salida


def snapshots(s, env: str, proyecto: str) -> list[Recurso]:
    rds = s.client("rds")
    base = nombre(env, "db")
    salida = []
    for pagina in rds.get_paginator("describe_db_snapshots").paginate(
            DBInstanceIdentifier=base, SnapshotType="manual"):
        for sn in pagina["DBSnapshots"]:
            arn = sn["DBSnapshotArn"]
            # El nombre de la copia ya sigue la política (bld-prod-sagrilaft-db-AAAAMMDD).
            salida.append(Recurso(
                "copia manual de la base", sn["DBSnapshotIdentifier"], de_lista(sn.get("TagList", [])),
                etiquetas(env, proyecto, "db", sn["DBSnapshotIdentifier"], "manual"),
                lambda t, arn=arn: rds.add_tags_to_resource(ResourceName=arn, Tags=a_lista(t)),
            ))
    return salida


def zona_cloud_map(s, env: str, proyecto: str) -> list[Recurso]:
    r53 = s.client("route53")
    zona = f"{nombre(env, 'ecs')}.local."
    salida = []
    for z in r53.list_hosted_zones_by_name(DNSName=zona)["HostedZones"]:
        if z["Name"] != zona or not z["Config"].get("PrivateZone"):
            continue
        zid = z["Id"].split("/")[-1]
        actuales = de_lista(r53.list_tags_for_resource(
            ResourceType="hostedzone", ResourceId=zid)["ResourceTagSet"]["Tags"])
        # La crea Cloud Map al crear el espacio de nombres: sin ManagedBy.
        salida.append(Recurso(
            "zona privada de Cloud Map", f"{zona} ({zid})", actuales,
            etiquetas(env, proyecto, "ecs", nombre(env, "ecs"), None),
            lambda t, zid=zid: r53.change_tags_for_resource(
                ResourceType="hostedzone", ResourceId=zid, AddTags=a_lista(t)),
        ))
    return salida


BUSQUEDAS = (alarmas, snapshots, zona_cloud_map)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", required=True, choices=sorted(SIGLAS_AMBIENTE))
    ap.add_argument("--profile", help="perfil de AWS CLI")
    ap.add_argument("--proyecto", default=PROYECTO_PENDIENTE,
                    help="código del proyecto en el Maestro de proyecto (etiqueta BLEND:ProjectId)")
    ap.add_argument("--apply", action="store_true", help="escribe las etiquetas (sin esto, simula)")
    ap.add_argument("--expected-account", help="obligatorio con --apply")
    ap.add_argument("--confirmo-prod", action="store_true", help="obligatorio con --apply en prod")
    ap.add_argument("--registro", help="archivo JSON con el antes y el después")
    args = ap.parse_args()

    if args.apply and not args.expected_account:
        ap.error("--apply exige --expected-account")
    if args.apply and args.env == "prod" and not args.confirmo_prod:
        ap.error("--apply en prod exige --confirmo-prod")

    s = boto3.Session(profile_name=args.profile, region_name=REGION)
    cuenta = s.client("sts").get_caller_identity()["Account"]
    if cuenta == CUENTA_ANTERIOR:
        print(MENSAJE_CUENTA_ANTERIOR)
        return 2
    if args.apply and cuenta != args.expected_account:
        print(f"Cuenta {cuenta} distinta de la esperada {args.expected_account}. No se hace nada.")
        return 2

    recursos = [r for buscar in BUSQUEDAS for r in buscar(s, args.env, args.proyecto)]
    modo = "APLICANDO" if args.apply else "SIMULACIÓN (no se escribe nada)"
    print(f"{modo} — cuenta {cuenta}, ambiente {args.env}, {len(recursos)} recursos encontrados\n")
    if args.proyecto == PROYECTO_PENDIENTE:
        print("Aviso: el código de proyecto sigue en PENDIENTE (use --proyecto cuando exista).\n")

    registro, pendientes = [], 0
    for r in recursos:
        faltan = r.faltantes()
        estado = "ya está bien" if not faltan else ("etiquetado" if args.apply else "se etiquetaría")
        print(f"[{estado}] {r.tipo}: {r.nombre}")
        if faltan:
            pendientes += 1
            for k, v in faltan.items():
                print(f"    {k}: {r.actuales.get(k, '—')} -> {v}")
            if args.apply:
                r.aplicar(faltan)
        registro.append({"tipo": r.tipo, "nombre": r.nombre,
                         "antes": {k: r.actuales.get(k) for k in CLAVES}, "agregadas": faltan})

    print(f"\n{pendientes} de {len(recursos)} recursos {'etiquetados' if args.apply else 'por etiquetar'}.")
    if args.registro:
        with open(args.registro, "w", encoding="utf-8") as f:
            json.dump({"fecha": datetime.now(timezone.utc).isoformat(), "cuenta": cuenta,
                       "ambiente": args.env, "aplicado": args.apply, "recursos": registro},
                      f, indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
