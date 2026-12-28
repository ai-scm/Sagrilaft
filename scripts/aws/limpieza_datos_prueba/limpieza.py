"""Limpieza de datos de prueba (P21). Corre DENTRO del contenedor backend (ECS Exec).
Uso: python limpieza.py ensayo|ejecutar [--confirmo-prod]
- Fuera de staging (APP_ENV distinto de "staging", incluido producción o sin valor), `ejecutar`
  exige --confirmo-prod. Sin eso se detiene antes de conectarse a la base. Staging no cambia.
- BD: TRUNCATE (lista cerrada, sin CASCADE) en una transacción; guarda que Keycloak/catálogo no cambien.
  ensayo => ROLLBACK. ejecutar => COMMIT.
- S3: borra TODAS las versiones y marcas de borrado bajo CLIENTES/, PROVEEDORES/, listas/custodia/, tmp/.
  Nunca toca _deployment/ (estado del orquestador de despliegues). ensayo => solo cuenta.
Orden: BD primero; si S3 falla quedan archivos huérfanos (inofensivos) y se puede repetir."""
import os, sys

# Primero la confirmación: antes de leer credenciales o conectarse a nada.
args = sys.argv[1:]
confirmo_prod = "--confirmo-prod" in args
args = [a for a in args if a != "--confirmo-prod"]
modo = args[0] if len(args) == 1 else ""
if modo not in ("ensayo", "ejecutar"):
    sys.exit("Uso: python limpieza.py ensayo|ejecutar [--confirmo-prod]")
ambiente = os.environ.get("APP_ENV", "")
if modo == "ejecutar" and ambiente != "staging" and not confirmo_prod:
    sys.exit(f"DETENIDO: el contenedor es de APP_ENV={ambiente or 'sin valor'}, no de staging. "
             "Borrar datos aquí exige --confirmo-prod. No se tocó nada.")

from urllib.parse import quote
e = os.environ
e.setdefault("DATABASE_URL", f"postgresql+psycopg://{quote(e['DB_USER'])}:{quote(e['DB_PASSWORD'])}@{e['DATABASE_HOST']}:5432/{e['DATABASE_NAME']}")
sys.path.insert(0, os.getcwd())
from sqlalchemy import text
from infrastructure.persistencia.database import engine
import boto3


BORRAR = """borrador_consulta coincidencia_lista consulta_fuente evento_consulta evidencia_consulta
hallazgo_proveedor progreso_consulta_externa revision_cumplimiento trabajo_consulta consulta_lista
grupo_consulta_lista accesos_manuales contactos documentos_adjuntos eventos_formulario
resultados_validacion formulario_alertas_inconsistencia formulario_accionistas
formulario_beneficiarios_finales formulario_clasificacion_tributaria formulario_cuentas_pago
formulario_junta_directiva formulario_persona_natural formulario_referencias_bancarias_declaradas
formulario_referencias_comerciales formulario_tipos_transaccion formularios""".split()
CONSERVAR = """user_entity user_group_membership credential user_role_mapping realm client keycloak_group
fuente_lista version_fuente registro_lista politica_listas alembic_version""".split()
PREFIJOS = ("CLIENTES/", "PROVEEDORES/", "listas/custodia/", "tmp/")

def contar(c, tablas):
    return {t: c.execute(text(f"select count(*) from {t}")).scalar() for t in tablas}

with engine.connect() as c:
    tx = c.begin()
    c.execute(text("set local lock_timeout = '10s'"))
    antes = contar(c, CONSERVAR)
    previo = contar(c, BORRAR)
    c.execute(text("TRUNCATE TABLE " + ", ".join(BORRAR) + " RESTART IDENTITY"))
    despues = contar(c, CONSERVAR)
    quedan = {t: n for t, n in contar(c, BORRAR).items() if n}
    if antes != despues or quedan:
        tx.rollback()
        sys.exit(f"ABORTADO: conservar cambió {antes} -> {despues}; quedan {quedan}")
    print("BD filas a borrar:", sum(previo.values()), "| formularios:", previo["formularios"],
          "| consultas:", previo["consulta_lista"])
    print("BD conservado intacto:", antes)
    if modo == "ejecutar":
        tx.commit(); print("BD: COMMIT")
    else:
        tx.rollback(); print("BD: ROLLBACK (ensayo)")

s3 = boto3.client("s3")
b = e["S3_BUCKET"]
total = 0
for pref in PREFIJOS:
    objs = []
    for p in s3.get_paginator("list_object_versions").paginate(Bucket=b, Prefix=pref):
        objs += [{"Key": v["Key"], "VersionId": v["VersionId"]} for v in p.get("Versions", []) + p.get("DeleteMarkers", [])]
    total += len(objs)
    print(f"S3 {pref:18s} {len(objs)} versiones/marcas")
    if modo == "ejecutar":
        for i in range(0, len(objs), 1000):
            r = s3.delete_objects(Bucket=b, Delete={"Objects": objs[i:i + 1000], "Quiet": True})
            if r.get("Errors"):
                sys.exit(f"Errores S3 en {pref}: {r['Errors'][:5]}")
restantes = sorted({o["Key"].split("/")[0] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=b) for o in p.get("Contents", [])})
print(f"S3 total {'borrado' if modo == 'ejecutar' else 'a borrar'}: {total} | prefijos actuales en el bucket: {restantes}")
