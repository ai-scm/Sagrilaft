"""ECS Exec sin DescribeTasks: llama ExecuteCommand y entrega la sesión al plugin.
Uso: python ecs_exec.py <cluster> <service-substr> <container> '<comando>' [--confirmo-prod]

Abrir una sesión en un clúster que no sea de staging (producción, o un nombre que no se
reconoce) exige --confirmo-prod. Así una limpieza no llega a producción por un error al
escribir el clúster. En staging funciona igual que siempre."""
import json, re, subprocess, sys

USO = "Uso: python ecs_exec.py <cluster> <service-substr> <container> '<comando>' [--confirmo-prod]"


def es_staging(cluster: str) -> bool:
    """sagrilaft-staging (cuenta anterior) o bld-stag-sagrilaft-ecs (cuenta nueva)."""
    return re.search(r"(^|-)(staging|stag)(-|$)", cluster) is not None


def revisar(argumentos: list[str]) -> tuple[str, str, str, str]:
    confirmo_prod = "--confirmo-prod" in argumentos
    resto = [a for a in argumentos if a != "--confirmo-prod"]
    if len(resto) != 4:
        sys.exit(USO)
    cluster = resto[0]
    if not es_staging(cluster) and not confirmo_prod:
        sys.exit(f"DETENIDO: '{cluster}' no es un clúster de staging. Si de verdad es producción, "
                 "repetir con --confirmo-prod. No se abrió ninguna sesión.")
    return resto[0], resto[1], resto[2], resto[3]


def main() -> int:
    cluster, servicio, contenedor, comando = revisar(sys.argv[1:])
    import boto3

    region = "us-east-1"
    ecs = boto3.client("ecs", region_name=region)
    svc = next(s for s in ecs.list_services(cluster=cluster)["serviceArns"] if servicio in s)
    tarea = ecs.list_tasks(cluster=cluster, serviceName=svc.split("/")[-1])["taskArns"][0]
    r = ecs.execute_command(cluster=cluster, task=tarea, container=contenedor, interactive=True, command=comando)
    sesion = r["session"]
    objetivo = {"Target": f"ecs:{cluster}_{tarea.split('/')[-1]}"}
    return subprocess.call(["session-manager-plugin", json.dumps(sesion), region, "StartSession", "",
                            json.dumps(objetivo), f"https://ssm.{region}.amazonaws.com"])


if __name__ == "__main__":
    sys.exit(main())
