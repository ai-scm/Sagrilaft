import { Tags } from 'aws-cdk-lib';
import { IConstruct } from 'constructs';

import { APLICACION, CLIENTE, nombre, prefijo, siglaAmbiente } from './nomenclatura';

/**
 * Etiquetas de SAGRILAFT según la política de etiquetado de Blend.
 *
 * - Env:             sigla del ambiente (PROD, STAG...).
 * - Client:          sigla del cliente en el Maestro de proyecto (BLD, Blend LATAM).
 * - App:             la aplicación (SAGRILAFT).
 * - Component:       parte del sistema a la que pertenece el recurso (lista cerrada abajo).
 * - Name:            nombre del recurso según la política de nombres (ver nomenclatura.ts).
 * - BLEND:ProjectId: código del proyecto en el Maestro de proyecto.
 * - ManagedBy:       no lo exige la política, pero ella permite etiquetas adicionales;
 *                    distingue lo que crea este stack (cdk) de lo creado a mano.
 *
 * Los recursos compartidos con otros proyectos (zona `ia.blend360.com`, certificados,
 * identidad SES) nunca se etiquetan como SAGRILAFT: no pertenecen a este stack.
 *
 * Criterio completo y recursos fuera de CDK: docs/produccion/configuracion/ETIQUETADO_AWS.md
 */
export const ETIQUETA_AMBIENTE = 'Env';
export const ETIQUETA_CLIENTE = 'Client';
export const ETIQUETA_APLICACION = 'App';
export const ETIQUETA_COMPONENTE = 'Component';
export const ETIQUETA_NOMBRE = 'Name';
export const ETIQUETA_PROYECTO = 'BLEND:ProjectId';
export const ETIQUETA_ADMINISTRACION = 'ManagedBy';

export const ADMINISTRADO_POR_CDK = 'cdk';
/** Código de SAGRILAFT en el Maestro de proyecto (etiqueta BLEND:ProjectId, formato Pxxxx). */
export const PROYECTO_BLEND = 'P2680';

/**
 * Prioridad de la etiqueta Name. CDK le pone a la red un Name propio (la ruta interna
 * del código); con más prioridad gana siempre el nombre de la política.
 */
const PRIORIDAD_NOMBRE = 200;
/** Gana sobre PRIORIDAD_NOMBRE: recursos numerados dentro de un mismo componente. */
const PRIORIDAD_NOMBRE_NUMERADO = 300;

export const COMPONENTES = [
  // Aplicación
  'form',
  'portal',
  'api',
  'auth',
  'worker',
  'migration',
  'db',
  // Secretos de integraciones externas
  'zoho',
  'smtp',
  'tusdatos',
  'listas',
  // El stack completo (y lo que hereda sus etiquetas)
  'infra',
  // Infraestructura compartida por todas las partes
  'net',
  'lb',
  'waf',
  'ecs',
  'monitor',
  'storage',
  'logs',
  // CI/CD de la cuenta nueva (CodePipeline + CodeBuild). Solo prod.
  'cicd',
] as const;

export type Componente = (typeof COMPONENTES)[number];

/**
 * Prioridad del Name y el Component del stack: la más baja. Solo queda en el stack mismo y en las piezas
 * que no se pueden etiquetar en la plantilla, a las que CloudFormation les copia las
 * etiquetas del stack (reglas del balanceador, rutas, escalado...). Todo recurso con
 * etiquetas propias lleva su Name de componente, que gana.
 */
const PRIORIDAD_NOMBRE_STACK = 50;

/** Etiquetas comunes a todo el stack. */
export function etiquetarSistema(alcance: IConstruct, ambiente: string, proyecto: string): void {
  Tags.of(alcance).add(ETIQUETA_NOMBRE, prefijo(ambiente), { priority: PRIORIDAD_NOMBRE_STACK });
  // El stack representa toda la infraestructura de SAGRILAFT. Cada recurso con etiquetas
  // propias lleva su componente, que gana (prioridad mayor).
  Tags.of(alcance).add(ETIQUETA_COMPONENTE, 'infra', { priority: PRIORIDAD_NOMBRE_STACK });
  Tags.of(alcance).add(ETIQUETA_AMBIENTE, siglaAmbiente(ambiente));
  Tags.of(alcance).add(ETIQUETA_CLIENTE, CLIENTE.toUpperCase());
  Tags.of(alcance).add(ETIQUETA_APLICACION, APLICACION.toUpperCase());
  Tags.of(alcance).add(ETIQUETA_PROYECTO, proyecto);
  Tags.of(alcance).add(ETIQUETA_ADMINISTRACION, ADMINISTRADO_POR_CDK);
}

/**
 * Marca el componente y el nombre de uno o varios constructs y de todo lo que contienen.
 * Si un recurso queda bajo dos alcances etiquetados, gana el más cercano
 * (p. ej. el servicio del backend dentro del construct ECS).
 */
export function etiquetarComponente(ambiente: string, componente: Componente, ...alcances: IConstruct[]): void {
  for (const alcance of alcances) {
    Tags.of(alcance).add(ETIQUETA_COMPONENTE, componente);
    Tags.of(alcance).add(ETIQUETA_NOMBRE, nombre(ambiente, componente), { priority: PRIORIDAD_NOMBRE });
  }
}

/**
 * Nombre con número para cuando hay varios recursos del mismo tipo en un componente
 * (p. ej. las 4 subredes: `bld-prod-sagrilaft-net-1` a `-4`).
 */
export function etiquetarNumerado(ambiente: string, componente: Componente, numero: number, alcance: IConstruct): void {
  Tags.of(alcance).add(ETIQUETA_COMPONENTE, componente);
  Tags.of(alcance).add(ETIQUETA_NOMBRE, nombre(ambiente, componente, numero), { priority: PRIORIDAD_NOMBRE_NUMERADO });
}

/**
 * Nombre sin número para un recurso único que vive dentro de un alcance numerado
 * (p. ej. el único NAT, que CDK crea dentro de la subred 1).
 */
export function etiquetarUnico(ambiente: string, componente: Componente, alcance: IConstruct): void {
  Tags.of(alcance).add(ETIQUETA_NOMBRE, nombre(ambiente, componente), { priority: PRIORIDAD_NOMBRE_NUMERADO });
}
