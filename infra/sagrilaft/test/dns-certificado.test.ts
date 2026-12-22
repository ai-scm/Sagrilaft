import { equal, ok, throws } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { CERTIFICADO_PRUEBA, CUENTA_PRUEBA } from './contexto-prueba';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

// DNS y certificado (decisión 2026-12-19): la zona ia.blend360.com vive en la cuenta de
// Cloud. El stack no crea registros DNS; usa el certificado que Cloud emite en esta cuenta.
function synth(environment: string, extra: Record<string, string> = {}) {
  const app = new App({ context: {
    environment,
    imageTag: 'dns-test',
    snsAlertasSub: 'pruebas@example.com',
    habilitarNatEgress: 'true',
    ...extra,
  } });
  const stack = new SagrilaftStack(app, 'TestStack', {
    env: { account: CUENTA_PRUEBA, region: 'us-east-1' },
  });
  return Template.fromStack(stack).toJSON();
}

const tipos = (plantilla: any, tipo: string) =>
  Object.values(plantilla.Resources).filter((r: any) => r.Type === tipo) as any[];

for (const environment of ['staging', 'prod']) {
  test(`${environment}: no crea registros ni zonas DNS, ni su propio certificado`, () => {
    const plantilla = synth(environment, { certificateArn: CERTIFICADO_PRUEBA });
    equal(tipos(plantilla, 'AWS::Route53::RecordSet').length, 0);
    equal(tipos(plantilla, 'AWS::Route53::HostedZone').length, 0);
    equal(tipos(plantilla, 'AWS::CertificateManager::Certificate').length, 0);
  });

  test(`${environment}: el balanceador usa el certificado de Cloud y publica su dirección para el CNAME`, () => {
    const plantilla = synth(environment, { certificateArn: CERTIFICADO_PRUEBA });
    const https = tipos(plantilla, 'AWS::ElasticLoadBalancingV2::Listener').find(l => l.Properties.Port === 443);
    equal(https.Properties.Certificates[0].CertificateArn, CERTIFICADO_PRUEBA);
    ok(plantilla.Outputs.AlbDns, 'falta la salida AlbDns, destino de los CNAME');
  });

  test(`${environment}: sin certificado no se genera la plantilla`, () => {
    throws(() => synth(environment), /requiere -c certificateArn/);
  });

  test(`${environment}: rechaza un certificado de otra cuenta o región`, () => {
    // Por ejemplo, el comodín *.ia.blend360.com de la cuenta de Cloud: ACM no lo comparte.
    throws(() => synth(environment, {
      certificateArn: 'arn:aws:acm:us-east-1:874641912777:certificate/11111111-1111-1111-1111-111111111111',
    }), /de esta cuenta y región/);
    throws(() => synth(environment, {
      certificateArn: `arn:aws:acm:us-west-2:${CUENTA_PRUEBA}:certificate/11111111-1111-1111-1111-111111111111`,
    }), /de esta cuenta y región/);
    throws(() => synth(environment, { certificateArn: 'no-es-un-arn' }), /de esta cuenta y región/);
  });
}

test('desarrollo sin certificado crea uno propio (validación DNS manual)', () => {
  const plantilla = synth('dev');
  equal(tipos(plantilla, 'AWS::CertificateManager::Certificate').length, 1);
  equal(tipos(plantilla, 'AWS::Route53::RecordSet').length, 0);
});
