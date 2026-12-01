"""Modalidad externa (Tusdatos): la fachada que el resto de SAGRILAFT conoce.

Cumple el protocolo `ModalidadListas` (ver `modalidad_base`) y lo que el trabajador y la API
le piden (`revisar_pendientes`, `es_sandbox`). Guarda la configuración y el cliente de Tusdatos
por entorno y delega cada responsabilidad en su módulo:

- `admision_externa`: admitir por documento, «bloquear y reutilizar» 6 horas dentro del
  expediente y del mismo ambiente (sandbox o servicio real), sin gastar créditos de más.
- `ejecucion_externa`: el protocolo por etapas en el trabajador (lanzar, sondear, CC en caché,
  releer o recargar una consulta que completa otra, interpretar el reporte). Lanzar es lo único
  que gasta crédito.
- `evidencia_externa`: la última etapa (PDF oficial, capturas, constancia y cierre) y los
  cierres sin reporte o por fallo.
- `recuperacion_externa`: después del cierre y sin crédito, la evidencia tardía, el
  seguimiento de fuentes pendientes (Tusdatos las recarga y completa el mismo reporte) y la
  recarga que pide una persona desde el portal («Reintentar fuentes pendientes»).
- `salud_proveedor_externo`: estado de las fuentes y créditos, con su caché. Nunca bloquea.

Sandbox y servicio real no se mezclan (2026-11-30): el manifiesto fija el ambiente de Tusdatos de
cada consulta (`ambiente`). La reutilización de 6 h, la ejecución y la recuperación posterior solo
actúan dentro del ambiente actual; una consulta de otro ambiente se cierra sin contactar al
proveedor (`AMBIENTE_PROVEEDOR_CAMBIADO`).
"""
import time

from domain.listas.puertos import ListasNoDisponibles
from services.listas import admision_externa, ejecucion_externa, recuperacion_externa
from services.listas.salud_proveedor_externo import SaludProveedor


class ModalidadExterna:
    implementacion = "externo"
    version_contrato = "2.0"
    admite_forzar = True
    admite_reintento_fuentes = True

    def __init__(self, fabrica_cliente=None, monotonic=time.monotonic):
        # Las pruebas inyectan un cliente con transporte simulado; en ejecución se arma desde el entorno.
        self._fabrica = fabrica_cliente
        self._clientes = {}
        # Estado de fuentes y créditos de Tusdatos, con su caché (reloj `monotonic`).
        self.salud = SaludProveedor(self.cliente, monotonic)

    # ── Configuración ────────────────────────────────────────────────────────

    @staticmethod
    def _configuracion(entorno):
        from infrastructure.listas.tusdatos.configuracion import ConfiguracionTusdatos
        return ConfiguracionTusdatos.desde_entorno(entorno)

    def cliente(self, entorno):
        if entorno not in self._clientes:
            if self._fabrica is not None:
                self._clientes[entorno] = self._fabrica(entorno)
            else:
                from infrastructure.listas.tusdatos.cliente import ClienteTusdatos
                self._clientes[entorno] = ClienteTusdatos(self._configuracion(entorno))
        return self._clientes[entorno]

    def es_sandbox(self, entorno) -> bool:
        """True si la consulta va al ambiente de pruebas de Tusdatos: resultados de ejemplo, sin créditos."""
        try:
            return bool(getattr(self.cliente(entorno).configuracion, "es_sandbox", False))
        except ListasNoDisponibles:
            return False

    def disponible(self, entorno):
        if self._fabrica is not None:
            return True
        try:
            self._configuracion(entorno)
            return True
        except ListasNoDisponibles:
            return False

    def ambiente_actual(self, entorno):
        """Ambiente de Tusdatos al que apunta hoy la configuración. Sale de la URL configurada,
        también con un cliente inyectado; «pruebas» solo si el cliente no tiene configuración."""
        configuracion = getattr(self.cliente(entorno), "configuracion", None)
        if configuracion is None:
            return "pruebas"
        return "sandbox" if getattr(configuracion, "es_sandbox", False) else "produccion"

    def manifiesto(self, entorno, sujeto: str, forzar: bool = False) -> dict:
        from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION, ALGORITMO_VERSION, PROVEEDOR, fuentes_para
        return {"implementacion": self.implementacion, "proveedor": PROVEEDOR, "adaptador": ADAPTADOR_VERSION,
                "algoritmo": ALGORITMO_VERSION, "ambiente": self.ambiente_actual(entorno),
                "fuentes": list(fuentes_para(sujeto)), "forzar": bool(forzar)}

    # ── Admisión ─────────────────────────────────────────────────────────────

    def recuperar_reintento(self, servicio, solicitud, clave):
        # El repositorio resuelve el reintento 2.0 dentro de la misma admisión.
        return None

    def crear(self, servicio, solicitud, clave, forzar: bool = False):
        return admision_externa.crear(self, servicio, solicitud, clave, forzar)

    def crear_grupo(self, servicio, expediente_id, clave, sesion):
        return admision_externa.crear_grupo(self, servicio, expediente_id, clave, sesion)

    # ── Ejecución ────────────────────────────────────────────────────────────

    def reconoce(self, consulta):
        from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION, ADAPTADORES_ANTERIORES
        return consulta.implementacion == self.implementacion and (
            consulta.manifiesto.get("adaptador") in {ADAPTADOR_VERSION, *ADAPTADORES_ANTERIORES})

    def ejecutar(self, trabajador, concesion, consulta):
        return ejecucion_externa.ejecutar(self, trabajador, concesion, consulta)

    # ── Recuperación después del cierre (gratis) ────────────────────────────

    def revisar_pendientes(self, trabajador):
        """Recupera sin gastar créditos lo que quedó incompleto en consultas ya cerradas."""
        return recuperacion_externa.revisar_pendientes(self, trabajador)

    def estado_reintento_fuentes(self, servicio, consulta_id):
        """Si se puede pedir ahora «Reintentar fuentes pendientes» y por qué no; None sin fuentes pendientes."""
        return recuperacion_externa.estado_reintento(self, servicio, consulta_id)

    def reintentar_fuentes(self, servicio, consulta_id, clave):
        """Recarga gratuita de las fuentes pendientes pedida desde el portal (no lanza una consulta nueva)."""
        return recuperacion_externa.solicitar_reintento(self, servicio, consulta_id, clave)
