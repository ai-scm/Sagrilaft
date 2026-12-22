// Esta copia existe solo para operar el staging de la cuenta anterior mientras se traslada.
// Estas pruebas comprueban que no se pueda usar para producción ni contra otra cuenta.
import { match } from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

const ANTERIOR = '874641912777';
// Número inventado, no es la cuenta nueva real: representa cualquier cuenta distinta de la
// anterior, que la copia tiene que rechazar.
const NUEVA = '111111111111';

function ejecutar(contexto: Record<string, string>, cuentaAws: string | undefined) {
  const env: Record<string, string> = { PATH: process.env.PATH ?? '' };
  env.CDK_CONTEXT_JSON = JSON.stringify(contexto);
  env.CDK_OUTDIR = mkdtempSync(join(tmpdir(), 'cuenta-anterior-'));
  if (cuentaAws !== undefined) env.CUENTA_AWS = cuentaAws;
  const r = spawnSync(process.execPath, ['-r', 'ts-node/register', join(__dirname, '../bin/app.ts')], {
    env, encoding: 'utf8', timeout: 120_000,
  });
  return `${r.stdout}${r.stderr}`;
}

test('rechaza producción', () => {
  match(ejecutar({ environment: 'prod', account: ANTERIOR }, ANTERIOR), /solo maneja staging/);
});

test('rechaza la cuenta nueva en el contexto', () => {
  match(ejecutar({ environment: 'staging', account: NUEVA }, ANTERIOR), /Cuenta bloqueada \(-c account/);
});

test('rechaza CUENTA_AWS de la cuenta nueva', () => {
  match(ejecutar({ environment: 'staging', account: ANTERIOR }, NUEVA), /Cuenta bloqueada \(CUENTA_AWS/);
});

test('rechaza si falta CUENTA_AWS', () => {
  match(ejecutar({ environment: 'staging', account: ANTERIOR }, undefined), /Cuenta bloqueada \(CUENTA_AWS: vacía/);
});
