"""Sesión de la contraparte en su formulario.

Cuando la contraparte entra con código y PIN (o con el enlace del correo), el backend le
entrega una llave de sesión firmada. Cada acción sobre el formulario la presenta, y el
backend comprueba que sea suya, que no haya vencido y que corresponda a ese formulario.

La llave es un JWT firmado con HS256. No se guarda en la base: la firma basta para saber
que la emitió este backend, y así sirve en cualquiera de sus copias. Lleva:

- `sub`: el formulario al que da acceso.
- `acc`: el acceso con el que se entró.
- `hpin`: una huella del PIN vigente. Si el equipo interno regenera el PIN, las llaves
  emitidas antes dejan de corresponder.
- `iat` y `exp`: emisión y vencimiento. Nunca vence después que el acceso.
- `ini`: cuándo se ingresó con código y PIN (o con el enlace). Se conserva al renovar, y
  ninguna llave vence más de 12 horas después del ingreso: una llave robada no se puede
  renovar para siempre. Que la sesión se cierre tras 60 minutos sin uso lo decide el
  formulario, que solo renueva cuando la contraparte está activa.

La firma usa una llave derivada de SECRET_KEY con un propósito propio: aunque se comparta
el secreto, una firma de otro uso (por ejemplo, la del reporte de auditoría) no sirve aquí.

Este módulo no sabe de HTTP ni de la base. Lo usan las rutas del formulario.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt

AUDIENCIA = "sagrilaft-formulario"
EMISOR = "sagrilaft-backend"
ALGORITMO = "HS256"
DURACION = timedelta(minutes=60)
# Desde el ingreso con código y PIN, la sesión dura como máximo esto aunque se renueve.
SESION_MAXIMA = timedelta(hours=12)
# Diferencia de reloj tolerada entre copias del backend al revisar la emisión.
TOLERANCIA_RELOJ = timedelta(seconds=30)

_PROPOSITO_FIRMA = b"sagrilaft/sesion-formulario/firma/v1"
_PROPOSITO_HUELLA = b"sagrilaft/sesion-formulario/huella-pin/v1"
_CAMPOS_OBLIGATORIOS = ("iss", "aud", "sub", "acc", "hpin", "iat", "exp", "ini")


class SesionInvalida(Exception):
    """La llave no sirve. El motivo es para los registros, nunca para la respuesta."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


@dataclass(frozen=True)
class SesionFormulario:
    formulario_id: str
    acceso_id: str
    huella_pin: str
    emitida: datetime
    vence: datetime
    iniciada: datetime


def derivar_llave(secret_key: str) -> bytes:
    """Llave de firma de las sesiones, derivada de SECRET_KEY para este único uso."""
    if not secret_key:
        raise ValueError("SECRET_KEY vacío: no se pueden firmar sesiones")
    return hmac.new(secret_key.encode("utf-8"), _PROPOSITO_FIRMA, hashlib.sha256).digest()


