# Etiquetas y nombres de los recursos AWS

SAGRILAFT sigue la política de etiquetado y nombres de Blend. Gracias a eso se sabe de
qué aplicación, ambiente y parte del sistema es cada recurso, y cuánto cuesta.

Esto aplica en la cuenta nueva, BLD - PROD - Apps Internal: primero
producción y después staging. Lo que hoy funciona en la cuenta anterior conserva las
etiquetas viejas hasta que se retire ([ver al final](#cuenta-anterior)).

## Las etiquetas

| Etiqueta | Valor | Para qué |
|---|---|---|
| `Name` | Nombre del recurso (ver [Nombres](#nombres)) | Reconocer cada recurso |
| `Env` | `PROD` o `STAG` | Saber de qué ambiente es |
| `Client` | `BLD` (Blend LATAM) | Saber a qué cliente se le carga el costo |
| `App` | `SAGRILAFT` | Saber de qué aplicación es |
| `Component` | Ver [Componentes](#componentes) | Saber qué parte del sistema es |
| `BLEND:ProjectId` | `P2680`, el código de SAGRILAFT en el Maestro de proyecto | Asignar el costo al proyecto |
| `ManagedBy` | `cdk`, `manual` o `autoescalado` | Saber quién lo crea y lo mantiene |

- `Name`, `Env`, `Client` y `App` son las que exige la regla de Blend al crear un recurso.
- `ManagedBy` no la pide la política, pero ella permite etiquetas adicionales.
  - `cdk`: el recurso está en el código, y un cambio hecho a mano se pierde en el
    siguiente despliegue.
  - `manual` y `autoescalado`: el recurso vive fuera del código.
- **El código de proyecto es `P2680`** (confirmado en diciembre de 2026). Está escrito en
  `infra/sagrilaft/lib/etiquetas.ts` y en `scripts/aws/etiquetar_fuera_de_cdk.py`, y una
  prueba revisa que los dos coincidan: no hay que pasarlo al desplegar.

## Nombres

| Qué | Formato | Ejemplo |
|---|---|---|
| La mayoría de los recursos | `bld-<ambiente>-sagrilaft-<componente>` | `bld-prod-sagrilaft-api` |
| Varios del mismo tipo en un componente | Lo mismo, más un número | `bld-prod-sagrilaft-net-2` |
| Secretos y grupos de logs | `/bld/<ambiente>/sagrilaft/<componente>` | `/bld/prod/sagrilaft/zoho` |
| Parámetros de configuración | `/bld/<ambiente>/sagrilaft/<componente>/<clave>` | `/bld/prod/sagrilaft/api/app_env` |
| El stack de CloudFormation | `bld-<ambiente>-sagrilaft` | `bld-prod-sagrilaft` |

- **El ambiente va en minúsculas:** `prod` o `stag`.
- **Llevan número** las subredes y sus tablas de rutas, las alarmas, los tableros y la
  etiqueta `Name` de los parámetros.
- **Los parámetros son la única excepción al formato de 4 niveles.** El backend tiene
  49, y no hay un componente para cada uno. AWS no permite dos parámetros con el mismo
  nombre, así que llevan un nivel más con su clave.
- **Una alarma dice lo que mide en su descripción,** que se ve en la consola y en el
  correo de aviso. Su nombre solo dice qué parte vigila (`bld-prod-sagrilaft-db-2`).
- **Un mismo nombre en recursos de distinto tipo es normal.** Por ejemplo, el
  servicio, la tarea, el rol y el repositorio del backend se llaman
  `bld-prod-sagrilaft-api`. AWS los distingue por el tipo.

### Excepciones al formato de nombres

Hay nombres que no siguen el formato porque los fija otro, no nosotros. Todos llevan las
etiquetas de Blend:

| Nombre | Por qué |
|---|---|
| `cdk-hnb659fds-...` (roles, bucket y repositorio de la preparación de CDK) | El prefijo lo pone CDK y no se puede cambiar |
| `/aws/ecs/containerinsights/<clúster>/performance` | Nombre fijo de AWS para las métricas de Container Insights |
| `TargetTracking-...` (alarmas del escalado) | Las nombra AWS al crear la regla de escalado |
| `auth` (servicio de la red interna) | Es parte de la dirección interna `auth.bld-<ambiente>-sagrilaft-ecs.local`, con la que el backend encuentra a Keycloak |

## Componentes

| `Component` | Qué incluye |
|---|---|
| `form` | Formulario público: servicio, tarea, rol, logs, grupo de destino y repositorio de imágenes |
| `portal` | Lo mismo, para el portal interno |
| `api` | Lo mismo, para el backend, más sus parámetros y la clave de la aplicación |
| `auth` | Lo mismo, para Keycloak, más su secreto de administrador y su parámetro |
| `worker` | Servicio, tarea, rol y logs del trabajador de listas |
| `migration` | Tarea y logs de las migraciones de la base (usan el rol del backend) |
| `db` | Base de datos, su grupo de subredes, su grupo de seguridad y su secreto |
| `zoho`, `smtp`, `tusdatos`, `listas` | El secreto de cada servicio externo |
| `net` | Red: VPC, subredes, NAT, IP fija, salida a internet, tablas de rutas, acceso privado a S3 |
| `lb` | Balanceador y su grupo de seguridad |
| `waf` | Firewall web |
| `ecs` | Clúster de contenedores, su grupo de seguridad, el rol con el que arrancan las tareas y la red interna de servicios |
| `monitor` | Tema de alertas y tableros |
| `storage` | Bucket de documentos |
| `logs` | Bucket con el historial de acceso del balanceador |
| `infra` | El stack completo (ver abajo) |
| `deploy` | Lo que crea el equipo de Cloud para desplegar: rol de GitHub, políticas y preparación de CDK. No está en el código |

Las alarmas llevan el componente que vigilan (`api`, `form`, `portal`, `auth` o `db`).

## Dónde está en el código

- [`infra/sagrilaft/lib/nomenclatura.ts`](../../../infra/sagrilaft/lib/nomenclatura.ts):
  arma todos los nombres. Ningún otro archivo escribe `bld-...` a mano.
- [`infra/sagrilaft/lib/etiquetas.ts`](../../../infra/sagrilaft/lib/etiquetas.ts):
  las etiquetas y la lista cerrada de componentes. Un componente que no esté en la
  lista no compila.
- [`infra/sagrilaft/lib/sagrilaft-stack.ts`](../../../infra/sagrilaft/lib/sagrilaft-stack.ts):
  le asigna su componente a cada parte.
- [`infra/sagrilaft/test/etiquetas.test.ts`](../../../infra/sagrilaft/test/etiquetas.test.ts):
  la prueba falla si pasa alguna de estas cosas:
  - a un recurso le falta una etiqueta, o tiene un valor que no corresponde;
  - un nombre se sale del formato;
  - un `Name` se repite dentro de un mismo tipo;
  - el stack crea algo que es compartido con otros proyectos.

## Lo que no lleva etiquetas propias

**Lo compartido con otros proyectos.** El stack lo usa, pero no lo crea ni lo etiqueta:
la zona `ia.blend360.com`, sus registros y la identidad de correo. La zona y los registros
están en la cuenta 874641912777 y los maneja el equipo de Cloud.

**Piezas que CloudFormation no deja etiquetar:** entradas y reglas del balanceador,
rutas, reglas de los grupos de seguridad, políticas de los roles, filtros de logs,
suscripciones de correo y reglas del escalado. Al crearlas,
CloudFormation les copia las etiquetas del stack. Por eso el stack lleva
`Name=bld-<ambiente>-sagrilaft` y `Component=infra`. Así ninguna queda sin `Name`.

## Lo que crea AWS por su cuenta

Hay cosas que no están en el código porque las crea AWS mientras el sistema funciona.
El código no puede etiquetarlas porque no existen cuando se despliega.

El grupo de logs de Container Insights era una de ellas. Ahora lo crea el código antes
que el clúster, con su nombre fijo de AWS (`/aws/ecs/containerinsights/<clúster>/performance`)
y las etiquetas de Blend. Como ya existe, ECS lo usa en lugar de crear otro.

| Qué | Quién lo crea y cuándo | Etiquetas |
|---|---|---|
| 4 alarmas `TargetTracking-...` | El escalado automático del backend, al crear su regla. Las vuelve a crear si la regla cambia | `api`, `autoescalado` |
| Zona privada `bld-<ambiente>-sagrilaft-ecs.local` | Cloud Map, al crear la red interna de servicios | `ecs` |
| Copias automáticas de la base | RDS, cada día | Heredan las de la base |
| Tareas de los contenedores | ECS, al arrancarlas | Heredan las de su servicio |
| Copias manuales de la base | Una persona (ver abajo) | `db`, `manual` |

Las alarmas, la zona privada y las copias manuales que se hayan creado sin etiquetas se
etiquetan con
[`scripts/aws/etiquetar_fuera_de_cdk.py`](../../../scripts/aws/etiquetar_fuera_de_cdk.py).
El script solo agrega etiquetas y, si no se le dice otra cosa, solo muestra lo que haría.
Conviene correrlo después de cada despliegue, porque AWS vuelve a crear las alarmas del
escalado.

```bash
# Ver qué haría (no escribe nada)
python3 scripts/aws/etiquetar_fuera_de_cdk.py --env prod --profile <perfil>

# Aplicar (en prod además --confirmo-prod)
python3 scripts/aws/etiquetar_fuera_de_cdk.py --env prod --profile <perfil> \
  --apply --expected-account <número de la cuenta nueva>
```

Para aplicar se necesita permiso de escritura. Los usuarios del equipo en la cuenta nueva
son de solo lectura, así que lo corre quien tenga ese permiso.

## Copias manuales de la base

Una copia manual se crea con todas las etiquetas. Cuando se pasan etiquetas al crearla,
RDS no copia las de la base. El nombre lleva la fecha, y el motivo va en una etiqueta
aparte:

```bash
aws rds create-db-snapshot \
  --db-instance-identifier bld-prod-sagrilaft-db \
  --db-snapshot-identifier bld-prod-sagrilaft-db-<AAAAMMDD> \
  --tags Key=Name,Value=bld-prod-sagrilaft-db-<AAAAMMDD> \
         Key=Env,Value=PROD Key=Client,Value=BLD Key=App,Value=SAGRILAFT \
         Key=Component,Value=db Key=BLEND:ProjectId,Value=P2680 \
         Key=ManagedBy,Value=manual Key=Motivo,Value="<por qué se toma>"
```

Si se olvidan las etiquetas, el script de arriba las completa.

## Buscar recursos y costos

- **En la consola:** Resource Groups → Tag Editor, región `us-east-1`.
  - Todo SAGRILAFT de producción: `App=SAGRILAFT` y `Env=PROD`.
  - Una parte: además `Component=<componente>`.
  - Lo que vive fuera del código: `App=SAGRILAFT` y `ManagedBy=manual`.
- **En Cost Explorer:** filtrar por `App=SAGRILAFT` y agrupar por `Env` o `Component`.
  El equipo de Cloud tiene que activar esas etiquetas para costos; la política dice que
  activa `Client`, `Env` y `App`.

## Cuenta anterior

SAGRILAFT sigue funcionando en la cuenta 874641912777 hasta que la nueva esté probada.
Allá los recursos tienen el esquema anterior, y **no se cambian**: se retiran cuando
termine el paso a la cuenta nueva.

| Antes | Ahora |
|---|---|
| `Project=sagrilaft` | `App=SAGRILAFT` y `Client=BLD` |
| `Environment=prod` / `staging` | `Env=PROD` / `STAG` |
| `Component=backend`, `red`, `base-datos`... | `Component=api`, `net`, `db`... |
| Stack `SagrilaftStack-<ambiente>` | Stack `bld-<ambiente>-sagrilaft` |

Para buscar los recursos de la cuenta anterior se sigue usando `Project=sagrilaft`. La
versión del script de etiquetado para esa cuenta está en el historial de git. El staging
que sigue allá se opera con el código de la etiqueta git `cuenta-anterior`.
