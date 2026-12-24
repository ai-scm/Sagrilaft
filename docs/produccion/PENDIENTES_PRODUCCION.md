# Pendientes de producción

Lista única de tareas de SAGRILAFT. Cada tarea tiene un código (P01, P02…) que no
cambia: los demás documentos enlazan el código en vez de copiar su estado.

- Qué versión corre en cada ambiente: su página de salud ([guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md#paso-4-comprobar)).
- Cómo se hace algo: [guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md) o [runbook](../operacion/RUNBOOK_OPERATIVO.md).
- Valores de configuración: [Configuración en AWS](configuracion/MATRIZ_AWS_CONFIG.md).

Revisado el 2026-12-22. Los datos de AWS son del 30 de noviembre, salvo los que dicen otra
fecha: el rol del equipo ya no puede leer ECS, SSM, RDS ni CloudWatch
([qué puede hacer el rol](configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo)).
Los permisos de la cuenta anterior están concedidos ([P23](#p23)); los de la cuenta nueva van en
[P24](#p24) y el pipeline de despliegue, en [P25](#p25).

**Plan de despliegue (2026-12-23).** Hay 10 ramas listas con cambios de seguridad, correos
y limpieza de código. Los permisos de la cuenta anterior ya están concedidos ([P23](#p23)):
unir a `dev` con PRs → desplegar en staging desde `dev` → probar → si todo funciona, pasar
`dev` a `main` con un PR y desplegar en producción (cuenta 874641912777). Las 3 ramas de
la cuenta nueva (nomenclatura Blend, firewall por países y rol de Bedrock) quedan aparte
hasta que la cuenta 703552289794 esté lista.

**Bloqueantes (2026-12-23):**
- **Ticket #209683** (permisos en la cuenta 874): concedido el 2026-12-23, lectura probada,
  falta probar el despliegue en staging ([P23](#p23)).
- **Zoho Sign sin créditos** ([P05](#p05)): las firmas están en modo de prueba desde el
  2026-11-25. En staging funciona, pero en producción los documentos salen con marca de
  agua y sin validez legal.
- **Ticket de la cuenta nueva**: borrador listo, sin enviar. El CI/CD pasa a AWS
  CodePipeline en la cuenta nueva. Esperando respuesta de Andrés sobre el primer montaje
  del pipeline.
- **Ticket de correos (cuenta nueva, aparte)**: sin crear. Para que la producción en la
  cuenta nueva pueda enviar correos hay que pedir: usuario SMTP
  (`bld-prod-sagrilaft-smtp`), sacar SES del modo de prueba (falta el volumen diario de
  correos), permiso de SES para el rol de CodeBuild (`ses:CreateEmailIdentity`) y los 3
  registros DKIM en la zona `ia.blend360.com` de la cuenta 874641912777.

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

**Estado:** 🟡 Concedido el 2026-12-23. La lectura se probó sin error; la escritura se
prueba al desplegar staging.

Cloud creó el permission set `PS-SAGRILAFT-Deploy` con dos políticas (lectura y escritura)
y el complemento de DNS, ticket #209683. La lectura se probó sin error
(foto en la carpeta de tickets, `foto_estado_2026-12-23.md`).

**Para cerrarla:** desplegar staging con este permission set y confirmar que el despliegue
completo funciona.

<a id="p24"></a>
### P24 — Permisos para alojar producción en la cuenta nueva (BLD - PROD - Apps Internal)

**Estado:** 🔴 Pendiente: pedido en borrador. Se envía cuando todo quede probado en la cuenta
anterior ([P23](#p23)).

**Qué pide:**
- Un acceso de solo lectura para mi usuario, que no puede abrir los documentos de las
  contrapartes ni leer los secretos.
- Los roles de despliegue de CodePipeline y CodeBuild, con los permisos de lectura y
  escritura probados en PS-SAGRILAFT-Deploy como base, limitados a
  `bld-prod-sagrilaft-*`. Lo que CDK puede crear, cambiar o borrar lo limitan las tres
  políticas del rol de ejecución de CDK, que Cloud pone al preparar la cuenta.
- La primera instalación del pipeline (permiso temporal para mi usuario o que la haga
  Cloud directamente).
- El rol `bld-prod-sagrilaft-bedrock`, con permiso solo para Amazon Nova Pro
  (`amazon.nova-pro-v1:0`, `bedrock:InvokeModel`), que solo puede usar el rol del
  backend.

**Lo que hacemos nosotros:** pedir el certificado de las 3 direcciones y, el día del
cambio, apuntar las direcciones, con el permiso del complemento de [P23](#p23).

El pedido va con las políticas ya validadas y los comandos listos para Cloud (carpeta de
tickets del equipo).

**Qué desbloquea:** el primer despliegue en la cuenta nueva. El backend ya sabe usar el
rol de Bedrock (rama `feature/rol-bedrock`, sin unir): pide el rol con la variable
`BEDROCK_ROLE_ARN` y ya no tiene permisos propios de Bedrock.

**Ojo:** el rol `bld-prod-sagrilaft-bedrock` debe existir antes del primer despliegue en
la cuenta nueva. Sin él, los documentos se suben igual pero sin lectura con IA.

<a id="p25"></a>
### P25 — Pipeline de despliegue con CodePipeline

**Estado:** 🔴 Pendiente: depende de [P24](#p24).

En la cuenta nueva el despliegue lo hace AWS CodePipeline con CodeBuild. El código sigue
en GitHub y lo lee una conexión (CodeStar Connections) aprobada por un administrador de
GitHub. El pipeline solo despliega producción, con aprobación manual antes de ejecutar.
En la cuenta nueva no se despliega nada hasta que exista el pipeline, salvo la primera
instalación ([P24](#p24)).

Hoy el CI solo corre pruebas y no entra a AWS ([P11](#p11)).

**Qué falta:** crear el pipeline en la cuenta nueva (CodePipeline + CodeBuild + la
conexión a GitHub), con los permisos de [P24](#p24). La primera instalación necesita un
permiso temporal o que la haga Cloud.

**Para cerrarla:** un despliegue completo en la cuenta nueva hecho desde el pipeline, con
aprobación manual.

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

**Estado:** 🔴 Sin protección (verificado el 2026-12-04: `branches/main/protection` responde
404, no hay rulesets, la rama por defecto sigue siendo `main` y el borrado automático de
ramas está apagado). `dev` existe desde el 2026-11-24.

Un administrador del repositorio debe proteger las dos ramas del
[flujo](despliegue/GUIA_DESPLIEGUE_LOCAL.md#ramas): todo cambio entra por PR y el CI debe
pasar. Hoy hay un solo desarrollador, así que no se exige aprobación de otra persona;
cuando haya más de uno, agregar al menos una aprobación. Se puede hacer en
*Settings → Branches* o con:

```bash
for rama in dev main; do
gh api -X PUT repos/ai-scm/Sagrilaft/branches/$rama/protection --input - <<'JSON'
{
  "required_status_checks": {
    "strict": true,
    "contexts": ["Secretos (gitleaks)", "Backend", "Frontend", "Infraestructura"]
  },
  "enforce_admins": true,
  "required_pull_request_reviews": null,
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
2. Credenciales reales en `sagrilaft/prod/tusdatos_credentials` (hoy, las de prueba del sandbox).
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

<a id="p20"></a>
### P20 — Versiones firmadas anteriores al corregir

**Estado:** 🟡 Decisión tomada, falta verificar retención en S3.

Al corregir un formulario ya firmado, el PDF firmado anterior queda guardado en S3 pero
sin referencia en el sistema (`ruta_documento_firmado` se sobrescribe con la nueva key).
El portal muestra solo la última versión firmada; las anteriores quedan en S3 para
auditoría. Falta verificar que ninguna regla de ciclo de vida de S3 las borre
(revisar las políticas de retención del bucket de documentos en staging y producción).

<a id="p26"></a>
### P26 — Unir a `dev` la limpieza de la verificación SAGRILAFT vieja

**Estado:** 🔴 Pendiente: rama `fix/codigo-muerto-sagrilaft` (un commit), con copia en GitHub,
sin unir.

Quita la verificación SAGRILAFT vieja, que ya no usa nadie: su servicio, la dependencia que
lo entregaba y lo que quedaba de ella en la ruta y los esquemas de expedientes. No cambia nada
de lo que ve el usuario.

**Para cerrarla:** unirla a `dev` con `merge --no-ff`, con las pruebas en verde.

<a id="p27"></a>
### P27 — Modelo de ramas y despliegue

**Estado:** 🟡 Definido, pendiente de aplicar.

Modelo acordado:

- **Dos ramas permanentes:** `dev` (se despliega en staging) y `main` (se despliega en producción).
- Cada arreglo o mejora va en su propia rama (`fix/...` o `feature/...`), entra a `dev`
  con un PR y se borra de GitHub después de unirse.
- Solo lo probado en staging pasa de `dev` a `main` con un PR.
- Arreglos urgentes de producción: rama `hotfix/...` desde `main`, se une a `main` y
  también a `dev`.
- Mientras el despliegue sea a mano, antes de desplegar hay que confirmar la rama y que
  no haya cambios sin guardar.
- Objetivo: pasar al despliegue automático desde GitHub (ver P25 en `docs/pendientes-cuentas`).

**Ramas limpias que reemplazan a las contaminadas con Blend** (2026-12-23):

Las ramas `fix/sesion-formulario`, `feature/copia-cuenta-anterior` y
`feature/cortafuegos-paises-cuenta-anterior` contenían commits de
`feature/nomenclatura-blend` (nombres, etiquetas y tags de Blend) que romperían la
infraestructura de la cuenta anterior. Se separaron en 4 ramas limpias, sin Blend:

| Rama limpia | Qué tiene | Reemplaza a |
|---|---|---|
| `fix/confirmacion-limpieza-datos` (C) | Confirmación antes de limpiar datos fuera de staging | Parte de `fix/sesion-formulario` |
| `fix/apagar-rutas-ia-sin-uso` (B) | Apagar rutas de IA sin pantalla | Parte de `fix/sesion-formulario` |
| `feature/infra-cuenta-anterior-limpia` (A) | Copia de infra + scripts + doc de transición + cortafuegos de la copia | `feature/copia-cuenta-anterior` y `feature/cortafuegos-paises-cuenta-anterior` |
| `fix/sesion-formulario-limpia` (D) | 13 commits de seguridad del formulario (llave de sesión, cookie, CSP, cabeceras, enlace de un solo uso, PDF temporal, docs) | `fix/sesion-formulario` |

Las ramas originales (`fix/sesion-formulario`, `feature/copia-cuenta-anterior`,
`feature/cortafuegos-paises-cuenta-anterior`) quedan de respaldo hasta probar las nuevas
en staging.

`tmp/integracion-cuenta-vieja` no se une a `dev`: es una rama temporal de trabajo.

**Pendiente de decisión: a dónde llegan las respuestas a los correos del sistema.**
Hoy, cuando alguien le da "Responder" a un correo del sistema, la respuesta va a
no-reply (`no-reply-sagrilaft@ia.blend360.com`) porque el dato de respuesta no llega a
las tareas. La copia (rama A) corrige eso y manda las respuestas a
`legal@blend360.com`. La rama de Blend (`feature/nomenclatura-blend`, commit 9304289)
las cambia a `legalcol@blend360.com`. La decisión entre las dos direcciones es del
usuario y está pendiente.

**Orden de unión a `dev`** (después de cada unión, desplegar staging con la copia
`infra/sagrilaft-cuenta-anterior` y probar antes de seguir con la siguiente):

La copia genera la misma infraestructura que la carpeta original (`infra/sagrilaft`),
con dos diferencias:

- **Cortafuegos por países y límite de subidas de archivos**: reglas nuevas en el
  cortafuegos web (WAF) que solo permite tráfico de ciertos países y frena las subidas
  excesivas. Es lo que se quiere probar.
- **Dirección de respuesta de los correos** (`SMTP_REPLY_TO`): hoy los correos de staging
  responden a no-reply porque ese dato no llega a las tareas. Con la copia, las respuestas
  irán a `legal@blend360.com`. La producción de la cuenta vieja no se toca y sigue como
  está.

**Antes del primer despliegue con la copia**, correr la comparación (`cdk diff`) con
credenciales reales de la cuenta vieja y confirmar que no reemplaza ni borra recursos
existentes. Los pasos están en
[TRANSICION_CUENTA_ANTERIOR.md](despliegue/TRANSICION_CUENTA_ANTERIOR.md#origen-de-la-copia).

1. `docs/pendientes-cuentas` — documentación
2. `docs/pendientes-modelo-ramas` — documentación (las dos tocan
   `PENDIENTES_PRODUCCION.md`: al unir la segunda habrá conflicto en ese archivo)
3. `feature/infra-cuenta-anterior-limpia` (A) — va primero porque trae la copia de
   infraestructura y los scripts con los que se despliega staging de la cuenta vieja, y el
   cortafuegos por países que se quiere probar. También debe estar en `dev` antes de
   `feature/nomenclatura-blend`: cuando esa rama cambie los nombres en la carpeta original,
   la copia será la única forma de desplegar staging en la cuenta vieja
4. `fix/codigo-muerto-sagrilaft` (base de las de limpieza)
5. `fix/quitar-cadena-consultor-v1` ← depende de 4
6. `fix/quitar-funciones-listas-v1` (independiente, sale de `dev`)
7. `fix/quitar-servicio-listas-v1` ← depende de 6
8. `fix/confirmacion-limpieza-datos` (C) — independiente
9. `fix/apagar-rutas-ia-sin-uso` (B) — independiente
10. `fix/sesion-formulario-limpia` (D) — independiente, pero ver nota B+D abajo
11. Las demás ramas `fix/` de limpieza — independientes entre sí

**Conflicto entre B y D:** las dos tocan las rutas del formulario (`formulario.py` y
`validacion.py`) y la prueba de las rutas de IA. Al unir la segunda (la que sea) habrá
conflicto en esos archivos. Si D va primero, al unir B la prueba de rutas de IA deberá
incluir la llave de sesión en las rutas apagadas. Si B va primero, al unir D hay que
agregar la protección de IA a las rutas que D protege con sesión.

**B y C ya están en `feature/nomenclatura-blend`:** los commits originales de B y C
siguen dentro de esa rama. Cuando se una para la cuenta nueva, habrá conflicto con lo que
ya esté en `dev` por las ramas limpias. Resolver tomando la versión de `dev` (que ya
tiene los cambios limpios).

**El candado `eb9d340` solo va con `feature/nomenclatura-blend`:** ese commit hace que la
infraestructura original (`infra/sagrilaft`) rechace la cuenta vieja (874641912777). Es
una protección para cuando producción esté en la cuenta nueva. Nunca se une a `dev`
directamente: si se uniera hoy, nadie podría desplegar producción en la cuenta vieja.

**Pruebas en staging después de cada unión:** probar en Safari (Mac y iPhone), Edge y
Chrome con la dirección real de staging. Al terminar las pruebas, apagar staging para no
acumular costos.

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
