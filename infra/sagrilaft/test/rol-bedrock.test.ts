// El backend llama a Bedrock solo a través del rol de Bedrock (lo crea Cloud, limitado al
// modelo aprobado). Pedido de Seguridad: si alguien entra al contenedor, no puede usar otros
// modelos, porque el backend ya no tiene permisos propios de Bedrock.
import { deepEqual, equal, ok } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { CERTIFICADO_PRUEBA, CUENTA_PRUEBA } from './contexto-prueba';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

function synth(environment: 'staging' | 'prod', habilitarNatEgress = 'true') {
  const app = new App({ context: {
    certificateArn: CERTIFICADO_PRUEBA,
    environment,
    imageTag: 'rol-bedrock-test',
    snsAlertasSub: 'pruebas@example.com',
    habilitarNatEgress,
  } });
  return Template.fromStack(new SagrilaftStack(app, 'TestStack', {
    env: { account: CUENTA_PRUEBA, region: 'us-east-1' },
  })).toJSON().Resources as Record<string, any>;
}

const deTipo = (recursos: Record<string, any>, tipo: string) =>
  Object.entries(recursos).filter(([, r]) => r.Type === tipo);
const lista = (valor: unknown) => (Array.isArray(valor) ? valor : [valor]);

/** Todas las declaraciones de permisos del stack, con el rol al que se aplican. */
function declaraciones(recursos: Record<string, any>) {
  return deTipo(recursos, 'AWS::IAM::Policy').flatMap(([, politica]) =>
    politica.Properties.PolicyDocument.Statement.map((d: any) => ({
      roles: lista(politica.Properties.Roles).map((r: any) => r.Ref),
      acciones: lista(d.Action) as string[],
      recursos: lista(d.Resource),
    })));
}

function idRol(recursos: Record<string, any>, nombreRol: string): string {
  const [id] = deTipo(recursos, 'AWS::IAM::Role').find(([, r]) => r.Properties.RoleName === nombreRol) ?? [];
  ok(id, `no existe el rol ${nombreRol}`);
  return id;
}

/** El ARN del rol de Bedrock como lo deja CDK: la cuenta la pone CloudFormation al desplegar. */
const arnRolBedrock = (nombreRol: string) => ({
  'Fn::Join': ['', ['arn:', { Ref: 'AWS::Partition' }, ':iam::', { Ref: 'AWS::AccountId' }, `:role/${nombreRol}`]],
});

for (const [environment, sigla] of [['staging', 'stag'], ['prod', 'prod']] as const) {
  const rolBackend = `bld-${sigla}-sagrilaft-api`;
  const rolBedrock = `bld-${sigla}-sagrilaft-bedrock`;

  test(`${environment}: ningún rol del stack tiene permisos propios de Bedrock`, () => {
    const conBedrock = declaraciones(synth(environment))
      .filter(d => d.acciones.some((a: string) => a.toLowerCase().startsWith('bedrock:')));
    deepEqual(conBedrock, []);
  });

  test(`${environment}: el backend solo puede asumir el rol ${rolBedrock}`, () => {
    const recursos = synth(environment);
    const asumir = declaraciones(recursos).filter(d => d.acciones.includes('sts:AssumeRole'));
    equal(asumir.length, 1, 'una sola declaración de sts:AssumeRole en todo el stack');
    deepEqual(asumir[0].roles, [idRol(recursos, rolBackend)]);
    deepEqual(asumir[0].recursos, [arnRolBedrock(rolBedrock)]);
  });

  test(`${environment}: el stack no crea el rol de Bedrock (lo crea Cloud)`, () => {
    const nombres = deTipo(synth(environment), 'AWS::IAM::Role').map(([, r]) => r.Properties.RoleName);
    ok(!nombres.includes(rolBedrock));
  });

  test(`${environment}: el backend recibe BEDROCK_ROLE_ARN con el rol de Bedrock`, () => {
    const recursos = synth(environment);
    const [idParametro, parametro] = deTipo(recursos, 'AWS::SSM::Parameter')
      .find(([, p]) => String(p.Properties.Name).endsWith('/bedrock_role_arn')) ?? [];
    ok(parametro, 'falta el parámetro bedrock_role_arn');
    equal(parametro.Properties.Name, `/bld/${sigla}/sagrilaft/api/bedrock_role_arn`);
    deepEqual(parametro.Properties.Value, arnRolBedrock(rolBedrock));

    const backend = deTipo(recursos, 'AWS::ECS::TaskDefinition')
      .flatMap(([, t]) => t.Properties.ContainerDefinitions)
      .find((c: any) => c.Name === 'backend');
    const variable = backend.Secrets.find((s: any) => s.Name === 'BEDROCK_ROLE_ARN');
    ok(variable, 'el contenedor del backend no recibe BEDROCK_ROLE_ARN');
    ok(JSON.stringify(variable.ValueFrom).includes(String(idParametro)));
  });
}

test('sin NAT (red aislada) el backend llega a STS por un punto de acceso privado', () => {
  const servicios = deTipo(synth('prod', 'false'), 'AWS::EC2::VPCEndpoint')
    .map(([, e]) => JSON.stringify(e.Properties.ServiceName));
  ok(servicios.some(s => s.includes('.sts')), 'falta el punto de acceso privado de STS');
});
