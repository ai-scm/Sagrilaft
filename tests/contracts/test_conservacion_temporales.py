"""
El plazo que S3 conserva los documentos de un borrador (carpeta tmp/) debe ser igual al
plazo máximo que tiene la contraparte para radicar.

El acceso vence a los DIAS_HABILES_VIGENCIA_ACCESO días hábiles. El bucket se define en
CDK (TypeScript), así que esta prueba lee el número de infra/sagrilaft/lib/constructs/storage.ts
y lo compara con el plazo del backend. Si alguien cambia uno sin el otro, falla.

Antes la regla borraba tmp/ a 1 día: un borrador retomado al día siguiente perdía sus
documentos en S3 aunque el acceso siguiera vigente.
"""

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from domain.utils.fechas import DIAS_HABILES_VIGENCIA_ACCESO, sumar_dias_habiles
from services.formulario.documento_service import DocumentoService

STORAGE_TS = Path(__file__).resolve().parents[2] / "infra/sagrilaft/lib/constructs/storage.ts"


def _constante_ts(nombre: str) -> str:
    coincidencia = re.search(rf"export const {nombre} = ([^;]+);", STORAGE_TS.read_text(encoding="utf-8"))
    assert coincidencia, f"No se encontró {nombre} en {STORAGE_TS}"
    return coincidencia.group(1).strip()


def _plazo_maximo_para_radicar_en_dias() -> int:
    """Días de calendario más largos que puede durar un acceso, según el día en que empieza."""
    lunes = datetime(2026, 1, 5, 12, tzinfo=timezone.utc)
    return max(
        (sumar_dias_habiles(inicio, DIAS_HABILES_VIGENCIA_ACCESO) - inicio).days
        for inicio in (lunes + timedelta(days=n) for n in range(7))
    )


def test_s3_conserva_los_temporales_tanto_como_dura_el_acceso():
    assert int(_constante_ts("DIAS_CONSERVACION_TEMPORALES")) == _plazo_maximo_para_radicar_en_dias()


def test_la_regla_de_s3_mira_la_misma_carpeta_donde_el_backend_guarda_los_borradores():
    prefijo = _constante_ts("PREFIJO_TEMPORALES").strip("'\"")
    key = DocumentoService(repo=None, storage=None).key_borrador("SAG-1", "rut.pdf")
    assert key.startswith(prefijo)
