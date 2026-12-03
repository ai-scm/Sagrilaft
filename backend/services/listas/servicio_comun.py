"""Consultas del portal con historial durable; no decide riesgo ni estado comercial."""
from sqlalchemy import select, text, or_, and_

from domain.listas.contratos import CrearConsultaV2, ConsultaV2
from domain.listas.contratos_busqueda import ConsultaBusquedaF6
from domain.listas.contratos_tusdatos import VERSION_CONTRATO_TUSDATOS, ConsultaTusdatos
from domain.listas.puertos import ListasNoDisponibles
from infrastructure.persistencia.models import Formulario, ResultadoValidacion
from infrastructure.persistencia.modelos_listas import ConsultaLista, CoincidenciaLista, EvidenciaConsulta, TrabajoConsulta, RevisionCumplimiento
from infrastructure.persistencia.modelos_grupos_listas import GrupoConsultaLista
from infrastructure.persistencia.repositorios.consultas_listas import RepositorioConsultasListas
from services.listas.informes import calcular_huella
from services.listas.modalidad_base import Admision
from services.listas.modalidades import modalidad_disponible, modalidad_vigente, reintento_admitido
from services.listas.politica_v2 import PoliticaListasV2
from services.listas.presentacion_eventos import historial_eventos

# Mensaje para la persona que revisa cuando una consulta termina sin resultado. El código técnico
# se sigue mostrando aparte; los que no están aquí usan el mensaje genérico.
MENSAJES_FALLO = {
    "REPORTE_NO_ENTREGADO": "Tusdatos no entregó el reporte de esta consulta, así que no hay resultados por fuente. "
                            "Puede repetirla con «Forzar actualización»",
    "CONSULTA_FALLIDA_PROVEEDOR": "Tusdatos informó que la consulta falló de su lado. Puede repetirla con «Forzar actualización»",
    "TRABAJO_PROVEEDOR_VENCIDO": "La consulta venció en Tusdatos antes de que el sistema pudiera leer su resultado",
    "SOLICITUD_RECHAZADA": "Tusdatos rechazó la solicitud. Revise el tipo y el número de documento",
    "CREDENCIALES_RECHAZADAS": "Tusdatos rechazó las credenciales del sistema. Avise al equipo técnico",
    "ACCESO_DENEGADO_PROVEEDOR": "Tusdatos negó el acceso: revise el plan, los créditos o los permisos de la cuenta",
    "EFECTO_EXTERNO_DESCONOCIDO": "No se sabe si la consulta llegó a Tusdatos y gastó un crédito. "
                                  "Revísela antes de repetirla",
    "RECARGA_NO_ADMITIDA_PROVEEDOR": "Tusdatos no admitió la recarga de las fuentes pendientes. Puede volver a "
                                     "pedirla con «Reintentar fuentes pendientes» cuando se habilite el botón",
    "AMBIENTE_PROVEEDOR_CAMBIADO": "La consulta se pidió con Tusdatos en otro ambiente (pruebas o servicio real) "
                                   "y el sistema cambió de ambiente antes de terminarla. No se mezclan resultados: "
                                   "repita la consulta",
}


def _ambiente_proveedor(consulta) -> str | None:
    """Ambiente de Tusdatos de una consulta externa, tal como quedó al admitirla; None en las demás."""
    if consulta.implementacion != "externo":
        return None
    from services.listas.admision_externa import ambiente_de
    ambiente = ambiente_de(consulta.manifiesto)
    return ambiente if ambiente in {"sandbox", "produccion", "pruebas"} else None


def _modo_actualizacion(consulta) -> str | None:
    """Cómo completa una consulta externa a la anterior: «relectura» o «recarga» (las previas al 2026-11-30, recarga)."""
    if consulta.implementacion != "externo" or not consulta.consulta_previa_id:
        return None
    recupera = (consulta.manifiesto or {}).get("recupera") or {}
    return "relectura" if recupera.get("modo") == "relectura" else "recarga"


def _recarga_pedida_en_portal(consulta) -> bool:
    """Recarga que pidió una persona con «Reintentar fuentes pendientes» (las demás, el seguimiento)."""
    return (_modo_actualizacion(consulta) == "recarga"
            and ((consulta.manifiesto or {}).get("recupera") or {}).get("origen") == "portal")


