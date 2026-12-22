import { deepStrictEqual, equal } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { DIAS_CONSERVACION_TEMPORALES, PREFIJO_TEMPORALES } from '../lib/constructs/storage';
import { CERTIFICADO_PRUEBA } from './contexto-prueba';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

function bucketDocumentos(environment: 'staging' | 'prod') {
  const app = new App({ context: {
    certificateArn: CERTIFICADO_PRUEBA,
    environment,
    imageTag: 'conservacion-test',
    proveedorListasCautela: 'deshabilitado',
    snsAlertasSub: 'pruebas@example.com',
  } });
  const stack = new SagrilaftStack(app, 'TestStack', {
    env: { account: '123456789012', region: 'us-east-1' },
  });
  const resources = Template.fromStack(stack).toJSON().Resources as Record<string, any>;
  const [bucket] = Object.entries(resources)
    .filter(([id, r]) => r.Type === 'AWS::S3::Bucket' && id.startsWith('StorageUploads'))
    .map(([, r]) => r);
  return bucket;
}

test('el plazo de conservación es igual al plazo máximo para radicar (21 días)', () => {
  equal(DIAS_CONSERVACION_TEMPORALES, 21);
  equal(PREFIJO_TEMPORALES, 'tmp/');
});

for (const environment of ['staging', 'prod'] as const) {
  const bucket = bucketDocumentos(environment);

  test(`${environment}: la única regla de borrado del bucket de documentos es la de tmp/`, () => {
    const reglas = bucket.Properties.LifecycleConfiguration.Rules;
    equal(reglas.length, 1);
    deepStrictEqual(reglas[0], {
      Id: 'expire-tmp',
      Prefix: 'tmp/',
      ExpirationInDays: DIAS_CONSERVACION_TEMPORALES,
      NoncurrentVersionExpiration: { NoncurrentDays: DIAS_CONSERVACION_TEMPORALES },
      Status: 'Enabled',
    });
  });

  test(`${environment}: el bucket de documentos se conserva si se borra el stack`, () => {
    equal(bucket.DeletionPolicy, 'Retain');
  });
}

test('prod guarda versiones y staging no', () => {
  equal(bucketDocumentos('prod').Properties.VersioningConfiguration?.Status, 'Enabled');
  equal(bucketDocumentos('staging').Properties.VersioningConfiguration, undefined);
});
