# Arquitectura de la aplicación

Cómo funciona el backend por dentro: los estados del expediente, las integraciones, la
seguridad del acceso externo y la auditoría. Dónde corre todo en AWS está en
[Arquitectura en AWS](DOCUMENTACION_ARQUITECTURA.md).

Revisado contra el código el 2026-12-04; el acceso de las contrapartes, el 2026-12-21. Si el código y este documento no coinciden,
manda el código.

## 1. Estados del expediente

Los estados y las transiciones están en `backend/domain/formulario/entidades.py`
(`FormularioDominio`). Ningún cambio de estado se hace directo en la base: pasa por un
método de la entidad, y una transición no permitida lanza `FormularioNoEditableError`.

| Estado | Qué significa |
|---|---|
| `BORRADOR` | La contraparte está llenando el formulario |
| `ENVIADO` | La contraparte lo envió, con los seis documentos obligatorios. Espera revisión interna |
| `EN_CORRECCION` | Se devolvió a la contraparte para corregir datos |
| `VALIDADO` | Aprobado por el equipo interno; listo para firma |
| `PENDIENTE_FIRMA` | El formulario y el certificado SAGRILAFT están en Zoho Sign esperando la firma |
| `FIRMADO` | Zoho avisó que todos firmaron |
| `RECHAZADO` | Descartado definitivamente |
| `CERRADO` | Proceso terminado |

