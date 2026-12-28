"""Emite y renueva la llave de sesión de la contraparte.

La llave se emite solo después de que el ingreso (código + PIN, o enlace del correo) ya
validó las credenciales. Este servicio no vuelve a revisarlas: busca el acceso del
formulario y firma una llave atada a él.

Renovar exige una llave vigente del mismo acceso y PIN, y que el acceso no haya vencido.
La llave nueva conserva la hora del ingreso: pasadas 12 horas desde ahí, ya no se renueva.
Se permite renovar aunque el formulario ya se haya enviado, porque la contraparte sigue
necesitando la sesión para descargar su PDF. Qué puede hacer con ella (leer o modificar)
lo decide cada ruta.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.excepciones import SesionFormularioInvalidaError
from domain.puertos.repositorios import RepositorioAccesoManual
from domain.utils.fechas import ahora_utc
from infrastructure.seguridad import sesion_formulario as llave_sesion


@dataclass(frozen=True)
class SesionEmitida:
    token: str
    vence: datetime


class SesionFormularioService:
    def __init__(self, repo_acceso: RepositorioAccesoManual, llave: bytes) -> None:
        self._repo = repo_acceso
        self._llave = llave

    def emitir(self, formulario_id: str, *, iniciada: datetime | None = None) -> SesionEmitida:
        """Llave para un formulario cuyo ingreso acaba de validarse (o que se renueva)."""
        acceso = self._repo.obtener_acceso_por_formulario_id(formulario_id)
        if not acceso or not acceso.pin_hash or acceso.expires_at is None:
            raise SesionFormularioInvalidaError("formulario sin acceso válido")
        try:
            token, vence = llave_sesion.emitir(
                self._llave,
                formulario_id=acceso.formulario_id,
                acceso_id=acceso.id,
                pin_hash=acceso.pin_hash,
                acceso_vence=acceso.expires_at,
                ahora=ahora_utc(),
                iniciada=iniciada,
            )
        except llave_sesion.SesionInvalida as error:
            raise SesionFormularioInvalidaError(error.motivo) from None
        return SesionEmitida(token=token, vence=vence)

    def validar(self, token: str) -> llave_sesion.SesionFormulario:
        """Llave vigente, del acceso y del PIN que siguen activos hoy."""
        try:
            sesion = llave_sesion.validar(self._llave, token, ahora=ahora_utc())
        except llave_sesion.SesionInvalida as error:
            raise SesionFormularioInvalidaError(error.motivo) from None
        acceso = self._repo.obtener_acceso_por_formulario_id(sesion.formulario_id)
        if not acceso or not acceso.pin_hash:
            raise SesionFormularioInvalidaError("formulario sin acceso")
        if not llave_sesion.corresponde_a(
            self._llave, sesion, formulario_id=acceso.formulario_id, acceso_id=acceso.id, pin_hash=acceso.pin_hash,
        ):
            raise SesionFormularioInvalidaError("la llave no corresponde al acceso o al PIN vigente")
        return sesion

    def renovar(self, sesion: llave_sesion.SesionFormulario) -> SesionEmitida:
        """Cambia una llave vigente (ya validada) por otra nueva, sin pasar del acceso ni
        de las 12 horas desde el ingreso."""
        return self.emitir(sesion.formulario_id, iniciada=sesion.iniciada)
