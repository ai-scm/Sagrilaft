"""Admisión de consultas externas (Tusdatos): por documento y sin gastar créditos de más.

«Bloquear y reutilizar»: dentro del mismo expediente, una consulta del mismo documento de las
últimas 6 horas se reutiliza en vez de gastar otro crédito. Solo dentro del expediente:
reutilizar la de otro expediente expondría su resultado a quien no tiene acceso a él. Solo del
mismo ambiente de Tusdatos (sandbox o servicio real), que queda fijo en el manifiesto al admitir.
"""
from datetime import timedelta

from domain.listas.contratos_tusdatos import VERSION_CONTRATO_TUSDATOS
from services.listas.modalidad_base import Admision, crear_grupo_por_documento, datos_sujeto

VENTANA_REUTILIZACION = timedelta(hours=6)
ESTADOS_REUTILIZABLES = ("PENDIENTE", "EN_CURSO", "COMPLETADA", "PARCIAL")


def documento_de(criterio) -> tuple[str, str] | None:
    """(tipo Tusdatos, número tal como lo recibe Tusdatos) del primer documento consultable del criterio.

    Es la clave con que se reconoce el mismo documento al reutilizar, seguir o reintentar: el NIT
    escrito con o sin dígito de verificación, o con o sin puntos, es el mismo."""
    from infrastructure.listas.tusdatos.adaptador import TIPOS_DOCUMENTO, numero_para_tusdatos
    for identificador in (criterio or {}).get("identificadores") or ():
        tipo = TIPOS_DOCUMENTO.get(str(identificador.get("tipo", "")).upper())
        if tipo:
            return tipo, numero_para_tusdatos(tipo, identificador.get("valor", "")).upper()
    return None


def bloquear_documento(sesion, expediente_id, documento) -> None:
    """Serializa admisiones del mismo documento en el expediente hasta el fin de la transacción."""
    from sqlalchemy import text
    from services.listas.informes import calcular_huella
    clave = calcular_huella(["tusdatos-reutilizacion", expediente_id, *documento])
    sesion.execute(text("SELECT pg_advisory_xact_lock(:clave)"), {"clave": int(clave[:15], 16)})


def ambiente_de(manifiesto) -> str | None:
    """Ambiente de Tusdatos en que se admitió la consulta («sandbox», «produccion» o «pruebas»).

    Se fija en el manifiesto al admitir y no cambia después. Todas las consultas externas lo
    tienen desde la primera versión de la modalidad (2026-11-12)."""
    return (manifiesto or {}).get("ambiente")


def consulta_reutilizable(sesion, expediente_id, documento, ahora, ambiente):
    """Consulta externa reciente del mismo documento en el expediente, en curso o con resultado usable.

    Solo del mismo ambiente de Tusdatos: un resultado de ejemplo del sandbox nunca se entrega como
    respuesta del servicio real, ni al revés. Una consulta sin ambiente no se reutiliza. De las
    fallidas, solo la que quedó con todas las fuentes pendientes (en seguimiento)."""
    from sqlalchemy import select
    from infrastructure.listas.tusdatos.adaptador import PROVEEDOR
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    filas = sesion.execute(select(ConsultaLista.id, ConsultaLista.criterio_original, ConsultaLista.manifiesto,
                                  ConsultaLista.estado, ConsultaLista.resultado).where(
        ConsultaLista.expediente_id == expediente_id, ConsultaLista.implementacion == "externo",
        ConsultaLista.proveedor == PROVEEDOR, ConsultaLista.estado.in_((*ESTADOS_REUTILIZABLES, "FALLIDA")),
        ConsultaLista.creado_en >= ahora - VENTANA_REUTILIZACION,
    ).order_by(ConsultaLista.creado_en.desc(), ConsultaLista.id.desc()))
    return next((fila.id for fila in filas if documento_de(fila.criterio_original) == documento
                 and ambiente_de(fila.manifiesto) == ambiente
                 and (fila.estado != "FALLIDA" or en_seguimiento(fila.resultado))), None)


def en_seguimiento(resultado) -> bool:
    """Fallida solo porque Tusdatos no pudo consultar las fuentes: tiene reporte y lo pendiente se
    recupera sin costo, así que repetirla gastaría otro crédito por lo mismo."""
    return ((resultado or {}).get("error") or {}).get("codigo") == "FUENTES_NO_CONSULTADAS"


