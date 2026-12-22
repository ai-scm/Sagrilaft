# Limpieza de datos de prueba

Borra los expedientes, accesos, historial y consultas de listas de un ambiente, en la base
y en S3, sin tocar los usuarios de Keycloak. Se usó el 2026-12-04 en staging y producción
(P21). **No tiene vuelta atrás.**

Cuándo usarla y paso a paso: [runbook, sección 7](../../../docs/operacion/RUNBOOK_OPERATIVO.md#limpieza).

| Archivo | Qué hace | Dónde corre |
|---|---|---|
| `ecs_exec.py` | Abre una sesión de ECS Exec en el contenedor de un servicio y ejecuta un comando. Llama `ExecuteCommand` con boto3 porque la CLI de AWS pide `DescribeTasks`, que el rol del equipo no tiene. Fuera de staging exige `--confirmo-prod` | En el computador, con `session-manager-plugin` instalado |
| `inventario.py` | Solo lectura: cuenta filas de las tablas que se borrarían y de las que se conservan, revisa dependencias y triggers, y cuenta objetos y versiones en S3 | Dentro del contenedor del backend |
| `limpieza.py` | `ensayo` cuenta todo y deshace; `ejecutar` borra, y fuera de staging (`APP_ENV` distinto de `staging`) exige `--confirmo-prod`. Vacía una lista cerrada de 27 tablas con `TRUNCATE` (sin `CASCADE`) y aborta si cambian las tablas de Keycloak o del catálogo de listas. En S3 borra todas las versiones bajo `CLIENTES/`, `PROVEEDORES/`, `listas/custodia/` y `tmp/`; nunca `_deployment/` | Dentro del contenedor del backend |
| `limpieza_datos_prueba.sql` | La misma limpieza de la base para correrla con `psql`. No se usó: el contenedor no trae `psql`. Termina en `ROLLBACK`; hay que cambiarlo a `COMMIT` para borrar | Con `psql` contra la base |

Ningún archivo lleva nombres de instancias, buckets ni credenciales: los scripts que corren
en el contenedor toman la conexión a la base (`DB_USER`, `DB_PASSWORD`, `DATABASE_HOST`,
`DATABASE_NAME`) y el bucket (`S3_BUCKET`) de sus variables.

Si se agrega una tabla nueva con datos de expedientes o de consultas, hay que sumarla a la
lista de `limpieza.py` (y de `inventario.py`). Sin `CASCADE`, una tabla dependiente que falte
hace fallar el `TRUNCATE` en vez de borrar de más.
