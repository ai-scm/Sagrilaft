import { deepEqual, equal, notEqual, ok } from 'node:assert/strict';
import { test } from 'node:test';
import { App, CfnResource, Stack, TagManager } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import { COMPONENTES, PROYECTO_BLEND } from '../lib/etiquetas';
import { nombre, prefijo, ruta, rutaAplicacion, siglaAmbiente } from '../lib/nomenclatura';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

// Contexto equivalente al de staging/prod: certificado, zona DNS e identidad SES
// importados (compartidos con otros proyectos), NAT activo.
function synth(environment: string) {
  const app = new App({ context: {
    environment,
    imageTag: 'etiquetas-test',
    snsAlertasSub: 'pruebas@example.com',
    hostedZoneName: 'ia.blend360.com',
    certificateArn: 'arn:aws:acm:us-east-1:123456789012:certificate/00000000-0000-0000-0000-000000000000',
    habilitarNatEgress: 'true',
    zohoSecretYaExiste: environment === 'prod' ? 'true' : 'false',
  } });
  const stack = new SagrilaftStack(app, 'TestStack', {
    env: { account: '123456789012', region: 'us-east-1' },
  });
  // Sintetizar antes de recorrer el árbol: algunas políticas IAM se generan en la síntesis.
  const recursos = Template.fromStack(stack).toJSON().Resources as Record<string, any>;
  return { stack, recursos };
}

// CloudFormation usa lista [{Key, Value}] en casi todos los tipos y mapa en SSM.
function etiquetas(recurso: any): Record<string, string> {
  const tags = recurso.Properties?.Tags;
  if (!tags) return {};
  if (Array.isArray(tags)) return Object.fromEntries(tags.map((t: any) => [t.Key, t.Value]));
  return tags;
}

/** Recursos del stack separados según CDK los considere etiquetables o no. */
function clasificar(stack: Stack) {
  const cfn = stack.node.findAll().filter(CfnResource.isCfnResource) as CfnResource[];
  const id = (r: CfnResource) => stack.resolve(r.logicalId) as string;
  const etiquetable = (r: CfnResource) => TagManager.isTaggable(r) || TagManager.isTaggableV2(r);
  return {
    etiquetables: cfn.filter(etiquetable).map(r => ({ id: id(r), tipo: r.cfnResourceType })),
    noEtiquetables: cfn.filter(r => !etiquetable(r) && r.cfnResourceType !== 'AWS::CDK::Metadata')
      .map(r => ({ id: id(r), tipo: r.cfnResourceType })),
  };
}

// Tipos que no admiten etiquetas en la plantilla. Algunos (listeners, sus reglas y
// el ScalableTarget) reciben igual las etiquetas del stack que CloudFormation les
// copia al desplegar: Name del stack y Component=infra, nunca el de su parte. Si aparece un tipo nuevo, esta lista
// obliga a revisar si de verdad no admite etiquetas antes de aceptarlo.
const TIPOS_NO_ETIQUETABLES = [
  'AWS::ApplicationAutoScaling::ScalableTarget',
  'AWS::ApplicationAutoScaling::ScalingPolicy',
  'AWS::EC2::Route',
  'AWS::EC2::SecurityGroupIngress',
  'AWS::EC2::SubnetRouteTableAssociation',
  'AWS::EC2::VPCGatewayAttachment',
  'AWS::ElasticLoadBalancingV2::Listener',
  'AWS::ElasticLoadBalancingV2::ListenerRule',
  'AWS::IAM::ManagedPolicy',
  'AWS::IAM::Policy',
  // Filtros que cuentan firmas y correos fallidos en los registros del backend.
  // El tipo no tiene propiedad Tags en CloudFormation.
  'AWS::Logs::MetricFilter',
  'AWS::Route53::RecordSet',
  // Política del bucket de registros de acceso del ALB (permiso de escritura del
  // ALB y exigencia de TLS). El tipo no tiene propiedad Tags en CloudFormation.
  'AWS::S3::BucketPolicy',
  'AWS::SNS::Subscription',
  'AWS::SecretsManager::SecretTargetAttachment',
  'AWS::WAFv2::WebACLAssociation',
];

