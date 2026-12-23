# Pendientes de producción

Lista única de tareas de SAGRILAFT. Cada tarea tiene un código (P01, P02…) que no
cambia: los demás documentos enlazan el código en vez de copiar su estado.

- Qué versión corre en cada ambiente: su página de salud ([guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md#paso-4-comprobar)).
- Cómo se hace algo: [guía de despliegue](despliegue/GUIA_DESPLIEGUE_LOCAL.md) o [runbook](../operacion/RUNBOOK_OPERATIVO.md).
- Valores de configuración: [Configuración en AWS](configuracion/MATRIZ_AWS_CONFIG.md).

Revisado el 2026-12-22. Los datos de AWS son del 30 de noviembre, salvo los que dicen otra
fecha: el rol del equipo ya no puede leer ECS, SSM, RDS ni CloudWatch
([qué puede hacer el rol](configuracion/MATRIZ_AWS_CONFIG.md#qué-puede-hacer-hoy-el-rol-del-equipo)).

**Plan de despliegue (2026-12-22).** Hay 10 ramas listas con cambios de seguridad, correos
y limpieza de código. Cuando Cloud responda el ticket #209683 y devuelva los permisos:
unir a `dev` con PRs → desplegar en staging desde `dev` → probar → si todo funciona, pasar
`dev` a `main` con un PR y desplegar en producción (cuenta 874641912777). Las 3 ramas de
la cuenta nueva (nomenclatura Blend, firewall por países y rol de Bedrock) quedan aparte
hasta que la cuenta 703552289794 esté lista.

**Bloqueantes (2026-12-22):**
- **Ticket #209683** (permisos en la cuenta 874): enviado a Cloud, sin respuesta. Sin esto
  no se puede desplegar en staging ni en producción.
- **Zoho Sign sin créditos** ([P05](#p05)): las firmas están en modo de prueba desde el
  2026-11-25. En staging funciona, pero en producción los documentos salen con marca de
  agua y sin validez legal.
- **Ticket de la cuenta nueva**: borrador listo, sin enviar. Falta el volumen diario de
  correos para salir del sandbox de SES.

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

**Dependencia entre ramas de limpieza** (unir a `dev` en este orden):

1. `fix/codigo-muerto-sagrilaft` (base)
2. `fix/quitar-cadena-consultor-v1` ← depende de 1
3. `fix/quitar-funciones-listas-v1` (independiente, sale de `dev`)
4. `fix/quitar-servicio-listas-v1` ← depende de 3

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
