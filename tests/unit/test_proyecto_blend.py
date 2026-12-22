"""El código de proyecto de la política de etiquetas de Blend es uno solo.

La etiqueta BLEND:ProjectId lleva el código de SAGRILAFT en el Maestro de proyecto. Lo usan
la infraestructura (infra/sagrilaft/lib/etiquetas.ts) y el script que etiqueta lo que queda
fuera de CDK: si alguien cambia uno y olvida el otro, esta prueba falla.
"""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _valor(ruta: str, patron: str) -> str:
    coincidencia = re.search(patron, (RAIZ / ruta).read_text(encoding="utf-8"), re.MULTILINE)
    assert coincidencia, f"no se encontró el código de proyecto en {ruta}"
    return coincidencia.group(1)


def test_infra_y_script_usan_el_mismo_codigo_con_el_formato_de_la_politica():
    infra = _valor("infra/sagrilaft/lib/etiquetas.ts", r"^export const PROYECTO_BLEND = '([^']+)';$")
    script = _valor("scripts/aws/etiquetar_fuera_de_cdk.py", r'^PROYECTO_BLEND = "([^"]+)"$')
    assert infra == script == "P2680"
    assert re.fullmatch(r"P[0-9]{4}", infra)
