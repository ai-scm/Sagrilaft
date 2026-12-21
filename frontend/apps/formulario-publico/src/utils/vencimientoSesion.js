/**
 * Cálculos de la vigencia de la sesión, sin React (fáciles de probar).
 *
 * El backend responde la hora de vencimiento de la llave (`vence`). Para avisar a tiempo
 * se mide con el reloj del servidor: si el computador tiene la hora corrida, se corrige
 * con la cabecera Date de la misma respuesta.
 */

/** Se renueva la llave, como mucho, una vez cada 5 minutos de actividad. */
export const RENOVAR_CADA_MS = 5 * 60 * 1000;

/** El aviso aparece 5 minutos antes de que venza la llave actual. */
export const AVISO_ANTES_MS = 5 * 60 * 1000;

/**
 * Momento de vencimiento expresado en el reloj de este computador (milisegundos).
 *
 * @param {string} venceIso       - `vence` que devolvió el backend.
 * @param {number|null} fechaServidor - hora del servidor al responder (cabecera Date), o null.
 * @param {number} ahoraLocal     - Date.now() al recibir la respuesta.
 */
export function venceEnRelojLocal(venceIso, fechaServidor, ahoraLocal = Date.now()) {
  const vence = Date.parse(venceIso);
  if (Number.isNaN(vence)) return null;
  if (fechaServidor == null) return vence;
  return ahoraLocal + (vence - fechaServidor);
}

/** Minutos que faltan, redondeando hacia arriba (nunca negativo). */
export function minutosRestantes(venceMs, ahora = Date.now()) {
  return Math.max(0, Math.ceil((venceMs - ahora) / 60000));
}

/** true si ya se puede volver a renovar por actividad. */
export function tocaRenovar(ultimaRenovacionMs, ahora = Date.now()) {
  return ahora - ultimaRenovacionMs >= RENOVAR_CADA_MS;
}

/**
 * true si la llave ya no se puede alargar más que el aviso (llegó al tope de 12 horas
 * desde el ingreso o al vencimiento del acceso): renovar no la extiende.
 */
export function llegoAlTope(venceMs, ahora = Date.now()) {
  return venceMs - ahora <= AVISO_ANTES_MS;
}
