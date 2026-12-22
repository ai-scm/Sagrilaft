/**
 * Nombres de los recursos de SAGRILAFT según la política de nombres de Blend.
 *
 * - Secretos, parámetros y grupos de logs: ruta `/cliente/entorno/aplicación/componente`.
 * - El resto: `cliente-entorno-aplicación-componente`, con `-número` solo cuando hay
 *   varios recursos del mismo tipo en el mismo componente.
 * - Todo en minúsculas. El entorno es la sigla del maestro de ambientes (PROD, STAG...).
 *
 * Es la única fuente de los nombres: los constructs nunca escriben `bld-...` a mano.
 * Política completa: docs/produccion/configuracion/ETIQUETADO_AWS.md
 */

/** Código del cliente en el Maestro de proyecto: Blend LATAM. */
export const CLIENTE = 'bld';
/** Nombre de la aplicación, en minúsculas para los nombres y en mayúsculas para la etiqueta App. */
export const APLICACION = 'sagrilaft';

/** Ambiente del código → sigla del maestro de ambientes de Blend. */
const SIGLAS_AMBIENTE: Record<string, string> = {
  prod: 'PROD',
  staging: 'STAG',
  dev: 'DEVS',
};

/** Sigla del ambiente para la etiqueta Env (en mayúsculas). */
export function siglaAmbiente(ambiente: string): string {
  const sigla = SIGLAS_AMBIENTE[ambiente];
  if (!sigla) {
    throw new Error(`Ambiente sin sigla en el maestro de ambientes de Blend: ${ambiente}. Use prod, staging o dev.`);
  }
  return sigla;
}

/** `bld-prod-sagrilaft`: nombre del stack y comienzo de todos los nombres. */
export function prefijo(ambiente: string): string {
  return `${CLIENTE}-${siglaAmbiente(ambiente).toLowerCase()}-${APLICACION}`;
}

/** `bld-prod-sagrilaft-api` o, si hay varios del mismo tipo, `bld-prod-sagrilaft-net-2`. */
export function nombre(ambiente: string, componente: string, numero?: number): string {
  return numero === undefined
    ? `${prefijo(ambiente)}-${componente}`
    : `${prefijo(ambiente)}-${componente}-${numero}`;
}

/** `/bld/prod/sagrilaft`: comienzo de todas las rutas de la aplicación en un ambiente. */
export function rutaAplicacion(ambiente: string): string {
  return `/${CLIENTE}/${siglaAmbiente(ambiente).toLowerCase()}/${APLICACION}`;
}

/**
 * `/bld/prod/sagrilaft/api` para secretos y grupos de logs. Los parámetros agregan un
 * nivel con su clave (`/bld/prod/sagrilaft/api/app_env`): no hay un componente por
 * parámetro y AWS no permite dos parámetros con el mismo nombre.
 */
export function ruta(ambiente: string, componente: string, clave?: string): string {
  const base = `${rutaAplicacion(ambiente)}/${componente}`;
  return clave === undefined ? base : `${base}/${clave}`;
}
