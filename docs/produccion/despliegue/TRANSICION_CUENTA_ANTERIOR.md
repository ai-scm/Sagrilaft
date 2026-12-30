# Operar durante el traslado de cuenta (temporal)

SAGRILAFT se traslada de la cuenta anterior (874641912777) a la cuenta nueva,
BLD - PROD - Apps Internal. El traslado va por partes:

1. Producción se monta en la cuenta nueva y se prueba.
2. Cuando esté estable, se retira producción de la cuenta anterior.
3. Staging sigue en la cuenta anterior hasta que Andrés autorice trasladarlo.
4. Se monta staging en la cuenta nueva, se prueba y se retira de la anterior.

Mientras staging siga en la cuenta anterior, hay que poder encenderlo, apagarlo y
desplegarle versiones nuevas. Para eso existe una **copia congelada de las herramientas
viejas**, que solo sirve para ese staging. Este documento y la copia se borran en el
paso 4 ([lista](#lo-que-se-borra-al-trasladar-staging)).

## Qué herramienta usar

| Quiero... | Cuenta | Herramienta |
|---|---|---|
| Desplegar o revisar producción | Nueva | `infra/sagrilaft`, `scripts/despliegue`, `scripts/aws` ([guía](GUIA_DESPLIEGUE_LOCAL.md)) |
| Encender o apagar staging | Anterior | `scripts/cuenta_anterior/staging_encendido.sh` |
| Publicar imágenes para staging | Anterior | `scripts/cuenta_anterior/build_and_push_ecr_images.py` |
| Desplegar una versión en staging | Anterior | `scripts/cuenta_anterior/deploy_release.sh` (usa `infra/sagrilaft-cuenta-anterior`) |
| Cambiar la infraestructura de staging | Anterior | `infra/sagrilaft-cuenta-anterior` (`npm run diff:staging`, `deploy:staging`) |
| Cargar secretos de Zoho o listas en staging | Anterior | `scripts/cuenta_anterior/sync_aws_runtime_assets.py` |
| Operar producción de la cuenta anterior | Anterior | **No se opera**: queda congelada hasta su retiro. Para una emergencia o el retiro, el código que corre allá está en la etiqueta local `cuenta-anterior` (`9ba756e`) |

Los pasos son los mismos de la [guía de despliegue](GUIA_DESPLIEGUE_LOCAL.md) y la
[guía de costos](../ESTIMACION_COSTOS_AWS.md#encender-y-apagar-staging). Solo cambia la
carpeta de los scripts y los nombres: en la cuenta anterior el stack es
`SagrilaftStack-staging`, el clúster `sagrilaft-staging` y los parámetros
`/sagrilaft/staging/config/<CLAVE>`.

Las imágenes se construyen desde el commit en el que uno está parado, así que una versión
nueva de la aplicación se puede llevar al staging de la cuenta anterior desde la misma
rama que la lleva a la cuenta nueva.

## Protecciones

- **La copia de la cuenta anterior** solo acepta `staging` y la cuenta 874641912777. No
  tiene comandos de producción. Si se le pide otro ambiente, o la cuenta activa es otra, se
  detiene antes de llamar a AWS. Lo prueban
  [`tests/unit/test_transicion_cuenta_anterior.py`](../../../tests/unit/test_transicion_cuenta_anterior.py)
  y [`infra/sagrilaft-cuenta-anterior/test/solo-staging-cuenta-anterior.test.ts`](../../../infra/sagrilaft-cuenta-anterior/test/solo-staging-cuenta-anterior.test.ts).
- **Las herramientas nuevas** todavía no rechazan la cuenta 874641912777 en `dev`: ese bloqueo
  está en el commit `eb9d340`, que entra con `feature/nomenclatura-blend` cuando la cuenta
  nueva esté lista. Mientras tanto no se usan las herramientas nuevas contra la cuenta
  anterior.
- El CI genera la plantilla de la copia y corre sus pruebas, para notar si alguien la rompe.

## Origen de la copia

La copia se tomó de `dev` en el commit `391ef68`, el último antes del cambio a los
nombres de Blend. La plantilla de staging que genera es **idéntica** a la de ese commit
(revisado el 2026-12-19). Los únicos cambios frente al original son los límites de
arriba, las rutas de la carpeta nueva y que se quitaron los comandos de producción.

**Cambios de la aplicación llevados a la copia** (por la regla de abajo):

| Fecha | Cambio | En la plantilla |
|---|---|---|
| 2026-12-20 | El backend, el trabajador de listas y las migraciones reciben `SMTP_REPLY_TO` (las respuestas a los correos van a `legal@blend360.com` y no a no-reply) | Cambian esas 3 definiciones de tarea, y el rol de arranque puede leer ese parámetro |
| 2026-12-24 | `SMTP_REPLY_TO` cambia de `legal@blend360.com` a `legalcol@blend360.com` | Solo cambia el valor del parámetro SSM; las definiciones de tarea no cambian |
| 2026-12-30 | El tablero de negocio lee las métricas que de verdad envía el backend ([P30](../PENDIENTES_PRODUCCION.md#p30), PR #43) | Solo cambia el tablero; en staging se aplicó con un `cdk deploy` aparte |

El primer despliegue con la copia se hizo el 2026-12-24 (release `ef33be7`, PR #24; el respaldo
de BD `sagrilaft-staging-pre-ef33be7` se tomó el 2026-12-23). Desde entonces staging se ha
desplegado varias veces con la copia (ver el
[historial del runbook](../../operacion/RUNBOOK_OPERATIVO.md#historial)); el último release es
`7e41a71`, del 2026-12-30.

**Antes de cada despliegue con la copia,** compararla con el staging real, pasando la imagen que
corre en ese momento y los destinatarios reales de las alertas; con los valores del comando
(`imageTag=synth-placeholder`) la comparación mostraría cambios que no existen. El comando:

```bash
cd infra/sagrilaft-cuenta-anterior
export CUENTA_AWS=874641912777 HOSTED_ZONE_ID=<zona> CERTIFICATE_ARN=<certificado de staging>
export ALERTAS_STAGING="<valor de /sagrilaft/staging/config/ALERTAS_EMAIL_DESTINATARIO>"
npm run diff:staging -- -c imageTag=<SHA completo que corre en staging; se confirma con aws ecs describe-task-definition, no con /health>
```

Revisar cualquier reemplazo, borrado o parámetro distinto antes de desplegar.

**Permisos:** el permission set `PS-SAGRILAFT-Deploy` (ticket #209683, [P23](../PENDIENTES_PRODUCCION.md#p23))
da lectura y escritura en la cuenta anterior. Con él ya se desplegó staging varias veces desde
el 2026-12-24 (desplegar). El rol anterior `PS-PowerUserAccess`
no servía para esto: no podía leer CloudFormation, el balanceador, SSM ni el detalle de los
servicios, ni asumir los roles de CDK.

## Regla mientras dure el traslado

Si un cambio de la aplicación necesita infraestructura (por ejemplo, una variable nueva
del backend), **se hace en las dos carpetas**: `infra/sagrilaft` y
`infra/sagrilaft-cuenta-anterior`. Si se hace solo en una, ese ambiente queda sin el
cambio. Lo demás de la copia no se toca.

## Lo que se borra al trasladar staging

Cuando staging funcione en la cuenta nueva y se haya retirado de la anterior, se borra en un
solo commit:

**Carpetas y archivos completos**

- `infra/sagrilaft-cuenta-anterior/`
- `scripts/cuenta_anterior/`
- `tests/unit/test_transicion_cuenta_anterior.py`
- `infra/sagrilaft/test/cuenta-anterior-bloqueada.test.ts`
- `infra/sagrilaft/policies/github-staging/` (política de GitHub con los nombres viejos).
  Con ella se ajustan también `tests/contracts/test_ci_sin_aws.py` (las dos pruebas de esa
  política) y `tests/unit/test_build_and_push_ecr_images.py` (la que lee su README).
- Este documento.

**Partes de otros archivos**

Las líneas de `CUENTA_ANTERIOR` y del bloqueo de la cuenta anterior (y la prueba
`cuenta-anterior-bloqueada.test.ts` de arriba) llegan con `eb9d340`
(`feature/nomenclatura-blend`); hoy no están en `dev`.

| Archivo | Qué se quita |
|---|---|
| `.github/workflows/ci.yml` | El paso "Copia temporal de la cuenta anterior" |
| `.gitignore` | La excepción que versiona este documento |
| `infra/sagrilaft/lib/deployment-constants.ts` y `infra/sagrilaft/bin/app.ts` | `CUENTA_ANTERIOR` y el bloqueo que la usa |
| `scripts/despliegue/nomenclatura_blend.py` | `CUENTA_ANTERIOR` y `MENSAJE_CUENTA_ANTERIOR` |
| `scripts/despliegue/deploy_release.py`, `build_and_push_ecr_images.py` | La línea que rechaza la cuenta anterior |
| `scripts/aws/sync_aws_runtime_assets.py`, `etiquetar_fuera_de_cdk.py`, `staging_encendido.sh` | El bloqueo de la cuenta anterior |
| `scripts/listas/crear_roles_listas_keycloak.sh` | El ejemplo del clúster de la cuenta anterior |
| `docs/produccion/despliegue/GUIA_DESPLIEGUE_LOCAL.md` | El aviso de cuenta nueva y anterior, y el enlace a la política de GitHub de staging |
| `docs/produccion/ESTIMACION_COSTOS_AWS.md` | El aviso de "Encender y apagar staging" |
| `docs/operacion/RUNBOOK_OPERATIVO.md` | Los nombres de la cuenta anterior |
| `docs/produccion/configuracion/ETIQUETADO_AWS.md` | La sección "Cuenta anterior" |
| `docs/produccion/PENDIENTES_PRODUCCION.md` | El enlace a la política de GitHub de staging |
| `scripts/aws/README.md`, `scripts/despliegue/README.md` | Las menciones a la copia |

Para confirmar que no quedó nada, revisar cada resultado de esta búsqueda. Solo pueden
quedar menciones históricas (por ejemplo, cómo estaba Zoho en la cuenta anterior) y el
mensaje del bloqueo de cuentas de `infra/sagrilaft/bin/app.ts`, que es anterior al traslado
y lo revisa `scripts/validacion/check_staging_readiness.py`:

```bash
git grep -niE "cuenta[ _-]anterior|SagrilaftStack-|github-staging"
```

La zona `ia.blend360.com` sigue en la cuenta 874641912777 después del traslado (la maneja
Cloud), así que las menciones de esa cuenta junto a la zona o los registros DNS se quedan.

## Retiro de la infraestructura en la cuenta anterior

El retiro de cada ambiente en AWS es un paso aparte, con su propia revisión y
aprobación: stack, base de datos y sus copias, buckets, repositorios de imágenes,
secretos, usuarios de correo y el rol de GitHub de staging. Producción se retira cuando la
de la cuenta nueva esté estable; staging, después de trasladarlo.