def crear(modalidad, servicio, solicitud, clave, forzar: bool = False):
    """Admite una consulta individual, o devuelve la reutilizable si no se pidió forzar."""
    from sqlalchemy import select
    from domain.listas.contratos import SolicitudIdempotente
    from infrastructure.listas.tusdatos.adaptador import PROVEEDOR, traducir_criterio
    from infrastructure.persistencia.modelos_listas import ConsultaLista
    traducida = traducir_criterio(solicitud.criterio)  # ValueError → 422, sin gastar créditos
    contexto = solicitud.contexto
    documento = documento_de(solicitud.criterio.model_dump(mode="json"))
    peticion = SolicitudIdempotente(clave=clave, solicitud=solicitud)
    with servicio.sesiones.begin() as sesion:
        bloquear_documento(sesion, contexto.expediente_id, documento)
        # Un reintento con la misma clave lo resuelve la admisión (misma consulta o conflicto),
        # no la reutilización: así no se informa como reutilizada la propia consulta.
        propia = sesion.scalar(select(ConsultaLista.id).where(ConsultaLista.actor_emisor == servicio.actor.issuer,
            ConsultaLista.actor_sujeto == servicio.actor.sub, ConsultaLista.clave_idempotencia == clave,
            ConsultaLista.ambito_idempotencia == f"expediente:{contexto.expediente_id}:{contexto.sujeto_rol}"))
        if not forzar and propia is None:
            anterior = consulta_reutilizable(sesion, contexto.expediente_id, documento, servicio.repositorio.reloj(),
                                             modalidad.ambiente_actual(servicio.entorno))
            if anterior:
                return Admision(anterior, reutilizada=True)
        identificador = servicio.repositorio.admitir(servicio.actor, peticion, PROVEEDOR,
            modalidad.manifiesto(servicio.entorno, traducida.sujeto, forzar=forzar), sesion_actual=sesion,
            version_resultado=VERSION_CONTRATO_TUSDATOS)
    return Admision(identificador)


def crear_grupo(modalidad, servicio, expediente_id, clave, sesion):
    """Consultas de contraparte y representante del expediente, reutilizando las recientes."""
    from domain.listas.contratos import Criterio
    from infrastructure.listas.tusdatos.adaptador import PROVEEDOR, TIPOS_DOCUMENTO, traducir_criterio

    def criterio_para(rol, expediente):
        nombre, tipo, documento = datos_sujeto(rol, expediente)
        tipo = (tipo or "").strip().upper()
        if not (documento and str(documento).strip()) or tipo not in TIPOS_DOCUMENTO:
            return None, "Tusdatos requiere un documento CC, CE, pasaporte o NIT"
        criterio = {"tipo_sujeto": "NO_DETERMINADO" if rol == "CONTRAPARTE" else "PERSONA",
                    "identificadores": [{"tipo": tipo, "valor": str(documento).strip()}]}
        if nombre and nombre.strip():
            criterio["nombre"] = nombre.strip()
        # La fecha de expedición del expediente se pide en el paso 3 del formulario público:
        # es la del documento del representante legal o, en persona natural, de la propia
        # persona (allí contraparte y representante son la misma). Solo CC y CE la usan.
        fecha = getattr(expediente, "fecha_expedicion", None)
        del_mismo = rol == "REPRESENTANTE" or getattr(expediente, "tipo_persona", None) == "natural"
        if fecha and del_mismo and TIPOS_DOCUMENTO[tipo] in ("CC", "CE"):
            criterio["fecha_expedicion"] = fecha.isoformat()
        try:
            traducir_criterio(Criterio.model_validate(criterio))
        except ValueError as error:
            return None, str(error).split("\n")[0]
        return criterio, ""

    def manifiesto_para(criterio):
        return modalidad.manifiesto(servicio.entorno, traducir_criterio(Criterio.model_validate(criterio)).sujeto)

    def reutilizable(criterio, sesion_grupo):
        documento = documento_de(criterio)
        bloquear_documento(sesion_grupo, expediente_id, documento)
        return consulta_reutilizable(sesion_grupo, expediente_id, documento, servicio.repositorio.reloj(),
                                     modalidad.ambiente_actual(servicio.entorno))

    return crear_grupo_por_documento(servicio, expediente_id, clave, sesion, proveedor=PROVEEDOR,
                                     criterio_para=criterio_para, manifiesto_para=manifiesto_para,
                                     reutilizable=reutilizable, version_resultado=VERSION_CONTRATO_TUSDATOS)
