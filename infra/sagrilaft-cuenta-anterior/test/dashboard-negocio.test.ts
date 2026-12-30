import { test } from 'node:test';
import { ok } from 'node:assert/strict';
import { App, Stack } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { DashboardNegocio } from '../lib/constructs/dashboard-negocio';

// El tablero de negocio debe consultar el namespace, el nombre y las dimensiones que el
// backend de verdad emite (comprobado contra CloudWatch y el código del backend):
//   - ExpedientesProcesados -> Sagrilaft/Negocio, dimensión Embudo.
//   - Bedrock*Tokens         -> Sagrilaft/Negocio, dimensiones Servicio+ModeloId+TipoDocumento.
//   - TusdatosLatency        -> Sagrilaft/Listas,  dimensiones Proveedor+Operacion.
//   - ZohoSignLatency        -> Sagrilaft/Negocio, dimensiones Servicio+Operacion.
// Para Bedrock, Tusdatos y Zoho se usa SEARCH, porque el backend publica esas métricas con
// dimensiones juntas y una consulta por un subconjunto no devolvería datos.

function cuerpoDelTablero(): string {
  const stack = new Stack(new App(), 'PruebaTablero', { env: { account: '123456789012', region: 'us-east-1' } });
  new DashboardNegocio(stack, 'DN', { ambiente: 'staging' });
  const plantilla = Template.fromStack(stack).toJSON();
  const tablero = Object.values(plantilla.Resources as Record<string, any>)
    .find((r) => r.Type === 'AWS::CloudWatch::Dashboard');
  const cuerpo = tablero.Properties.DashboardBody;
  // DashboardBody puede ser un string o un {"Fn::Join": ["", [partes...]]}.
  const partes: unknown[] = typeof cuerpo === 'string' ? [cuerpo] : cuerpo['Fn::Join'][1];
  return partes.filter((p): p is string => typeof p === 'string').join('');
}

test('embudo: ExpedientesProcesados en Sagrilaft/Negocio por dimensión Embudo', () => {
  const b = cuerpoDelTablero();
  ok(b.includes('Sagrilaft/Negocio'));
  ok(b.includes('ExpedientesProcesados'));
  ok(b.includes('Embudo'));
});

test('Bedrock: SEARCH sobre Sagrilaft/Negocio con las 3 dimensiones reales', () => {
  const b = cuerpoDelTablero();
  for (const frag of ['BedrockInputTokens', 'BedrockOutputTokens', 'ModeloId', 'TipoDocumento', 'Servicio=\\"Bedrock\\"']) {
    ok(b.includes(frag), `falta el fragmento: ${frag}`);
  }
});

test('Tusdatos: SEARCH sobre Sagrilaft/Listas con Proveedor+Operacion (no Sagrilaft/Negocio)', () => {
  const b = cuerpoDelTablero();
  ok(b.includes('Sagrilaft/Listas'), 'Tusdatos debe leerse de Sagrilaft/Listas');
  ok(b.includes('TusdatosLatency'), 'nombre real: TusdatosLatency (d minúscula)');
  ok(b.includes('Proveedor=\\"Tusdatos\\"'));
  ok(b.includes('Operacion'));
  // El nombre viejo y equivocado no debe quedar.
  ok(!b.includes('TusDatosLatency'), 'no debe quedar el nombre viejo TusDatosLatency');
});

test('Zoho: SEARCH sobre Sagrilaft/Negocio con Servicio+Operacion', () => {
  const b = cuerpoDelTablero();
  ok(b.includes('ZohoSignLatency'));
  ok(b.includes('Servicio=\\"ZohoSign\\"'));
  ok(b.includes('Operacion'));
});
