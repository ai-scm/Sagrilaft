# Guía de despliegue (staging y producción)

Cómo publicar una versión nueva y cómo cambiar la infraestructura de un ambiente que ya
existe, desde un computador. Si algo falla, ver el
[runbook](../../operacion/RUNBOOK_OPERATIVO.md#ecs).

**En pocas palabras.** Desplegar una versión es:

1. Construir y subir las 4 imágenes de la aplicación.
2. Llenar un plan con la configuración del despliegue.
3. Revisar ese plan sin cambiar nada.
4. Ejecutarlo: el script actualiza la base de datos, cambia los servicios a la versión nueva
   y comprueba que respondan.
5. Confirmar en la página de salud que corre la versión nueva y, en producción, crear su
   etiqueta de versión.

Si en la misma entrega hay cambios de infraestructura, esos van **primero**.

Hay dos tipos de despliegue y no se mezclan:

- **Release (código nuevo):** se publican las imágenes y `deploy_release.py` migra la
  base y actualiza los servicios. Pasos 1 a 4.
- **Cambio de infraestructura** (alarmas, parámetros, red, capacidad): `cdk deploy` con
  el contexto completo del ambiente. Ver [Cambios de infraestructura](#infraestructura).

`deploy_release.py` rechaza cualquier cambio que no sea de imagen. Por eso un cambio de
infraestructura va antes y por separado.

**Las cuatro imágenes van juntas.** Backend, formulario, portal y Keycloak usan el mismo
tag: el SHA completo del commit. Si se publica solo una y se despliega, ECS no encuentra
las otras tres, el despliegue falla con `CannotPullContainerError` y se revierte.

Todo se ejecuta desde la raíz del repositorio, con una sesión de AWS activa.

**Permisos.** Cuenta anterior: con `PS-SAGRILAFT-Deploy` (perfil `sagrilaft-vieja`) el equipo
publica imágenes y despliega staging. Cuenta nueva: sin permisos hasta que Cloud responda
#209804; allí desplegará CodePipeline ([P25](../PENDIENTES_PRODUCCION.md#p25)). Detalle en
[qué puede hacer hoy el rol](../configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo).

<a id="ci"></a>
## Qué hace el CI y qué no

El [CI](../../../.github/workflows/ci.yml) corre en cada PR y en cada push a `dev` o
`main`, y **solo revisa**: no entra a AWS, no publica imágenes y no despliega. No usa roles, variables
ni secretos de GitHub. Tiene cuatro revisiones:

| Revisión | Qué comprueba |
|---|---|
| Secretos (gitleaks) | Que no se haya subido una contraseña o llave en ningún commit |
| Backend | `pytest`, las plantillas `.env` (`validate_envs.py`) y, solo como aviso, librerías con fallas conocidas (`pip-audit`) |
| Frontend | Pruebas del formulario (`vitest`), que el formulario y el portal compilen y, como aviso, `npm audit` |
| Infraestructura | Tipos (`tsc`), pruebas de `infra/sagrilaft/test/` y que la plantilla de staging y la de producción se generen (`cdk synth` con valores ficticios y sin consultar AWS) |

Lo que el CI no hace se hace con esta guía: publicar imágenes (paso 1), desplegar (pasos 2
a 4) y revisar el `cdk diff` de un cambio de infraestructura contra AWS
([abajo](#infraestructura)). Quien cambie la infraestructura pega el resumen del diff en
el PR.

<a id="ramas"></a>
### Flujo de ramas

| Rama | Para qué |
|---|---|
| `feature/*` y `fix/*` | Donde se hace cada cambio. Salen de `dev` |
| `dev` | Integración: se juntan y se validan los cambios, en staging si hace falta |
| `main` | Estable: lo que se despliega en producción |

Todo llega por PR: de `feature/*` o `fix/*` a `dev`, y cuando está validado, un PR de
`dev` a `main`. Nadie sube directo a `dev` ni a `main`. Una rama se borra cuando su PR
se une.

Las releases de producción salen de `main`. Las de staging pueden salir de `dev` para
validar antes de pasar a `main`.

Está preparado, sin activar, un rol solo para publicar en staging desde GitHub
([`infra/sagrilaft/policies/github-staging/`](../../../infra/sagrilaft/policies/github-staging/README.md)).
Lo que falta configurar en GitHub está en [P11 y P12](../PENDIENTES_PRODUCCION.md#p11).

<a id="build"></a>
## Paso 1: publicar las imágenes en ECR

Requisitos: Python 3.12 o posterior, Docker, un checkout limpio y el SHA completo
(40 caracteres) igual a `HEAD`. El script construye desde `git archive`, así que solo
entran los archivos del commit. Las imágenes se construyen para `linux/amd64`.

«Limpio» incluye no tener cambios sin commit ni archivos nuevos sin versionar (los que
ignora `.gitignore` no cuentan). Para no depender del estado de la carpeta de trabajo, las
releases recientes publicaron las imágenes desde una copia de trabajo aparte:

```bash
git worktree add /ruta/temporal/sagrilaft-<sha-corto> <SHA_COMPLETO>
cd /ruta/temporal/sagrilaft-<sha-corto>
# aquí el comando de abajo, con --from-ssm en vez de --env-file
cd - && git worktree remove /ruta/temporal/sagrilaft-<sha-corto>
```

```bash
export SHA_ACTUAL='<SHA_COMPLETO>'
export CUENTA_AWS='<CUENTA_AWS>'
python3 scripts/despliegue/build_and_push_ecr_images.py \
  --environment staging --account "$CUENTA_AWS" \
  --env-file .env.staging --tag "$SHA_ACTUAL" \
  --manifest /tmp/ecr-staging-intento-1.json
```

- Para producción: `--environment prod --env-file .env.prod`.
- En vez de `--env-file` se puede usar `--from-ssm`, que lee la configuración de build de
  SSM, o `--from-environment`, que la lee de variables del proceso.
- `--manifest` debe ser un archivo nuevo. Guarda, por imagen, el repositorio, el digest y
  la huella de la configuración. Solo `complete: true` significa que las cuatro quedaron
  publicadas y verificadas; su campo `digests` es el que va al plan de la release.
- Los repositorios son inmutables: un tag publicado no se puede sobrescribir. El script
  nunca usa `latest`.

**Si falla a mitad.** Conservar el manifiesto parcial y repetir con
`--reuse-manifest <manifiesto-anterior> --manifest <manifiesto-nuevo>`. El script
reutiliza solo las imágenes que ese manifiesto acredita y construye las que faltan. Si un
`push` terminó pero no se pudo leer su digest, hay que detenerse y revisar antes de
reintentar.

Otras cosas que conviene saber:

- Aunque las imágenes base están fijadas, algunos paquetes del sistema no lo están:
  reconstruir la misma versión puede dar una imagen distinta. Para volver atrás se
  reutilizan las imágenes ya publicadas, nunca se reconstruyen.
- ECR conserva las últimas 30 imágenes por repositorio. Antes de contar con una versión
  anterior para volver atrás, comprobar que siga ahí.
- Inmutable no impide borrar una imagen y volver a crear el mismo tag.
- Dos publicaciones del mismo SHA en el mismo computador no pueden correr a la vez: el
  script toma un `flock` en `/tmp/sagrilaft-publication-<hash>.lock` y falla de inmediato
  si otra lo tiene. No borrar ese archivo. El bloqueo no protege entre computadores.

<a id="coordinado"></a>
## Paso 2: preparar y revisar la release

[deploy_release.py](../../../scripts/despliegue/deploy_release.py) ordena todo: toma un
lock en S3, migra la base con la imagen nueva mientras siguen activos los servicios
viejos, comprueba la revisión de Alembic, activa los servicios, verifica tareas y
digests, y corre la prueba de humo. No construye imágenes ni crea el stack.

1. Armar el plan: copiar el [ejemplo](../../../scripts/despliegue/deploy_release.example.json)
   fuera del repositorio y llenar cada dato.

   | Dato | De dónde sale |
   |---|---|
   | `account` | [Datos de la cuenta](../configuracion/MATRIZ_AWS_CONFIG.md#datos-de-la-cuenta) |
   | `previous_tag` | El `commit` que muestra hoy la página de salud del ambiente ([paso 4](#paso-4-comprobar)) |
   | `candidate_tag` | El código completo (40 caracteres) del commit que se va a desplegar |
   | `digests` | El campo `digests` del manifiesto del [paso 1](#paso-1-publicar-las-imágenes-en-ecr) |
   | `expected_head` | La última migración de base de datos que trae el código nuevo |
   | `previous_revisions` | La última migración que trae el código que corre hoy |
   | Dominios, zona, certificado, modelo de IA | [Configuración en AWS](../configuracion/MATRIZ_AWS_CONFIG.md#datos-de-la-cuenta) |
   | `snsAlertasSub` | El parámetro `ALERTAS_EMAIL_DESTINATARIO` de AWS; no se escribe en ningún documento |

   Los demás datos (región, modo, capacidad, NAT, `zohoSecretYaExiste`) ya vienen en el
   ejemplo con el valor que se usa hoy.

   ⚠️ **Tres datos que hay que revisar siempre:**
   - `proveedorListasCautela`: el ejemplo trae `deshabilitado`, que **apaga Tusdatos**. Hoy
     los dos ambientes usan `sagrilaft`.
   - `tusdatosUrl`: **no está en el ejemplo y hay que agregarlo** dentro de `context`. Si
     falta, el sistema usa el servicio real de Tusdatos en vez del de pruebas. Los valores
     de cada ambiente están en
     [Configuración en AWS](../configuracion/MATRIZ_AWS_CONFIG.md#listas-cautelares)
     ([P15](../PENDIENTES_PRODUCCION.md#p15)).
   - `zohoSignTesting`: **no está en el ejemplo y hay que agregarlo** dentro de `context`.
     En producción, si falta, Zoho pasa a **modo real**; mientras la cuenta no tenga
     créditos, la firma deja de funcionar. Hoy va `true` en los dos ambientes
     (`ZOHO_SIGN_TESTING` en [Configuración en AWS](../configuracion/MATRIZ_AWS_CONFIG.md#parámetros-ssm),
     [P05](../PENDIENTES_PRODUCCION.md#p05)).
   - `mode: compatible` exige que el código anterior siga funcionando con la base ya
     migrada.
   - En producción la prueba de humo es automática:
     [smoke_readonly.py](../../../scripts/despliegue/smoke_readonly.py) (solo `GET`;
     comprueba redirección a HTTPS, HSTS, `/health` con el SHA candidato y el OIDC de
     Keycloak). Detalle en el [README de los scripts](../../../scripts/despliegue/README.md).
     No reemplaza las pruebas funcionales.
2. Ejecutar la revisión previa (consulta AWS y sintetiza, pero no cambia nada):

```bash
python3 scripts/despliegue/deploy_release.py --environment staging \
  --plan /ruta/privada/plan-staging.json \
  --evidence-dir /ruta/privada/evidencia-staging-nueva
```

3. Revisar las plantillas y la evidencia que deja en el directorio. El script rechaza
   cualquier cambio de infraestructura que no sea la imagen; si aparece uno, se separa en
   un `cdk deploy` aparte, no se salta el control.

Cada ejecución guarda `orchestrator.json` con el commit, los hashes de los scripts usados
y una copia de ellos. No modificar los scripts mientras corre una release, y no usar el
mismo directorio de evidencia para dos ejecuciones a la vez.

**Textos con tildes.** AWS devuelve `?` en lugar de las tildes al leer la plantilla
desplegada, lo que parece un cambio. El script acepta solo cinco textos antiguos con
tildes (`APPROVED_UNICODE_PAIRS`). Todo texto nuevo que llegue a AWS (alarmas, filtros,
títulos) se escribe sin tildes ni «ñ»; una prueba de infraestructura lo exige.

## Paso 3: ejecutar

Con autorización, el mismo comando con `--execute`. Si algo falla o el resultado es
dudoso, el script se detiene y deja el lock puesto: no borrarlo ni reintentar a ciegas
([runbook](../../operacion/RUNBOOK_OPERATIVO.md#despliegue-coordinado)).

<a id="smoke-manual"></a>
### Validación manual (solo staging)

Staging admite una prueba de humo hecha por una persona. En el plan:
`"smoke_mode": "manual"`, `"smoke_command": []` y
`"manual_checks": ["release_sha", "crear_y_leer_correo", "guardar_y_recuperar", "borrador_con_correo"]`.

Después de activar los servicios, el script termina con código **3**: no es un error,
significa que falta la validación. El lock queda puesto y se crean `manual-state.json` y
`manual-validation.json`. No relanzar el despliegue.

El operador entra con su usuario, usa un correo de prueba sin acceso activo y datos
ficticios:

| Comprobación | Qué guardar |
|---|---|
| `release_sha` | El JSON de `/health` con el SHA candidato, la URL y la hora |
| `crear_y_leer_correo` | Crear un acceso con un correo válido: respuesta 201 y captura del correo recibido (redactada) |
| `guardar_y_recuperar` | Guardar un teléfono ficticio y recuperarlo con código y PIN en una ventana privada: respuestas 200 y captura del valor guardado |
| `borrador_con_correo` | Confirmar que el borrador y el correo se conservan. El registro de prueba no se borra |

En `manual-validation.json` se completan `operator`, `completedAt` (fecha ISO con zona),
`formularioId` y `accesoId`, y por cada comprobación `status: "passed"` y
`evidence: ["capturas/archivo.png"]`. Si todas pasan, `status: "approved"`; si algo
falla, `failed`; si falta algo, `pending`. No guardar PIN, tokens, enlaces de acceso,
credenciales ni archivos HAR. No editar `manual-state.json` ni `lock.json`.

Revisar la evidencia (sin tocar AWS):

```bash
python3 scripts/despliegue/deploy_release.py --environment staging \
  --plan /ruta/privada/plan-staging.json \
  --evidence-dir /ruta/privada/evidencia-de-la-ejecucion \
  --close-manual
```

Con autorización, el mismo comando con `--execute` comprueba de nuevo el stack, los
servicios y el lock, guarda `manual-accepted.json` y libera el lock. Termina con
`release_completed` y código 0. El script verifica que los archivos existan, pero no
mira las capturas: esa revisión es del operador.

<a id="validacion"></a>
## Paso 4: comprobar

Esperar `UPDATE_COMPLETE`, tareas de ECS estables y destinos del balanceador sanos.
Luego:

```bash
curl -fsS "https://<dominio-del-portal>/health"
```

El campo `commit` debe ser el SHA candidato
([dominios](../configuracion/MATRIZ_AWS_CONFIG.md#datos-de-la-cuenta)). `/health` no dice
en qué revisión está la base: para eso está la evidencia de Alembic de la release.

Esa misma dirección sirve en cualquier momento para saber qué versión corre en un ambiente:
es la fuente de verdad, no hay un documento que lo registre.

<a id="release"></a>
## Después de una release de producción: tag y notas

`GET /health` ya dice qué commit corre, pero el tag y las notas dicen qué cambió. Hoy no
hay ningún tag ni `CHANGELOG.md` ([P01](../PENDIENTES_PRODUCCION.md#p01)).

Se etiqueta cada versión que sale a producción **a partir de la próxima release**. Las
versiones anteriores no se etiquetan.

```bash
# 1. Crear o actualizar CHANGELOG.md con lo que trae la versión
#    y, si corresponde, _VERSION_SERVICIO en backend/main.py (hoy "2.0.0").
# 2. Crear el tag sobre el commit desplegado:
git tag -a vX.Y.Z -m "Descripción corta" "$SHA_ACTUAL"
git push origin vX.Y.Z
```

<a id="infraestructura"></a>
## Cambios de infraestructura (`cdk deploy`)

Un `cdk deploy` no ejecuta migraciones. Si solo cambian alarmas, parámetros o atributos
del balanceador, no reinicia los servicios.

**Staging en la cuenta anterior** se despliega desde `infra/sagrilaft-cuenta-anterior/`
(stack `SagrilaftStack-staging`), no desde `infra/sagrilaft/`.

**Debe existir `cdk.context.json`** en la carpeta de infra. Está ignorado por git (no se
sube). Sin él, `cdk diff` y `cdk deploy` con `--no-lookups` fallan con «Missing context keys:
availability-zones…». Si falta, se recrea con una línea, sin AWS (staging, cuenta anterior):

```bash
printf '%s\n' '{"availability-zones:account=874641912777:region=us-east-1":["us-east-1a","us-east-1b","us-east-1c"]}' \
  > infra/sagrilaft-cuenta-anterior/cdk.context.json
```

0. **Poner el candado**, el mismo que usa `deploy_release.py`, para que no corra a la vez que
   una release: `aws s3api put-object --bucket <bucket S3Bucket del stack> --key
   _deployment/<stack>.lock --body <archivo> --if-none-match "*" --expected-bucket-owner <cuenta>`.
   Guardar el ETag que devuelve. Si dice que ya existe, parar: hay otro despliegue.
1. **Usar los mismos datos de la tabla del [paso 2](#paso-2-preparar-y-revisar-la-release)**,
   que forman el contexto completo (dominios, certificado, zona, modelo de IA, proveedor
   y dirección de Tusdatos, modo de pruebas de Zoho, NAT, capacidad). El tag de imagen debe ser el que corre hoy
   (`/health`), para no cambiar la versión sin querer.
2. **Leer los destinatarios vigentes de SSM** (`ALERTAS_EMAIL_DESTINATARIO`) y pasarlos
   como `snsAlertasSub`, sin imprimirlos. Si se pasa otra lista, cambian las
   suscripciones.
3. **Variables:** `AWS_PROFILE`, `AWS_REGION=us-east-1` y `CUENTA_AWS` (CDK la exige).
4. **En zsh, pasar el contexto como arreglo** (`"${CTX[@]}"`). Si se pasa como texto,
   CDK ignora los `-c` y el diff sale falso (por ejemplo, propone borrar el NAT o crear
   un certificado).
5. **Revisar `cdk diff SagrilaftStack-<ambiente> --method=template --no-lookups`.** Con
   `--method=template` el diff no sube nada a AWS ni crea un change set; solo lee la
   plantilla desplegada. Solo debe aparecer lo que se quiere cambiar. Cualquier cambio en
   servicios de ECS, IAM o la base exige revisarlo antes. Si sale algo de más, soltar el
   candado y parar. El CI no hace este diff: pegar su resumen en el PR del cambio.
6. **En producción, tomar una copia manual de la base** ([cómo](../configuracion/ETIQUETADO_AWS.md#snapshots-de-rds)).
7. **Desplegar** con `cdk deploy SagrilaftStack-<ambiente> --require-approval never
   --no-lookups` y los mismos argumentos del diff. No interrumpirlo. Comparar las tareas de
   ECS antes y después: deben seguir con la misma imagen y el mismo número de copias.
8. **Soltar el candado** con `aws s3api delete-object ... --if-match <ETag>`. Después,
   `head-object` debe dar 403 (no hay candado; el rol no puede listar el bucket).
9. **Dejar evidencia** en una carpeta nueva (fuera de git): el diff, la salida del deploy,
   el estado de los servicios antes y después, y el ETag del candado. Anotar una fila en el
   [historial del runbook](../../operacion/RUNBOOK_OPERATIVO.md#historial).
10. **Después**, si hace falta, la release.

En la producción de la cuenta anterior (874641912777), `zohoSecretYaExiste=true` va siempre
en el contexto: el secreto de Zoho se creó a mano y CDK lo importa. En la cuenta nueva
(703552289794) va siempre en `false`: allí CDK crea el secreto.

⚠️ **No usar `npm run deploy:staging` ni `npm run deploy:prod`** de `infra/sagrilaft` para
cambiar un ambiente que ya existe. Traen valores fijos que no son los de hoy:
`deploy:prod` **apaga Tusdatos** (`proveedorListasCautela=deshabilitado`, sin
`tusdatosUrl`), y ninguno trae la capacidad del backend (`backendMaxCapacity`). Usar
`cdk deploy` con los datos del [paso 2](#paso-2-preparar-y-revisar-la-release).