| Acción | De → a | Quién o qué la dispara |
|---|---|---|
| `enviar` | BORRADOR o EN_CORRECCION → ENVIADO | La contraparte, con su sesión ([sección 4](#4-acceso-de-las-contrapartes)) |
| `aprobar` | ENVIADO → VALIDADO | Analista |
| `deshacer_aprobacion` | VALIDADO → ENVIADO | Analista, mientras no se haya enviado a firma |
| `rechazar` | ENVIADO o VALIDADO → RECHAZADO | Analista. No se puede deshacer |
| `devolver_para_correccion` | ENVIADO o VALIDADO → EN_CORRECCION | Analista. Suma uno al contador de correcciones |
| `deshacer_devolucion` | EN_CORRECCION → ENVIADO | Analista. Resta uno al contador |
| `iniciar_firma` | VALIDADO → PENDIENTE_FIRMA | Analista («Enviar a firma») |
| `cancelar_firma` | PENDIENTE_FIRMA → VALIDADO | El analista, el webhook de Zoho (firma rechazada o vencida) o la verificación manual (solicitud retirada en Zoho) |
| `completar_firma` | PENDIENTE_FIRMA → FIRMADO | El webhook de Zoho. Si ya estaba FIRMADO, no hace nada |
| `reabrir_revision_firmado` | FIRMADO → ENVIADO | Analista. Conserva el documento firmado |
| `carga_manual` | Cualquier estado salvo CERRADO → ENVIADO | Analista que sube un formulario en papel escaneado |
| `cerrar_con_reporte` | Cualquier estado salvo BORRADOR y RECHAZADO → CERRADO | Analista, con el informe final en PDF o, si la causal es que no siguieron los diálogos, con una justificación sin informe |
| `reabrir_por_actualizacion` | CERRADO → EN_CORRECCION | Analista, para una actualización periódica. Genera un acceso nuevo para la contraparte |

### Qué pasa al enviar

En una sola operación:

1. Se comprueba que el formulario esté completo y que estén los seis documentos
   obligatorios (cédula del representante, certificado de existencia, estados
   financieros, declaración de renta, RUT y referencias bancarias). Si falta algo, se
   devuelve la lista y no se hace nada más.
2. Los adjuntos pasan de la zona temporal a la carpeta de la contraparte.
3. Se genera un PDF con lo que envió la contraparte, con número de versión (V1, V2 si
   corrige…) y su huella SHA-256.
4. El acceso queda consumido: la contraparte ya no puede editar ni volver a entrar con
   el enlace o con código y PIN. La sesión abierta sigue sirviendo para descargar el PDF.
5. Se registra el evento en la auditoría.
6. Se avisa al equipo interno: `FORMULARIO_RECIBIDO` si es la primera vez o
   `FORMULARIO_CORREGIDO` si venía de una devolución.

### Qué pasa en cada decisión

Lo orquestan `AprobacionRechazoHandler`, `DevolucionCorreccionHandler`,
`CargaDocumentoHandler` (en `backend/services/expedientes/handlers/`) y `FirmaService`.

- **Aprobar:** cambia el estado y registra la auditoría. No avisa al equipo: lo hizo el
  propio analista.
- **Rechazar:** registra el motivo interno y avisa al equipo. A la contraparte solo le
  llega un correo si el analista escribió un mensaje para ella.
- **Devolver:** genera un enlace nuevo (el anterior deja de servir), guarda los campos a
  corregir, avisa al equipo y manda a la contraparte un correo con los campos y el enlace.
  El enlace nuevo se guarda junto con el cambio de estado: si algo falla, no queda un
  enlace válido para un expediente bloqueado.
- **Enviar a firma:** genera el certificado SAGRILAFT, manda formulario y certificado a
  Zoho y registra `FIRMA_INICIADA`. Al completarse, descarga el PDF firmado, lo guarda y
  registra `FIRMA_COMPLETADA`. Al cancelarse, borra el `zoho_request_id` y registra
  `FIRMA_CANCELADA`.
- **Subir un documento como analista:** si es un formulario en papel, el expediente pasa
  a ENVIADO; si es el informe final, pasa a CERRADO.

## 2. Integraciones

El negocio no llama directo a los servicios externos: lo hace por interfaces
(`backend/domain/puertos/`) con un adaptador por servicio.

### Correo a contrapartes (`EmailService`)

`backend/infrastructure/notificaciones/email_service.py`, por SMTP (SES en AWS).
Variables: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`,
`SMTP_REPLY_TO`.

Hay cuatro correos, todos en HTML y texto plano, con sus plantillas en el mismo archivo:
acceso creado (enlace y PIN), devolución (campos a corregir y enlace), rechazo (mensaje
del analista) y reapertura por actualización. Los que llevan enlace avisan que sirve una
sola vez y que después se entra con el código de petición y el PIN.

- Sin credenciales SMTP (lo normal en local), registra un aviso y sigue sin enviar.
- Si falta el correo de la contraparte, lanza `CorreoDestinatarioVacioError`.
- Si un correo no sale, escribe «Error al enviar notificación…», que dispara la alarma
  `AlarmaCorreoFallido` ([runbook](../operacion/RUNBOOK_OPERATIVO.md#que-hacer-alarma)).

### Avisos al equipo interno

`backend/infrastructure/notificaciones/`. Al arrancar se elige un adaptador: SES si
`SES_NOTIFICACIONES_ENABLED=true`, si no SNS si `SNS_NOTIFICACIONES_ENABLED=true`, y si
ninguno, los avisos quedan apagados sin impedir el arranque. En staging y producción se
usa SES; SNS queda solo para las alarmas de CloudWatch.

Los avisos van a `ALERTAS_EMAIL_DESTINATARIO` con un enlace a `PORTAL_INTERNO_URL`.
Tipos: `FORMULARIO_RECIBIDO`, `FORMULARIO_DEVUELTO`, `FORMULARIO_CORREGIDO`,
`FORMULARIO_ENVIADO_A_FIRMA`, `FORMULARIO_FIRMADO`, `FORMULARIO_RECHAZADO` y
`REPORTE_FINAL_CARGADO`. Las plantillas están en `templates_correos.py`; algunos avisos,
como el de devolución, van sin botón al expediente, porque ya está en manos de la
contraparte.

### Firma electrónica (`ZohoSignService`)

`backend/infrastructure/zoho_sign/zoho_sign_service.py`, API REST de Zoho (centro de
datos de Estados Unidos) con OAuth. Variables: `ZOHO_CLIENT_ID`, `ZOHO_CLIENT_SECRET`,
`ZOHO_REFRESH_TOKEN`, `ZOHO_WEBHOOK_SECRET`, `ZOHO_SIGN_TESTING` y los tiempos de espera
([configuración](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#firma-zoho-sign)).

- **Envío en dos pasos:** crea el borrador con los dos PDF y luego lo envía al firmante.
  Las posiciones de firma van como etiquetas de texto invisibles dentro del PDF.
- **Reintentos:** hasta 3 intentos ante 429, 502, 503, 504 o fallas de red. Si se
  agotan, o si Zoho rechaza las credenciales, el backend responde 502 con una pista de
  qué hacer ([runbook](../operacion/RUNBOOK_OPERATIVO.md#reintentos)).
- **Webhook:** Zoho avisa a `POST /api/webhooks/zoho-sign`, firmado con HMAC SHA-256. El
  `ZOHO_WEBHOOK_SECRET` solo se exige al recibir un aviso, no al arrancar, para que el
  backend local funcione sin túnel público.
- **Descarga:** cuando la firma está completa, baja el documento con el certificado de
  finalización de Zoho (`with_coc=true`). Puede llegar como PDF o como ZIP.

### Lectura de documentos con IA (`ExtractorBedrock`)

`backend/infrastructure/ia/bedrock_extractor.py`, con la API Converse de Bedrock. El
modelo sale de `BEDROCK_MODEL_ID`; si no está, la IA queda apagada. Los demás
parámetros `BEDROCK_*` están en la
[configuración](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#ia-bedrock). En AWS
usa los permisos del rol de la tarea, sin llaves.

- Lee los seis tipos de documento y devuelve los datos en JSON para prellenar el
  formulario.
- Cada PDF se recorta a las primeras 7 páginas antes de enviarlo.
- La cédula admite PDF, JPG y PNG; los demás, solo PDF. Extensión, tipo y tamaño se
  validan antes de guardar o de llamar a la IA.
- La llamada corre en un hilo aparte para no bloquear el servidor.
- La IA se usa al subir cada documento. Las rutas de prellenar y validar bajo demanda
  están apagadas porque ninguna pantalla las usa
  ([cómo encenderlas](../produccion/configuracion/VARIABLES_DE_ENTORNO.md#ia-rutas-bajo-demanda)).

### Validación cruzada de documentos

`backend/services/validacion/orquestador.py`. Después de la extracción, cinco
validadores revisan cada documento (cámara de comercio, RUT, estados financieros,
cédula y referencia bancaria) y un validador cruzado comprueba que coincidan entre sí
(por ejemplo, el NIT del RUT con el del certificado de existencia).

### Archivos (`S3Storage` y `LocalStorage`)

`backend/infrastructure/storage/backend.py`. `STORAGE_BACKEND=s3` en AWS (bucket en
`S3_BUCKET`) y `local` en desarrollo (carpeta `UPLOAD_DIR`). En S3, las descargas usan
enlaces firmados de corta duración. Cuando un proceso necesita el archivo en disco (por
ejemplo, para mandarlo a Zoho), se descarga a un temporal que se borra al terminar.

### Consulta de listas cautelares

Tiene documentación propia en [`docs/listas/`](../listas/ARQUITECTURA_LISTAS.md). En
resumen: las consultas se hacen desde la pestaña «Verificar SAGRILAFT» del portal, las
procesa un trabajador aparte, y una coincidencia es una alerta para revisión humana:
nunca aprueba, rechaza ni cambia el estado del expediente. Hay tres modalidades
implementadas (simulada, archivos locales con OFAC y Tusdatos). Staging y producción usan
Tusdatos contra su sandbox desde el 2026-11-30 ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)).

El circuito anterior (verificación con Tusdatos dentro del expediente y riesgo calculado
contando listas) está retirado: sus rutas responden 410, pero el código sigue en el
repositorio.

## 3. Inicio de sesión del equipo interno (Keycloak)

`backend/api/middleware/autenticacion.py`. Variables: `KEYCLOAK_URL`,
`KEYCLOAK_REALM`, `KEYCLOAK_CLIENT_ID`, `KEYCLOAK_ISSUER_URL`.

- El backend valida el token JWT con las llaves públicas de Keycloak. Las guarda en
  memoria 5 minutos (`JWKS_CACHE_TTL_SECONDS`) y, si Keycloak no responde, sigue usando
  las que tiene para no expulsar a todos por un corte corto.
- `PORTAL_AUTH_DISABLED=true` reemplaza el inicio de sesión por un usuario simulado,
  solo para desarrollo. En cualquier otro `APP_ENV` el backend se niega a arrancar.
- **Permisos por tipo de contraparte:** el rol `acceso_clientes` da acceso a los
  expedientes de clientes y `acceso_proveedores` a los de proveedores. Se aplica al
  listar, crear y reenviar accesos, ver el detalle, descargar documentos y decidir. Sin
  ninguno de los dos, la API responde 403. No existe un rol de administrador.
- Los mismos `acceso_clientes` y `acceso_proveedores` dan las funciones de consulta de
  listas sobre los expedientes de su tipo. La administración de listas tiene roles propios
  (`listas_cargador`, `listas_aprobador`…); ver
  [permisos](../listas/ARQUITECTURA_LISTAS.md#8-seguridad-y-permisos).
- Si una IP manda 10 tokens inválidos en 5 minutos, el backend registra
  `AUTH_ALERT event=brute_force_suspected`.

El cliente `sagrilaft-portal` de Keycloak es público, con PKCE desde el frontend
(`S256`). Según una revisión del 2026-11-03 (no repetida), en los dos ambientes acepta
solo las direcciones del portal y del formulario, y Keycloak no exige PKCE de forma
explícita.

## 4. Acceso de las contrapartes

La contraparte no tiene usuario ni contraseña. Entra con lo que le llega por correo y,
mientras trabaja, el backend la reconoce por una **llave de sesión** que solo sirve para
su formulario.

### Qué recibe por correo

- **Enlace:** `https://<dominio del formulario>/#t=<token>`, con un token aleatorio de
  32 bytes. Va después de `#`, así que el navegador nunca lo manda al servidor y no queda
  en los registros del balanceador. **Sirve una sola vez:** al usarlo, el backend lo
  cambia por otro que nadie conoce (si dos pestañas lo abren a la vez, solo una entra).
  El correo lo avisa.
- **Código de petición y PIN:** para entrar después de usar el enlace o desde otro
  equipo. El PIN tiene 8 caracteres de un alfabeto sin letras ni números que se
  confundan (no hay O, 0, I, 1 ni l) y se guarda cifrado con Argon2.
- **Vigencia del acceso:** 15 días hábiles desde que se crea o se reactiva
  (`DIAS_HABILES_VIGENCIA_ACCESO` en `backend/domain/utils/fechas.py`).

El código está en `backend/services/acceso_manual/acceso_manual_service.py`.

### Cómo entra

| Forma | Ruta | Qué pasa |
|---|---|---|
| Enlace del correo | `POST /api/accesos-manuales/enlace/ingresar`, con el token en el cuerpo | El formulario lee el `#t=`, lo borra de la barra de direcciones y lo cambia por la sesión |
| Código y PIN | `POST /api/formularios/sesion/recuperar-por-acceso` | Si son correctos, abre la sesión |
| Recargar la página | `GET /api/formularios/{id}/sesion` | La pestaña recuerda su formulario y lo recupera sin pedir el PIN, mientras la llave siga vigente |

Un enlace que no existe o ya se usó, un código que no existe o un PIN equivocado dan
siempre el mismo tipo de respuesta. Cuando el código no existe, igual se calcula un hash
de Argon2, para que el tiempo de respuesta no revele si el código era válido.

### La llave de sesión

- **Qué es:** un token firmado (JWT HS256) con el formulario, el acceso y una huella del
  PIN vigente. La firma usa una llave derivada de `SECRET_KEY` solo para esto
  (`backend/infrastructure/seguridad/sesion_formulario.py`).
- **Dónde viaja:** en una cookie que la página no puede leer (HttpOnly), que el navegador
  no manda en peticiones que nacen en otro sitio (SameSite=Strict) y que dura lo mismo que
  la llave. Hay **una cookie por formulario**, con su id en el nombre, para que dos
  formularios abiertos en el mismo navegador no se pisen. En staging y producción se llama
  `__Host-sesion-formulario-<id>` y exige HTTPS; en local, `sesion-formulario-<id>`
  (`backend/api/sesion_cookie.py`). La llave nunca va en una URL ni en el cuerpo de las
  respuestas.
- **Cuánto dura:** 60 minutos. Mientras la persona escribe, toca o hace clic, el
  formulario la renueva como mucho una vez cada 5 minutos
  (`POST /api/formularios/{id}/sesion/renovar`). Una pestaña abierta sin uso no se renueva
  sola. Cinco minutos antes de que venza aparece un aviso con el botón «Seguir
  trabajando»; si vence, vuelve a la pantalla de ingreso. El tiempo se mide con la hora
  del servidor, no con la del computador.
- **Tope:** nunca pasa de 12 horas desde el ingreso ni de la fecha de vencimiento del
  acceso. Llegado el tope, el aviso dice que hay que volver a ingresar con código y PIN.
- **Deja de servir** si el equipo interno reenvía el acceso con un PIN nuevo, si el
  acceso vence o si la persona pulsa «Salir» (`DELETE /api/formularios/{id}/sesion`, que
  borra la cookie).

### Qué protege la llave

Todas las rutas del formulario exigen la llave de **ese** formulario: guardar, listar,
subir y borrar documentos, enviar, descargar el PDF y las rutas de IA bajo demanda. Sin
llave, con una falsa, con la de otro formulario o con una vencida responden `401` con el
mismo mensaje y registran `SECURITY event=SESSION_INVALID` (sin escribir la llave).

Las únicas rutas públicas de `/api` son la fecha del servidor, los dos ingresos y el
webhook de Zoho (con firma HMAC). La prueba `tests/contracts/test_rutas_protegidas.py`
falla si alguien agrega una ruta sin protegerla. Ya no existen crear un formulario desde
el navegador, leer un formulario por su código ni rutas con el token en la URL: el
formulario lo crea el equipo interno al dar el acceso.

- **Origen de la petición:** todo lo que cambia algo (POST, PUT, DELETE), incluidos los
  dos ingresos, tiene que traer la cabecera `Origin` de una de las direcciones de
  `FRONTEND_URL`. Si no, responde `403` y registra `SECURITY event=ORIGIN_REJECTED`. Las
  lecturas no la exigen. Los navegadores la mandan siempre en estos casos (probado en
  Chrome, Firefox y WebKit, el motor de Safari).
- **Enviar** ya no pide el PIN: basta la llave.
- **PDF del formulario enviado:** `GET /api/formularios/{id}/pdf`, por el id y con la
  llave. Con S3 responde un enlace temporal de 5 minutos en JSON (sin caché); en local,
  el archivo.
- **Límite de intentos por IP** (`backend/api/limitador.py`): 5 por minuto al ingresar
  con código y PIN, 30 con el enlace, 30 renovaciones, 10 envíos y 60 subidas. La IP real
  se obtiene en `backend/api/ip_cliente.py`: la última dirección que agrega el balanceador
  ([runbook](../operacion/RUNBOOK_OPERATIVO.md#ip-real)). Cada proceso del backend lleva su
  propia cuenta, así que el límite real es algo mayor que el configurado. El límite
  global por IP lo pone el cortafuegos.

### En la página

- **Política de seguridad (CSP)** en `frontend/apps/formulario-publico/nginx.conf`: la
  página solo puede conectarse con su propio dominio (`connect-src 'self'`). Si alguien
  lograra inyectar código, no podría mandar los datos del formulario a otro sitio. El PDF
  de S3 se abre como navegación, no como conexión, así que no lo afecta.
- **Cabeceras de seguridad** (nosniff, CSP, Referrer-Policy y las demás) en todas las
  respuestas, también en los JS, CSS e imágenes, en el formulario y en el portal.
- **Borrador local:** el formulario guarda una copia en el navegador mientras se
  escribe. Al pulsar «Salir», si quedó guardado en el servidor, se borra esa copia.

### Pruebas

- Backend: `tests/integration/test_sesion_*.py`, `test_enlace_un_solo_uso.py` y la de
  rutas protegidas.
- Navegadores reales contra el backend real:
  `tests/integration/test_formulario_en_navegadores.py` (cómo correrla en
  [tests/integration/README.md](../../tests/integration/README.md)).

## 5. Auditoría

- **En la misma transacción:** cada cambio de estado escribe su evento en
  `eventos_formulario` junto con el cambio. Si falla la auditoría, no se guarda el
  cambio.
- **Cada evento guarda** quién lo hizo, de qué estado a qué estado y los datos de la
  decisión (motivo, justificación, número de corrección…).
- **Cambios hechos por fuera de la aplicación:** un trigger de la base registra como
  `CAMBIO_DIRECTO_BD` cualquier cambio de estado que no venga del backend (migración
  `a1b2c3d4e5f6`). El informe lo marca como alerta.
- **Informe de auditoría en PDF** (`AuditoriaService.generar_reporte_pdf()` en
  `backend/services/auditoria/auditoria_service.py`): línea de tiempo, documentos con su
  huella SHA-256 y, al final, un sello HMAC-SHA256 hecho con `SECRET_KEY` (el secreto
  `app_secret`) que permite comprobar que el informe no se modificó.