def _documento_consultado(consulta) -> str | None:
    """«TIPO número» del primer documento del criterio admitido, para el historial. En Tusdatos, el
    número como se le envió (sin puntos ni dígito de verificación): así se ve igual que se compara."""
    for identificador in (consulta.criterio_original or {}).get("identificadores") or ():
        tipo, valor = identificador.get("tipo"), identificador.get("valor")
        if tipo and valor:
            if consulta.implementacion == "externo":
                from infrastructure.listas.tusdatos.adaptador import TIPOS_DOCUMENTO, numero_para_tusdatos
                tipo_tusdatos = TIPOS_DOCUMENTO.get(str(tipo).upper())
                valor = numero_para_tusdatos(tipo_tusdatos, valor) if tipo_tusdatos else valor
            return f"{tipo} {valor}"[:140]
    return None

class ServicioComunListas:
    def __init__(self, sesiones, politica: PoliticaListasV2, custodia, actor, contrapartes, entorno="development"):
        self.sesiones, self.politica, self.actor = sesiones, politica, actor
        self.contrapartes = frozenset(contrapartes)
        self.custodia = custodia
        self.entorno = entorno
        self.repositorio = self._repositorio(sesiones)

    def _repositorio(self, sesiones):
        return RepositorioConsultasListas(sesiones, self.politica, self.custodia,
            self.puede_acceder_expediente, self.puede_acceder_consulta, self._sin_archivos)

    @staticmethod
    def _sin_archivos(*_):
        raise ListasNoDisponibles("El buscador por archivos no está disponible")

    def puede_acceder_expediente(self, _actor, expediente_id):
        with self.sesiones() as sesion:
            expediente = sesion.get(Formulario, expediente_id)
            return expediente is not None and expediente.tipo_contraparte in self.contrapartes

    def puede_acceder_consulta(self, actor, consulta_id):
        with self.sesiones() as sesion:
            consulta = sesion.get(ConsultaLista, consulta_id)
            return consulta is not None and consulta.expediente_id is not None and self.puede_acceder_expediente(actor, consulta.expediente_id)

    def exigir_expediente(self, expediente_id):
        if not self.puede_acceder_expediente(self.actor, expediente_id):
            raise LookupError("Expediente no disponible")

    def exigir_consulta(self, consulta_id):
        if not self.puede_acceder_consulta(self.actor, consulta_id):
            raise LookupError("Consulta no disponible")

    def crear(self, expediente_id, solicitud: CrearConsultaV2, clave, forzar: bool = False) -> Admision:
        """`forzar`: consulta nueva aunque haya una reciente reutilizable (gasta créditos del proveedor)."""
        self.exigir_expediente(expediente_id)
        self.actor.exigir("listas.consultar")
        if forzar:
            self.actor.exigir("listas.forzar_actualizacion")
        if solicitud.contexto.tipo != "EXPEDIENTE" or solicitud.contexto.expediente_id != expediente_id:
            raise ValueError("El contexto debe corresponder al expediente de la ruta")
        anterior = reintento_admitido(self, solicitud, clave)
        if anterior:
            return Admision(anterior)
        modalidad = modalidad_vigente(self.politica.config)
        if solicitud.version_contrato != modalidad.version_contrato:
            raise ListasNoDisponibles(f"La modalidad vigente admite el contrato {modalidad.version_contrato}")
        if forzar and not modalidad.admite_forzar:
            raise ValueError("Forzar actualización solo aplica a la modalidad externa")
        resultado = modalidad.crear(self, solicitud, clave, **({"forzar": True} if forzar else {}))
        return resultado if isinstance(resultado, Admision) else Admision(resultado)

    def reintentar_fuentes(self, consulta_id, clave) -> Admision:
        """Pide al proveedor que vuelva a consultar, sin costo, las fuentes pendientes de la consulta."""
        self.actor.exigir("listas.reintentar_fuentes")
        self.exigir_consulta(consulta_id)
        modalidad = modalidad_vigente(self.politica.config)
        if not modalidad.admite_reintento_fuentes:
            raise ListasNoDisponibles("Reintentar fuentes pendientes solo aplica a la modalidad externa")
        return modalidad.reintentar_fuentes(self, consulta_id, clave)

    def _estado_reintento_fuentes(self, consulta) -> dict | None:
        modalidad = modalidad_disponible(self.politica.config, self.entorno)
        if consulta.implementacion != "externo" or not getattr(modalidad, "admite_reintento_fuentes", False):
            return None
        return modalidad.estado_reintento_fuentes(self, consulta.id)

    def crear_grupo(self, expediente_id, clave):
        self.exigir_expediente(expediente_id)
        self.actor.exigir("listas.consultar")
        with self.sesiones.begin() as sesion:
            # Serializa solo esta identidad/expediente/clave y se libera con el commit.
            bloqueo = calcular_huella([self.actor.issuer, self.actor.sub, expediente_id, clave])
            sesion.execute(text("SELECT pg_advisory_xact_lock(:clave)"), {"clave": int(bloqueo[:15], 16)})
            anterior = sesion.scalar(select(GrupoConsultaLista).where(GrupoConsultaLista.actor_emisor == self.actor.issuer,
                GrupoConsultaLista.actor_sujeto == self.actor.sub, GrupoConsultaLista.expediente_id == expediente_id,
                GrupoConsultaLista.clave == clave))
            if anterior:
                return anterior.respuesta
            return modalidad_vigente(self.politica.config).crear_grupo(self, expediente_id, clave, sesion)

    def detalle(self, consulta_id):
        self.actor.exigir("listas.ver_evidencias")
        self.exigir_consulta(consulta_id)
        with self.sesiones() as sesion:
            consulta = sesion.get(ConsultaLista, consulta_id)
            trabajo = sesion.scalar(select(TrabajoConsulta).where(TrabajoConsulta.consulta_id == consulta_id))
            evidencias = list(sesion.scalars(select(EvidenciaConsulta).where(EvidenciaConsulta.consulta_id == consulta_id)))
            tusdatos = consulta.version_contrato == VERSION_CONTRATO_TUSDATOS
            resultado = consulta.resultado or {"consulta_id": consulta.id, "implementacion": consulta.implementacion,
                "version_contrato": consulta.version_contrato,
                "proveedor": consulta.proveedor, "estado_ejecucion": consulta.estado, "conclusion_busqueda": consulta.conclusion,
                "fecha_inicio": consulta.creado_en, "fecha_fin": consulta.finalizada_en,
                **({"fuentes": []} if tusdatos else {"cobertura": [], "advertencias": [
                    {"codigo": "SIMULADO", "descripcion": "Datos ficticios"}] if consulta.implementacion == "simulado" else []})}
            if not consulta.resultado and trabajo.error:
                resultado["error"] = {"codigo": trabajo.error,
                                      "mensaje": MENSAJES_FALLO.get(trabajo.error, "La consulta no pudo completarse"),
                                      "correlacion_id": consulta.id, "reintentable": False}
            modelo = {"2.1": ConsultaBusquedaF6, VERSION_CONTRATO_TUSDATOS: ConsultaTusdatos}.get(
                consulta.version_contrato, ConsultaV2)
            datos = modelo(**resultado, contexto={"tipo": "EXPEDIENTE", "expediente_id": consulta.expediente_id,
                "sujeto_rol": consulta.sujeto_rol, "motivo": consulta.motivo}, criterio=consulta.criterio_original,
                grupo_id=consulta.grupo_id, fase=trabajo.fase,
                **({"trazabilidad": consulta.manifiesto.get("busqueda")} if consulta.version_contrato == "2.1" else {}),
                **({"ambiente_proveedor": _ambiente_proveedor(consulta)} if tusdatos else {}),
                evidencias=[{"id": e.id, "tipo": e.tipo, "estado": "DISPONIBLE", "sha256": e.huella,
                    "creada_en": e.creado_en, "generador_version": e.version_generador,
                    "fuente_codigo": e.fuente_codigo} for e in evidencias])
            revisiones = list(sesion.scalars(select(RevisionCumplimiento).where(RevisionCumplimiento.consulta_id == consulta_id)
                                            .order_by(RevisionCumplimiento.creado_en, RevisionCumplimiento.id)))
            reintento = self._estado_reintento_fuentes(consulta) if tusdatos else None
            # Una consulta indeterminada no tiene resultado ni constancia: su historial de eventos es lo que
            # cuenta qué pasó (por ejemplo, si alcanzó a enviarse al proveedor y gastó un crédito).
            eventos = historial_eventos(sesion, consulta_id) if consulta.estado == "INDETERMINADA" else None
            return {"consulta": datos.model_dump(mode="json"), "reintento_fuentes": reintento, "eventos": eventos,
                    "revisiones": [{"id": str(r.id), "resultado": r.resultado,
                "justificacion": r.justificacion, "coincidencia_id": str(r.coincidencia_id) if r.coincidencia_id else None,
                "revision_previa_id": str(r.revision_previa_id) if r.revision_previa_id else None,
                "creado_en": r.creado_en.isoformat(), "actor_sujeto": r.actor_sujeto, "actor_emisor": r.actor_emisor} for r in revisiones]}

    def historial(self, expediente_id, antes=None, limite=20):
        self.actor.exigir("listas.ver_evidencias")
        self.exigir_expediente(expediente_id)
        with self.sesiones() as sesion:
            sentencia = select(ConsultaLista).where(ConsultaLista.expediente_id == expediente_id)
            if antes:
                ultima = sesion.get(ConsultaLista, antes)
                if not ultima or ultima.expediente_id != expediente_id:
                    raise ValueError("Cursor no válido para el expediente")
                sentencia = sentencia.where(or_(ConsultaLista.creado_en < ultima.creado_en,
                    and_(ConsultaLista.creado_en == ultima.creado_en, ConsultaLista.id < ultima.id)))
            filas = list(sesion.scalars(sentencia.order_by(ConsultaLista.creado_en.desc(), ConsultaLista.id.desc()).limit(limite + 1)))
            expediente = sesion.get(Formulario, expediente_id)
            return {"consultas": [{"consulta_id": str(c.id), "estado": c.estado, "conclusion": c.conclusion,
                    "sujeto_rol": c.sujeto_rol, "creado_en": c.creado_en.isoformat(),
                    # Recarga automática: la consulta anterior que completa.
                    "recupera": str(c.consulta_previa_id) if c.consulta_previa_id else None,
                    # «relectura»: Tusdatos completó fuentes pendientes en su reporte; «recarga»: se le pidió /api/retry.
                    "actualizacion": _modo_actualizacion(c),
                    "recarga_pedida_en_portal": _recarga_pedida_en_portal(c),
                    # Una fuente que estaba pendiente llegó con registros: hay que revisarla aunque la anterior ya se revisó.
                    "hallazgo_nuevo": any(a.get("codigo") == "HALLAZGO_NUEVO_POR_RECARGA"
                                          for a in (c.resultado or {}).get("avisos") or () if isinstance(a, dict)),
                    "documento": _documento_consultado(c),
                    "ambiente_proveedor": _ambiente_proveedor(c)} for c in filas[:limite]],
                "siguiente": str(filas[limite-1].id) if len(filas) > limite else None,
                "legado": {"validaciones": [{"campo": r.campo, "resultado_original": r.resultado, "detalle": r.detalle}
                    for r in sesion.scalars(select(ResultadoValidacion).where(ResultadoValidacion.formulario_id == expediente_id,
                        ResultadoValidacion.tipo == "lista_cautela").order_by(ResultadoValidacion.id))],
                           "reporte_id": expediente.sagrilaft_reporte_id, "evidencia_disponible": False,
                           "descripcion": "Referencia heredada sin custodia v2; no se consulta al proveedor"}}

    def evidencia(self, consulta_id, evidencia_id) -> tuple[bytes, str, str]:
        """(contenido, nombre de archivo, tipo MIME). Lo que entrega el proveedor (PDF y capturas)
        exige un permiso propio: trae datos sensibles."""
        self.actor.exigir("listas.ver_evidencias")
        self.exigir_consulta(consulta_id)
        with self.sesiones() as sesion:
            evidencia = sesion.get(EvidenciaConsulta, evidencia_id)
            if not evidencia or evidencia.consulta_id != consulta_id or evidencia.tipo not in {
                    "INFORME_INTERNO", "PDF_PROVEEDOR", "CAPTURA_PROVEEDOR"}:
                raise LookupError("Evidencia no disponible")
            tipo, fuente = evidencia.tipo, evidencia.fuente_codigo
        if tipo == "CAPTURA_PROVEEDOR":
            self.actor.exigir("listas.ver_pdf_proveedor")
            return (self.repositorio.leer_evidencia_proveedor(self.actor, consulta_id, evidencia_id),
                    f"captura_{fuente}_{consulta_id}.jpg", "image/jpeg")
        if tipo == "PDF_PROVEEDOR":
            self.actor.exigir("listas.ver_pdf_proveedor")
            return (self.repositorio.leer_evidencia_proveedor(self.actor, consulta_id, evidencia_id),
                    f"proveedor_{consulta_id}.pdf", "application/pdf")
        return self.repositorio.leer_informe(self.actor, consulta_id), f"listas_{consulta_id}.pdf", "application/pdf"

    def revisar(self, consulta_id, resultado, justificacion, coincidencia_id=None, revision_previa_id=None):
        self.actor.exigir("listas.revisar")
        self.exigir_consulta(consulta_id)
        with self.sesiones() as sesion:
            for modelo, identificador in ((CoincidenciaLista, coincidencia_id), (RevisionCumplimiento, revision_previa_id)):
                if identificador:
                    objeto = sesion.get(modelo, identificador)
                    if objeto is None or objeto.consulta_id != consulta_id:
                        raise LookupError("Referencia de revisión no disponible")
        return self.repositorio.revisar(self.actor, consulta_id, resultado, justificacion, coincidencia_id, revision_previa_id)
