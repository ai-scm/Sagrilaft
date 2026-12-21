"""Las cabeceras de seguridad de nginx llegan también a los archivos JS, CSS e imágenes.

En nginx, un add_header dentro de un location anula todas las cabeceras del servidor. Por
eso ningún location de los frontends define cabeceras: la de caché se calcula con un map y
se pone a nivel del servidor, junto con las de seguridad.
"""
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CONFIGURACIONES = [
    RAIZ / "frontend/apps/formulario-publico/nginx.conf",
    RAIZ / "frontend/apps/portal-interno/nginx.conf",
]
CABECERAS_DE_SEGURIDAD = [
    "X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy",
    "Permissions-Policy", "Content-Security-Policy",
]


def _sin_comentarios(ruta: Path) -> str:
    return "\n".join(linea.split("#", 1)[0] for linea in ruta.read_text(encoding="utf-8").splitlines())


def _bloques_location(texto: str) -> list[str]:
    return re.findall(r"location\b[^{]*\{([^}]*)\}", texto)


@pytest.mark.parametrize("ruta", CONFIGURACIONES, ids=lambda r: r.parent.name)
def test_ningun_location_anula_las_cabeceras_del_servidor(ruta):
    con_cabeceras = [b.strip() for b in _bloques_location(_sin_comentarios(ruta)) if "add_header" in b]
    assert con_cabeceras == []


@pytest.mark.parametrize("ruta", CONFIGURACIONES, ids=lambda r: r.parent.name)
def test_las_cabeceras_de_seguridad_estan_en_el_servidor_y_siempre(ruta):
    texto = _sin_comentarios(ruta)
    for cabecera in CABECERAS_DE_SEGURIDAD:
        assert re.search(rf'add_header\s+{cabecera}\s+"[^"]+"\s+always;', texto), cabecera


@pytest.mark.parametrize("ruta", CONFIGURACIONES, ids=lambda r: r.parent.name)
def test_la_cache_larga_es_solo_para_archivos_con_hash_y_no_para_errores(ruta):
    texto = _sin_comentarios(ruta)
    assert re.search(r'default\s+"";', texto)  # index.html y lo demás: sin caché larga
    assert re.search(r"add_header\s+Cache-Control\s+\$cabecera_cache;", texto)  # sin always: no en 404
