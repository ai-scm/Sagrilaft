import { deepStrictEqual, equal, ok } from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { CERTIFICADO_PRUEBA } from './contexto-prueba';
import { LIMITE_SUBIDAS_DOCUMENTOS, PAISES_PERMITIDOS, RUTA_AVISOS_ZOHO_SIGN } from '../lib/constructs/cortafuegos-web';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

function synth(environment: 'staging' | 'prod') {
  const app = new App({ context: {
    certificateArn: CERTIFICADO_PRUEBA,
    environment,
    imageTag: 'cortafuegos-test',
    proveedorListasCautela: 'deshabilitado',
    snsAlertasSub: 'pruebas@example.com',
  } });
  const stack = new SagrilaftStack(app, 'TestStack', {
    env: { account: '123456789012', region: 'us-east-1' },
  });
  return Template.fromStack(stack).toJSON().Resources as Record<string, any>;
}

function regla(acl: any, nombre: string) {
  const encontrada = acl.Rules.find((r: any) => r.Name === nombre);
  ok(encontrada, `falta la regla ${nombre}`);
  return encontrada;
}

test('los países permitidos son los ocho confirmados por Legal y Seguridad', () => {
  deepStrictEqual([...PAISES_PERMITIDOS], ['CO', 'PE', 'BR', 'MX', 'CL', 'AR', 'EC', 'US']);
});

test('la ruta exceptuada es la ruta real de los avisos de Zoho Sign en el backend', () => {
  const raiz = join(__dirname, '..', '..', '..');
  const router = readFileSync(join(raiz, 'backend/api/routers/webhooks.py'), 'utf-8');
  ok(router.includes('prefix="/api/webhooks"'), 'cambió el prefijo del router de webhooks');
  ok(router.includes('"/zoho-sign"'), 'cambió la ruta de los avisos de Zoho Sign');
  equal(RUTA_AVISOS_ZOHO_SIGN, '/api/webhooks/zoho-sign');
});

for (const environment of ['staging', 'prod'] as const) {
  const recursos = synth(environment);
  const acls = Object.values(recursos).filter((r: any) => r.Type === 'AWS::WAFv2::WebACL');
  const acl = acls[0]?.Properties;

  test(`${environment}: hay un solo firewall y sigue asociado al balanceador`, () => {
    equal(acls.length, 1);
    const asociaciones = Object.values(recursos).filter((r: any) => r.Type === 'AWS::WAFv2::WebACLAssociation');
    equal(asociaciones.length, 1);
  });

  test(`${environment}: la regla de países va primero y bloquea todo lo que no venga de los ocho`, () => {
    const r = regla(acl, 'SoloPaisesPermitidos');
    equal(r.Priority, 0);
    deepStrictEqual(r.Action, { Block: {} });
    equal(Math.min(...acl.Rules.map((x: any) => x.Priority)), 0, 'debe evaluarse antes que las demás');
    const [paises] = r.Statement.AndStatement.Statements;
    deepStrictEqual(paises.NotStatement.Statement.GeoMatchStatement.CountryCodes, [...PAISES_PERMITIDOS]);
  });

  test(`${environment}: la única excepción es el POST exacto de los avisos de Zoho Sign`, () => {
    const r = regla(acl, 'SoloPaisesPermitidos');
    const condiciones = r.Statement.AndStatement.Statements;
    equal(condiciones.length, 2, 'no debe haber más excepciones');
    const [metodo, ruta] = condiciones[1].NotStatement.Statement.AndStatement.Statements;
    deepStrictEqual(
      [metodo.ByteMatchStatement.FieldToMatch, metodo.ByteMatchStatement.SearchString, metodo.ByteMatchStatement.PositionalConstraint],
      [{ Method: {} }, 'POST', 'EXACTLY'],
    );
    deepStrictEqual(
      [ruta.ByteMatchStatement.FieldToMatch, ruta.ByteMatchStatement.SearchString, ruta.ByteMatchStatement.PositionalConstraint],
      [{ UriPath: {} }, RUTA_AVISOS_ZOHO_SIGN, 'EXACTLY'],
    );
  });

  test(`${environment}: las subidas de documentos tienen límite de 60 cada 5 minutos por IP`, () => {
    const r = regla(acl, 'LimiteSubidasDocumentos');
    const tasa = r.Statement.RateBasedStatement;
    equal(LIMITE_SUBIDAS_DOCUMENTOS, 60);
    equal(tasa.Limit, LIMITE_SUBIDAS_DOCUMENTOS);
    equal(tasa.AggregateKeyType, 'IP');
    equal(tasa.EvaluationWindowSec, 300);
    const [metodo, ruta] = tasa.ScopeDownStatement.AndStatement.Statements;
    equal(metodo.ByteMatchStatement.SearchString, 'POST');
    deepStrictEqual([ruta.ByteMatchStatement.SearchString, ruta.ByteMatchStatement.PositionalConstraint], ['/documentos', 'ENDS_WITH']);
  });

  test(`${environment}: al pasar el límite responde 429 con el mensaje del backend`, () => {
    const r = regla(acl, 'LimiteSubidasDocumentos');
    const respuesta = r.Action.Block.CustomResponse;
    equal(respuesta.ResponseCode, 429);
    const cuerpo = acl.CustomResponseBodies[respuesta.CustomResponseBodyKey];
    equal(cuerpo.ContentType, 'APPLICATION_JSON');
    deepStrictEqual(JSON.parse(cuerpo.Content), { detail: 'Demasiadas solicitudes. Intente más tarde.' });
  });

  test(`${environment}: las reglas que ya existían siguen igual`, () => {
    equal(regla(acl, 'ProteccionVulnerabilidadesComunes').Priority, 1);
    equal(regla(acl, 'BloqueoEntradasMaliciosasConocidas').Priority, 2);
    equal(regla(acl, 'LimiteTasaGlobalPorIp').Statement.RateBasedStatement.Limit, 2000);
    equal(regla(acl, 'LimiteTasaAdminKeycloak').Statement.RateBasedStatement.Limit, 200);
    equal(acl.Rules.length, 6);
    const prioridades = acl.Rules.map((x: any) => x.Priority);
    equal(new Set(prioridades).size, prioridades.length, 'prioridades duplicadas');
  });
}
