# Estado de staging y producción

Qué corre en cada ambiente y cómo se comprobó. Las tareas abiertas están en
[Pendientes](../produccion/PENDIENTES_PRODUCCION.md) y la forma de desplegar, en la
[guía de despliegue](../produccion/despliegue/GUIA_DESPLIEGUE_LOCAL.md).

**Verificado el 2026-11-30** con consultas de solo lectura a AWS (ECS, SSM, Secrets Manager
solo metadatos, RDS, CloudWatch, S3, registros), `/health` y git. Si pasó tiempo, hay que volver
a mirar antes de decidir algo.

## Producción

**Activa, pero sin abrir a usuarios reales.** Faltan el Go final (P02) y las pruebas
P05, P06 y P07 ([Pendientes](../produccion/PENDIENTES_PRODUCCION.md#corte)). Tusdatos y Zoho
Sign están **en modo de pruebas**: ninguno de los dos da resultados reales.

| Componente | Estado | Cómo se comprobó |
|---|---|---|
| Versión | `ea5c1dc06927b8c8df7a202f904762202086c795` (`main`, release del 2026-11-30) | `/health` y definiciones de tarea de ECS (los 5 servicios con la misma imagen) |
| Esquema de la base | Revisión Alembic `o65e78f901ab` (la release del 30-nov la subió desde `n54c67d890eb`) | Registro de la release (`tmp/despliegue-prod-20261130/release_execute.log`) |
| Servicios ECS | Backend, trabajador de listas, portal, formulario y Keycloak con 1 tarea cada uno, despliegue `COMPLETED` | `describe-services` |
| Backend | 2 GB de memoria; escala solo entre 1 y 2 copias | Definición de tarea `backend:9` |
| Base de datos | `db.t3.small`, PostgreSQL 16.13, una sola zona, 14 días de copias automáticas, protección contra borrado | `describe-db-instances` |
| Copias manuales | `sagrilaft-prod-base-pre-pruebas-20261123`, `sagrilaft-prod-pre-ip-cliente-20261123` y `sagrilaft-prod-pre-tusdatos-sandbox-20261130` | `describe-db-snapshots` |
| Alarmas | 16, todas en `OK`. Avisan por SNS a **un solo correo** | `describe-alarms` |
| Errores del backend | Ninguna línea `ERROR` entre el 23 y el 30-nov | Registros de CloudWatch |
| Listas | Modalidad externa (Tusdatos) contra el **sandbox**: `PROVEEDOR_LISTAS_CAUTELA=sagrilaft`, `LISTAS_TUSDATOS_URL=http://docs.tusdatos.co`, secreto con el usuario y la clave de pruebas que publica Tusdatos | Parámetros SSM, metadatos del secreto y registro de la release |
| Uso real de listas | **Ninguna consulta.** El trabajador arrancó el 2026-11-30 («modalidad externo, entorno production») y no ha llamado a Tusdatos; la custodia `listas/custodia/` está vacía | Registros del trabajador y `s3 ls` |
| Firma con Zoho | `ZOHO_SIGN_TESTING=true`: documentos de prueba, con marca de agua y sin validez legal. La cuenta sigue sin créditos de API (P05) | Parámetro SSM |
| Tags de versión en git | Ninguno | `git tag` |

## Staging

**Encendido.** Mismo esquema de servicios que producción.

| Componente | Estado | Cómo se comprobó |
|---|---|---|
| Versión | `4413c4325eef879f928f2958d16ed7af849bcaf6` (`dev`, release del 2026-11-30) | `/health` y definiciones de tarea |
| Esquema de la base | `o65e78f901ab` desde el 2026-11-27 | `tmp/release-staging-20261127d/` |
| Base de datos | `db.t4g.small`, 7 días de copias | `describe-db-instances` |
| Listas | Tusdatos contra el sandbox (igual que producción) | Parámetros SSM |
| Uso real de listas | 14 consultas al sandbox entre el 25 y el 30-nov (detalle en [pruebas de punta a punta](../listas/PRUEBAS_E2E_TUSDATOS.md#staging)); 25 objetos en la custodia | Registros del trabajador y `s3 ls` |
| Firma con Zoho | Modo de pruebas | Parámetro SSM |

## Diferencias entre ambientes

| Qué | Staging | Producción |
|---|---|---|
| Código | `dev`: además de lo de producción, retira CIDOB y guarda la lista y la categoría originales de «Listas y PEP» | `main` |
| Pendiente de llevar a algún ambiente | Rama `fix/tusdatos-mensaje-sin-reporte` (mensaje claro cuando Tusdatos no entrega el reporte) y la separación de consultas sandbox y reales (ver [TUSDATOS.md](../listas/TUSDATOS.md#sandbox-y-servicio-real)) | Lo mismo, más lo que ya está en `dev` |
| Base de datos | `db.t4g.small`, 7 días de copias | `db.t3.small`, 14 días de copias |
| Parámetro sin uso | — | `PORTAL_URL` (creado a mano, apunta a un dominio que no existe; el código no lo lee) |

## Releases

Sacado de las definiciones de tarea del backend en ECS y de las carpetas de evidencia.

### Producción

| Fecha | Versión | Evidencia |
|---|---|---|
| 2026-10-07 | Creación del stack, con imagen provisional y servicios en 0 | No se conservó; queda el registro de CloudFormation ([detalle](../evidencia/README.md#bootstrap-prod-20261007)) |
| 2026-10-21 | `f8d9dcf`: primer corte, migración a `f8a9b0c1d2e3` | [Recuperada](../evidencia/primer-corte-prod-20261021/README.md) |
| 2026-10-30 | `58125cb`: corrige el arranque de nginx en los frontends | Sin evidencia archivada ([detalle](../evidencia/README.md#sin-evidencia)) |
| 2026-11-03 | `84ca98e`: mensaje claro cuando Zoho no tiene créditos | Sin evidencia archivada ([detalle](../evidencia/README.md#sin-evidencia)) |
| 2026-11-18 | `d4cdb84`: adaptador de listas y migración a `n54c67d890eb` | `tmp/despliegue-prod-20261118/` (fuera de git) |
| 2026-11-23 | `972f993`: IP real del cliente y 13 alarmas nuevas, sin migración | `tmp/despliegue-prod-20261123/RESUMEN.md` (fuera de git) |
| 2026-11-30 | `ea5c1dc`: Tusdatos (formato propio, constancia, capturas, permisos por acceso del portal), migración a `o65e78f901ab`; después, cambio de configuración aparte: Tusdatos contra el sandbox y trabajador de listas 0 → 1 | `tmp/despliegue-prod-20261130/RESUMEN.md` (fuera de git) |

Cambios de infraestructura sin imagen nueva: etiquetado y autoescalado (2026-11-18);
2 GB de memoria para el backend y 14 días de copias (2026-11-23); `ZOHO_SIGN_TESTING=true`
(2026-11-25).

### Staging

| Fecha | Versión | Evidencia |
|---|---|---|
| 2026-11-23 | `02d3ea9`: IP real y alarmas | `tmp/ip-cliente-staging-20261123/RESUMEN.md` |
| 2026-11-24 | `d4cd26a`: correo del representante y justificación | `tmp/release-staging-20261124/` |
| 2026-11-25 | `191a1d5` y `ee36845`: Tusdatos contra el sandbox y campos de consulta | `tmp/release-staging-20261125/`, `…20261125b/` |
| 2026-11-27 | `2a64d74`, `a043b46`, `a1f0bbe` y `3bbf103` (migración a `o65e78f901ab`) | `tmp/release-staging-20261127/` a `…20261127d/` |
| 2026-11-29 | `0fb5a60`: `force` solo con cédula de ciudadanía | `tmp/release-staging-20261129/` |
| 2026-11-30 | `4413c43`: CIDOB retirada y categorías originales | `tmp/release-staging-20261130/RESUMEN.md` |

Todas las carpetas `tmp/` están fuera de git.

## Decisiones de operación vigentes

- El despliegue con CDK se hace a mano (decisión del 2026-09-29).
- Producción usa Tusdatos contra el sandbox desde el 2026-11-30 para probar el flujo sin gastar
  créditos. Pasar al servicio real requiere el contrato y las credenciales
  ([P15](../produccion/PENDIENTES_PRODUCCION.md#p15)).
- Producción usa Zoho en modo de pruebas desde el 2026-11-25 hasta tener créditos de API
  ([P05](../produccion/PENDIENTES_PRODUCCION.md#p05)).
- El riesgo de que Outlook marque correos como spam se aceptó el 2026-10-06
  ([P02](../produccion/despliegue/P02_GO_NO_GO_ROLLBACK.md#riesgo-outlook)).

Los registros anteriores (puesta en marcha de staging, primer corte, verificación del
2026-11-23) están en el historial de git de este archivo y en la
[evidencia](../evidencia/README.md).
