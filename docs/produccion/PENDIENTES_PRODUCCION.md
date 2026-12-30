# Pendientes de producción

Lista única de tareas de SAGRILAFT. Cada tarea tiene un código (P01, P02…) que no
cambia: los demás documentos enlazan el código en vez de copiar su estado.

- Qué versión corre en cada ambiente: su página de salud ([guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md#paso-4-comprobar)).
- Cómo se hace algo: [guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md) o [runbook](../operacion/RUNBOOK_OPERATIVO.md).
- Valores de configuración: [Configuración en AWS](configuracion/MATRIZ_AWS_CONFIG.md).

Revisado el 2026-12-30. Los datos de AWS son del 30 de noviembre, salvo los que dicen otra
fecha. En la cuenta anterior, el permission set `PS-SAGRILAFT-Deploy` (perfil `sagrilaft-vieja`,
[P23](#p23)) publica imágenes, despliega staging y lee ECS, CloudFormation y los registros
([qué puede hacer el rol](configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo)).
En la cuenta nueva todavía no hay permisos: esperan la respuesta de Cloud al ticket #209804
([P24](#p24)). El pipeline de despliegue va en [P25](#p25).

**Plan de despliegue.** Staging (cuenta anterior) está al día con `dev` (`7e41a71`). Lo último,
el 2026-12-30: el tablero de negocio arreglado ([P30](#p30)), las imágenes base bajadas de la
galería pública de AWS (PR #45) y las dependencias del backend fijadas (PR #46). Lo que sigue
son los pendientes abiertos de este documento. Producción va a vivir en la cuenta nueva
(703552289794, con CodePipeline). En la cuenta anterior no se despliega nada en producción: allí
solo se usa staging para unir y probar. Nada pasa a `main` todavía. Las 3 ramas de la cuenta nueva
(nomenclatura Blend, firewall por países y rol de Bedrock) quedan aparte hasta que la cuenta
703552289794 esté lista.

**Bloqueantes:**
- **Zoho Sign sin créditos** ([P05](#p05)): las firmas están en modo de prueba desde el
  2026-11-25. En staging funciona, pero en producción los documentos salen con marca de
  agua y sin validez legal.
- **Ticket 1 (permisos de la cuenta nueva)** ([P24](#p24)): enviado el 2026-12-30 (ticket
  #209804), esperando respuesta de Cloud. Pide el permission set, la política de ejecución de
  CDK, los dos roles del pipeline y el usuario SMTP. El CI/CD pasa a AWS CodePipeline en la
  cuenta nueva.
- **Ticket 2 (DNS en `ia.blend360.com`)**: se escribe **después** de que Cloud responda el
  ticket 1. Con el certificado y SES ya preparados por nosotros, le pasa a Cloud los registros
  exactos a crear en la zona compartida (validación del certificado, DKIM y, en el corte, los
  3 dominios hacia el balanceador).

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

**Estado:** 🟡 Casi cerrada: probado en staging en Chrome (Linux) el 2026-12-24 (commit `6289926`,
rama `dev` con PR #26) y en Safari y Edge, en Mac y en iPhone, el 2026-12-30 (staging con
`7e41a71`). Solo falta revisar `ORIGIN_REJECTED` en los registros.

Los 3 huecos de seguridad quedaron cerrados en Chrome (Linux):

- Hueco 1: `GET /api/formularios/{id}` sin sesión responde 405 (ruta eliminada).
- Hueco 3: el enlace del correo, la segunda vez, pide código y PIN (por dentro,
  `POST /api/accesos-manuales/enlace/ingresar` responde 404 porque el enlace de un
  solo uso ya fue consumido).
- Hueco 4: `GET /api/formularios/{id}/pdf` sin sesión responde «la sesión no es válida».

El formulario funciona: autoguardado, ingreso con código y PIN, radicar, devolver para
corrección, correo de corrección, corregir y recibir la corrección en el portal.
`FRONTEND_URL` está bien configurado en staging.

**Safari y Edge, Mac y iPhone (2026-12-30):** el acceso nuevo funciona. Lo registró Bryan;
no se guardaron capturas ni registros. Lo que se pedía probar: ingresar con el enlace y
comprobar que desaparece de la dirección; volver a abrir el mismo enlace (debe pedir código y
PIN); ingresar con código y PIN; subir un documento; recargar la página (debe seguir adentro);
pulsar «Salir»; enviar y descargar el PDF.

**Lo único pendiente:** en los registros del backend de staging, que no aparezca
`SECURITY event=ORIGIN_REJECTED` durante las pruebas del 2026-12-30. No se ha revisado.
Con eso, P22 pasa a la tabla de cierres, al final de este documento.

<a id="p23"></a>
### P23 — Permisos para operar SAGRILAFT en la cuenta anterior (874641912777)

**Estado:** 🟢 Cerrado el 2026-12-24.

Cloud creó el permission set `PS-SAGRILAFT-Deploy` con dos políticas (lectura y escritura)
y el complemento de DNS, ticket #209683. Staging se desplegó el 2026-12-24 con este
permission set (commits `ef33be7` y `6289926`): lectura y escritura funcionan.

<a id="p24"></a>
### P24 — Permisos para alojar producción en la cuenta nueva (BLD - PROD - Apps Internal)

**Estado:** 🟡 Enviado el 2026-12-30 (ticket #209804), pendiente de respuesta de Cloud. El
ticket pide permisos de la cuenta nueva (permission set, política cdk-exec, roles de
CodePipeline/CodeBuild y usuario SMTP), con sus políticas en JSON. Se pidió asignar en la
cuenta nueva el mismo permission set PS-SAGRILAFT-Deploy que ya tenemos en la cuenta vieja
(874641912777), con las 3 políticas propias de esta cuenta.

**Qué pide (lo que trae el ticket):**
- El permission set `PS-SAGRILAFT-Deploy` para mi usuario, con sus 3 políticas
  (`politica_lectura`, `politica_escritura`, `politica_preparacion`).
- La política administrada `bld-prod-sagrilaft-cdk-exec` (lo que CloudFormation puede crear,
  cambiar o borrar; se la pasamos a CDK en el bootstrap).
- Los dos roles del pipeline, con esos nombres exactos para que coincidan con los permisos:
  `bld-prod-sagrilaft-codepipeline` y `bld-prod-sagrilaft-codebuild`.
- Un usuario de IAM `bld-prod-sagrilaft-smtp`, solo con `ses:SendRawEmail`, con su clave
  entregada de forma segura (la guardamos en Secrets Manager).

**Lo que hacemos nosotros (con `politica_preparacion`):** preparar la cuenta (`cdk bootstrap`),
hacer la primera instalación a mano, pedir el certificado en ACM para las 3 direcciones,
preparar la identidad de correo en SES y guardar el ARN del certificado en SSM
(`/bld/prod/sagrilaft/cicd/certificate_arn`).

**Los registros DNS los pone Cloud (ticket 2).** De pedir el certificado y preparar SES salen
los registros que hay que crear en `ia.blend360.com` (validación del certificado y DKIM, y en
el corte los 3 dominios hacia el balanceador). Esa zona no es nuestra: va en un segundo ticket
que se escribe **después de que Cloud responda el ticket 1**, con los valores exactos.

**Qué desbloquea:** el primer despliegue en la cuenta nueva. (El permiso de Bedrock del backend
ya va dentro del rol de su tarea, que crea CDK; no hace falta un rol de Bedrock aparte.)

<a id="p25"></a>
### P25 — Pipeline de despliegue con CodePipeline

**Estado:** 🔴 Pendiente: depende de [P24](#p24). El pipeline ya está construido en la rama
`feature/pipeline-cuenta-nueva` (respaldada en GitHub, sin PR, sin unir a `dev` ni `main`).
Ticket de [P24](#p24) enviado (#209804), esperando respuesta. Falta preparar la cuenta e
instalar por primera vez a mano.

En la cuenta nueva el despliegue lo hace AWS CodePipeline con CodeBuild. El código sigue
en GitHub y lo lee una conexión (CodeStar Connections) aprobada por un administrador de
GitHub. El pipeline solo despliega producción, con aprobación manual antes de ejecutar.
En la cuenta nueva no se despliega nada hasta que exista el pipeline, salvo la primera
instalación ([P24](#p24)).

Hoy el CI solo corre pruebas y no entra a AWS ([P11](#p11)).

**Qué falta:** ticket 1 enviado (#209804), esperando respuesta; preparar la cuenta; hacer la
primera instalación a mano; crear la conexión a GitHub (la aprueba un administrador de la
organización `ai-scm`); y escoger la rama que vigila el pipeline.

**Para cerrarla:** un despliegue completo en la cuenta nueva hecho desde el pipeline, con
aprobación manual.

<a id="p34"></a>
### P34 — Cómo aplicar cambios de infraestructura en producción (cuenta nueva)

**Estado:** 🟡 Sin decidir.

El pipeline solo instala cambios de imagen: su fase de despliegue usa `deploy_release.py`,
que rechaza cualquier otro cambio («cambio ajeno a la release»). Pasó en staging con el
tablero de negocio ([P30](#p30)). Un cambio de alarmas, tableros, parámetros o red en
producción necesita otro camino. Opciones:

- **A mano**, con el permission set y el procedimiento de la
  [guía](despliegue/GUIA_DESPLIEGUE_LOCAL.md#infraestructura): candado, `cdk diff`, `cdk deploy`,
  revisar los servicios, soltar el candado y dejar evidencia. Ya hay permisos para esto.
- **Un paso nuevo en el pipeline**: `cdk diff`, aprobación manual y `cdk deploy`, en el mismo
  proyecto de CodeBuild. Más trabajo, pero deja aprobación y rastro en el pipeline.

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

<a id="p27"></a>
### P27 — Modelo de ramas y despliegue

**Estado:** 🟢 Aplicado para la cuenta anterior: las ramas de limpieza, seguridad y correos
están unidas a `dev` y probadas en staging. Pendiente lo de la cuenta nueva (ramas con Blend).

Modelo acordado:

- **Dos ramas permanentes:** `dev` (se despliega en staging) y `main` (se despliega en producción).
- Cada arreglo o mejora va en su propia rama (`fix/...` o `feature/...`), entra a `dev`
  con un PR. Las ramas se conservan en GitHub después de unirse.
- Solo lo probado en staging pasa de `dev` a `main` con un PR.
- Arreglos urgentes de producción: rama `hotfix/...` desde `main`, se une a `main` y
  también a `dev`.
- Mientras el despliegue sea a mano, antes de desplegar hay que confirmar la rama y que
  no haya cambios sin guardar.
- Producción va a la cuenta nueva y la despliega AWS CodePipeline ([P25](#p25)).

**Ramas limpias (2026-12-23).** Las ramas `fix/sesion-formulario`,
`feature/copia-cuenta-anterior` y `feature/cortafuegos-paises-cuenta-anterior` traían commits de
`feature/nomenclatura-blend` (nombres y tags de Blend) que romperían la cuenta anterior. Se
separaron en 4 ramas limpias, sin Blend: A (`feature/infra-cuenta-anterior-limpia`),
B (`fix/apagar-rutas-ia-sin-uso`), C (`fix/confirmacion-limpieza-datos`) y
D (`fix/sesion-formulario-limpia`). Las originales quedan de respaldo y ya se pueden borrar.

**Ya aplicado (al 2026-12-29).** Todas las ramas de limpieza, seguridad y correos están unidas a
`dev` y probadas en staging: docs (#21, #22), infra copia A (#24), seguridad D (#26), reply-to a
`legalcol@blend360.com` (#27), limpieza de código 1-4 y la combinada (#28, #29, #30, #32, #33),
arreglo del instalador (#31), confirmación de limpieza C (#35), apagar rutas de IA B (#36) y
escape de correos (#37). Staging corre `7e41a71`. El detalle de cada despliegue y los incidentes
(candado de la rama 3, token de SSO) están en el
[historial del runbook](../operacion/RUNBOOK_OPERATIVO.md#historial). D ya se probó en Safari y
Edge; falta revisar `ORIGIN_REJECTED` en los registros ([P22](#p22)).

**Pendiente: las ramas con Blend, para la cuenta nueva.** `feature/nomenclatura-blend`,
`feature/cortafuegos-paises` y `feature/rol-bedrock` no se unen a `dev` hasta que la cuenta nueva
esté lista. Reglas que siguen vigentes:

- **El candado `eb9d340` solo va con `feature/nomenclatura-blend`.** Ese commit hace que
  `infra/sagrilaft` rechace la cuenta anterior (874641912777); protege a producción cuando esté
  en la cuenta nueva. Nunca se une a `dev` directamente: si se uniera hoy bloquearía la
  infraestructura de la cuenta anterior, incluida la producción que allí queda **congelada**
  hasta su retiro (solo se tocaría para una emergencia o el traslado; ver
  [TRANSICION_CUENTA_ANTERIOR.md](despliegue/TRANSICION_CUENTA_ANTERIOR.md)).
- **B y C ya están dentro de `feature/nomenclatura-blend`.** Cuando esa rama se una para la cuenta
  nueva, chocará con lo que ya tiene `dev`; resolver tomando la versión de `dev`.
- `tmp/integracion-cuenta-vieja` no se une a `dev`: es una rama temporal de trabajo.

**Reglas de despliegue vigentes.** Antes de cada despliegue a mano, confirmar la rama y que no
haya cambios sin guardar. Después de unir y desplegar, probar en staging (Safari, Edge y Chrome
con la dirección real) y apagar staging para no acumular costos. Antes del primer despliegue con
la copia en un ambiente nuevo, comparar con `cdk diff`
([TRANSICION_CUENTA_ANTERIOR.md](despliegue/TRANSICION_CUENTA_ANTERIOR.md#origen-de-la-copia)).

<a id="p31"></a>
### P31 — Actualizar las pruebas PG-01 y PG-02 de listas

**Estado:** 🟡 Parcial. PG-02 resuelta el 2026-12-28; PG-01 sigue pendiente (necesita un
cambio mayor).

Las dos pruebas habían quedado desactualizadas por la migración `k21f34a567b8` («Permite
cargar y aprobar con el mismo usuario; conserva la auditoría»). No es una falla de seguridad;
hay que actualizar las pruebas, no el sistema.

- **PG-02** (`test_carga_importa_sella_deduplica_y_conserva_fecha`): ✅ resuelta. Se quitó la
  revisión de la regla vieja (403 cuando el solicitante decidía). Ahora el mismo usuario
  (`operador-local`) carga y aprueba, y la prueba comprueba que la auditoría guarda quién
  decidió.
- **PG-01** (`test_f62_migracion_revierte_solo_derivados_y_reaplica`): 🔴 pendiente. Cambiar
  solo el head esperado (`j10e23f456a7` → `p76f89a012bc`) no basta: al pasar esa aserción, la
  prueba ejecuta su ciclo `downgrade`→`upgrade`, que recrea las tablas creadas después de
  `h98c01d234e5` (`progreso_consulta_externa` y otras) **sin restaurar sus permisos** a
  `aplicacion_listas` (solo restaura 3 tablas de F62), y eso rompe en cascada al resto de la
  suite (116 fallos en la corrida del 2026-12-28). Arreglarla exige completar la restauración
  de permisos para todas las tablas nuevas; no es un cambio pequeño. Queda pendiente de decidir
  cómo abordarlo.

Detalle en [la deuda técnica de listas](../listas/OPERACION_PRUEBAS_Y_PENDIENTES.md#deuda-técnica).

<a id="p03"></a><a id="p04"></a><a id="p08"></a><a id="p13"></a><a id="p21"></a><a id="p23c"></a><a id="p26"></a><a id="p28"></a><a id="p29"></a><a id="p30"></a><a id="p32"></a><a id="p33"></a>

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
| P23 — Permisos cuenta anterior (874641912777) | 2026-12-24: staging desplegado con `PS-SAGRILAFT-Deploy` (commits `ef33be7` y `6289926`); lectura y escritura funcionan | Ticket #209683 |
| P26 — Limpieza de la verificación SAGRILAFT vieja | 2026-12-27: `fix/codigo-muerto-sagrilaft` unida a `dev` (PR #28, `c1518af`) y desplegada en staging. Quitó el servicio y la ruta de la verificación vieja, sin cambios visibles | — |
| Clasificación de Actividad (campo del Paso 2) se puede perder | 2026-12-24: negocio confirmó que no bloquea producción. Campo eliminado en migración `p76f89a012bc` | Confirmado en reunión (Isabel Castrillon, 2026-12-24) |
| P28 — 404 `/api/expedientes/undefined` en «Verificar SAGRILAFT» | 2026-12-29: `useExpedienteDetalle.js` ahora no consulta si no hay `formularioId` (guarda `if (!formularioId) return`); sin selección queda sin expediente, sin error y sin cargar | — |
| P29 — Ruta `/api/expedientes/sagrilaft/disponibilidad` (resto v1) | 2026-12-29: borrada la ruta, su endpoint `disponibilidad_sagrilaft` y el schema `DisponibilidadSagrilaft`. Ninguna pantalla la usaba (el portal usa la v2 `/listas/disponibilidad`) | — |
| P32 — Mock viejo de `/prefill` en las pruebas | 2026-12-29: quitado el mock de `**/documentos/*/prefill` en `networkMocks.js` y corregido el e2e `04-ia-prefill.spec.js` (el autocompletado ocurre al subir el documento) | — |
| P33 — `docs/operacion` en `.gitignore` | 2026-12-29: `.gitignore` afinado (negación de la carpeta + `RUNBOOK_OPERATIVO.md` versionado), sin romper la disciplina de versionar solo lo explícito | — |
| P30 — Gráficas vacías del tablero de negocio (Tusdatos, Bedrock, Zoho) | 2026-12-30, staging: el tablero consultaba nombres o dimensiones que el backend no envía; ahora usa `SEARCH` con lo que se envía de verdad (PR #43). Aplicado con un `cdk deploy` aparte, sin tocar los servicios. Tusdatos y Bedrock ya muestran datos; Zoho, sin datos porque no hubo firmas | `tmp/release-staging-cuenta-anterior-3/infra-tablero-2026-12-30/` (fuera de git) y [runbook, historial](../operacion/RUNBOOK_OPERATIVO.md#historial) |