def huella_pin(llave: bytes, pin_hash: str) -> str:
    """Huella corta del PIN vigente. No revela el hash ni permite recuperarlo."""
    return hmac.new(llave, _PROPOSITO_HUELLA + pin_hash.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def emitir(
    llave: bytes,
    *,
    formulario_id: str,
    acceso_id: str,
    pin_hash: str,
    acceso_vence: datetime,
    ahora: datetime | None = None,
    duracion: timedelta = DURACION,
    iniciada: datetime | None = None,
) -> tuple[str, datetime]:
    """Firma una llave para el formulario. Devuelve la llave y su vencimiento.

    `iniciada` es la hora del ingreso con código y PIN: al renovar se pasa la de la llave
    anterior. Sin ella, la sesión empieza ahora.
    """
    ahora = _a_utc(ahora or datetime.now(timezone.utc))
    iniciada = _a_utc(iniciada) if iniciada else ahora
    if iniciada > ahora + TOLERANCIA_RELOJ:
        raise SesionInvalida("ingreso en el futuro")
    if _a_utc(acceso_vence) <= ahora:
        raise SesionInvalida("el acceso ya venció")
    vence = min(ahora + duracion, _a_utc(acceso_vence), iniciada + SESION_MAXIMA)
    if vence <= ahora:
        raise SesionInvalida("se alcanzó la duración máxima de la sesión")
    contenido = {
        "iss": EMISOR,
        "aud": AUDIENCIA,
        "sub": formulario_id,
        "acc": acceso_id,
        "hpin": huella_pin(llave, pin_hash),
        "iat": int(ahora.timestamp()),
        "exp": int(vence.timestamp()),
        "ini": int(iniciada.timestamp()),
        "jti": secrets.token_urlsafe(12),
    }
    return jwt.encode(contenido, llave, algorithm=ALGORITMO), datetime.fromtimestamp(contenido["exp"], timezone.utc)


def validar(llave: bytes, token: str, *, ahora: datetime | None = None) -> SesionFormulario:
    """Comprueba firma, emisor, audiencia y fechas. Lanza SesionInvalida si algo falla."""
    if not token or not isinstance(token, str):
        raise SesionInvalida("sin llave")
    try:
        contenido = jwt.decode(
            token,
            llave,
            algorithms=[ALGORITMO],  # solo HS256: rechaza "none" y cualquier otro algoritmo
            audience=AUDIENCIA,
            issuer=EMISOR,
            # Las fechas se revisan abajo con `ahora`, para poder probarlas sin depender del reloj.
            options={"require": list(_CAMPOS_OBLIGATORIOS), "verify_exp": False, "verify_iat": False},
        )
    except jwt.PyJWTError as error:
        raise SesionInvalida(f"llave rechazada: {type(error).__name__}") from None

    ahora = _a_utc(ahora or datetime.now(timezone.utc))
    try:
        emitida = datetime.fromtimestamp(int(contenido["iat"]), timezone.utc)
        vence = datetime.fromtimestamp(int(contenido["exp"]), timezone.utc)
        iniciada = datetime.fromtimestamp(int(contenido["ini"]), timezone.utc)
    except (TypeError, ValueError, OverflowError):
        raise SesionInvalida("fechas inválidas") from None
    if vence <= ahora:
        raise SesionInvalida("llave vencida")
    if emitida > ahora + TOLERANCIA_RELOJ:
        raise SesionInvalida("llave emitida en el futuro")
    if vence - emitida > DURACION:
        raise SesionInvalida("duración mayor que la permitida")
    if iniciada > emitida:
        raise SesionInvalida("ingreso posterior a la emisión")
    if vence - iniciada > SESION_MAXIMA:
        raise SesionInvalida("sesión más larga que la permitida desde el ingreso")

    for campo in ("sub", "acc", "hpin"):
        if not isinstance(contenido[campo], str) or not contenido[campo]:
            raise SesionInvalida(f"campo {campo} inválido")
    return SesionFormulario(
        formulario_id=contenido["sub"],
        acceso_id=contenido["acc"],
        huella_pin=contenido["hpin"],
        emitida=emitida,
        vence=vence,
        iniciada=iniciada,
    )


def corresponde_a(llave: bytes, sesion: SesionFormulario, *, formulario_id: str, acceso_id: str, pin_hash: str) -> bool:
    """La llave es de este formulario, de este acceso y del PIN que está vigente hoy."""
    return (
        hmac.compare_digest(sesion.formulario_id, formulario_id)
        and hmac.compare_digest(sesion.acceso_id, acceso_id)
        and hmac.compare_digest(sesion.huella_pin, huella_pin(llave, pin_hash))
    )


def _a_utc(momento: datetime) -> datetime:
    """Las fechas sin zona se toman como UTC (así las guarda la base)."""
    return momento.replace(tzinfo=timezone.utc) if momento.tzinfo is None else momento.astimezone(timezone.utc)
