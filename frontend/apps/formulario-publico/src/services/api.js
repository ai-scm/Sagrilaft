import {
  API_BASE,
  leerDetalleError,
  requestJson,
  requestJsonConFecha,
  configurarTokenPortal,
  configurarManejadorAuthError,
} from '@shared/services/apiClient';
import { venceEnRelojLocal } from '../utils/vencimientoSesion';

export { configurarTokenPortal, configurarManejadorAuthError };

/*
 * La llave de sesión de la contraparte viaja en una cookie HttpOnly, una por formulario:
 * la pone el backend al ingresar y el navegador la manda sola en cada petición. Esta
 * página nunca la lee ni la escribe; solo recibe la hora de vencimiento (`vence`).
 */

const JSON_HEADERS = { 'Content-Type': 'application/json' };

/** Separa el formulario de los datos de la sesión y calcula el vencimiento local. */
function _formularioYVencimiento({ datos, fechaServidor }) {
  const { sesion, ...formulario } = datos ?? {};
  return { formulario, venceMs: venceEnRelojLocal(sesion?.vence, fechaServidor) };
}

function _vencimiento({ datos, fechaServidor }) {
  return venceEnRelojLocal(datos?.vence, fechaServidor);
}

export const api = {
  async obtenerFechaServidor() {
    return requestJson('/formularios/fecha-servidor');
  },

  // ─── Sesión ────────────────────────────────────────────────────────────────

  /** Ingreso con código de petición + PIN. */
  async ingresarConCodigo(codigoPeticion, pin) {
    try {
      return _formularioYVencimiento(await requestJsonConFecha('/formularios/sesion/recuperar-por-acceso', {
        method: 'POST',
        headers: JSON_HEADERS,
        body: JSON.stringify({ codigo_peticion: codigoPeticion, pin }),
      }));
    } catch (err) {
      if (err.status === 401) err.code = 'CREDENCIALES_INVALIDAS';
      else if (err.status === 409) err.code = 'FORMULARIO_YA_ENVIADO';
      else if (err.status === 410) err.code = 'ACCESO_EXPIRADO';
      throw err;
    }
  },

  /** Ingreso con el enlace del correo. El token va en el cuerpo y sirve una sola vez. */
  async ingresarConEnlace(token) {
    try {
      return _formularioYVencimiento(await requestJsonConFecha('/accesos-manuales/enlace/ingresar', {
        method: 'POST',
        headers: JSON_HEADERS,
        body: JSON.stringify({ token }),
      }));
    } catch (err) {
      if (err.status === 404 || err.status === 422) err.code = 'ENLACE_USADO_O_INVALIDO';
      else if (err.status === 410) err.code = 'ACCESO_EXPIRADO';
      throw err;
    }
  },

  /** Al recargar la página: recupera el formulario con la cookie vigente y la renueva. */
  async recuperarSesion(formularioId) {
    return _formularioYVencimiento(await requestJsonConFecha(`/formularios/${formularioId}/sesion`));
  },

  /** Cambia la llave vigente por otra nueva. Devuelve el nuevo vencimiento local. */
  async renovarSesion(formularioId) {
    return _vencimiento(await requestJsonConFecha(`/formularios/${formularioId}/sesion/renovar`, {
      method: 'POST',
    }));
  },

  /** Borra la cookie de este formulario. */
  async cerrarSesion(formularioId) {
    return requestJson(`/formularios/${formularioId}/sesion`, { method: 'DELETE' });
  },

  // ─── Formulario ────────────────────────────────────────────────────────────

  async actualizarFormulario(id, data) {
    return requestJson(`/formularios/${id}`, {
      method: 'PUT',
      headers: JSON_HEADERS,
      body: JSON.stringify(data),
    });
  },

  async enviarFormulario(id, alertasIgnoradas = []) {
    const resultado = await requestJson(`/formularios/${id}/enviar`, {
      method: 'POST',
      headers: JSON_HEADERS,
      body: JSON.stringify({ alertas_ignoradas: alertasIgnoradas }),
    });
    if (!resultado.valido) {
      const detalle = resultado.errores?.map(e => e.mensaje).join('\n') ?? 'El formulario no pudo enviarse';
      throw new Error(detalle);
    }
    return resultado;
  },

  /**
   * PDF del formulario enviado. Con S3 el backend responde un enlace temporal en JSON;
   * en local responde el archivo. Devuelve { url, nombre } o { archivo, nombre }.
   */
  async obtenerPdf(formularioId) {
    const res = await fetch(`${API_BASE}/formularios/${formularioId}/pdf`, { credentials: 'same-origin' });
    if (!res.ok) {
      const err = new Error(await leerDetalleError(res));
      err.status = res.status;
      throw err;
    }
    if ((res.headers.get('content-type') ?? '').includes('application/json')) {
      const { url, nombre_archivo } = await res.json();
      return { url, nombre: nombre_archivo };
    }
    const disposicion = res.headers.get('content-disposition') ?? '';
    const nombre = /filename="?([^";]+)"?/i.exec(disposicion)?.[1] ?? 'formulario.pdf';
    return { archivo: await res.blob(), nombre };
  },

  // ─── Documentos ────────────────────────────────────────────────────────────

  async subirDocumento(formularioId, tipoDocumento, archivo) {
    const formData = new FormData();
    formData.append('tipo_documento', tipoDocumento);
    formData.append('archivo', archivo);

    return requestJson(`/formularios/${formularioId}/documentos`, {
      method: 'POST',
      body: formData,
    });
  },

  async eliminarDocumento(formularioId, docId) {
    return requestJson(`/formularios/${formularioId}/documentos/${docId}`, {
      method: 'DELETE',
    });
  },

  // ─── IA bajo demanda (rutas apagadas por defecto en el backend) ───────────

  async validarFormulario(id) {
    return requestJson(`/validar/${id}`, { method: 'POST' });
  },

  async prefillDocumento(formularioId, docId) {
    return requestJson(`/formularios/${formularioId}/documentos/${docId}/prefill`, { method: 'POST' });
  },

  async prefillAll(formularioId) {
    return requestJson(`/formularios/${formularioId}/prefill-all`, { method: 'POST' });
  },
};
