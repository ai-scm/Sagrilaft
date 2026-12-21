// Cada parámetro de configuración que crea el código tiene que llegarle a algún contenedor.
// Si se agrega un parámetro y se olvida entregarlo, la aplicación nunca lo ve: así pasó con
// SMTP_REPLY_TO, que existía pero no llegaba al backend, y las respuestas iban a no-reply.
import { deepEqual, ok } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';
import { CERTIFICADO_PRUEBA } from './contexto-prueba';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

function synth(environment: 'staging' | 'prod') {
  const app = new App({ context: {
    certificateArn: CERTIFICADO_PRUEBA,
    environment,
    imageTag: 'parametros-test',
    proveedorListasCautela: environment === 'staging' ? 'externo' : 'deshabilitado',
    tusdatosUrl: 'https://docs.tusdatos.co',
    habilitarNatEgress: 'true',
    snsAlertasSub: 'pruebas@example.com',
  } });
  const stack = new SagrilaftStack(app, 'TestStack', {
    env: { account: '123456789012', region: 'us-east-1' },
  });
  return Template.fromStack(stack).toJSON().Resources as Record<string, any>;
}

// Parámetros (por su id en la plantilla) que recibe cada contenedor como variable.
function parametrosPorContenedor(recursos: Record<string, any>) {
  const salida = new Map<string, Set<string>>();
  for (const recurso of Object.values(recursos)) {
    if (recurso.Type !== 'AWS::ECS::TaskDefinition') continue;
    for (const contenedor of recurso.Properties.ContainerDefinitions) {
      const refs = new Set<string>();
      for (const secreto of contenedor.Secrets ?? []) {
        for (const ref of JSON.stringify(secreto.ValueFrom).matchAll(/"Ref":"([^"]+)"/g)) {
          if (recursos[ref[1]]?.Type === 'AWS::SSM::Parameter') refs.add(ref[1]);
        }
      }
      salida.set(contenedor.Name, refs);
    }
  }
  return salida;
}

for (const environment of ['staging', 'prod'] as const) {
  test(`${environment}: todo parámetro de configuración llega a algún contenedor`, () => {
    const recursos = synth(environment);
    const parametros = Object.keys(recursos).filter(id => recursos[id].Type === 'AWS::SSM::Parameter');
    const entregados = new Set([...parametrosPorContenedor(recursos).values()].flatMap(refs => [...refs]));
    const sinEntregar = parametros.filter(id => !entregados.has(id)).map(id => recursos[id].Properties.Name);
    deepEqual(sinEntregar, []);
  });

  test(`${environment}: backend, trabajador de listas y migraciones reciben los mismos parámetros, incluido SMTP_REPLY_TO`, () => {
    const recursos = synth(environment);
    const porContenedor = parametrosPorContenedor(recursos);
    const backend = [...(porContenedor.get('backend') ?? [])].sort();
    deepEqual([...(porContenedor.get('listas-worker') ?? [])].sort(), backend);
    deepEqual([...(porContenedor.get('migration') ?? [])].sort(), backend);
    const nombres = backend.map(id => String(recursos[id].Properties.Name).toLowerCase());
    ok(nombres.some(nombre => nombre.endsWith('smtp_reply_to')), 'SMTP_REPLY_TO no llega al backend');
  });
}
