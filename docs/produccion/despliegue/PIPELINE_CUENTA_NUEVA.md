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

### Orden de preparación

1. **Ticket 1 (Cloud):** permission set, política de ejecución de CDK, los dos roles del
   pipeline y el usuario de correo `bld-prod-sagrilaft-smtp`.
2. **Nosotros:** con `politica_preparacion.json`, pedimos el certificado en ACM (cuenta
   nueva) y preparamos la identidad de correo en SES; guardamos el ARN del certificado en
   `/bld/prod/sagrilaft/cicd/certificate_arn`. De ambos pasos salen los registros DNS
   (validación del certificado y DKIM) que hay que crear en la zona compartida.
3. **Ticket 2 (Cloud - DNS):** que Cloud cree en `ia.blend360.com` los registros exactos
   que le pasemos: los CNAME de validación del certificado, los 3 CNAME de DKIM del correo
   y, cuando hagamos el corte, los 3 CNAME de los dominios hacia `AlbDns`.

## La primera instalación va a mano (no por el pipeline)

`deploy_release.py` es un **actualizador**: espera que el stack ya exista y que los servicios
estén corriendo la versión anterior (compara contra ella). En una cuenta nueva no hay nada
(ni stack, ni base, ni versión anterior), así que **la primera instalación se hace a mano**,
con la guía de despliegue local:

1. `cdk bootstrap` de la cuenta nueva (con la política del ticket).
2. **Crear los roles vinculados a servicio** (una sola vez, con `politica_preparacion`). En
   una cuenta nueva no existen, y CloudFormation (que despliega como el rol `cfn-exec`) no
   puede crearlos; sin ellos el primer `deploy:prod:bootstrap` falla al crear ECS, ELB, RDS
   o el autoescalado. Si alguno dice "already exists", está bien: ya estaba.
   ```
   aws iam create-service-linked-role --aws-service-name ecs.amazonaws.com
   aws iam create-service-linked-role --aws-service-name rds.amazonaws.com
   aws iam create-service-linked-role --aws-service-name elasticloadbalancing.amazonaws.com
   aws iam create-service-linked-role --aws-service-name ecs.application-autoscaling.amazonaws.com
   ```
3. `deploy:prod:bootstrap` (crea el stack con 0 copias) y los secretos manuales (Zoho, etc.).
4. Construir y subir las 4 imágenes a ECR.
5. `deploy:prod` con el `imageTag` del commit (sube las copias a 1) y correr la migración.
6. **Sembrar la nota de versión:** escribir en `_deployment/ultimo-head` (bucket
   `bld-prod-sagrilaft-storage`) el head de Alembic que quedó instalado. Desde ahí el
   pipeline ya puede encargarse de los despliegues siguientes.

A partir de la segunda versión, el pipeline hace todo solo.

### Secretos (Zoho, Tusdatos, SMTP)

CDK crea los 7 secretos vacíos o autogenerados (como en staging). **Después de la primera
instalación**, el operador carga a mano con `PutSecretValue` los valores de:
- **Zoho** (`/bld/prod/sagrilaft/zoho`): client_id, client_secret, refresh_token, webhook_secret.
- **Tusdatos** (`/bld/prod/sagrilaft/tusdatos`): token (o usuario y clave en sandbox).
- **SMTP** (`/bld/prod/sagrilaft/smtp`): usuario y clave que entregue Cloud.

`zohoSecretYaExiste` debe quedar en **`false` para siempre** en la cuenta nueva: así CDK
administra el secreto, igual que los demás. **Nunca** cambiarlo a `true`: eso sacaría el
secreto del stack y CloudFormation lo borraría. Todos los secretos tienen `RemovalPolicy.RETAIN`,
así que un `cdk destroy` no se los lleva.

## La nota de la versión de la base (`_deployment/ultimo-head`)

`armar_plan.py` lee `_deployment/ultimo-head` para el `previous_revisions` del plan (la
versión que la base tiene hoy). La fase **desplegar** del pipeline **escribe** esa nota, con
el head que quedó, **solo cuando el despliegue termina bien**.

Si un despliegue falla a mitad de camino, la nota **no** se actualiza: queda en la versión
anterior. Eso es seguro: el siguiente despliegue compara la versión real de la base contra
la nota y, si no coinciden (porque la base quedó a medias), **se detiene** en vez de instalar
encima. Hay que reconciliar a mano (no hay vuelta atrás automática).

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
