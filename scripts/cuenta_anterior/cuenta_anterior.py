"""Límites de las herramientas temporales de la cuenta anterior.

Los scripts de esta carpeta son una copia congelada para operar SOLO el staging de la
cuenta anterior (874641912777) mientras se traslada a la cuenta nueva. Producción y la
cuenta nueva usan scripts/despliegue y scripts/aws.

Toda la carpeta se borra al trasladar staging:
docs/produccion/despliegue/TRANSICION_CUENTA_ANTERIOR.md
"""

from __future__ import annotations

CUENTA_ANTERIOR = "874641912777"
AMBIENTE = "staging"


class FueraDeAlcance(ValueError):
    """Se intentó usar la copia de la cuenta anterior para otra cuenta u otro ambiente."""


def exigir_alcance(ambiente: str, cuenta: str | None) -> None:
    """Detiene todo si no es el staging de la cuenta anterior."""
    if ambiente != AMBIENTE:
        raise FueraDeAlcance(
            f"Estas herramientas solo manejan staging de la cuenta anterior; se pidió '{ambiente}'. "
            "Para producción o la cuenta nueva usar scripts/despliegue y scripts/aws.")
    if cuenta != CUENTA_ANTERIOR:
        raise FueraDeAlcance(
            f"Cuenta bloqueada ({cuenta or 'sin cuenta'}): estas herramientas solo operan en la cuenta "
            f"anterior {CUENTA_ANTERIOR}. Para la cuenta nueva usar scripts/despliegue y scripts/aws.")
