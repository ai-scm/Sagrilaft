# Variables de entorno (archivos `.env`)

Qué hace cada archivo `.env` del repositorio y qué significa cada variable. Los valores
que usa AWS y los secretos están en [Configuración en AWS](MATRIZ_AWS_CONFIG.md); aquí no
se repiten.

Revisado contra el código el 2026-12-04 (`backend/infrastructure/config/configuracion.py`,
`backend/entrypoint.sh`, `docker-compose*.yml`, `infra/sagrilaft/lib/`, `scripts/` y
`frontend/`). Este documento no contiene valores secretos.

## Los archivos

| Archivo | Para qué sirve | En git |
|---|---|---|
| `.env` | Configura el ambiente local. Docker Compose lo lee al levantar los contenedores. Es el único archivo `.env` que llega a una aplicación en ejecución | No |
| `.env.dev.example` | Plantilla para armar un `.env` desde cero y lista de las variables que existen, con comentarios | Sí |
| `.env.staging` y `.env.prod` | Solo los usan dos scripts: el que publica las imágenes (toma los valores `VITE_*` y las direcciones de Keycloak) y el que carga en AWS los secretos de Zoho y Tusdatos. **No configuran los servidores de AWS** | No |
| `.env.staging.example` y `.env.prod.example` | Plantillas de los dos anteriores, con marcadores `REPLACE_*` | Sí |

