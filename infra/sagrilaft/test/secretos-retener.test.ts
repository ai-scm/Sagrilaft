import { equal } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { CERTIFICADO_PRUEBA } from './contexto-prueba';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

// En la cuenta nueva CDK crea los 7 secretos (zohoSecretYaExiste=false). Deben quedarse
// aunque se borre el stack: una credencial de producción no se borra por un cdk destroy.
function plantillaProd() {
  const app = new App({ context: {
    certificateArn: CERTIFICADO_PRUEBA,
    imageTag: 'retener-test',
    snsAlertasSub: 'pruebas@example.com',
    environment: 'prod',
    habilitarNatEgress: 'true',
  } });
  return Template.fromStack(new SagrilaftStack(app, 'TestStack', {
    env: { account: '123456789012', region: 'us-east-1' },
  })).toJSON();
}

test('los 7 secretos los crea CDK y todos se conservan al borrar el stack (Retain)', () => {
  const secretos = Object.values(plantillaProd().Resources as Record<string, any>)
    .filter((r) => r.Type === 'AWS::SecretsManager::Secret');
  equal(secretos.length, 7);
  for (const s of secretos) {
    equal(s.DeletionPolicy, 'Retain');
    equal(s.UpdateReplacePolicy, 'Retain');
  }
});
