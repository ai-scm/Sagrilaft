"""Contratos HTTP de listas; los permisos y la identidad nunca llegan en el cuerpo."""
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field
from domain.listas.contratos import Criterio, ConsultaV2
from domain.listas.contratos_busqueda import CriterioBusqueda, ConsultaBusquedaF6
from domain.listas.contratos_tusdatos import ConsultaTusdatos


class SolicitudConsultaLista(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sujeto_rol: Literal["CONTRAPARTE", "REPRESENTANTE"] = "CONTRAPARTE"
    criterio: Criterio
    motivo: str | None = Field(default=None, min_length=10, max_length=500)
    # Consulta nueva aunque exista una reciente reutilizable; exige permiso y gasta créditos.
    forzar_actualizacion: bool = False


class RevisionLista(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resultado: Literal["DESCARTADA", "IDENTIDAD_CORROBORADA", "REQUIERE_INFORMACION"]
    justificacion: str = Field(min_length=1, max_length=2000)
    coincidencia_id: UUID | None = None
    revision_previa_id: UUID | None = None


class SolicitudConsultaArchivos(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version_contrato: Literal["2.1"]
    sujeto_rol: Literal["CONTRAPARTE", "REPRESENTANTE"] = "CONTRAPARTE"
    criterio: CriterioBusqueda
    motivo: str | None = Field(default=None, min_length=10, max_length=500)


class AdmisionLista(BaseModel):
    consulta_id: UUID
    ubicacion: str
    # Verdadero si se devolvió una consulta reciente del mismo documento en el expediente.
    reutilizada: bool = False


class ReintentoFuentes(BaseModel):
    """Solo Tusdatos, si la consulta tiene fuentes pendientes: si se puede pedir ahora su recarga gratuita."""
    disponible: bool
    motivo: str | None = None  # Por qué no, si no se puede.
    fuentes_pendientes: list[str]
    recargas_pedidas: int  # Para esta persona consultada; no hay máximo.
    recarga_proveedor_hasta: str | None = None  # Hasta cuándo Tusdatos reintenta sola, sin costo.
    recarga_disponible_desde: str | None = None  # Desde cuándo se puede pedir la siguiente (plazo de Tusdatos o espera).


class EventoConsultaVisible(BaseModel):
    """Un evento del historial de la consulta, en palabras de quien revisa."""
    tipo: str
    descripcion: str
    datos: list[str]  # p. ej. «Código: REPORTE_NO_ENTREGADO»
    creado_en: str


class DetalleConsultaLista(BaseModel):
    consulta: ConsultaV2 | ConsultaBusquedaF6 | ConsultaTusdatos = Field(discriminator="version_contrato")
    revisiones: list[dict]
    reintento_fuentes: ReintentoFuentes | None = None
    # Solo en consultas indeterminadas: no tienen resultado ni constancia, y el historial cuenta qué pasó.
    eventos: list[EventoConsultaVisible] | None = None


class ConsultaDelGrupo(BaseModel):
    consulta_id: UUID
    sujeto_rol: Literal["CONTRAPARTE", "REPRESENTANTE"]
    reutilizada: bool = False


class SujetoNoConsultado(BaseModel):
    sujeto_rol: Literal["CONTRAPARTE", "REPRESENTANTE"]
    motivo: str


class AdmisionGrupo(BaseModel):
    grupo_id: UUID
    consultas: list[ConsultaDelGrupo]
    no_consultados: list[SujetoNoConsultado]


class DisponibilidadListas(BaseModel):
    consultar: bool
    historial: bool
    revisar: bool
    implementacion: Literal["deshabilitado", "simulado", "archivos", "externo"]
    # Contrato que el portal debe usar al crear consultas; nulo si no se puede consultar.
    version_contrato: Literal["2.0", "2.1"] | None = None
    forzar: bool = False
    reintentar_fuentes: bool = False  # «Reintentar fuentes pendientes»: recarga gratuita, sin consulta nueva.
    ver_pdf_proveedor: bool = False
    sandbox: bool = False  # Tusdatos en su ambiente de pruebas: resultados de ejemplo, sin créditos


class RevisionRegistrada(BaseModel):
    revision_id: UUID


class ResumenConsultaLista(BaseModel):
    consulta_id: UUID
    estado: Literal["PENDIENTE", "EN_CURSO", "COMPLETADA", "PARCIAL", "FALLIDA", "INDETERMINADA"]
    conclusion: Literal["SIN_CANDIDATOS", "CON_CANDIDATOS", "NO_CONCLUYENTE"] | None
    sujeto_rol: Literal["CONTRAPARTE", "REPRESENTANTE"]
    creado_en: str
    recupera: UUID | None = None  # recarga automática de esa consulta anterior
    documento: str | None = None  # tipo y número consultados (p. ej. «CC 111»), para distinguir las consultas
    # Solo Tusdatos: ambiente en que se hizo. «sandbox» = resultado de ejemplo, no corresponde a nadie real.
    ambiente_proveedor: Literal["sandbox", "produccion", "pruebas"] | None = None
    # Solo Tusdatos, si completa a otra consulta: «relectura» (Tusdatos completó su reporte) o «recarga» (/api/retry).
    actualizacion: Literal["relectura", "recarga"] | None = None
    # Recarga pedida por una persona con «Reintentar fuentes pendientes» (si no, la pidió el seguimiento).
    recarga_pedida_en_portal: bool = False
    # Una fuente que estaba pendiente llegó con registros: requiere revisión aunque la anterior ya se revisó.
    hallazgo_nuevo: bool = False


class AntecedenteLista(BaseModel):
    campo: str | None
    resultado_original: str | None
    detalle: str | None


class LegadoListas(BaseModel):
    validaciones: list[AntecedenteLista]
    reporte_id: str | None
    evidencia_disponible: Literal[False]
    descripcion: str


class HistorialListas(BaseModel):
    consultas: list[ResumenConsultaLista]
    siguiente: UUID | None
    legado: LegadoListas
