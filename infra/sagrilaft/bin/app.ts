#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { SagrilaftStack } from '../lib/sagrilaft-stack';
import { PipelineStack } from '../lib/pipeline-stack';
import { CUENTA_ANTERIOR, DEFAULT_REGION, TARGET_ACCOUNT } from '../lib/deployment-constants';
import { nombre, prefijo } from '../lib/nomenclatura';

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

// Pipeline de CI/CD (solo cuenta nueva/prod). Se arma solo cuando se pide con -c pipeline=true,
// para no alterar el synth normal de la aplicación. Los nombres y permisos salen del ticket.
const construirPipeline = ['1', 'true', 'si', 'sí'].includes(
  String(app.node.tryGetContext('pipeline') ?? '').toLowerCase(),
);
if (construirPipeline) {
  if (environment !== 'prod') {
    throw new Error('El pipeline solo se arma para prod (cuenta nueva).');
  }
  const requerido = (clave: string): string => {
    const valor = String(app.node.tryGetContext(clave) ?? '');
    if (!valor) {
      throw new Error(`Falta -c ${clave} para armar el pipeline.`);
    }
    return valor;
  };
  new PipelineStack(app, nombre(environment, 'cicd'), {
    env: { account, region },
    ambiente: environment,
    githubConnectionArn: requerido('githubConnectionArn'),
    githubOwner: String(app.node.tryGetContext('githubOwner') ?? 'ai-scm'),
    githubRepo: String(app.node.tryGetContext('githubRepo') ?? 'Sagrilaft'),
    githubBranch: String(app.node.tryGetContext('githubBranch') ?? 'main'),
    codepipelineRoleArn: requerido('codepipelineRoleArn'),
    codebuildRoleArn: requerido('codebuildRoleArn'),
    alertasPipelineEmail: requerido('alertasPipelineEmail'),
    alertasCorteEmail: String(
      app.node.tryGetContext('snsAlertasSub') ?? app.node.tryGetContext('alertasCorteEmail') ?? '',
    ),
  });
}

app.synth();
