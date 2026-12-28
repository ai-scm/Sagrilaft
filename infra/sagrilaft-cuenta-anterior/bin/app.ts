#!/usr/bin/env node
// COPIA TEMPORAL: solo para el staging de la cuenta anterior (874641912777), con sus
// nombres viejos (SagrilaftStack-staging). Producción y la cuenta nueva usan
// infra/sagrilaft. Esta carpeta se borra al trasladar staging: ver
// docs/produccion/despliegue/TRANSICION_CUENTA_ANTERIOR.md
import * as cdk from 'aws-cdk-lib';
import { SagrilaftStack } from '../lib/sagrilaft-stack';
import { DEFAULT_REGION, TARGET_ACCOUNT } from '../lib/deployment-constants';

const CUENTA_ANTERIOR = '874641912777';
const AMBIENTE = 'staging';

const app = new cdk.App();
const environment = String(app.node.tryGetContext('environment') ?? '');
const account = String(app.node.tryGetContext('account') ?? process.env.CDK_DEFAULT_ACCOUNT ?? '');
const region = String(app.node.tryGetContext('region') ?? process.env.CDK_DEFAULT_REGION ?? DEFAULT_REGION);

if (environment !== AMBIENTE) {
  throw new Error(
    `Esta copia solo maneja staging de la cuenta anterior; se pidió '${environment || 'sin ambiente'}'. ` +
    'Para producción o la cuenta nueva usar infra/sagrilaft.',
  );
}

for (const [origen, valor] of [
  ['-c account', account],
  ['CUENTA_AWS', TARGET_ACCOUNT],
  ['credenciales activas', process.env.CDK_DEFAULT_ACCOUNT],
] as const) {
  if (valor !== undefined && valor !== CUENTA_ANTERIOR) {
    throw new Error(
      `Cuenta bloqueada (${origen}: ${valor || 'vacía'}). Esta copia solo opera en la cuenta ` +
      `anterior ${CUENTA_ANTERIOR}. Para la cuenta nueva usar infra/sagrilaft.`,
    );
  }
}

new SagrilaftStack(app, `SagrilaftStack-${environment}`, {
  env: {
    account,
    region,
  },
});

app.synth();
