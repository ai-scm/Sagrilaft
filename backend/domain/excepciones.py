"""
Excepciones de dominio compartidas.

Objetivo: mantener la capa de negocio libre de HTTP y evitar duplicados
de excepciones con el mismo significado en distintos servicios.
"""


class FormularioNoEncontradoError(Exception):
    """Excepcion de dominio: el formulario solicitado no existe."""

    def __init__(self, formulario_id: str) -> None:
        self.formulario_id = formulario_id
        super().__init__(f"Formulario '{formulario_id}' no encontrado")


class FormularioNoEditableError(Exception):
    """Excepcion de dominio: la operacion no es valida para el estado actual del formulario."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class FormularioYaEnviadoError(Exception):
    """
    Excepcion de dominio: el formulario existe pero ya fue enviado y no es editable/recuperable como borrador.
    """


class DocumentoNoEncontradoError(Exception):
    """Excepcion de dominio: el documento solicitado no existe o fue eliminado."""

    def __init__(self, formulario_id: str, doc_id: str) -> None:
        self.formulario_id = formulario_id
        self.doc_id = doc_id
        super().__init__(f"Documento '{doc_id}' no encontrado para formulario '{formulario_id}'")


class ContraparteInvalidaError(Exception):
    """Excepcion de dominio: el tipo de contraparte no corresponde a un valor reconocido."""

    def __init__(self, tipo_contraparte: str) -> None:
        self.tipo_contraparte = tipo_contraparte
        super().__init__(
            f"Tipo de contraparte no reconocido: '{tipo_contraparte}'. "
            "Valores válidos: 'cliente', 'proveedor'."
        )


class CredencialesAccesoInvalidasError(Exception):
    """
    Excepcion de dominio: el código de petición no existe o el PIN no coincide.

    Se usa un único tipo de excepción para ambos casos (código no encontrado y PIN
    incorrecto) con el fin de no revelar cuál de las dos condiciones falló y así
    prevenir ataques de enumeración de códigos de petición válidos.
    """

    def __init__(self) -> None:
        super().__init__("Código de petición o PIN incorrecto.")


class TokenDiligenciamientoInvalidoError(Exception):
    """El enlace no existe o ya se usó. No guarda el token, para que no termine en registros."""

    def __init__(self) -> None:
        super().__init__("El enlace de diligenciamiento no es válido.")


class TokenConsumidoError(Exception):
    """
    El token existió y fue consumido: el formulario asociado ya fue enviado.

    Semánticamente distinto de TokenDiligenciamientoInvalidoError (token nunca existió).
    Aquí el token fue válido y usado — el recurso está 'gone' (HTTP 410), no 'not found' (HTTP 404).
    Esto permite al frontend diferenciar "link inválido" de "formulario ya completado"
    y mostrar el mensaje apropiado en cada caso.
    """

    def __init__(self) -> None:
        super().__init__("Este formulario ya fue completado y no puede ser modificado.")


class FirmaNoDisponibleError(Exception):
    """
    El documento firmado no está disponible: el formulario no ha sido firmado
    o el archivo no existe en disco.
    """

    def __init__(self, formulario_id: str) -> None:
        self.formulario_id = formulario_id
        super().__init__(
            f"El documento firmado del formulario '{formulario_id}' no está disponible."
        )


class AccesoExpiradoError(Exception):
    """
    Excepcion de dominio: el AccesoManual superó su fecha de vigencia.

    Se distingue de TokenDiligenciamientoInvalidoError (token nunca existió)
    y de CredencialesAccesoInvalidasError (PIN incorrecto): aquí las credenciales
    existieron y eran correctas, pero el plazo de 15 días hábiles ya venció.
    """

    def __init__(self) -> None:
        super().__init__("El acceso ha expirado. Solicite un nuevo enlace al área responsable.")


class SesionFormularioInvalidaError(Exception):
    """
    Excepcion de dominio: la llave de sesión de la contraparte falta, no es válida,
    venció o no corresponde al formulario.

    Un solo tipo y un solo mensaje para todos los casos: la respuesta no dice cuál
    falló. El motivo concreto queda solo en los registros de seguridad.
    """

    def __init__(self, motivo: str = "") -> None:
        super().__init__("La sesión no es válida o venció. Vuelva a ingresar con su código y PIN.")
        self.motivo = motivo


class OrigenNoPermitidoError(Exception):
    """
    Excepcion de dominio: una acción que modifica el formulario no viene de la página del
    formulario (encabezado Origin ausente o de otro sitio). Protege contra peticiones
    falsas armadas desde otro sitio (CSRF), además de SameSite=Strict en la cookie.
    """

    def __init__(self) -> None:
        super().__init__("La solicitud no viene del formulario.")


class SinPermisoError(Exception):
    """El usuario autenticado no tiene rol para acceder a este recurso."""

    def __init__(self, tipo_contraparte: str) -> None:
        super().__init__(f"Sin acceso a la carpeta '{tipo_contraparte.upper()}'.")


class WebhookTokenInvalidoError(Exception):
    """
    El secret_token recibido en el webhook de ZohoSign no coincide con el configurado.

    Usar esta excepción en lugar de PermissionError (built-in de Python para errores
    de sistema de archivos) evita que errores reales de permisos en disco sean
    silenciosamente capturados como HTTP 403.
    """

    def __init__(self) -> None:
        super().__init__("Token de webhook inválido.")


class CorreoDestinatarioNoRegistradoError(Exception):
    """
    Excepcion de dominio: el destinatario no ha registrado su correo electrónico.

    Ocurre cuando se intenta realizar operaciones que REQUIEREN un correo válido
    (envío del formulario, firma electrónica, notificaciones) pero el acceso
    manual no tiene correo asociado. En el flujo principal actual esto solo
    deberia ocurrir con datos historicos o inconsistentes, porque el correo es
    obligatorio al crear el acceso.

    Es diferente de FormularioNoEditableError: aquí el problema es específicamente
    la falta de correo, no el estado general del formulario.
    """

    def __init__(self, formulario_id: str) -> None:
        self.formulario_id = formulario_id
        super().__init__(
            f"Destinatario sin correo registrado para formulario '{formulario_id}'. "
            "El acceso manual debe tener un correo destinatario antes de enviar."
        )

class AccesoActivoExistenteError(Exception):
    def __init__(self, acceso_id: str) -> None:
        self.acceso_id = acceso_id
        super().__init__("Ya existe un acceso activo para este correo electrónico.")

class FrecuenciaEnvioExcedidaError(Exception):
    def __init__(self, segundos_restantes: int) -> None:
        self.segundos_restantes = segundos_restantes
        super().__init__(f"Debe esperar {segundos_restantes} segundos antes de solicitar otro correo.")


class ZohoSignIndisponibleError(Exception):
    """
    Excepcion de dominio: ZohoSign no respondió con éxito tras agotar los
    reintentos configurados (error transitorio: 429/502/503/504 o falla de red).

    Distinta de ZohoSignAutenticacionError: aquí el problema es temporal, del
    lado de Zoho o de la red — la acción correcta es reintentar la operación
    más adelante, no revisar credenciales.
    """

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ZohoSignAutenticacionError(Exception):
    """
    Excepcion de dominio: ZohoSign rechazó la solicitud por un problema de
    autenticación (401/403) — credenciales inválidas, revocadas o expiradas.

    Distinta de ZohoSignIndisponibleError: aquí reintentar no soluciona nada;
    se requiere que alguien revise/renueve las credenciales de ZohoSign
    (client_id, client_secret o refresh_token) configuradas en el servidor.
    """

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ZohoSignSinCreditosError(Exception):
    """
    Excepcion de dominio: ZohoSign rechazó el envío porque la cuenta no tiene
    créditos o plan activo para enviar documentos vía API (HTTP 400, code 12000).

    Distinta de ZohoSignAutenticacionError: las credenciales son correctas, el
    problema es comercial, no técnico. La acción correcta es que el
    responsable de la cuenta de ZohoSign compre créditos o active un plan con
    soporte de API — reintentar o revisar credenciales no soluciona nada.
    """

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ZohoSignSolicitudNoCancelableError(Exception):
    """
    Excepcion de dominio: ZohoSign rechazó el recall (cancelación) de una
    solicitud con HTTP 400 — la solicitud ya no está en un estado que admita
    cancelación (ya fue firmada, expiró o ya se canceló antes).

    Distinta de ZohoSignIndisponibleError y ZohoSignAutenticacionError: aquí
    no hay nada que reintentar ni credenciales que revisar — es un conflicto
    de estado real. La accion correcta es que el operador verifique el
    estado actual del expediente antes de intentar cancelarlo de nuevo.
    """

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
