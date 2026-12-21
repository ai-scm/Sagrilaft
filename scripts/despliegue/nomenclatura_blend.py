"""Nombres de los recursos de SAGRILAFT en AWS según la política de nombres de Blend.

Mismas reglas que infra/sagrilaft/lib/nomenclatura.ts, para que los scripts busquen en AWS
exactamente lo que crea el despliegue:

- La mayoría de los recursos: `bld-<ambiente>-sagrilaft-<componente>`.
- Secretos y grupos de logs: `/bld/<ambiente>/sagrilaft/<componente>`.
- Parámetros: `/bld/<ambiente>/sagrilaft/<componente>/<clave en minúsculas>`.

Política completa: docs/produccion/configuracion/ETIQUETADO_AWS.md
"""

from __future__ import annotations

CLIENTE = "bld"

# Cuenta anterior de SAGRILAFT. Mientras dure el traslado, su staging se opera con el código
# de la etiqueta git cuenta-anterior; estos scripts nunca deben actuar sobre ella.
CUENTA_ANTERIOR = "874641912777"
MENSAJE_CUENTA_ANTERIOR = (
    f"La cuenta {CUENTA_ANTERIOR} es la anterior: estos scripts solo operan la cuenta nueva. "
    "El staging que sigue allá se opera con el código de la etiqueta git cuenta-anterior.")
APLICACION = "sagrilaft"

# Ambiente de los scripts -> sigla del maestro de ambientes de Blend.
SIGLAS_AMBIENTE = {"prod": "PROD", "staging": "STAG"}

# Los scripts identifican cada imagen con su nombre de siempre; en AWS cada una vive en el
# repositorio de su componente.
COMPONENTE_DE_IMAGEN = {
    "backend": "api",
    "formulario-publico": "form",
    "portal-interno": "portal",
    "keycloak": "auth",
}


def sigla(ambiente: str) -> str:
    """`prod` o `stag`: la sigla del ambiente, en minúsculas como va en los nombres."""
    if ambiente not in SIGLAS_AMBIENTE:
        raise ValueError(f"Ambiente sin sigla en el maestro de Blend: {ambiente}. Use prod o staging.")
    return SIGLAS_AMBIENTE[ambiente].lower()


def prefijo(ambiente: str) -> str:
    """`bld-prod-sagrilaft`: nombre del stack y comienzo de todos los nombres."""
    return f"{CLIENTE}-{sigla(ambiente)}-{APLICACION}"


def nombre(ambiente: str, componente: str, numero: int | None = None) -> str:
    """`bld-prod-sagrilaft-api`, o `bld-prod-sagrilaft-api-2` si hay varios del mismo tipo."""
    base = f"{prefijo(ambiente)}-{componente}"
    return base if numero is None else f"{base}-{numero}"


def ruta(ambiente: str, componente: str, clave: str | None = None) -> str:
    """`/bld/prod/sagrilaft/zoho`, o `/bld/prod/sagrilaft/api/app_env` para un parámetro."""
    base = f"/{CLIENTE}/{sigla(ambiente)}/{APLICACION}/{componente}"
    return base if clave is None else f"{base}/{clave.lower()}"


def repositorio(ambiente: str, imagen: str) -> str:
    """Repositorio de ECR de una imagen: `bld-prod-sagrilaft-api` para `backend`."""
    return nombre(ambiente, COMPONENTE_DE_IMAGEN[imagen])