**En AWS, los contenedores no leen ningún `.env`.** Reciben su configuración de los
parámetros (SSM) y los secretos que crea CDK, más algunos valores fijos en
`infra/sagrilaft/lib/constructs/ecs-fargate.ts`. Cambiar, por ejemplo, `UVICORN_WORKERS`
en `.env.prod` no cambia nada en AWS: hay que cambiar el código o el contexto de CDK y
desplegar ([guía](../despliegue/GUIA_DESPLIEGUE_LOCAL.md#infraestructura)).

`.env.staging` y `.env.prod` guardan secretos reales de Zoho. Deben tener permisos `600`
(solo el dueño los lee); así quedaron los dos el 2026-12-04.

Para revisar las plantillas: `python3 scripts/validacion/validate_envs.py`. Solo comprueba
que las claves existan, no sus valores ni lo que hay en AWS.

## Cómo leer las tablas

- **Local** es lo que pasa con Docker Compose en un computador. **AWS** es staging y
  producción.
- Si una variable es obligatoria, el backend o Compose no arrancan sin ella. Las demás
  tienen un valor por defecto en el código.
- Las marcadas como **secreto** nunca van en git, chats, tickets ni registros.

## Generales

| Variable | Para qué sirve | De dónde sale | ¿Obligatoria? |
|---|---|---|---|
| `APP_ENV` | Nombre del ambiente: `development`, `staging` o `production`. En staging y producción obliga a usar S3 y no deja apagar el inicio de sesión | Local: `.env`. AWS: parámetro | Sí en el backend. Compose base pone `production` si falta y `entrypoint.sh` asume `development` |
| `AWS_REGION` | Región de AWS | Local: `.env`. AWS: fija en CDK | No (`us-east-1`) |
| `AWS_PROFILE` | Perfil SSO que usa el backend en local para llegar a AWS ([sesión SSO](MATRIZ_AWS_CONFIG.md#credenciales-de-aws)) | Local: `.env`. En AWS no existe | No. Sin él, la IA queda apagada |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | Ya no se usan en ningún ambiente. `validate_envs.py` las rechaza | — | Prohibidas |
| `UVICORN_WORKERS` | Procesos del backend por contenedor | Local: Compose fija `1`. AWS: CDK fija `4` | No (`4`) |
| `TRUSTED_PROXY_IPS` | Red desde la que el backend acepta la IP real del visitante que envía el balanceador. Con ella cuenta intentos y registra quién hizo qué ([runbook](../../operacion/RUNBOOK_OPERATIVO.md#ip-real)). Si está mal escrita, el backend no arranca | Local: Compose pone `172.0.0.0/8` (la red de Docker). AWS: la red interna, que CDK calcula | No (`127.0.0.1`) |
| `SECRET_KEY` | Llave con la que se sella el PDF de auditoría y se firman las sesiones de las contrapartes. En staging y producción tiene que tener al menos 32 caracteres y no ser un valor de ejemplo, o el backend no arranca (en AWS la genera la infraestructura con 64). Si se cambia, los PDF anteriores ya no se pueden comprobar con la nueva y las contrapartes con el formulario abierto tienen que volver a ingresar | Local: `.env`. AWS: secreto `/bld/<ambiente>/sagrilaft/api` (en la cuenta anterior, `app_secret`) | Sí. **Secreto** |
| `MAX_UPLOAD_SIZE_MB` | Tamaño máximo de un archivo subido | AWS: fija en CDK (`15`). Compose no la pasa | No (`15`) |
| `JWKS_CACHE_TTL_SECONDS` | Cada cuánto el backend vuelve a pedir a Keycloak sus llaves públicas | No la pasan ni Compose ni CDK | No (`300`). Si se define vacía, el backend no arranca |
| `PORTAL_AUTH_DISABLED` | En `true` apaga el inicio de sesión del portal. Solo para desarrollo: fuera de `development` el backend se niega a arrancar | Local: Compose. En AWS no se define | No |

## Base de datos y puertos (solo local)

| Variable | Para qué sirve | ¿Obligatoria? |
|---|---|---|
| `DATABASE_URL` | Conexión a PostgreSQL. En local, Compose la arma con las `POSTGRES_*` y no usa la del `.env`. En AWS la arma el contenedor con el secreto `db_credentials` | Sí. **Secreto** |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Base, usuario y clave del PostgreSQL local. Keycloak local usa los mismos | Sí en local. La clave es **secreto** |
| `PORT_PUBLICO` / `PORT_PORTAL` | Puertos del formulario y del portal en el computador | No (`80` / `81`) |

## Direcciones y frontends

| Variable | Para qué sirve | De dónde sale | ¿Obligatoria? |
|---|---|---|---|
| `FRONTEND_URL` | Direcciones web del formulario y del portal, separadas por coma. Sirven para CORS y para la revisión de `Origin`: el formulario solo acepta acciones que vengan de una de ellas ([acceso de las contrapartes](../../arquitectura/ARQUITECTURA_CORE.md#4-acceso-de-las-contrapartes)). La primera es la del formulario: con ella se arma el enlace de los correos y se construye la imagen de Keycloak | Local: `.env`. AWS: parámetro | Sí en AWS. En local, `http://localhost:5173` |
| `PORTAL_INTERNO_URL` | Dirección del portal, para los enlaces de los correos | Local: `.env`. AWS: parámetro | Sí |
| `VITE_BACKEND_URL` | Dónde buscan los frontends el backend. Vacía en AWS: llaman a `/api` en el mismo dominio. En local, la dirección del backend | `.env` y `.env.staging`/`.env.prod` al construir | La clave debe existir; puede ir vacía |
| `VITE_PORTAL_INTERNO_URL` | Dirección del portal dentro del formulario | Igual que la anterior, o el parámetro con `--from-ssm` | Sí al construir |
| `VITE_KEYCLOAK_URL` | Dirección pública de Keycloak para el inicio de sesión del portal. Vacía en local: el portal no pide inicio de sesión | Igual | Sí al construir para AWS |
| `VITE_KEYCLOAK_REALM` / `VITE_KEYCLOAK_CLIENT_ID` | Realm y cliente de Keycloak del portal | Igual | No (`sagrilaft` / `sagrilaft-portal`) |
| `VITE_RAZON_SOCIAL` / `VITE_CORREO_DATOS` | Razón social y correo de los textos legales (Habeas Data). El PDF del formulario usa los mismos valores, escritos en el código del backend | Igual | No |

Las `VITE_*` quedan escritas dentro de los archivos del frontend al construir la imagen.
Cualquiera puede verlas en el navegador: nunca deben llevar secretos.

## Inteligencia artificial (Bedrock)

| Variable | Para qué sirve | ¿Obligatoria? |
|---|---|---|
| `BEDROCK_MODEL_ID` | Modelo que lee los documentos. Vacía: la IA se apaga y solo queda un aviso en el registro | Sí en AWS (CDK no despliega sin ella). No en local |
| `BEDROCK_MAX_TOKENS`, `BEDROCK_TEMPERATURE`, `BEDROCK_CONNECT_TIMEOUT_SECONDS`, `BEDROCK_READ_TIMEOUT_SECONDS`, `BEDROCK_MAX_ATTEMPTS`, `BEDROCK_PDF_MAX_PAGES`, `BEDROCK_DEFAULT_CONFIDENCE`, `BEDROCK_RESPONSE_LOG_CHARS` | Largo de la respuesta, tiempos de espera, reintentos, páginas que se envían y cuánto se guarda en el registro | No. Sus valores están en [Configuración en AWS](MATRIZ_AWS_CONFIG.md#ia-bedrock) |

| `IA_RUTAS_BAJO_DEMANDA` | Enciende 3 rutas de IA que ninguna pantalla usa: prellenar un documento, prellenar todos y validar el formulario contra sus documentos. Apagada (`false`), responden 404 | No. Apagada por defecto, y no va en las plantillas ni en CDK mientras siga así |

**La lectura con IA del formulario no depende de `IA_RUTAS_BAJO_DEMANDA`.** Cuando la
contraparte sube un documento, el backend lo lee con IA y devuelve los campos sugeridos,
que el formulario coloca solo. Eso funciona igual con la variable apagada.

<a id="ia-rutas-bajo-demanda"></a>
**Por qué están apagadas las 3 rutas (revisado el 2026-12-20).** Ninguna pantalla del
formulario ni del portal las llama, en ninguna versión ni rama del repositorio. Tampoco las
usa ningún script ni integración. Los resultados de la validación no se muestran en ningún
lado. Abiertas, permitían llamar a Bedrock sin límite y sin uso real. El código se conserva.

**Para volver a encenderlas:**

1. Antes, ponerles límite de uso: un `@limitador.limit(...)` por ruta en
   `backend/api/routers/formulario.py` y `validacion.py`, y en el firewall una regla de
   límite para esas rutas.
2. **En local:** `IA_RUTAS_BAJO_DEMANDA=true` en `.env`.
3. **En AWS:** agregar el parámetro en `infra/sagrilaft/lib/constructs/config-parameters.ts`
   y entregarlo al backend en `ecs-fargate.ts` (la prueba
   `parametros-al-contenedor.test.ts` falla si se olvida este paso). Después, desplegar.
4. Si una pantalla las va a usar, llamarlas desde el frontend: las funciones
   `prefillDocumento`, `prefillAll` y `validarFormulario` ya existen en
   `frontend/apps/formulario-publico/src/services/api.js`.

La prueba `tests/integration/test_ia_rutas_bajo_demanda.py` comprueba tres cosas: que
apagadas responden 404 sin llamar a la IA, que al encenderlas vuelven a funcionar, y que la
lectura al subir sigue igual.

En local, el modelo tiene que ser uno al que llegue la sesión SSO. El 2026-10-20 funcionaba
`us.amazon.nova-pro-v1:0`. Con el rol recortado desde el 2026-12-04 es probable que
ninguno funcione ([detalle](MATRIZ_AWS_CONFIG.md#credenciales-de-aws)).

## Firma (Zoho Sign)

| Variable | Para qué sirve | De dónde sale | ¿Obligatoria? |
|---|---|---|---|
| `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`, `ZOHO_REFRESH_TOKEN` | Credenciales de la aplicación de Zoho | Local: `.env`. AWS: secreto `zoho_credentials` | Sí. **Secreto** |
| `ZOHO_WEBHOOK_SECRET` | Clave con la que se comprueba que un aviso viene de Zoho | Igual | El backend arranca sin ella, pero el webhook falla. **Secreto** |
| `ZOHO_REDIRECT_URI` | Dirección que se envía a Zoho al renovar el permiso | Local: `.env`. AWS: parámetro | Sí |
| `ZOHO_SIGN_TESTING` | En `true`, Zoho firma en modo de pruebas: marca de agua, sin validez legal y sin gastar créditos | Local: Compose pone `true`. AWS: parámetro, desde el contexto `-c zohoSignTesting` | No (`false`) |
| `ZOHO_WEBHOOK_SIGNATURE_HEADER`, `ZOHO_SIGN_REQUEST_EXPIRATION_DAYS` y los tiempos y reintentos (`ZOHO_*_TIMEOUT_SECONDS`, `ZOHO_HTTP_*`, `ZOHO_REFRESH_MARGIN_SECONDS`, `ZOHO_TOKEN_EXPIRATION_DEFAULT_SECONDS`) | Cabecera de la firma del aviso, días para firmar, tiempos de espera y reintentos | Local: `.env`. AWS: parámetros | No. Valores en [Configuración en AWS](MATRIZ_AWS_CONFIG.md#firma-zoho-sign) |

## Correo y alertas

| Variable | Para qué sirve | De dónde sale | ¿Obligatoria? |
|---|---|---|---|
| `SMTP_HOST` / `SMTP_PORT` | Servidor de correo (SES) y puerto | Local: `.env`. AWS: parámetros | No. Sin servidor no se envían correos |
| `SMTP_USER` / `SMTP_PASSWORD` | Usuario y clave de SES | Local: `.env`. AWS: secreto `smtp_credentials`. Nunca en `.env.staging` ni `.env.prod` | No. **Secreto** |
| `SMTP_FROM` / `SMTP_REPLY_TO` | Remitente y dirección de respuesta de los correos a las contrapartes | Local: `.env`. AWS: parámetros | No |
| `SES_EMAIL_ORIGEN`, `SES_NOTIFICACIONES_ENABLED` | Remitente y encendido de los avisos internos por correo | Local: `.env` (Compose apaga los avisos por defecto). AWS: parámetros (encendidos) | No |
| `ALERTAS_EMAIL_DESTINATARIO` | Quién recibe los avisos internos, separados por coma. Vacía: no se envían | AWS: parámetro, desde `-c snsAlertasSub` ([destinatarios](MATRIZ_AWS_CONFIG.md#destinatarios)) | No |
| `SNS_NOTIFICACIONES_ENABLED`, `SNS_TOPIC_ARN` | Avisos de la aplicación por SNS. Apagados: el canal es el correo. El tema lo pone CDK | AWS: CDK. En local, comentadas | No |

## Listas cautelares

El módulo y todas sus variables, incluidas las de pruebas locales, se explican en
[Operación de listas](../../listas/OPERACION_PRUEBAS_Y_PENDIENTES.md#1-puesta-en-marcha-local)
y en la [arquitectura de listas](../../listas/ARQUITECTURA_LISTAS.md#7-selección-de-modalidad-y-configuración).
Aquí solo va lo que cambia entre ambientes.

| Variable | Para qué sirve | De dónde sale | ¿Obligatoria? |
|---|---|---|---|
| `LISTAS_IMPLEMENTACION` | Cómo se consultan las listas: `deshabilitado`, `simulado`, `archivos` o `externo` (Tusdatos). Si existe, manda sobre la siguiente. Producción solo admite `deshabilitado` o `externo`; `archivos` solo sirve en local | Local: Compose (por defecto `deshabilitado`). En AWS no se usa | No. Sin esta ni la siguiente: `deshabilitado` |
| `PROVEEDOR_LISTAS_CAUTELA` | Nombre antiguo de la anterior: `dummy` es `simulado` y `sagrilaft` es `externo`. Si contradice a `LISTAS_IMPLEMENTACION`, el backend no arranca | Local: el archivo de desarrollo de Compose la deja vacía. AWS: parámetro, desde `-c proveedorListasCautela` | No |
| `LISTAS_TUSDATOS_URL` | Dirección de Tusdatos | AWS: parámetro ([valores](MATRIZ_AWS_CONFIG.md#listas-cautelares)) | Sí con `externo` |
| `LISTAS_TUSDATOS_TOKEN`, `LISTAS_TUSDATOS_USUARIO`, `LISTAS_TUSDATOS_CLAVE` | Credenciales de Tusdatos: token, o usuario y clave | AWS: secreto `tusdatos_credentials` | Sí con `externo`. **Secreto** |
| `LISTAS_CUSTODIA_BACKEND`, `LISTAS_CUSTODIA_S3_PREFIJO` | Dónde se guardan los reportes de las consultas | AWS: parámetros. En local se usa `LISTAS_CUSTODIA_DIRECTORIO` | No |
| `SAGRILAFT_API_URL`, `SAGRILAFT_API_KEY` | Restos de un proveedor retirado. No se usan | AWS: parámetro y secreto | No |

## Almacenamiento y Keycloak

| Variable | Para qué sirve | De dónde sale | ¿Obligatoria? |
|---|---|---|---|
| `STORAGE_BACKEND` | Dónde se guardan los archivos: `local` (disco) o `s3`. Staging y producción solo admiten `s3` | Local: Compose (`local`). AWS: CDK (`s3`) | No (`local`) |
| `S3_BUCKET` | Bucket de archivos. Solo en AWS; no va en ningún `.env` | AWS: parámetro que crea CDK | Sí en AWS |
| `KEYCLOAK_URL` | Dirección interna de Keycloak, donde el backend busca sus llaves | Local: `.env`. AWS: parámetro | No. Vacía, y sin el apagado de desarrollo, el portal responde que la autenticación no está configurada (error 503) |
| `KEYCLOAK_REALM` / `KEYCLOAK_CLIENT_ID` | Realm y cliente del portal | Local: `.env`. AWS: parámetros | No (`sagrilaft` / vacío) |
| `KEYCLOAK_ISSUER_URL`, `KEYCLOAK_HOSTNAME` | Dirección pública de Keycloak, la que aparece en las sesiones | Local: `.env`. AWS: parámetros | No |
| `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD` | Usuario y clave del administrador de Keycloak | Local: `.env`. AWS: secreto `keycloak_admin`, que genera CDK | La clave es obligatoria en Compose. **Secreto** |
| `KEYCLOAK_DB_URL`, `KEYCLOAK_DB_USER`, `KEYCLOAK_DB_PASSWORD` | Conexión de Keycloak a la base | Local: `.env` (el archivo de desarrollo fija la dirección). AWS: CDK y el secreto `db_credentials` | Usuario y clave obligatorios en Compose. **Secreto** |

## Qué cambia entre ambientes

Solo los valores que no son secretos y que cambian. Se muestran las plantillas `.example`; los valores reales de AWS están en
[Configuración en AWS](MATRIZ_AWS_CONFIG.md).

| Variable | Local | Plantilla de staging | Plantilla de producción |
|---|---|---|---|
| `APP_ENV` | `development` | `staging` | `production` |
| `STORAGE_BACKEND` | `local` | `s3` | `s3` |
| `VITE_BACKEND_URL` | `http://localhost:8000` | vacía | vacía |
| `KEYCLOAK_URL` | `http://localhost:8080` | dirección interna de AWS | dirección interna de AWS |
| `ZOHO_SIGN_TESTING` | `true` | `true` | `false` (en AWS hoy es `true`) |
| `PROVEEDOR_LISTAS_CAUTELA` | vacía; manda `LISTAS_IMPLEMENTACION` | `dummy` (en AWS hoy es Tusdatos) | `deshabilitado` (en AWS hoy es Tusdatos) |
| `LISTAS_TUSDATOS_URL` | `http://docs.tusdatos.co` (sandbox) | `https://dash-board.tusdatos.co` (en AWS hoy es el sandbox) | `https://dash-board.tusdatos.co` (en AWS hoy es el sandbox) |
| `SES_NOTIFICACIONES_ENABLED` | `false` | `true` | `true` |
| `UVICORN_WORKERS` | `1` | `2` (en AWS es `4`) | `4` |
| `AWS_PROFILE` | el perfil SSO | no aplica | no aplica |

Las plantillas de staging y producción no se usan para configurar AWS (ver
[Los archivos](#los-archivos)). Por eso pueden diferir de lo que corre.

## Detalles que pueden confundir

Comprobados en los archivos versionados el 2026-12-04:

- `docker-compose.yml` dice en un comentario `--env-file .env.dev`, pero ese archivo no
  existe: se usa `.env`.
- `APP_ENV` tiene tres valores por defecto distintos: `production` en `docker-compose.yml`,
  `development` en `entrypoint.sh` y ninguno en el backend.
- `docker-compose.yml` pone por defecto `PROVEEDOR_LISTAS_CAUTELA=dummy`, pero el archivo de
  desarrollo la deja vacía.
- Compose no pasa al contenedor `JWKS_CACHE_TTL_SECONDS`, `MAX_UPLOAD_SIZE_MB`,
  `VITE_RAZON_SOCIAL` ni `VITE_CORREO_DATOS`: en local se usan los valores por defecto del
  código aunque se cambien en `.env`.
- `.env.staging` y `.env.prod` tienen menos claves que sus plantillas. No afecta a AWS.
- Las plantillas `.example` todavía declaran `SECRET_KEY`, `KEYCLOAK_ADMIN*` y
  `KEYCLOAK_DB_*`, aunque en AWS esos valores vienen de secretos.
- Hay variables que influyen y no están en las plantillas: `UPLOAD_DIR`, `DATABASE_HOST`,
  `KEYCLOAK_FORMULARIO_URL` y `KEYCLOAK_PORTAL_URL`. Las dos últimas las calcula el
  publicador de imágenes a partir de las direcciones del formulario y del portal.

## Al agregar una variable

Explicarla aquí, decir de dónde sale su valor y, si llega a AWS, agregarla en
[Configuración en AWS](MATRIZ_AWS_CONFIG.md). Actualizar en el mismo cambio las
plantillas, `validate_envs.py` y la inyección en Compose o CDK, solo en los ambientes
que la necesitan.
