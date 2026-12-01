"""Salud del proveedor externo (Tusdatos): estado de las fuentes y saldo de créditos.

Las dos revisiones son gratuitas y nunca bloquean una consulta:

- El estado de las fuentes (`/api/v1/sources/status`) dice cuáles están caídas o en
  mantenimiento. Se usa para dejar constancia al lanzar, para no recargar una fuente que
  sigue caída y para explicar el motivo de una fuente no consultada.
- El saldo (`/api/plans`) se publica como métrica y avisa cuando está bajo.

Ambas se reutilizan unos segundos por entorno (caché en memoria del proceso). En el sandbox
no se consultan: su estado es fijo (Procuraduría siempre en mantenimiento) y su saldo es cero.
"""
import logging
import time

VIGENCIA_SALUD = 60.0          # Segundos que se reutiliza el estado de fuentes y créditos.
VIGENCIA_SALUD_RECARGA = 10.0  # Para decidir la recarga se usa un estado reciente, no el de antes de lanzar.
ESTADOS_CAIDOS = frozenset({"under_maintenance", "source_down"})
registro = logging.getLogger(__name__)


class SaludProveedor:
    """Estado de fuentes y créditos de Tusdatos con su caché. Una por modalidad externa."""

    def __init__(self, cliente_de, monotonic=time.monotonic):
        self._cliente_de = cliente_de  # entorno → cliente de Tusdatos (el de la modalidad)
        self._monotonic = monotonic    # reloj de la caché
        self._salud = {}  # entorno → (instante, {código: estado} | None)
        self._sin_estado_avisado = set()  # entornos donde ya se registraron las fuentes sin estado

    def estado_fuentes(self, entorno, vigencia=VIGENCIA_SALUD):
        """{código: estado} de Tusdatos, reutilizado `vigencia` segundos; None si no se pudo saber."""
        from infrastructure.listas.tusdatos.errores import ErrorTusdatos
        guardado = self._salud.get(entorno)
        if guardado and self._monotonic() - guardado[0] < vigencia:
            return guardado[1]
        try:
            estados = {f.codigo: f.estado for f in self._cliente_de(entorno).estado_fuentes()}
        except ErrorTusdatos:
            estados = None  # Sin estado no se bloquea: la consulta sigue como siempre.
        self._salud[entorno] = (self._monotonic(), estados)
        if estados and entorno not in self._sin_estado_avisado:
            self._avisar_fuentes_sin_estado(estados)
            self._sin_estado_avisado.add(entorno)
        return estados

    @staticmethod
    def _avisar_fuentes_sin_estado(estados):
        """Deja constancia (una vez por proceso) de las fuentes aprobadas que Tusdatos no informa.

        Esas fuentes no se pueden revisar antes de consultar. El registro dice con qué
        códigos las informa Tusdatos en realidad, para corregir `codigos_estado` si hace falta.
        """
        from infrastructure.listas.tusdatos.adaptador import FUENTES
        faltantes = sorted(f.codigo for f in FUENTES if not f.codigos_estado & set(estados))
        if faltantes:
            registro.warning("Tusdatos sources/status no informa estas fuentes aprobadas: %s. Códigos informados: %s",
                             ", ".join(faltantes), ", ".join(sorted(estados)))

    def codigos_caidos(self, entorno, codigos, vigencia=VIGENCIA_SALUD) -> set[str]:
        """De esos códigos de fuente, los que Tusdatos reporta caídos o en mantenimiento."""
        from infrastructure.listas.tusdatos.adaptador import FUENTES_POR_CODIGO
        if getattr(self._cliente_de(entorno).configuracion, "es_sandbox", False):
            return set()  # El sandbox devuelve un estado fijo (Procuraduría siempre en mantenimiento).
        estados = self.estado_fuentes(entorno, vigencia)
        if not estados:
            return set()
        return {codigo for codigo in codigos if codigo in FUENTES_POR_CODIGO
                and any(estados.get(c) in ESTADOS_CAIDOS for c in FUENTES_POR_CODIGO[codigo].codigos_estado)}

    def fuentes_caidas(self, entorno, consulta) -> list[str]:
        """Nombres de las fuentes que deciden el resultado y Tusdatos reporta caídas."""
        from infrastructure.listas.tusdatos.adaptador import FUENTES_POR_CODIGO
        bloqueantes = [c for c in consulta.manifiesto.get("fuentes") or ()
                       if c in FUENTES_POR_CODIGO and FUENTES_POR_CODIGO[c].ausencia_bloquea]
        caidas = self.codigos_caidos(entorno, bloqueantes)
        return [FUENTES_POR_CODIGO[c].nombre for c in bloqueantes if c in caidas]

    def vigilar_creditos(self, entorno):
        """Publica el saldo de créditos y avisa cuando está bajo; nunca bloquea la consulta."""
        from infrastructure.listas.tusdatos.errores import ErrorTusdatos
        cliente = self._cliente_de(entorno)
        configuracion = cliente.configuracion
        if configuracion.es_sandbox:
            return  # El sandbox informa siempre 0 créditos.
        clave = (entorno, "creditos")
        guardado = self._salud.get(clave)
        if guardado and self._monotonic() - guardado[0] < VIGENCIA_SALUD:
            return
        try:
            restantes = cliente.creditos_restantes()
        except ErrorTusdatos:
            restantes = None
        self._salud[clave] = (self._monotonic(), restantes)
        if restantes is None:
            return
        try:
            cliente.metricas("Sagrilaft/Listas", {"Proveedor": "Tusdatos"}, {"TusdatosCreditosRestantes": restantes})
        except Exception:  # Las métricas nunca interrumpen la consulta.
            registro.debug("No se pudo emitir la métrica de créditos", exc_info=True)
        if restantes <= configuracion.alerta_creditos:
            registro.warning("Tusdatos: quedan %d créditos (umbral de aviso %d)", restantes, configuracion.alerta_creditos)
