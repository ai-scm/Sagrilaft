"""Los scripts deben buscar en AWS los mismos nombres que crea el despliegue.

scripts/despliegue/nomenclatura_blend.py repite las reglas de infra/sagrilaft/lib/nomenclatura.ts.
Si una de las dos cambia y la otra no, los scripts dejan de encontrar los recursos.
"""
from pathlib import Path
import re
import sys

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts" / "despliegue"))
import nomenclatura_blend as n  # noqa: E402

NOMENCLATURA_TS = (RAIZ / "infra/sagrilaft/lib/nomenclatura.ts").read_text(encoding="utf-8")
ECR_TS = (RAIZ / "infra/sagrilaft/lib/constructs/ecr.ts").read_text(encoding="utf-8")


def test_mismos_datos_que_el_cdk():
    assert f"CLIENTE = '{n.CLIENTE}'" in NOMENCLATURA_TS
    assert f"APLICACION = '{n.APLICACION}'" in NOMENCLATURA_TS
    for ambiente, sigla in n.SIGLAS_AMBIENTE.items():
        assert re.search(rf"\b{ambiente}: '{sigla}'", NOMENCLATURA_TS), ambiente


def test_nombres_y_rutas():
    assert n.prefijo("prod") == "bld-prod-sagrilaft"
    assert n.prefijo("staging") == "bld-stag-sagrilaft"
    assert n.nombre("prod", "api") == "bld-prod-sagrilaft-api"
    assert n.nombre("prod", "net", 2) == "bld-prod-sagrilaft-net-2"
    assert n.ruta("prod", "zoho") == "/bld/prod/sagrilaft/zoho"
    # Los parámetros van con su clave en minúsculas, como los crea el CDK.
    assert n.ruta("staging", "api", "APP_ENV") == "/bld/stag/sagrilaft/api/app_env"


def test_repositorios_coinciden_con_los_del_cdk():
    for imagen, componente in n.COMPONENTE_DE_IMAGEN.items():
        assert f"nombre(props.ambiente, '{componente}')" in ECR_TS, imagen
    assert n.repositorio("prod", "backend") == "bld-prod-sagrilaft-api"
    assert n.repositorio("staging", "formulario-publico") == "bld-stag-sagrilaft-form"


def test_ambiente_desconocido_falla():
    with pytest.raises(ValueError):
        n.prefijo("dev")
