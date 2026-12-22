# Pendientes de producción

Lista única de tareas de SAGRILAFT. Cada tarea tiene un código (P01, P02…) que no
cambia: los demás documentos enlazan el código en vez de copiar su estado.

- Qué versión corre en cada ambiente: su página de salud ([guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md#paso-4-comprobar)).
- Cómo se hace algo: [guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md) o [runbook](../operacion/RUNBOOK_OPERATIVO.md).
- Valores de configuración: [Configuración en AWS](configuracion/MATRIZ_AWS_CONFIG.md).

Revisado el 2026-12-04. Los datos de AWS son del 30 de noviembre, salvo los que dicen otra
fecha: el rol del equipo ya no puede leer ECS, SSM, RDS ni CloudWatch
([qué puede hacer el rol](configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo)).
Los permisos de la cuenta anterior están pedidos a Cloud ([P23](#p23)); los de la cuenta nueva van en
[P24](#p24) y el despliegue desde GitHub, en [P25](#p25).

Para cerrar una tarea: anotar fecha, ambiente y evidencia, y pasarla a la
[tabla de cierres](#cierres) sin cambiar su código.

<a id="corte"></a>
## 1. Antes de abrir producción

<a id="p01"></a>
### P01 — Tag y notas de versión

**Estado:** 🟡 Parcial.

Las releases se hacen y se verifican con `deploy_release.py`. Falta crear el tag
(`vX.Y.Z`) sobre el SHA que se apruebe en el Go (hoy en producción: `9ba756e`) y escribir sus notas en
un `CHANGELOG.md`, que todavía no existe ([guía](despliegue/GUIA_DESPLIEGUE_LOCAL.md#release)).
El repositorio no tiene ningún tag.

<a id="p02"></a>
### P02 — Go final de apertura

**Estado:** 🟡 Parcial.

Están definidos quién decide, los criterios, los riesgos aceptados y cómo volver atrás
([registro P02](despliegue/P02_GO_NO_GO_ROLLBACK.md)). Falta el acta del Go final firmada
por Andrés Hurtado, con el SHA, la fecha, los riesgos aceptados y el resultado de cada
criterio. El Go del 2026-10-06 solo autorizó empezar el corte, no abrir a usuarios.

<a id="p05"></a>
### P05 — Firma automática en producción

**Estado:** 🔴 Bloqueado: la cuenta de Zoho Sign no tiene créditos de API.

Desde el 2026-11-25 producción firma en **modo de pruebas** (`ZOHO_SIGN_TESTING=true`): los
documentos salen con marca de agua, sin validez legal y sin gastar créditos. Para cerrar esta
tarea también hay que volver a `false` (`-c zohoSignTesting=false` en los scripts y planes de
producción).

El único intento en producción (2026-11-03, 17:09 UTC) lo rechazó Zoho con `code 12000`
(«Compre créditos de Zoho Sign para enviar documentos a través de la API»). Desde
entonces no hubo más intentos ni llamadas al webhook. Ese intento probablemente dejó un
borrador en Zoho ([P16](#p16)). El saldo de créditos no se pudo consultar: hay que
revisarlo en la consola de Zoho.

Para cerrar: con créditos, firmar un expediente de prueba y comprobar que el webhook lo
pase a `FIRMADO` sin intervención, con el PDF firmado en S3 y la auditoría registrada.
En staging ya funciona ([runbook](../operacion/RUNBOOK_OPERATIVO.md#zoho)).

<a id="p06"></a>
### P06 — Alarmas probadas de punta a punta

**Estado:** 🟡 Parcial.

Producción tiene 16 alarmas, todas en `OK` el 2026-11-30, que avisan por SNS a un solo
correo confirmado. Ninguna vigila el trabajador de listas ni los créditos de Tusdatos
([P15](#p15)). La ruta CloudWatch → SNS → correo se probó el 2026-10-07 forzando el
estado de una alarma. Falta:

1. Decidir si se agregan más destinatarios. Los once de la lista original se retiraron
   el 2026-10-21 porque nunca confirmaron; volver a incluirlos requiere autorización
   ([destinatarios](configuracion/MATRIZ_AWS_CONFIG.md#destinatarios)).
2. Provocar una alarma con una métrica real y comprobar que el aviso llegue en menos de
   cinco minutos, o aceptar el riesgo por escrito en el Go.

<a id="p07"></a>
### P07 — Prueba funcional y de correo en producción

**Estado:** 🔴 Pendiente.

Hacer un recorrido completo con datos ficticios: crear un acceso, recibir el correo
(Gmail y Outlook), guardar, subir adjuntos y usar la IA, radicar, devolver, corregir,
aprobar, firmar y cerrar. Comprobar inicio de sesión y roles, y que no haya errores.
Archivar la evidencia aparte de la de staging. El
[recorrido de staging](../evidencia/e2e-staging/EVIDENCIA_E2E_STAGING_2026-10-01.md) sirve
de guía.

Los usuarios internos y sus roles ya están creados en el Keycloak de producción (revisado
el 2026-10-27 en la consola). Los datos de prueba anteriores ya se borraron ([P21](#p21)).

<a id="p22"></a>
### P22 — Probar en staging el acceso nuevo de las contrapartes

**Estado:** 🔴 Pendiente: el cambio está en la rama `fix/sesion-formulario`, sin desplegar. Bloqueada
por [P23](#p23): sin ese permiso no se puede desplegar en staging.

El formulario cambió su forma de entrar: llave de sesión en cookie, revisión de `Origin`,
enlace del correo de un solo uso (`/#t=`) y aviso antes de que venza la sesión
([cómo funciona](../arquitectura/ARQUITECTURA_CORE.md#4-acceso-de-las-contrapartes)).
Las pruebas automáticas pasan en Chrome, Firefox y WebKit (el motor de Safari, también con
pantalla de iPhone). Falta, en staging:

1. **`FRONTEND_URL` real.** El rol del equipo no puede leer SSM. Quien pueda, ejecuta
   `aws ssm get-parameter --region us-east-1 --name /sagrilaft/<ambiente>/config/FRONTEND_URL --query Parameter.Value`
   para `staging` y `prod` (en la cuenta nueva: `/bld/stag/sagrilaft/api/frontend_url` y `/bld/prod/sagrilaft/api/frontend_url`).
   Debe decir `https://<dominio del formulario>,https://<dominio del portal>`. Si no
   coincide con la dirección con que se abre el formulario, nadie podrá ingresar.
2. **Safari real (Mac y iPhone) y Edge**, que no se pudieron probar en el equipo de
   desarrollo: ingresar con el enlace y comprobar que desaparece de la dirección; volver a
   abrir el mismo enlace (debe pedir código y PIN); ingresar con código y PIN; subir un
   documento; recargar la página (debe seguir adentro); pulsar «Salir»; enviar y descargar
   el PDF.
3. En los registros, que no aparezca `SECURITY event=ORIGIN_REJECTED` durante esas pruebas.

<a id="p23"></a>
### P23 — Permisos para operar SAGRILAFT en la cuenta anterior (874641912777)

**Estado:** 🟡 Esperando a Cloud: ticket #209683, enviado el 2026-12-22 y asignado a Cloud. El
complemento del DNS se envió el mismo día, como respuesta al ticket.

Con el permission set actual (`PS-PowerUserAccess`) solo se pueden listar los servicios de ECS
(revisado el 2026-12-22). No se puede desplegar, encender ni apagar staging o producción, ni ver
su configuración, logs, base, balanceador o firewall.

**Qué se pidió:** un permission set nuevo para SAGRILAFT (por ejemplo, `PS-SAGRILAFT-Deploy`), con
dos políticas administradas, una de lectura y otra de escritura, limitadas a los recursos de
SAGRILAFT de staging y producción. Es temporal: mientras SAGRILAFT siga en esa cuenta. Cubre CDK y
sus roles, las imágenes, los servicios, la base de datos y su actualización, los secretos, el
candado del despliegue, las etiquetas, los logs, el balanceador y el firewall. Las políticas se
guardan fuera del repositorio, en la carpeta de tickets del equipo.

**Complemento:** una tercera política para editar en la zona `ia.blend360.com`, que se queda en esa
cuenta, solo los registros de las 3 direcciones de producción y los de validación de su
certificado. Sirve para validar el certificado HTTPS de la cuenta nueva y, el día del cambio,
apuntar las direcciones al balanceador nuevo o devolverlas si algo falla. La firma de correo
(DKIM) sigue a cargo de Cloud.

**Qué desbloquea:** comparar la copia de la cuenta anterior con el staging real, encender staging y
desplegar las ramas terminadas para probarlas (entre ellas, el acceso nuevo de las contrapartes de
`fix/sesion-formulario`); y operar la producción de esa cuenta si hace falta antes de retirarla.

**Para cerrarla:** repetir las consultas de prueba y confirmar que ya no se niega nada.

<a id="p24"></a>
### P24 — Permisos para alojar producción en la cuenta nueva (BLD - PROD - Apps Internal)

**Estado:** 🔴 Pendiente: pedido en borrador. Se envía cuando todo quede probado en la cuenta
anterior ([P23](#p23)).

**Qué pide:**
- Un permission set de despliegue (`PS-SAGRILAFT-Deploy`), con dos políticas limitadas a
  `bld-prod-sagrilaft-*`, para desplegar con CDK y operar producción. Lo que CDK puede crear,
  cambiar o borrar lo limitan las tres políticas del rol de ejecución de CDK, que Cloud pone al
  preparar la cuenta.
- Un acceso de solo lectura aparte, que no puede abrir los documentos de las contrapartes ni leer
  los secretos.
- Lo que solo puede hacer Cloud, una vez: preparar la cuenta para CDK, crear los permission sets,
  crear el usuario SMTP limitado al remitente de SAGRILAFT, sacar el correo del modo de prueba y
  anotar en la zona los 3 registros de la firma de correo (DKIM).
- El rol `bld-prod-sagrilaft-bedrock`, con permiso solo para Amazon Nova Pro
  (`amazon.nova-pro-v1:0`, `bedrock:InvokeModel`), que solo puede usar el rol del backend.

**Lo que hacemos nosotros:** pedir el certificado de las 3 direcciones y registrar el dominio en el
correo, con el permission set de despliegue; anotar los registros del certificado y, el día del
cambio, apuntar las direcciones, con el permiso del complemento de [P23](#p23).

El pedido va con las políticas ya validadas y los comandos listos para Cloud (carpeta de tickets
del equipo). Antes de enviarlo falta el volumen diario de correos, que pide AWS para sacar el
correo del modo de prueba.

**Qué desbloquea:** el primer despliegue en la cuenta nueva. El backend ya sabe usar el rol de
Bedrock (rama `feature/rol-bedrock`, sin unir): pide el rol con la variable `BEDROCK_ROLE_ARN` y ya
no tiene permisos propios de Bedrock.

**Ojo:** el rol `bld-prod-sagrilaft-bedrock` debe existir antes del primer despliegue en la cuenta
nueva. Sin él, los documentos se suben igual pero sin lectura con IA.

<a id="p25"></a>
### P25 — Desplegar desde GitHub Actions

**Estado:** 🔴 Pendiente: depende de [P24](#p24).

Seguridad pidió que en la cuenta nueva el despliegue lo haga una identidad exclusiva desde GitHub
Actions. Mientras ese flujo no exista, se despliega a mano con el permission set de [P24](#p24).
Hoy el CI solo corre pruebas y no entra a AWS ([P11](#p11)).

**Qué falta:** crear el flujo de despliegue en GitHub Actions (subir las imágenes, actualizar la
base y desplegar con CDK en la cuenta nueva) y pedir a Cloud su identidad en un ticket aparte,
preferiblemente un rol con OIDC de GitHub, sin llaves guardadas. El flujo solo corre a mano o al
unir a `main`.

**Para cerrarla:** un despliegue completo en la cuenta nueva hecho desde GitHub Actions.

## 2. Operación

<a id="p09"></a>
### P09 — Ver actuar el autoescalado

**Estado:** 🟡 No bloqueante.

En la prueba de carga de staging no se llegó al umbral, porque el límite de peticiones
por IP frenó el tráfico ([runbook](../operacion/RUNBOOK_OPERATIVO.md#historial)). Queda
observarlo con carga desde varios orígenes o en un pico real.

<a id="p10"></a>
### P10 — Ensayar la restauración en producción

**Estado:** 🟡 Pendiente; riesgo aceptado en [P02](despliegue/P02_GO_NO_GO_ROLLBACK.md#riesgo-rds).

Restaurar una copia de producción en una instancia temporal, comprobar los datos, medir
el tiempo y borrar solo la temporal ([procedimiento](../operacion/RUNBOOK_OPERATIVO.md#restauracion)).
Keycloak usa la misma base, así que una restauración también devuelve usuarios y sesiones
al momento de la copia.

Hoy nadie del equipo puede hacerlo: el rol de AWS no tiene permisos sobre RDS (ni crear,
ni listar, ni restaurar copias). Hace falta que el administrador de la cuenta lo haga o
dé esos permisos. Lo mismo aplica a la copia previa a la apertura
([P02](despliegue/P02_GO_NO_GO_ROLLBACK.md#datos-go)).

## 3. Mejoras y verificaciones externas

<a id="p11"></a>
### P11 — GitHub sin acceso a AWS

**Estado:** 🟡 Parcial. Solo falta borrar un ambiente vacío, y no bloquea nada (sigue ahí
el 2026-12-04).

El CI ya no entra a AWS: solo corre pruebas ([qué revisa](despliegue/GUIA_DESPLIEGUE_LOCAL.md#ci)).
Antes publicaba imágenes con el rol compartido `GithubActionsOIDC-DeployRole`, que acepta
cualquier repositorio de la organización y tiene permisos de más, y fallaba desde el 18 de
noviembre porque ese rol no lee SSM. El cambio se unió a `main` el 2026-11-24 (PR #3), y
el CI de `main` volvió a verde.

Limpieza en GitHub del 2026-11-24:

- Se borraron las variables `AWS_ROLE_TO_ASSUME`, `AWS_ACCOUNT_ID`, `HOSTED_ZONE_ID` y
  `CERTIFICATE_ARN`. El secreto `ALERTAS_STAGING` no existía.
- Se borraron los secretos `VITE_KEYCLOAK_CLIENT_ID`, `VITE_KEYCLOAK_REALM`,
  `VITE_KEYCLOAK_URL` y `VITE_PORTAL_INTERNO_URL`, de junio de 2026. Ningún workflow los
  usó nunca: las imágenes toman esos valores de SSM o del `.env` del ambiente.
- Falta borrar el ambiente `production` de *Settings → Environments*. Lo creó solo el CI
  anterior, que lo mencionaba; está vacío y el CI nuevo no lo vuelve a crear. Borrarlo
  requiere ser administrador del repositorio.

El rol compartido no se toca en AWS: lo pueden usar otros repositorios. Si más adelante se
quiere publicar en staging desde GitHub, hay un rol propio preparado, limitado a staging
([pasos](../../infra/sagrilaft/policies/github-staging/README.md)).

<a id="p12"></a>
### P12 — Proteger las ramas `dev` y `main`

**Estado:** 🔴 Sin protección (verificado el 2026-12-04: `branches/main/protection` responde 404, no hay rulesets, la rama por defecto sigue siendo `main` y el borrado automático de ramas está apagado). `dev` existe desde el 2026-11-24.

Un administrador del repositorio debe proteger las dos ramas del
[flujo](despliegue/GUIA_DESPLIEGUE_LOCAL.md#ramas): exigir PR, al menos una revisión y las
cuatro revisiones del CI en verde. Se puede hacer en *Settings → Branches* o con:

```bash
for rama in dev main; do
gh api -X PUT repos/ai-scm/Sagrilaft/branches/$rama/protection --input - <<'JSON'
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["Secretos (gitleaks)", "Backend", "Frontend", "Infraestructura"]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": { "required_approving_review_count": 1 },
  "restrictions": null
}
JSON
done
```

Los nombres deben coincidir con los de los jobs de `ci.yml`. Si cambian, hay que cambiarlos
aquí también.

También en *Settings → General*: dejar `dev` como rama por defecto, para que los PR nuevos
apunten ahí, y activar *Automatically delete head branches*, para que GitHub borre la rama
al unir su PR.

<a id="p14"></a>
### P14 — Caso de uso de SES ante AWS

**Estado:** 🔴 Abierto; no bloquea.

El caso de uso registrado ante AWS para la cuenta tiene la URL y la descripción de otro
proyecto. Hay un ticket con el administrador de la cuenta compartida. Falta que lo
actualice y guardar la confirmación.

<a id="p15"></a>
### P15 — Activar la consulta de listas

**Estado:** 🟡 En pruebas: producción consulta el **sandbox** de Tusdatos desde el 2026-11-30.
No hay ninguna consulta todavía. No bloquea la apertura si Cumplimiento lo acepta.

El código ya admite Tusdatos en producción (desde el 2026-11-27). Para pasar al servicio real
falta:

1. El contrato con Tusdatos (la propuesta comercial venció el 2026-07-22) y que habiliten el
   API Token. Con la cuenta de cortesía crearlo dio 403.
2. Credenciales reales en `/bld/prod/sagrilaft/tusdatos` (hoy, en la cuenta anterior, las de prueba
   del sandbox en `sagrilaft/prod/tusdatos_credentials`).
3. Corregir los scripts `deploy:prod`/`diff:prod` de `infra/sagrilaft/package.json` y el
   ejemplo `scripts/despliegue/deploy_release.example.json`, que todavía dicen
   `proveedorListasCautela=deshabilitado`. Un `cdk deploy` con esos scripts apagaría Tusdatos.
4. Alarmas sobre los créditos (`TusdatosCreditosRestantes`) y sobre el trabajador de listas.
5. La prueba de punta a punta en producción, que no se ha ejecutado
   ([plan](../listas/PRUEBAS_E2E_TUSDATOS.md#produccion)).

La separación entre consultas de prueba y reales, que también era necesaria, está en
producción desde el 2026-12-03.

Los pasos del día de la compra están en
[TUSDATOS.md, «Activar en producción»](../listas/TUSDATOS.md#activar-en-producción).

**Sin confirmar:** si Cumplimiento aprobó por escrito operar sin consulta de listas
mientras tanto. Es un riesgo de cumplimiento, no técnico. Lo pendiente del módulo está
en [Operación de listas](../listas/OPERACION_PRUEBAS_Y_PENDIENTES.md#7-pendientes).

<a id="p16"></a>
### P16 — Borradores huérfanos en Zoho

**Estado:** 🔴 Limitación aceptada.

Si Zoho crea el borrador pero falla el envío, el sistema no guarda el `request_id` y no
puede cancelarlo ([detalle](../operacion/RUNBOOK_OPERATIVO.md#huerfanos)). Ya hay al menos
uno, del 2026-11-03.

<a id="p17"></a>
### P17 — Ampliar la documentación técnica

**Estado:** 🔴 Mejora no bloqueante.

Documentar el modelo de datos, el contrato HTTP y la arquitectura del frontend (React,
Keycloak, Axios).

<a id="p18"></a>
### P18 — Evidencia complementaria de staging

**Estado:** ⚪ Sin evidencia suficiente.

Falta acreditar que se invalidaron todos los accesos de prueba. Si la evidencia se va a
compartir fuera del equipo, hacer copias anonimizadas: las capturas y el PDF de
[staging](../evidencia/e2e-staging/EVIDENCIA_E2E_STAGING_2026-10-01.md) tienen datos
sensibles. No se modifican los originales.

<a id="p19"></a>
### P19 — Más pruebas automáticas en CI

**Estado:** 🟡 Parcial.

El CI corre las pruebas del backend, del formulario público y de infraestructura, y
compila los dos frontends. Faltan: pruebas contra PostgreSQL (las de persistencia de
listas se saltan), pruebas propias del portal interno y las de navegador (Playwright). Los comandos están en el
[README del arnés](../../tests/integration/README.md).

<a id="p26"></a>
### P26 — Unir a `dev` la limpieza de la verificación SAGRILAFT vieja

**Estado:** 🔴 Pendiente: rama `fix/codigo-muerto-sagrilaft` (un commit), con copia en GitHub,
sin unir.

Quita la verificación SAGRILAFT vieja, que ya no usa nadie: su servicio, la dependencia que
lo entregaba y lo que quedaba de ella en la ruta y los esquemas de expedientes. No cambia nada
de lo que ve el usuario.

**Para cerrarla:** unirla a `dev` con `merge --no-ff`, con las pruebas en verde.

<a id="cierres"></a>
## 4. Cerrado

<a id="p03"></a><a id="p04"></a><a id="p08"></a><a id="p13"></a><a id="p21"></a>

| Tarea o decisión | Fecha y alcance | Evidencia |
|---|---|---|
| P03 — Configuración de producción | 2026-10-20: secretos de SMTP y Zoho conciliados con `.env.prod`; 2026-10-27: DNS, TLS, SSM, S3 y Bedrock responden desde el contenedor del backend | [Configuración en AWS](configuracion/MATRIZ_AWS_CONFIG.md) |
| P04 — Primer despliegue de producción | 2026-10-21, `f8d9dcf`; el lock que quedó tomado se liberó el 2026-10-24 | Sin evidencia guardada |
| P08 — HSTS y consola de Keycloak | 2026-10-21: HSTS en los tres dominios. 2026-10-24: regla de WAF para `/admin` y `/realms/master`, probada en staging | Regla en `cortafuegos-web.ts` |
| P13 — CDK Diff en CI | 2026-11-24: retirado en la rama `ci/ci-basico-sin-aws`, porque necesitaba leer toda la cuenta de AWS. El diff se hace a mano y se pega en el PR | [Guía](despliegue/GUIA_DESPLIEGUE_LOCAL.md#infraestructura) |
| P20 — Eliminado a pedido del usuario | 2026-11-23 | — |
| P21 — Datos de prueba | 2026-12-04: se borraron de la base y de S3 en staging (1102 filas, 246 archivos) y producción (97 filas, 79 versiones de archivos). Keycloak no se tocó. Las copias manuales de la base anteriores a esa fecha siguen teniendo datos de prueba | `tmp/limpieza-p21-20261204/RESUMEN.md` (fuera de git); procedimiento en el [runbook](../operacion/RUNBOOK_OPERATIVO.md#limpieza) y scripts en `scripts/aws/limpieza_datos_prueba/` |
| Flujo completo en staging, con firma, auditoría y cierre | 5 y 6 de octubre | [E2E](../evidencia/e2e-staging/EVIDENCIA_E2E_STAGING_2026-10-01.md) |
| Migraciones desde cero en PostgreSQL | 1 de octubre | [Validación local](../evidencia/e2e-staging/VALIDACION_STAGING_E2E.md) |
| Simulacros de staging (carga, restauración, alarmas, Zoho, SES) | Septiembre y octubre | [Runbook, historial](../operacion/RUNBOOK_OPERATIVO.md#historial) |
| Pruebas del backend obligatorias en CI | 19 de septiembre | [Workflow](../../.github/workflows/ci.yml) |
| Volumen acordado con negocio | 27 de septiembre: unas 100 contrapartes al mes | Decisión registrada |
