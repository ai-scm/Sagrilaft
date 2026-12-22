#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { SagrilaftStack } from '../lib/sagrilaft-stack';
import { CUENTA_ANTERIOR, DEFAULT_REGION, TARGET_ACCOUNT } from '../lib/deployment-constants';
import { prefijo } from '../lib/nomenclatura';

const app = new cdk.App();
const environment = String(app.node.tryGetContext('environment') ?? 'prod');
const account = String(app.node.tryGetContext('account') ?? process.env.CDK_DEFAULT_ACCOUNT ?? '');
const region = String(app.node.tryGetContext('region') ?? process.env.CDK_DEFAULT_REGION ?? DEFAULT_REGION);
const protectedEnvironments = new Set(['staging', 'prod']);

if (protectedEnvironments.has(environment) && !TARGET_ACCOUNT) {
  throw new Error(`Define CUENTA_AWS (cuenta objetivo) para ${environment}.`);
}

if (protectedEnvironments.has(environment) && account !== TARGET_ACCOUNT) {
  throw new Error(
    `Cuenta AWS bloqueada para ${environment}: se recibio ${account || 'sin cuenta'}; ` +
    `la unica cuenta permitida es ${TARGET_ACCOUNT}. No usar la cuenta anterior.`,
  );
}

if ([account, TARGET_ACCOUNT, process.env.CDK_DEFAULT_ACCOUNT].includes(CUENTA_ANTERIOR)) {
  throw new Error(
    `La cuenta ${CUENTA_ANTERIOR} es la anterior: este código usa los nombres de Blend y solo ` +
    'despliega en la cuenta nueva. El staging que sigue en la cuenta anterior se opera con el ' +
    'código de la etiqueta git cuenta-anterior.',
  );
}

if (
  protectedEnvironments.has(environment) &&
  process.env.CDK_DEFAULT_ACCOUNT &&
  process.env.CDK_DEFAULT_ACCOUNT !== TARGET_ACCOUNT
) {
  throw new Error(
    `Credenciales AWS activas pertenecen a ${process.env.CDK_DEFAULT_ACCOUNT}; ` +
    `staging/prod solo pueden ejecutarse con ${TARGET_ACCOUNT}.`,
  );
}

// Nombre del stack según la política de nombres de Blend: bld-<ambiente>-sagrilaft.
new SagrilaftStack(app, prefijo(environment), {
  env: {
    account,
    region,
  },
});

app.synth();
