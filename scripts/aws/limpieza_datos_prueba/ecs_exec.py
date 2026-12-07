"""ECS Exec sin DescribeTasks: llama ExecuteCommand y entrega la sesión al plugin.
Uso: python ecs_exec.py <cluster> <service-substr> <container> '<comando>'"""
import json, subprocess, sys
import boto3

cluster, servicio, contenedor, comando = sys.argv[1:5]
region = "us-east-1"
ecs = boto3.client("ecs", region_name=region)
svc = next(s for s in ecs.list_services(cluster=cluster)["serviceArns"] if servicio in s)
tarea = ecs.list_tasks(cluster=cluster, serviceName=svc.split("/")[-1])["taskArns"][0]
r = ecs.execute_command(cluster=cluster, task=tarea, container=contenedor, interactive=True, command=comando)
sesion = r["session"]
objetivo = {"Target": f"ecs:{cluster}_{tarea.split('/')[-1]}"}
sys.exit(subprocess.call(["session-manager-plugin", json.dumps(sesion), region, "StartSession", "",
                          json.dumps(objetivo), f"https://ssm.{region}.amazonaws.com"]))
