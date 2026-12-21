export const API_BASE = '/api';

let _tokenGetter = null;
let _onAuthError = null;

export function configurarTokenPortal(getter) {
  _tokenGetter = getter;
}

export function configurarManejadorAuthError(handler) {
  _onAuthError = handler;
}

export async function getToken() {
  return _tokenGetter ? await _tokenGetter() : null;
}

export async function leerDetalleError(res) {
  const contentType = res.headers.get('content-type') ?? '';

  const leerComoJson = async () => {
    const data = await res.json();
    if (data && typeof data === 'object') {
      const detail = data.detail;
      // Pydantic 422: detail es un array de objetos [{loc, msg, type}, ...]
      if (Array.isArray(detail)) {
        return detail
          .map(e => {
            const campo = e.loc?.filter(l => l !== 'body').join(' → ') || '';
            const msg   = e.msg || JSON.stringify(e);
            return campo ? `${campo}: ${msg}` : msg;
          })
          .join('\n');
      }
      if (detail !== undefined && detail !== null) return String(detail);
      return JSON.stringify(data);
    }
    return String(data ?? '');
  };

  const leerComoTexto = async () => {
    const texto = await res.text();
    if (!texto) return '';
    try {
      const data = JSON.parse(texto);
      return data?.detail ?? texto;
    } catch {
      return texto;
    }
  };

  try {
    if (contentType.includes('application/json')) return await leerComoJson();
    const texto = await leerComoTexto();
    return texto || res.statusText || `HTTP ${res.status}`;
  } catch {
    return res.statusText || `HTTP ${res.status}`;
  }
}

async function _solicitar(path, options = {}) {
  const token = await getToken();
  if (token) {
    options = { ...options, headers: { 'Authorization': `Bearer ${token}`, ...options.headers } };
  }
  // same-origin: el navegador manda las cookies del sitio (la llave de sesión del
  // formulario público va en una cookie HttpOnly) y nunca a otro dominio.
  const res = await fetch(`${API_BASE}${path}`, { credentials: 'same-origin', ...options });
  if (!res.ok) {
    if (res.status === 401 && _onAuthError) {
      _onAuthError();
    }
    const err = new Error();
    try {
      err.data = await res.clone().json();
    } catch (e) {}
    err.message = await leerDetalleError(res);
    err.status = res.status;
    throw err;
  }
  return res;
}

export async function requestJson(path, options = {}) {
  const res = await _solicitar(path, options);
  if (res.status === 204) return null;
  return res.json();
}

/**
 * Como requestJson, pero también devuelve la hora del servidor (cabecera Date) en
 * milisegundos, o null si no llegó. Sirve para medir vencimientos con el reloj del
 * servidor y no con el del computador, que puede estar adelantado o atrasado.
 */
export async function requestJsonConFecha(path, options = {}) {
  const res = await _solicitar(path, options);
  const fecha = Date.parse(res.headers.get('date') ?? '');
  const datos = res.status === 204 ? null : await res.json();
  return { datos, fechaServidor: Number.isNaN(fecha) ? null : fecha };
}
