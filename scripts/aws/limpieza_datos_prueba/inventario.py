"""Inventario SOLO LECTURA: filas de tablas de prueba, Keycloak y catálogo; objetos y versiones S3."""
import os, sys, collections
sys.path.insert(0, os.getcwd())
from urllib.parse import quote
e = os.environ
e.setdefault("DATABASE_URL", f"postgresql+psycopg://{quote(e['DB_USER'])}:{quote(e['DB_PASSWORD'])}@{e['DATABASE_HOST']}:5432/{e['DATABASE_NAME']}")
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
CONSERVAR = "user_entity user_group_membership credential fuente_lista version_fuente registro_lista politica_listas alembic_version".split()

with engine.connect() as c:
    print("DB:", c.execute(text("select current_database(), current_user, version()")).first()[:2])
    print("alembic:", c.execute(text("select version_num from alembic_version")).scalar())
    for grupo, tablas in (("BORRAR", BORRAR), ("CONSERVAR", CONSERVAR)):
        print(f"-- {grupo}")
        for t in tablas:
            print(f"   {t:45s} {c.execute(text(f'select count(*) from {t}')).scalar()}")
    # Dependencias: FKs que apuntan a tablas a borrar desde tablas fuera de la lista
    fks = c.execute(text("""select conrelid::regclass::text, confrelid::regclass::text from pg_constraint
        where contype='f' and confrelid::regclass::text = any(:b) and not conrelid::regclass::text = any(:b)"""), {"b": BORRAR}).all()
    print("FKs externas hacia tablas a borrar:", fks or "ninguna")
    trg = c.execute(text("""select tgrelid::regclass::text, tgname from pg_trigger where not tgisinternal
        and (tgtype & 32) <> 0"""))  # TRUNCATE triggers
    print("Triggers de TRUNCATE:", trg.all() or "ninguno")
    own = c.execute(text("select count(*) from pg_tables where tablename = any(:b) and tableowner <> current_user"), {"b": BORRAR}).scalar()
    print("Tablas a borrar cuyo dueño no es el usuario actual:", own)

b = os.environ["S3_BUCKET"]
s3 = boto3.client("s3")
print("S3 versionado:", s3.get_bucket_versioning(Bucket=b).get("Status", "nunca"))
cnt = collections.Counter()
for p in s3.get_paginator("list_object_versions").paginate(Bucket=b):
    for v in p.get("Versions", []):
        cnt[(v["Key"].split("/")[0], "actual" if v["IsLatest"] else "vieja")] += 1
    for d in p.get("DeleteMarkers", []):
        cnt[(d["Key"].split("/")[0], "marca_borrado")] += 1
for k, n in sorted(cnt.items()):
    print(f"   S3 {k[0]:15s} {k[1]:14s} {n}")
