# Pipeline de producción (cuenta nueva)

CI/CD de SAGRILAFT en la cuenta 703552289794 con **CodePipeline + CodeBuild**. Reemplaza
el despliegue manual para producción; la revisión de código de GitHub Actions (`ci.yml`)
se queda para los PR de `dev`.

## Cómo funciona

Un push a la rama que vigila el pipeline dispara:

1. **Fuente** — GitHub (repo `ai-scm/Sagrilaft`) por la conexión de CodeStar.
2. **Construir** — un solo proyecto `bld-prod-sagrilaft-build` (`FASE=construir`): pruebas,
   compila el frontend, construye y sube las imágenes a ECR y arma el plan. Si el commit ya
   tiene imágenes (repos inmutables), las reutiliza y no las vuelve a subir.
3. **AprobarInstalacion** — aprobación manual antes de tocar producción.
4. **Desplegar** — el mismo proyecto (`FASE=desplegar`) llama a `scripts/despliegue/deploy_release.py --execute`
   tal cual: candado, preparar, migración, activar, smoke automático y cierre (suelta el
   candado). En prod el smoke es automático (`smoke_readonly.py`); no hay validación manual.

Las imágenes base de Docker Hub y el cambio de los Dockerfile a `public.ecr.aws` se harán
aparte, en una rama hacia dev con prueba en staging (no van en esta rama).

## Antes de la primera instalación

El pipeline lee el ARN del certificado desde un parámetro de SSM. **Antes del primer
despliegue**, alguien (Cloud o nosotros con permiso) debe crearlo, una sola vez, con el ARN
del certificado que Cloud emite en la cuenta nueva:

- **Parámetro:** `/bld/prod/sagrilaft/cicd/certificate_arn`
- **Valor:** el ARN del certificado de ACM (cuenta 703552289794, us-east-1) para
  `forms-sagrilaft`, `sagrilaft` y `login-sagrilaft`.

El rol de CodeBuild ya puede leer `/bld/prod/sagrilaft/*`, así que no hace falta ningún
permiso nuevo. La zona `ia.blend360.com` **no** se pasa por su ID: el stack no crea
registros en Route 53, solo usa su nombre (fijo en el código).

## Alertas

- **Canal técnico** (pipeline y AWS): topic `bld-prod-sagrilaft-monitor-2`, correo de
  `ALERTAS_PIPELINE_EMAIL` (fijo, de Bryan). Lo usa la alarma `FailedBuilds` del build.
- **Canal de la aplicación**: topic `bld-prod-sagrilaft-monitor`, correo de `ALERTAS_CORTE`.
  Cambiarlo no afecta al canal técnico.

## Soltar el candado (si un despliegue se cuelga)

El candado vive en el bucket de almacenamiento, clave `_deployment/bld-prod-sagrilaft.lock`.
Si una fase Desplegar se cuelga y lo deja puesto:

```bash
# 1. Ver el ETag actual (confirmar que no hay un despliegue sano en curso).
aws s3api head-object --bucket bld-prod-sagrilaft-storage \
  --key _deployment/bld-prod-sagrilaft.lock \
  --expected-bucket-owner 703552289794 --query ETag --output text

# 2. Borrarlo solo con ese ETag (así no se pisa un candado nuevo).
aws s3api delete-object --bucket bld-prod-sagrilaft-storage \
  --key _deployment/bld-prod-sagrilaft.lock \
  --if-match '"<ETAG>"' --expected-bucket-owner 703552289794
```

## Volver a la versión anterior

No hay rollback automático (a propósito). Para volver: lanzar el pipeline de nuevo sobre
el commit anterior (el que corría antes), o re-desplegar ese tag con `deploy_release.py`
usando un plan cuyo `candidate_tag` sea el tag anterior. La base no se revierte sola: las
migraciones son compatibles hacia adelante y RDS guarda copias automáticas (14 días + PITR).