// Recursos compartidos con otros proyectos de la cuenta: el stack los importa y
// nunca debe crearlos (crearlos los convertiría en recursos de SAGRILAFT).
const TIPOS_COMPARTIDOS = [
  'AWS::CertificateManager::Certificate',
  'AWS::Route53::HostedZone',
  'AWS::SES::EmailIdentity',
  'AWS::SES::ConfigurationSet',
  'AWS::IAM::OIDCProvider',
  'Custom::AWSCDKOpenIdConnectProvider',
  'AWS::IAM::User',
  'AWS::IAM::Group',
];

test('el código de proyecto es el del Maestro de proyecto, con el formato de la política (Pxxxx)', () => {
  equal(PROYECTO_BLEND, 'P2680');
  ok(/^P[0-9]{4}$/.test(PROYECTO_BLEND));
});

for (const environment of ['staging', 'prod']) {
  const { stack, recursos } = synth(environment);
  const { etiquetables, noEtiquetables } = clasificar(stack);

  test(`${environment}: todo recurso que admite etiquetas lleva las etiquetas obligatorias de Blend`, () => {
    ok(etiquetables.length > 100, `se esperaban más de 100 recursos etiquetables, hay ${etiquetables.length}`);
    const formatoNombre = new RegExp(`^${prefijo(environment)}-[a-z]+(-[0-9]+)?$`);
    for (const { id, tipo } of etiquetables) {
      const t = etiquetas(recursos[id]);
      const contexto = `${id} (${tipo}) tiene ${JSON.stringify(t)}`;
      equal(t.Env, siglaAmbiente(environment), contexto);
      equal(t.Client, 'BLD', contexto);
      equal(t.App, 'SAGRILAFT', contexto);
      equal(t['BLEND:ProjectId'], PROYECTO_BLEND, contexto);
      equal(t.ManagedBy, 'cdk', contexto);
      ok((COMPONENTES as readonly string[]).includes(t.Component), contexto);
      ok(formatoNombre.test(t.Name), contexto);
      ok(t.Name.startsWith(nombre(environment, t.Component)), `el Name no coincide con el componente: ${contexto}`);
      notEqual(t.Component, 'infra', `infra es solo del stack: ${contexto}`);
      // Etiquetas viejas que la política de Blend reemplaza (App y Env).
      equal(t.Project, undefined, contexto);
      equal(t.Environment, undefined, contexto);
    }
  });

  test(`${environment}: solo quedan sin etiquetas los tipos que CloudFormation no permite etiquetar`, () => {
    const tipos = [...new Set(noEtiquetables.map(r => r.tipo))];
    for (const tipo of tipos) ok(TIPOS_NO_ETIQUETABLES.includes(tipo), `tipo sin etiquetas no previsto: ${tipo}`);
    for (const { id } of noEtiquetables) deepEqual(etiquetas(recursos[id]), {}, id);
  });

  test(`${environment}: la plantilla no tiene recursos fuera del inventario`, () => {
    const enArbol = new Set([...etiquetables, ...noEtiquetables].map(r => r.id));
    const sueltos = Object.entries(recursos)
      .filter(([id, r]) => r.Type !== 'AWS::CDK::Metadata' && !enArbol.has(id))
      .map(([id, r]) => `${id} (${r.Type})`);
    deepEqual(sueltos, []);
  });

  test(`${environment}: no crea ni etiqueta recursos compartidos con otros proyectos`, () => {
    const compartidos = Object.entries(recursos)
      .filter(([, r]) => TIPOS_COMPARTIDOS.includes(r.Type))
      .map(([id, r]) => `${id} (${r.Type})`);
    deepEqual(compartidos, [], 'certificado, zona DNS, identidad SES y credenciales de CI se importan, no se crean');
    // Los únicos roles del stack son los de las tareas ECS; los roles de CI y de
    // bootstrap de CDK son compartidos y viven fuera de este stack.
    const roles = Object.values(recursos).filter((r: any) => r.Type === 'AWS::IAM::Role');
    equal(roles.length, 6);
    for (const r of roles) {
      const principales = JSON.stringify(r.Properties.AssumeRolePolicyDocument.Statement.map((s: any) => s.Principal));
      equal(principales, JSON.stringify([{ Service: 'ecs-tasks.amazonaws.com' }]));
    }
    // Los registros DNS los crea Cloud en la zona compartida: el stack no crea ninguno.
    equal(Object.values(recursos).filter((x: any) => x.Type === 'AWS::Route53::RecordSet').length, 0);
  });

  test(`${environment}: cada bloque recibe su componente`, () => {
    const componentesDe = (prefijoId: string, excluir: string[] = []) => [...new Set(etiquetables
      .filter(r => r.id.startsWith(prefijoId) && !excluir.some(e => r.id.startsWith(e)))
      .map(r => etiquetas(recursos[r.id]).Component))];
    const esperado: Array<[string, string, string[]?]> = [
      ['NetworkingVpc', 'net'],
      ['NetworkingSgAlb', 'lb'],
      ['NetworkingSgEcs', 'ecs'],
      ['NetworkingSgRds', 'db'],
      ['Storage', 'storage'],
      ['SecretsDbSecret', 'db'],
      ['SecretsAppSecret', 'api'],
      ['SecretsKeycloakAdminSecret', 'auth'],
      ['SecretsSmtpCredentialsSecret', 'smtp'],
      ['SecretsSagrilaftCredentialsSecret', 'listas'],
      ['SecretsTusdatosCredentialsSecret', 'tusdatos'],
      ['Notifications', 'monitor'],
      ['ConfigParameterskeycloakhostnameParam', 'auth'],
      ['ConfigParameters', 'api', ['ConfigParameterskeycloakhostnameParam']],
      ['Database', 'db'],
      ['LbRegistrosAcceso', 'logs'],
      ['Lb', 'lb', ['LbRegistrosAcceso']],
      ['CortafuegosWeb', 'waf'],
      ['DashboardTecnico', 'monitor'],
      ['DashboardNegocio', 'monitor'],
      ['EcsFargateCluster', 'ecs'],
      ['EcsFargateTaskExecutionRole', 'ecs'],
      ['EcsFargateBackend', 'api'],
      ['EcsFargateFrontend', 'form'],
      ['EcsFargatePortal', 'portal'],
      ['EcsFargateKeycloak', 'auth'],
      ['EcsFargateListasWorker', 'worker'],
      ['EcsFargateMigration', 'migration'],
      ['EcrBackendRepo', 'api'],
      ['EcrFormularioPublicoRepo', 'form'],
      ['EcrPortalInternoRepo', 'portal'],
      ['EcrKeycloakRepo', 'auth'],
    ];
    for (const [prefijoId, componente, excluir] of esperado) {
      deepEqual(componentesDe(prefijoId, excluir), [componente], prefijoId);
    }
    // Zoho solo se crea donde no existe ya (en prod se importa y no es un recurso del stack).
    const zoho = componentesDe('SecretsZohoCredentialsSecret');
    deepEqual(zoho, environment === 'prod' ? [] : ['zoho']);
    // Cada alarma lleva el componente que vigila.
    for (const c of componentesDe('AlarmasCriticas')) ok(['api', 'form', 'portal', 'auth', 'db'].includes(c), c);
  });

  test(`${environment}: los nombres propios siguen la política de nombres de Blend`, () => {
    const de = (tipo: string, propiedad: string) => Object.values(recursos)
      .filter((r: any) => r.Type === tipo).map((r: any) => r.Properties[propiedad]).sort();
    deepEqual(de('AWS::ECS::Cluster', 'ClusterName'), [nombre(environment, 'ecs')]);
    deepEqual(de('AWS::ECR::Repository', 'RepositoryName'),
      ['api', 'auth', 'form', 'portal'].map(c => nombre(environment, c)));
    deepEqual(de('AWS::S3::Bucket', 'BucketName'), ['logs', 'storage'].map(c => nombre(environment, c)));
    deepEqual(de('AWS::RDS::DBInstance', 'DBInstanceIdentifier'), [nombre(environment, 'db')]);
    deepEqual(de('AWS::RDS::DBSubnetGroup', 'DBSubnetGroupName'), [nombre(environment, 'db')]);
    // Con grupo de subredes propio, la base debe seguir siendo privada (no pública).
    deepEqual(de('AWS::RDS::DBInstance', 'PubliclyAccessible'), [false]);
    deepEqual(de('AWS::ElasticLoadBalancingV2::LoadBalancer', 'Name'), [nombre(environment, 'lb')]);
    deepEqual(de('AWS::ElasticLoadBalancingV2::TargetGroup', 'Name'),
      ['api', 'auth', 'form', 'portal'].map(c => nombre(environment, c)));
    deepEqual(de('AWS::SNS::Topic', 'TopicName'), [nombre(environment, 'monitor')]);
    deepEqual(de('AWS::WAFv2::WebACL', 'Name'), [nombre(environment, 'waf')]);
    // El de Container Insights tiene nombre fijo de AWS; los demás, ruta de Blend.
    deepEqual(de('AWS::Logs::LogGroup', 'LogGroupName'), [
      `/aws/ecs/containerinsights/${nombre(environment, 'ecs')}/performance`,
      ...['api', 'auth', 'form', 'migration', 'portal', 'worker'].map(c => ruta(environment, c)),
    ]);
    deepEqual(de('AWS::ECS::TaskDefinition', 'Family'),
      ['api', 'auth', 'form', 'migration', 'portal', 'worker'].map(c => nombre(environment, c)));
    deepEqual(de('AWS::ECS::Service', 'ServiceName'),
      ['api', 'auth', 'form', 'portal', 'worker'].map(c => nombre(environment, c)));
    deepEqual(de('AWS::IAM::Role', 'RoleName'),
      ['api', 'auth', 'ecs', 'form', 'portal', 'worker'].map(c => nombre(environment, c)));
    deepEqual(de('AWS::CloudWatch::Dashboard', 'DashboardName'), [1, 2].map(n => nombre(environment, 'monitor', n)));
    // Piezas internas que CDK nombraba solo: también siguen el formato.
    deepEqual(de('AWS::ApplicationAutoScaling::ScalingPolicy', 'PolicyName'), [1, 2].map(n => nombre(environment, 'api', n)));
    deepEqual(de('AWS::Logs::MetricFilter', 'FilterName'), [1, 2].map(n => nombre(environment, 'api', n)));
    deepEqual(de('AWS::IAM::Policy', 'PolicyName'),
      ['api', 'auth', 'ecs', 'form', 'portal', 'worker'].map(c => nombre(environment, c)));
    // Sin políticas extra de CDK: los permisos de los parámetros caben en la política de cada rol.
    deepEqual(de('AWS::IAM::ManagedPolicy', 'ManagedPolicyName'), []);
    // El servicio de la red interna conserva el nombre corto: es parte de la dirección
    // auth.bld-<ambiente>-sagrilaft-ecs.local (excepción documentada en ETIQUETADO_AWS.md).
    deepEqual(de('AWS::ServiceDiscovery::Service', 'Name'), ['auth']);
    const secretos = environment === 'prod'
      ? ['api', 'auth', 'db', 'listas', 'smtp', 'tusdatos']
      : ['api', 'auth', 'db', 'listas', 'smtp', 'tusdatos', 'zoho'];
    deepEqual(de('AWS::SecretsManager::Secret', 'Name'), secretos.map(c => ruta(environment, c)));
    // Parámetros: un nivel más con la clave, en minúsculas, bajo la parte que los usa.
    const formatoParametro = new RegExp(`^${ruta(environment, '(api|auth)').replace(/\//g, '\\/')}/[a-z0-9_]+$`);
    for (const n of de('AWS::SSM::Parameter', 'Name')) ok(formatoParametro.test(n), n);
    // Alarmas: componente que vigilan más número, sin repetirse.
    const alarmas = de('AWS::CloudWatch::Alarm', 'AlarmName');
    equal(new Set(alarmas).size, alarmas.length);
    for (const n of alarmas) ok(new RegExp(`^${prefijo(environment)}-(api|form|portal|auth|db)-[0-9]+$`).test(n), n);
  });

  test(`${environment}: ningún Name se repite dentro de un mismo tipo de recurso`, () => {
    // Política de Blend: número consecutivo cuando hay varios del mismo tipo en un componente.
    const vistos = new Map<string, string>();
    for (const { id, tipo } of etiquetables) {
      const clave = `${tipo} ${etiquetas(recursos[id]).Name}`;
      ok(!vistos.has(clave), `${clave} repetido en ${id} y ${vistos.get(clave)}`);
      vistos.set(clave, id);
    }
    // Los parámetros del backend van numerados; el único de Keycloak no.
    const nombresParametro = Object.values(recursos).filter((r: any) => r.Type === 'AWS::SSM::Parameter')
      .map((r: any) => etiquetas(r).Name);
    ok(nombresParametro.includes(nombre(environment, 'api', 1)));
    ok(nombresParametro.includes(nombre(environment, 'auth')));
  });

  test(`${environment}: el stack lleva Name y las etiquetas de Blend`, () => {
    const t = stack.tags.tagValues();
    equal(t.Name, prefijo(environment));
    equal(t.Component, 'infra');
    equal(t.Env, siglaAmbiente(environment));
    equal(t.Client, 'BLD');
    equal(t.App, 'SAGRILAFT');
    equal(t['BLEND:ProjectId'], PROYECTO_BLEND);
    equal(t.ManagedBy, 'cdk');
  });

  test(`${environment}: el grupo de logs de Container Insights nace etiquetado y antes que el clúster`, () => {
    const [idGrupo, grupo] = Object.entries(recursos).find(([, r]: [string, any]) => r.Type === 'AWS::Logs::LogGroup'
      && r.Properties.LogGroupName === `/aws/ecs/containerinsights/${nombre(environment, 'ecs')}/performance`) as [string, any];
    equal(grupo.Properties.RetentionInDays, 1);
    equal(etiquetas(grupo).Component, 'ecs');
    equal(etiquetas(grupo).Name, nombre(environment, 'ecs'));
    const [, cluster] = Object.entries(recursos).find(([, r]: [string, any]) => r.Type === 'AWS::ECS::Cluster') as [string, any];
    // El nombre del grupo debe coincidir con el del clúster: así ECS usa este y no crea otro.
    equal(cluster.Properties.ClusterName, nombre(environment, 'ecs'));
    ok((cluster.DependsOn ?? []).includes(idGrupo), 'el clúster debe crearse después del grupo de logs');
  });

  test(`${environment}: la salida RuntimeConfigPrefix apunta a la ruta real de los parámetros`, () => {
    const salidas = Template.fromStack(stack).toJSON().Outputs as Record<string, any>;
    const prefijoParametros = salidas.RuntimeConfigPrefix.Value;
    equal(prefijoParametros, `${ruta(environment, 'api')}/`);
    // El script de despliegue le pega la clave del ambiente: ese parámetro tiene que existir.
    ok(Object.values(recursos).some((r: any) => r.Type === 'AWS::SSM::Parameter'
      && r.Properties.Name === `${prefijoParametros}app_env`));
  });

  test(`${environment}: los roles leen la configuración por ruta y solo la de su ambiente`, () => {
    const rutaPermitida = `parameter${rutaAplicacion(environment)}/*`;
    for (const politica of Object.values(recursos).filter((r: any) => r.Type === 'AWS::IAM::Policy') as any[]) {
      for (const bloque of politica.Properties.PolicyDocument.Statement) {
        const acciones = [bloque.Action].flat();
        if (!acciones.some((a: string) => a.startsWith('ssm:GetParameter'))) continue;
        const recursosBloque = JSON.stringify(bloque.Resource);
        ok(recursosBloque.includes(rutaPermitida), `${politica.Properties.PolicyName}: ${recursosBloque}`);
        ok(!recursosBloque.includes('parameter/*'), 'nunca todos los parámetros de la cuenta');
      }
    }
  });

  test(`${environment}: las subredes y sus tablas de rutas van numeradas, el NAT no`, () => {
    const nombres = (tipo: string) => Object.values(recursos).filter((r: any) => r.Type === tipo)
      .map((r: any) => etiquetas(r).Name).sort();
    const numeradas = [1, 2, 3, 4].map(n => nombre(environment, 'net', n));
    deepEqual(nombres('AWS::EC2::Subnet'), numeradas);
    deepEqual(nombres('AWS::EC2::RouteTable'), numeradas);
    deepEqual(nombres('AWS::EC2::NatGateway'), [nombre(environment, 'net')]);
    deepEqual(nombres('AWS::EC2::EIP'), [nombre(environment, 'net')]);
    deepEqual(nombres('AWS::EC2::VPC'), [nombre(environment, 'net')]);
  });

  test(`${environment}: los servicios ECS siguen propagando sus etiquetas a las tareas`, () => {
    const servicios = Object.values(recursos).filter((r: any) => r.Type === 'AWS::ECS::Service');
    equal(servicios.length, 5);
    for (const s of servicios) equal(s.Properties.PropagateTags, 'SERVICE');
  });
}
