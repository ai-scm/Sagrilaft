"""Cierre de una consulta externa (Tusdatos) con su evidencia.

- Etapa DESCARGANDO_PDF: pide el PDF oficial dentro del plazo y lo custodia; guarda las
  capturas de pantalla por fuente; prepara la constancia técnica y cierra.
- Cierres sin reporte o por fallo, y el cierre de una consulta admitida en otro ambiente.
- `capturas_disponibles`: pedir las capturas por fuente, compartido con la recuperación
  posterior al cierre (que suma las que no alcanzaron a pedirse).

Una captura o un PDF que falte nunca impide cerrar: el JSON del reporte ya es la evidencia
principal.
"""
ESPERA_RED = 15.0  # Segundos antes de reintentar una llamada que no llegó al proveedor (también la usa la ejecución).


def capturas_disponibles(cliente, dest, codigos):
    """(código, captura) de cada fuente de `codigos` que publica captura y la tiene para este reporte.

    Es un generador: cada captura se pide cuando se necesita, así quien la custodia lo hace antes
    de pedir la siguiente. Una que falte o falle se omite sin detener las demás."""
    from infrastructure.listas.tusdatos.adaptador import FUENTES_POR_CODIGO
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos
    for codigo in codigos:
        fuente = FUENTES_POR_CODIGO.get(codigo)
        if fuente is None or not fuente.captura:
            continue
        try:
            captura = cliente.captura(dest, fuente.captura)
        except (ErrorTusdatos, ValueError):
            captura = None
        if captura is not None:
            yield codigo, captura


def cerrar(cliente, trabajador, concesion, consulta, solicitud):
    """Última etapa: PDF oficial y capturas (si toca), constancia técnica y cierre."""
    from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION
    from infrastructure.listas.tusdatos.cliente import PdfPendiente
    from infrastructure.listas.tusdatos.errores import ErrorTusdatos, ProveedorNoDisponible
    repositorio = trabajador.repositorio
    progreso = repositorio.progreso_externo(consulta.id)
    if progreso is not None and progreso.etapa == "DESCARGANDO_PDF":
        documento = None
        if repositorio.reloj() < progreso.vence_en:
            try:
                documento = cliente.pdf(progreso.reporte_id, es_nit=solicitud.es_nit)
            except ProveedorNoDisponible:
                return repositorio.posponer(concesion, ESPERA_RED)
            except ErrorTusdatos:
                documento = None
            if isinstance(documento, PdfPendiente):
                return repositorio.posponer(concesion, documento.reintentar_en)
        custodiado = False
        if documento is not None:
            try:
                objeto = trabajador.custodia.guardar(documento.contenido)
                repositorio.agregar_evidencia_proveedor(concesion, "PDF_PROVEEDOR", objeto, "application/pdf", ADAPTADOR_VERSION)
                custodiado = True
            except OSError:
                custodiado = False
        repositorio.guardar_progreso(concesion, evento="PDF_PROVEEDOR_CUSTODIADO" if custodiado else "PDF_PROVEEDOR_NO_DISPONIBLE")
        repositorio.guardar_progreso(concesion, etapa="TERMINADA", evento=custodiar_capturas(cliente, trabajador, concesion, consulta, progreso))
    return informe_y_cierre(repositorio, concesion)


def custodiar_capturas(cliente, trabajador, concesion, consulta, progreso) -> str:
    """Guarda las capturas por fuente del reporte; devuelve el evento con que se deja constancia.

    Una captura que falle o no exista no detiene nada: el PDF y el JSON ya son la evidencia
    principal. No se repite en otra pasada, para no alargar el cierre.
    """
    from infrastructure.listas.tusdatos.adaptador import ADAPTADOR_VERSION
    repositorio = trabajador.repositorio
    dest = (progreso.respuesta_filtrada or {}).get("dest")
    if not getattr(cliente.configuracion, "capturas", False) or not dest or repositorio.reloj() >= progreso.vence_en:
        return "CAPTURAS_PROVEEDOR_OMITIDAS"
    custodiadas = 0
    for codigo, captura in capturas_disponibles(cliente, dest, consulta.manifiesto.get("fuentes") or ()):
        try:
            objeto = trabajador.custodia.guardar(captura.contenido)
            if repositorio.agregar_evidencia_proveedor(concesion, "CAPTURA_PROVEEDOR", objeto, "image/jpeg",
                                                       ADAPTADOR_VERSION, fuente_codigo=codigo):
                custodiadas += 1
        except OSError:
            continue
    return "CAPTURAS_PROVEEDOR_CUSTODIADAS" if custodiadas else "CAPTURAS_PROVEEDOR_NO_DISPONIBLES"


def cerrar_con_resultado(trabajador, concesion, resultado):
    """Cierre con un resultado armado sin reporte (titular que no autoriza, documento no encontrado…)."""
    trabajador.repositorio.guardar_borrador(concesion, resultado)
    return informe_y_cierre(trabajador.repositorio, concesion)


def informe_y_cierre(repositorio, concesion):
    from domain.listas.errores import ErrorIntegridadEvidencia
    try:
        repositorio.preparar_informe(concesion)
        repositorio.cerrar(concesion)
    except (ErrorIntegridadEvidencia, OSError):
        repositorio.fallar(concesion, "CUSTODIA_NO_DISPONIBLE")


def cerrar_por_cambio_de_ambiente(repositorio, concesion, consulta):
    """Cierra, sin llamar a Tusdatos, una consulta admitida en otro ambiente que el actual.

    - Con el resultado ya interpretado (borrador): se cierra con él, sin PDF ni capturas, que
      habría que pedir al ambiente original.
    - Sin lanzar todavía: falla sin gasto; quien consulta la repite en el ambiente actual.
    - Lanzada sin resultado: queda indeterminada, porque pudo gastar un crédito en el otro ambiente.
    """
    progreso = repositorio.progreso_externo(consulta.id)
    if consulta.tiene_borrador:
        if progreso is not None and progreso.etapa != "TERMINADA":
            repositorio.guardar_progreso(concesion, etapa="TERMINADA", evento="PDF_PROVEEDOR_NO_DISPONIBLE")
        return informe_y_cierre(repositorio, concesion)
    lanzada = progreso is not None and progreso.etapa not in {"POR_LANZAR", "TERMINADA"}
    return terminar_con_fallo(repositorio, concesion, "AMBIENTE_PROVEEDOR_CAMBIADO", indeterminada=lanzada)


def terminar_con_fallo(repositorio, concesion, codigo, indeterminada=False):
    # El progreso se cierra antes que la consulta: después de cerrarla ya no cambia.
    if repositorio.progreso_externo(concesion.consulta_id) is not None:
        repositorio.guardar_progreso(concesion, etapa="TERMINADA")
    repositorio.fallar(concesion, codigo, indeterminada=indeterminada)
