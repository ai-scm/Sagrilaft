// Este código usa los nombres de Blend. Si se desplegara en la cuenta anterior, crearía un
// segundo staging o producción al lado de los que hay allá. Por eso se niega a usarla.
import { doesNotMatch, match } from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

const ANTERIOR = '874641912777';

function ejecutar(contexto: Record<string, string>, cuentaAws: string) {
  const r = spawnSync(process.execPath, ['-r', 'ts-node/register', join(__dirname, '../bin/app.ts')], {
    env: {
      PATH: process.env.PATH ?? '',
      CUENTA_AWS: cuentaAws,
      CDK_CONTEXT_JSON: JSON.stringify(contexto),
      CDK_OUTDIR: mkdtempSync(join(tmpdir(), 'cuenta-nueva-')),
    },
    encoding: 'utf8',
    timeout: 120_000,
  });
  return `${r.stdout}${r.stderr}`;
}

for (const environment of ['staging', 'prod']) {
  test(`${environment}: rechaza la cuenta anterior`, () => {
    match(ejecutar({ environment, account: ANTERIOR }, ANTERIOR), /La cuenta 874641912777 es la anterior/);
  });
}

test('dev tampoco puede apuntar a la cuenta anterior', () => {
  match(ejecutar({ environment: 'dev', account: ANTERIOR }, ANTERIOR), /La cuenta 874641912777 es la anterior/);
});

test('otra cuenta no recibe ese error', () => {
  doesNotMatch(ejecutar({ environment: 'staging', account: '123456789012' }, '123456789012'), /es la anterior/);
});
