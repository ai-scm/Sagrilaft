"""Cookie con la llave de sesión de la contraparte, una por formulario.

La llave viaja en una cookie que el código de la página no puede leer (HttpOnly). Cada
formulario tiene la suya, con su id en el nombre: así se pueden tener varios formularios
abiertos en el mismo navegador sin que un ingreso borre al otro.

- En staging y producción: `__Host-sesion-formulario-<id>`, con Secure. El prefijo __Host-
  obliga al navegador a aceptarla solo por HTTPS, sin dominio y para todo el sitio, así que
  ningún subdominio puede pisarla.
- En local y en pruebas (http): el mismo nombre sin el prefijo y sin Secure.

En los dos casos: SameSite=Strict (el navegador no la manda en peticiones que nacen en
otro sitio) y una vida igual a la de la llave.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Request, Response

from infrastructure.config.configuracion import AppConfig, entorno_es_productivo

_BASE = "sesion-formulario-"
_PREFIJO_SEGURO = "__Host-"


def es_segura(config: AppConfig) -> bool:
    return entorno_es_productivo(config.entorno)


def nombre(formulario_id: str, segura: bool) -> str:
    return f"{_PREFIJO_SEGURO if segura else ''}{_BASE}{formulario_id}"


def leer(request: Request, formulario_id: str, segura: bool) -> str | None:
    return request.cookies.get(nombre(formulario_id, segura)) or None


def poner(response: Response, formulario_id: str, token: str, vence: datetime, segura: bool) -> None:
    segundos = max(1, int((vence - datetime.now(timezone.utc)).total_seconds()))
    response.set_cookie(
        nombre(formulario_id, segura),
        token,
        max_age=segundos,
        path="/",
        secure=segura,
        httponly=True,
        samesite="strict",
    )


def borrar(response: Response, formulario_id: str, segura: bool) -> None:
    response.delete_cookie(nombre(formulario_id, segura), path="/", secure=segura, httponly=True, samesite="strict")
