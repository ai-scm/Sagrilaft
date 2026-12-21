"""La política de seguridad (CSP) del formulario público solo permite conectarse a su dominio.

El formulario habla únicamente con /api en su propio dominio. Con connect-src 'self', un
código inyectado no podría mandar los datos del formulario a otro sitio.
"""
import re
from pathlib import Path

NGINX = Path(__file__).resolve().parents[2] / "frontend/apps/formulario-publico/nginx.conf"


def _directivas_csp() -> dict[str, list[str]]:
    texto = NGINX.read_text(encoding="utf-8")
    coincidencia = re.search(r'add_header\s+Content-Security-Policy\s+"([^"]+)"\s+always;', texto)
    assert coincidencia, "nginx.conf no define la CSP con 'always'"
    directivas = {}
    for parte in coincidencia.group(1).split(";"):
        palabras = parte.split()
        if palabras:
            directivas[palabras[0]] = palabras[1:]
    return directivas


def test_solo_se_conecta_con_su_propio_dominio():
    assert _directivas_csp()["connect-src"] == ["'self'"]


def test_lo_demas_sigue_cerrado():
    csp = _directivas_csp()
    assert csp["default-src"] == ["'none'"]
    assert csp["script-src"] == ["'self'"]
    assert csp["frame-ancestors"] == ["'self'"]
    assert csp["form-action"] == ["'self'"]
    assert csp["base-uri"] == ["'self'"]
