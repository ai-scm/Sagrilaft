/**
 * Qué formulario tiene abierto esta pestaña.
 *
 * La llave de sesión viaja en una cookie HttpOnly que la página no puede leer (una por
 * formulario). Para recuperar el formulario al recargar, la pestaña solo necesita
 * recordar el id: con él le pide al backend `GET /formularios/{id}/sesion`, y el
 * navegador manda la cookie de ese formulario.
 *
 * Se usa sessionStorage (y no localStorage) porque es de cada pestaña: dos pestañas con
 * formularios distintos no se pisan, y al cerrar la pestaña se olvida.
 */

const CLAVE = 'sagrilaft_formulario_en_pestana';

export function recordarFormulario(formularioId) {
  try {
    sessionStorage.setItem(CLAVE, String(formularioId));
  } catch {
    // Navegación privada sin almacenamiento: solo se pierde la recuperación al recargar.
  }
}

export function formularioRecordado() {
  try {
    return sessionStorage.getItem(CLAVE) || null;
  } catch {
    return null;
  }
}

export function olvidarFormulario() {
  try {
    sessionStorage.removeItem(CLAVE);
  } catch {
    // Sin almacenamiento no hay nada que olvidar.
  }
}
