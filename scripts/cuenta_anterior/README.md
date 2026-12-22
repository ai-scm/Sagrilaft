# Scripts de la cuenta anterior (TEMPORAL)

Copia congelada de los scripts de despliegue y operación con los nombres viejos. Sirven
**solo para el staging de la cuenta anterior (874641912777)** mientras se traslada a la
cuenta nueva. Se niegan a correr con producción o con otra cuenta.

| Script | Para qué |
|---|---|
| `staging_encendido.sh estado\|apagar\|encender` | Encender y apagar staging ([precauciones](../../docs/produccion/ESTIMACION_COSTOS_AWS.md#encender-y-apagar-staging)) |
| `build_and_push_ecr_images.py` | Publicar las cuatro imágenes en los repositorios `sagrilaft-staging-*` |
| `deploy_release.sh` | Desplegar una versión (usa `infra/sagrilaft-cuenta-anterior`) |
| `sync_aws_runtime_assets.py` | Cargar los secretos de Zoho y listas (`sagrilaft/staging/*`) |
| `run_ecs_migration.py`, `smoke_readonly.py` | Los usa `deploy_release` |
| `cuenta_anterior.py` | Los límites: solo staging, solo la cuenta anterior |

Uso igual al de la [guía de despliegue](../../docs/produccion/despliegue/GUIA_DESPLIEGUE_LOCAL.md),
cambiando la carpeta. Todo lo demás:
[Operar durante el traslado](../../docs/produccion/despliegue/TRANSICION_CUENTA_ANTERIOR.md).
Se borra entera al trasladar staging.
