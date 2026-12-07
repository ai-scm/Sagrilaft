/**
 * Ruta de corrección — funciones puras que deciden por qué pasos puede
 * moverse la contraparte cuando el formulario fue devuelto para corrección.
 *
 * La ruta son los pasos que tienen campos marcados más el último paso visible
 * (Declaraciones), que siempre hace falta para radicar. Los demás pasos se
 * saltan al usar «Siguiente» / «Anterior» y quedan bloqueados en la barra
 * de progreso.
 */

import { PASO_POR_CAMPO } from '@shared/data/catalogoCorrecciones';

/**
 * Pasos (ordenados, sin repetir) que contienen alguno de los campos dados.
 * Los campos que no están en el catálogo se ignoran.
 *
 * @param {Iterable<string>} campos
 * @returns {number[]}
 */
export function calcularPasosConCorreccion(campos) {
  const pasos = new Set();
  for (const id of campos ?? []) {
    const paso = PASO_POR_CAMPO[id];
    if (paso !== undefined) pasos.add(paso);
  }
  return [...pasos].sort((a, b) => a - b);
}

/**
 * Cuenta cuántos campos quedan pendientes en cada paso.
 *
 * @param {Iterable<string>} camposPendientes
 * @returns {Map<number, number>} paso → cantidad de campos pendientes
 */
export function contarPendientesPorPaso(camposPendientes) {
  const conteo = new Map();
  for (const id of camposPendientes ?? []) {
    const paso = PASO_POR_CAMPO[id];
    if (paso !== undefined) conteo.set(paso, (conteo.get(paso) ?? 0) + 1);
  }
  return conteo;
}

/**
 * Pasos por los que se puede navegar durante la corrección.
 *
 * Retorna null (navegación normal) cuando ninguno de los pasos marcados está
 * visible, para no dejar a la contraparte encerrada solo en Declaraciones.
 *
 * @param {object}   params
 * @param {number[]} params.pasosConCorreccion
 * @param {number[]} params.pasosVisibles
 * @returns {number[]|null}
 */
export function calcularRutaCorreccion({ pasosConCorreccion, pasosVisibles }) {
  if (!pasosConCorreccion?.length || !pasosVisibles?.length) return null;
  const marcadosVisibles = pasosConCorreccion.filter(p => pasosVisibles.includes(p));
  if (marcadosVisibles.length === 0) return null;
  const ultimoPaso = pasosVisibles[pasosVisibles.length - 1];
  return [...new Set([...marcadosVisibles, ultimoPaso])].sort((a, b) => a - b);
}

/** Primer paso de la lista mayor que el actual, o null. */
export function pasoSiguienteEn(pasos, actual) {
  return pasos.find(p => p > actual) ?? null;
}

/** Último paso de la lista menor que el actual, o null. */
export function pasoAnteriorEn(pasos, actual) {
  return [...pasos].reverse().find(p => p < actual) ?? null;
}

/**
 * Siguiente paso con campos pendientes a partir del actual; si no hay
 * ninguno más adelante, vuelve al primero pendiente. null si no queda nada.
 *
 * @param {Map<number, number>} pendientesPorPaso
 * @param {number} actual
 */
export function siguientePasoPendiente(pendientesPorPaso, actual) {
  const pendientes = [...pendientesPorPaso.keys()].sort((a, b) => a - b);
  if (pendientes.length === 0) return null;
  return pendientes.find(p => p > actual) ?? pendientes[0];
}
