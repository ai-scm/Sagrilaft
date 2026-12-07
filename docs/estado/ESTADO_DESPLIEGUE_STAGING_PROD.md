# Estado de staging y producción

Qué corre en cada ambiente y cómo se comprobó. Las tareas abiertas están en
[Pendientes](../produccion/PENDIENTES_PRODUCCION.md) y la forma de desplegar, en la
[guía de despliegue](../produccion/despliegue/GUIA_DESPLIEGUE_LOCAL.md).

**Revisado el 2026-12-04.** Desde esa semana el rol de AWS del equipo solo puede listar S3
y entrar a los contenedores con ECS Exec: ya no puede leer ECS, SSM, RDS, CloudWatch ni
Secrets Manager. Por eso cada dato dice de cuándo es. Lo marcado «hoy» se comprobó el
2026-12-04; lo demás viene de la release del 3 de diciembre o de la última revisión con
permisos completos, el 30 de noviembre.

## Producción

**Activa, con datos limpios, pero sin abrir a usuarios reales.** Faltan el Go final (P02) y
las pruebas P05, P06 y P07 ([Pendientes](../produccion/PENDIENTES_PRODUCCION.md#corte)).
Tusdatos y Zoho Sign están **en modo de pruebas**: ninguno de los dos da resultados reales.

| Qué | Estado | De dónde sale |
|---|---|---|
| Versión | `9ba756e7b890ec43f33898750f152dc14ee3046e` (`main`, release del 2026-12-03). Mismo contenido que `dev` | `/health` del portal y del formulario (hoy) |
| Esquema de la base | Revisión Alembic `o65e78f901ab`. La release del 3 de diciembre no tuvo migración | Registro de la release (`tmp/despliegue-prod-20261203/`) |
| Servicios | Backend, trabajador de listas, portal, formulario y Keycloak, 1 tarea cada uno, todos en la versión nueva | Registro de la release (2026-12-03) |
| Datos | Sin datos de prueba: el 2026-12-04 se borraron 97 filas de la base y 79 versiones de archivos en S3. Los 12 usuarios de Keycloak siguen igual | Limpieza P21 ([cierre](../produccion/PENDIENTES_PRODUCCION.md#p21)); bucket de subidas vacío (hoy) |
| Base de datos | `db.t3.small`, PostgreSQL 16.13, una sola zona, 14 días de copias automáticas, protección contra borrado | `describe-db-instances` (2026-11-30) |
| Copias manuales | `sagrilaft-prod-base-pre-pruebas-20261123`, `sagrilaft-prod-pre-ip-cliente-20261123` y `sagrilaft-prod-pre-tusdatos-sandbox-20261130`. Las tres tienen datos de prueba. No hay copia después de la limpieza | `describe-db-snapshots` (2026-11-30). Antes de la release del 3 de diciembre se decidió no tomar copia |
| Alarmas | 16, todas en `OK`. Avisan por correo a **una sola dirección** | `describe-alarms` (2026-11-30) |
| Listas | Tusdatos contra su **sandbox** (ambiente de pruebas del proveedor). Valores en [Configuración en AWS](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#listas-cautelares) | Parámetros SSM (2026-11-30) y plan de la release (2026-12-03) |
| Consultas de listas | Ninguna. En la release del 3 de diciembre no se hicieron consultas de prueba a propósito | Registro de la release |
| Firma con Zoho | Modo de pruebas: documentos con marca de agua y sin validez legal. La cuenta sigue sin créditos de API ([P05](../produccion/PENDIENTES_PRODUCCION.md#p05)) | Parámetro SSM (2026-11-30) |
| Tags de versión en git | Ninguno | `git tag` (hoy) |

## Staging

**Encendido.** Mismos servicios que producción.

| Qué | Estado | De dónde sale |
|---|---|---|
| Versión | `1aa4f89d93eef21578d8ba388624fc1a2e70e2aa` (`dev`, release del 2026-12-02) | `/health` (hoy) |
| Esquema de la base | `o65e78f901ab` | Registro de la release (`tmp/release-staging-20261202b/`) |
| Datos | Sin datos de prueba: el 2026-12-04 se borraron 1102 filas y 246 archivos. Los 2 usuarios de Keycloak siguen igual | Limpieza P21; bucket de subidas vacío (hoy) |
| Base de datos | `db.t4g.small`, 7 días de copias | `describe-db-instances` (2026-11-30) |
| Listas | Tusdatos contra el sandbox, igual que producción | Parámetros SSM (2026-11-30) |
| Firma con Zoho | Modo de pruebas | Parámetro SSM (2026-11-30) |

Las releases anteriores de staging están en las carpetas `tmp/release-staging-*` (fuera de
git), una por release.

## Diferencias entre ambientes

| Qué | Staging | Producción |
|---|---|---|
| Código | `1aa4f89` | `9ba756e`, con el mismo contenido |
| Dirección del sandbox de Tusdatos | Por `https` | Por `http`. Se cambia de todas formas al pasar al servicio real ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)) |
| Base de datos | `db.t4g.small`, 7 días de copias | `db.t3.small`, 14 días de copias |
| Parámetro sin uso | — | `PORTAL_URL`, creado a mano ([detalle](../produccion/configuracion/MATRIZ_AWS_CONFIG.md#parámetro-creado-a-mano)) |

## Releases de producción

Sacado de las definiciones de tarea del backend en ECS y de las carpetas de evidencia.

| Fecha | Versión | Evidencia |
|---|---|---|
| 2026-10-07 | Creación del stack, con imagen provisional y servicios en 0 | No se conservó; queda el registro de CloudFormation ([detalle](../evidencia/README.md#bootstrap-prod-20261007)) |
| 2026-10-21 | `f8d9dcf`: primer corte, migración a `f8a9b0c1d2e3` | [Recuperada](../evidencia/primer-corte-prod-20261021/README.md) |
| 2026-10-30 | `58125cb`: corrige el arranque de nginx en los frontends | Sin evidencia archivada ([detalle](../evidencia/README.md#sin-evidencia)) |
| 2026-11-03 | `84ca98e`: mensaje claro cuando Zoho no tiene créditos | Sin evidencia archivada ([detalle](../evidencia/README.md#sin-evidencia)) |
| 2026-11-18 | `d4cdb84`: adaptador de listas y migración a `n54c67d890eb` | `tmp/despliegue-prod-20261118/` |
| 2026-11-23 | `972f993`: IP real del cliente y 13 alarmas nuevas, sin migración | `tmp/despliegue-prod-20261123/RESUMEN.md` |
| 2026-11-30 | `ea5c1dc`: Tusdatos (pantalla propia, constancia, capturas, permisos por acceso del portal), migración a `o65e78f901ab`. Después, en un cambio aparte, Tusdatos contra el sandbox y el trabajador de listas encendido | `tmp/despliegue-prod-20261130/RESUMEN.md` |
| 2026-12-03 | `9ba756e`: Tusdatos separa las consultas de prueba de las reales, sigue las fuentes pendientes y las recarga solo con el botón «Reintentar fuentes pendientes»; explica cuando no entrega el reporte; guarda la lista y la categoría originales de «Listas y PEP»; reconoce el NIT con o sin dígito de verificación; muestra el historial de eventos. Sin migración | `tmp/despliegue-prod-20261203/RESUMEN.md` |

Cambios de infraestructura sin imagen nueva: etiquetado y autoescalado (2026-11-18);
2 GB de memoria para el backend y 14 días de copias (2026-11-23); Zoho en modo de pruebas
(2026-11-25). Todas las carpetas `tmp/` están fuera de git.

## Decisiones de operación vigentes

- El despliegue con CDK se hace a mano (decisión del 2026-09-29).
- Producción usa Tusdatos contra el sandbox desde el 2026-11-30 para probar el flujo sin gastar
  créditos. Pasar al servicio real requiere el contrato y las credenciales
  ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)).
- Producción usa Zoho en modo de pruebas desde el 2026-11-25 hasta tener créditos de API
  ([P05](../produccion/PENDIENTES_PRODUCCION.md#p05)).
- El riesgo de que Outlook marque correos como spam se aceptó el 2026-10-06
  ([P02](../produccion/despliegue/P02_GO_NO_GO_ROLLBACK.md#riesgo-outlook)).

Los registros anteriores están en el historial de git de este archivo y en la
[evidencia](../evidencia/README.md).
