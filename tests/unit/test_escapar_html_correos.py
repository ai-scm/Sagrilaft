"""
Verifica que el escape HTML en los correos transaccionales maneje
correctamente caracteres especiales sin alterar el contenido visible.
"""

from html import escape as escapar_html

from infrastructure.notificaciones.email_service import (
    _construir_cuerpo_html,
    _construir_cuerpo_html_acceso_creado,
    _construir_cuerpo_html_actualizacion_reabierta,
    _construir_cuerpo_html_rechazo,
)
from infrastructure.notificaciones.templates_correos import _escapar_html


TEXTO_ESPECIAL = 'Ruiz <Hermanos> & "Cía"'
_ARGS_ACCESO = dict(
    codigo_peticion="SAG-00000001",
    pin="1234",
    fecha_validez="2026-12-31",
    enlace="https://portal.example.com/formulario?token=abc",
)


class TestEscaparHtmlWrapper:
    def test_escapa_todos_los_caracteres_peligrosos(self):
        resultado = _escapar_html(TEXTO_ESPECIAL)
        assert "&lt;" in resultado
        assert "&gt;" in resultado
        assert "&amp;" in resultado
        assert "&quot;" in resultado
        assert "<" not in resultado
        assert ">" not in resultado

    def test_comilla_simple(self):
        assert "&#x27;" in _escapar_html("O'Brien")

    def test_valor_none_retorna_vacio(self):
        assert _escapar_html(None) == ""

    def test_valor_vacio_retorna_vacio(self):
        assert _escapar_html("") == ""

    def test_coincide_con_html_escape_stdlib(self):
        assert _escapar_html(TEXTO_ESPECIAL) == escapar_html(TEXTO_ESPECIAL)


class TestCorreoDevolucionEscapeCompleto:
    def test_caracteres_especiales_escapados(self):
        html = _construir_cuerpo_html(TEXTO_ESPECIAL, enlace=None)
        assert "&lt;Hermanos&gt;" in html
        assert "&amp;" in html
        assert "&quot;Cía&quot;" in html
        assert "Ruiz <Hermanos>" not in html

    def test_saltos_de_linea_se_convierten_a_br(self):
        html = _construir_cuerpo_html("línea1\nlínea2", enlace=None)
        assert "línea1<br>línea2" in html

    def test_texto_sin_especiales_queda_intacto(self):
        html = _construir_cuerpo_html("Falta firma", enlace=None)
        assert "Falta firma" in html


class TestCorreoRechazoEscapeCompleto:
    def test_caracteres_especiales_escapados(self):
        html = _construir_cuerpo_html_rechazo(TEXTO_ESPECIAL)
        assert "&lt;Hermanos&gt;" in html
        assert "&quot;Cía&quot;" in html
        assert "Ruiz <Hermanos>" not in html

    def test_saltos_de_linea_se_convierten_a_br(self):
        html = _construir_cuerpo_html_rechazo("motivo1\nmotivo2")
        assert "motivo1<br>motivo2" in html

    def test_texto_sin_especiales_queda_intacto(self):
        html = _construir_cuerpo_html_rechazo("No cumple requisitos")
        assert "No cumple requisitos" in html


class TestCorreoActualizacionReabiertaEscapeCompleto:
    def test_caracteres_especiales_escapados(self):
        html = _construir_cuerpo_html_actualizacion_reabierta(TEXTO_ESPECIAL, enlace=None)
        assert "&lt;Hermanos&gt;" in html
        assert "&quot;Cía&quot;" in html
        assert "Ruiz <Hermanos>" not in html

    def test_saltos_de_linea_se_convierten_a_br(self):
        html = _construir_cuerpo_html_actualizacion_reabierta("obs1\nobs2", enlace=None)
        assert "obs1<br>obs2" in html

    def test_texto_sin_especiales_queda_intacto(self):
        html = _construir_cuerpo_html_actualizacion_reabierta("Actualizar RUT", enlace=None)
        assert "Actualizar RUT" in html


class TestCorreoAccesoCreadoEscapeCompleto:
    def test_caracteres_especiales_escapados(self):
        html = _construir_cuerpo_html_acceso_creado(razon_social=TEXTO_ESPECIAL, **_ARGS_ACCESO)
        assert "&lt;Hermanos&gt;" in html
        assert "&quot;Cía&quot;" in html
        assert "Ruiz <Hermanos>" not in html

    def test_texto_sin_especiales_queda_intacto(self):
        html = _construir_cuerpo_html_acceso_creado(razon_social="Empresa ABC S.A.S.", **_ARGS_ACCESO)
        assert "Empresa ABC S.A.S." in html
        assert "SAG-00000001" in html
        assert "1234" in html
