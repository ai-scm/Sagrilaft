import * as cdk from 'aws-cdk-lib';
import { CfnOutput, Token } from 'aws-cdk-lib';
import * as acm from 'aws-cdk-lib/aws-certificatemanager';
import { Construct } from 'constructs';

import { Networking } from './constructs/networking';
import { Storage } from './constructs/storage';
import { Secrets } from './constructs/secrets';
import { Notifications } from './constructs/notifications';
import { Database } from './constructs/database';
import { LoadBalancer } from './constructs/load-balancer';
import { Ecr } from './constructs/ecr';
import { ConfigParameters } from './constructs/config-parameters';
import { EcsFargate } from './constructs/ecs-fargate';
import { CortafuegosWeb } from './constructs/cortafuegos-web';
import { ObservabilidadAlarmas } from './constructs/observabilidad-alarmas';
import { DashboardTecnico } from './constructs/dashboard-tecnico';
import { DashboardNegocio } from './constructs/dashboard-negocio';
import { DEFAULT_BEDROCK_MODEL_ID, SAGRILAFT_DB_NAME } from './deployment-constants';
import { etiquetarComponente, etiquetarNumerado, etiquetarSistema, etiquetarUnico, PROYECTO_PENDIENTE } from './etiquetas';
import { componenteDeParametro } from './constructs/config-parameters';
import { ruta } from './nomenclatura';

// ─────────────────────────────────────────────────────────────────────────────
// Dominios productivos actuales.
//
//   Formulario público : DEFAULT_DOMINIO          (ej: forms-sagrilaft.ia.blend360.com)
//   Portal interno     : DEFAULT_DOMINIO_PORTAL    (ej: sagrilaft.ia.blend360.com)
//   Autenticación      : DEFAULT_DOMINIO_KEYCLOAK  (ej: login-sagrilaft.ia.blend360.com)
//
// DNS y certificado (decisión 2026-12-19): la zona ia.blend360.com es compartida y vive en
// la cuenta de Cloud (874641912777). Este stack NO crea registros DNS: Cloud crea en esa zona
// un CNAME por dominio hacia la salida AlbDns. El certificado lo emite Cloud en la misma
// cuenta y región del stack, y entra por -c certificateArn (obligatorio en staging y prod).
//
// Para desplegar con los dominios reales:
//   npx cdk deploy \
//     -c hostedZoneName=ia.blend360.com \
//     -c certificateArn=<ARN del certificado en esta cuenta> \
//     -c domainName=forms-sagrilaft.ia.blend360.com \
//     -c portalDomainName=sagrilaft.ia.blend360.com \
//     -c keycloakDomainName=login-sagrilaft.ia.blend360.com \
//     -c sesEmailOrigen=no-reply-sagrilaft@ia.blend360.com \
//     -c smtpReplyTo=legal@blend360.com \
//     -c snsAlertasSub=equipo-interno@ia.blend360.com \
//     -c imageTag=<commit-sha> \
//     -c bedrockModelId=<model-id-o-inference-profile>
//
// Si el secreto de Zoho (/bld/<ambiente>/sagrilaft/zoho) ya fue creado manualmente por
// fuera de CDK (ej. credenciales reales de Zoho cargadas antes del primer
// bootstrap de prod), agregar:
//     -c zohoSecretYaExiste=true
// para que CDK lo IMPORTE en vez de intentar crearlo (evita AlreadyExists).
//
// La identidad de dominio SES ia.blend360.com la registra Cloud en cada cuenta, por fuera
// de este stack (con sus registros DKIM en la zona compartida). CDK NUNCA debe intentar
// crearla — solo se importa (falla con "AlreadyExists" si se intenta crear).
// ─────────────────────────────────────────────────────────────────────────────
const DEFAULT_HOSTED_ZONE = 'ia.blend360.com';
const DEFAULT_DOMINIO = 'forms-sagrilaft.ia.blend360.com';
const DEFAULT_DOMINIO_PORTAL = 'sagrilaft.ia.blend360.com';
const DEFAULT_DOMINIO_KEYCLOAK = 'login-sagrilaft.ia.blend360.com';

export class SagrilaftStack extends cdk.Stack {
  constructor(scope: Construct, constructId: string, props?: cdk.StackProps) {
    super(scope, constructId, props);

    // ── Parámetros de contexto ─────────────────────────────────────────────
    const ambiente = String(this.node.tryGetContext('environment') ?? 'prod');
    const hostedZoneName = String(this.node.tryGetContext('hostedZoneName') ?? DEFAULT_HOSTED_ZONE);
    const dominio = String(this.node.tryGetContext('domainName') ?? DEFAULT_DOMINIO);
    const dominioPortal = String(this.node.tryGetContext('portalDomainName') ?? DEFAULT_DOMINIO_PORTAL);
    const dominioKeycloak = String(this.node.tryGetContext('keycloakDomainName') ?? DEFAULT_DOMINIO_KEYCLOAK);
    const certArn = String(this.node.tryGetContext('certificateArn') ?? '');
    if (['staging', 'prod'].includes(ambiente)) {
      if (!certArn) {
        throw new Error(`El ambiente ${ambiente} requiere -c certificateArn: el certificado lo emite Cloud en esta cuenta (ver ETIQUETADO_AWS.md y la guía de despliegue).`);
      }
      // ACM no comparte certificados entre cuentas: el del balanceador debe ser de esta cuenta y región.
      const cuenta = Token.isUnresolved(this.account) ? '[0-9]{12}' : this.account;
      const region = Token.isUnresolved(this.region) ? '[a-z0-9-]+' : this.region;
      if (!new RegExp(`^arn:aws:acm:${region}:${cuenta}:certificate/[A-Za-z0-9-]+$`).test(certArn)) {
        throw new Error(`certificateArn debe ser un certificado de ACM de esta cuenta y región (${this.account}, ${this.region}): ${certArn}`);
      }
    }
    // true si el secreto de Zoho (/bld/<ambiente>/sagrilaft/zoho) ya fue creado manualmente
    // por fuera de CDK (ver Secrets construct) antes del primer deploy.
    const zohoSecretYaExiste = String(
      this.node.tryGetContext('zohoSecretYaExiste') ?? 'false',
    ).toLowerCase() === 'true';
    const defaultSesEmailOrigen = `no-reply-sagrilaft@${hostedZoneName}`;
    // Sin destinatario por defecto: los scripts pasan -c snsAlertasSub (ALERTAS_STAGING / ALERTAS_CORTE).
    const defaultAlertasEmailDestino = '';
    const sesEmailOrigen = String(this.node.tryGetContext('sesEmailOrigen') ?? defaultSesEmailOrigen);
    const smtpReplyTo = String(this.node.tryGetContext('smtpReplyTo') ?? 'legal@blend360.com');
    const snsAlertasSub = String(this.node.tryGetContext('snsAlertasSub') ?? defaultAlertasEmailDestino);
    if (['staging', 'prod'].includes(ambiente) && snsAlertasSub.trim() === '') {
      throw new Error('snsAlertasSub es obligatorio en staging/prod: sin destinatario las alertas no llegan.');
    }
    const imageTag = String(this.node.tryGetContext('imageTag') ?? '');
    // Omitirlo conserva bootstrap y despliegues existentes. Un override permite
    // preparar la migración sin cambiar las imágenes de los servicios.
    const migrationImageTag = String(this.node.tryGetContext('migrationImageTag') ?? (imageTag || 'dev'));
    const bedrockModelId = String(this.node.tryGetContext('bedrockModelId') ?? DEFAULT_BEDROCK_MODEL_ID);
    // Modalidad de listas. Valores nuevos (simulado/externo) y heredados (dummy/sagrilaft)
    // se guardan con el nombre heredado en PROVEEDOR_LISTAS_CAUTELA, que el backend traduce.
    // Por defecto: simulado en staging y deshabilitado en el resto (antes prod caía en
    // `sagrilaft` y el backend no arrancaba).
    const equivalenciasListas: Record<string, string> = {
      dummy: 'dummy', simulado: 'dummy', sagrilaft: 'sagrilaft', externo: 'sagrilaft', deshabilitado: 'deshabilitado',
    };
    const listasSolicitada = String(
      this.node.tryGetContext('proveedorListasCautela') ?? (ambiente === 'staging' ? 'dummy' : 'deshabilitado'),
    ).toLowerCase();
    const proveedorListasCautela = equivalenciasListas[listasSolicitada];
    if (!proveedorListasCautela) {
      throw new Error(`proveedorListasCautela desconocido: ${listasSolicitada}. Use deshabilitado, simulado (dummy) o externo (sagrilaft).`);
    }
    const sagrilaftApiUrl = String(this.node.tryGetContext('sagrilaftApiUrl') ?? '');
    // Zoho Sign en modo prueba (testing=true): documentos con marca de agua, sin validez legal
    // y sin gastar créditos. Por defecto, real solo en prod; -c zohoSignTesting=true lo mantiene
    // en prueba también allí mientras se terminan las validaciones.
    const zohoSignTestingRaw = String(
      this.node.tryGetContext('zohoSignTesting') ?? (ambiente === 'prod' ? 'false' : 'true'),
    ).toLowerCase();
    if (!['true', 'false'].includes(zohoSignTestingRaw)) {
      throw new Error(`zohoSignTesting invalido: ${zohoSignTestingRaw}. Use true o false.`);
    }
    // Tusdatos: producción usa HTTPS; el sandbox público (HTTP, sin créditos) solo fuera de prod.
    const tusdatosUrl = String(this.node.tryGetContext('tusdatosUrl') ?? 'https://dash-board.tusdatos.co').replace(/\/+$/, '');
    // Una copia por servicio: es lo que corre hoy en staging y producción (plan de
    // release). En picos, el backend sube hasta backendMaxCapacity (2 por defecto).
    const desiredCountRaw = String(this.node.tryGetContext('desiredCount') ?? '1');
    const desiredCount = Number.parseInt(desiredCountRaw, 10);
    const backendMaxCapacityRaw = String(this.node.tryGetContext('backendMaxCapacity') ?? '2');
    const backendMaxCapacity = Number.parseInt(backendMaxCapacityRaw, 10);
    const habilitarNatEgress = String(this.node.tryGetContext('habilitarNatEgress') ?? 'false').toLowerCase() === 'true';
    // Un trabajador de listas basta: los turnos y concesiones viven en PostgreSQL.
    // Con las listas deshabilitadas no hay nada que procesar: no se enciende.
    const listasWorkerPorDefecto = desiredCount > 0 && proveedorListasCautela !== 'deshabilitado' ? '1' : '0';
    const listasWorkerCountRaw = String(this.node.tryGetContext('listasWorkerCount') ?? listasWorkerPorDefecto);
    const listasWorkerCount = Number.parseInt(listasWorkerCountRaw, 10);
    if (!Number.isInteger(listasWorkerCount) || listasWorkerCount < 0 || listasWorkerCount > 2) {
      throw new Error(`listasWorkerCount invalido: ${listasWorkerCountRaw}. Use 0, 1 o 2.`);
    }

    if (['staging', 'prod'].includes(ambiente) && !imageTag) {
      throw new Error(`El ambiente ${ambiente} requiere -c imageTag=<commit-sha>. No usar latest en despliegues controlados.`);
    }
    if (['staging', 'prod'].includes(ambiente) && imageTag === 'latest') {
      throw new Error(`El ambiente ${ambiente} requiere imageTag de una release explicita, no latest.`);
    }
    if (!/^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$/.test(migrationImageTag)) {
      throw new Error('migrationImageTag invalido: use una etiqueta de imagen no vacia de hasta 128 caracteres.');
    }
    if (['staging', 'prod'].includes(ambiente) && migrationImageTag === 'latest') {
      throw new Error(`El ambiente ${ambiente} requiere migrationImageTag de una release explicita, no latest.`);
    }
    if (['staging', 'prod'].includes(ambiente) && !bedrockModelId) {
      throw new Error(`El ambiente ${ambiente} requiere -c bedrockModelId=<model-id-o-inference-profile>. No usar credenciales AWS personales.`);
    }
    if (ambiente === 'prod' && proveedorListasCautela === 'dummy') {
      throw new Error('El ambiente prod no permite -c proveedorListasCautela=dummy.');
    }
    if (!/^(https:\/\/[A-Za-z0-9.-]+|http:\/\/docs\.tusdatos\.co)$/.test(tusdatosUrl)) {
      throw new Error('tusdatosUrl invalida: use https://<host> o el sandbox http://docs.tusdatos.co, sin ruta.');
    }
    // Desde el 2026-11-30 producción admite el sandbox de Tusdatos (-c tusdatosUrl=http://docs.tusdatos.co)
    // para probar el flujo sin gastar créditos; el portal avisa que los resultados son de ejemplo.
    // Producción admite Tusdatos (externo) desde el 2026-11-27, pero sus scripts siguen con
    // `deshabilitado`: se enciende pasando -c proveedorListasCautela=externo al desplegar, con el
    // secreto /bld/prod/sagrilaft/tusdatos ya relleno. El simulador sigue prohibido.
    if (proveedorListasCautela === 'sagrilaft' && ['staging', 'prod'].includes(ambiente) && !habilitarNatEgress) {
      throw new Error(
        'La modalidad externa necesita salida a Internet para llegar a Tusdatos: use -c habilitarNatEgress=true.',
      );
    }
    if (!Number.isInteger(desiredCount) || desiredCount < 0) {
      throw new Error(`desiredCount invalido: ${desiredCountRaw}. Use 0 para bootstrap o 1+ para activar servicios.`);
    }
    if (!Number.isInteger(backendMaxCapacity) || backendMaxCapacity < desiredCount) {
      throw new Error(
        `backendMaxCapacity invalido: ${backendMaxCapacityRaw}. Debe ser un entero >= desiredCount (${desiredCount}).`,
      );
    }
    // Código del proyecto en el Maestro de proyecto (etiqueta BLEND:ProjectId de la política de Blend).
    const proyectoBlend = String(this.node.tryGetContext('blendProjectId') ?? PROYECTO_PENDIENTE);
    etiquetarSistema(this, ambiente, proyectoBlend);

    // ── Constructs ─────────────────────────────────────────────────────────
    const networking = new Networking(this, 'Networking', { ambiente, habilitarNatEgress });
    const storage = new Storage(this, 'Storage', { 
      ambiente,
      dominioPortal,
    });
    const secrets = new Secrets(this, 'Secrets', { ambiente, zohoSecretYaExiste });
    const notifications = new Notifications(this, 'Notifications', {
      ambiente,
      sesEmailOrigen,
      dominioSesVerificado: hostedZoneName || undefined,
      snsAlertasSub,
    });
    const ecrRepos = new Ecr(this, 'Ecr', { ambiente });
    const configParams = new ConfigParameters(this, 'ConfigParameters', {
      ambiente,
      dominio,
      dominioPortal,
      dominioKeycloak,
      s3BucketName: storage.bucket.bucketName,
      sesEmailOrigen,
      smtpReplyTo,
      alertasEmailDestino: snsAlertasSub,
      bedrockModelId,
      proveedorListasCautela,
      sagrilaftApiUrl,
      tusdatosUrl,
      zohoSignTesting: zohoSignTestingRaw === 'true',
      redesProxyConfiables: networking.vpc.vpcCidrBlock,
    });

    const database = new Database(this, 'Database', {
      vpc: networking.vpc,
      securityGroup: networking.sgRds,
      credentialsSecret: secrets.dbSecret,
      ambiente,
      subnetType: networking.ecsSubnetType,
    });

    const ecsFargate = new EcsFargate(this, 'EcsFargate', {
      ambiente,
      imageTag: imageTag || 'dev',
      migrationImageTag,
      desiredCount,
      backendMaxCapacity,
      vpc: networking.vpc,
      serviceSubnetType: networking.ecsSubnetType,
      securityGroup: networking.sgEcs,
      bucket: storage.bucket,
      db: database.instance,
      alertasTopic: notifications.alertasTopic,
      backendRepo: ecrRepos.backendRepo,
      formularioPublicoRepo: ecrRepos.formularioPublicoRepo,
      portalInternoRepo: ecrRepos.portalInternoRepo,
      keycloakRepo: ecrRepos.keycloakRepo,
      dbSecret: secrets.dbSecret,
      appSecret: secrets.appSecret,
      zohoSecret: secrets.zohoSecret,
      keycloakAdminSecret: secrets.keycloakAdminSecret,
      smtpSecret: secrets.smtpSecret,
      sagrilaftSecret: secrets.sagrilaftSecret,
      tusdatosSecret: secrets.tusdatosSecret,
      listasWorkerCount,
      configParameterNames: configParams.parameterNames,
      configParameterNameByKey: configParams.parameterNameByKey,
      configParameterByKey: configParams.parameterByKey,
      grantSecretsRead: (grantee) => secrets.grantReadAll(grantee),
      grantEcrPull: (grantee) => ecrRepos.grantPull(grantee),
    });

    // Staging y prod usan el certificado que emite Cloud (validado en la zona compartida).
    // Solo desarrollo crea uno propio, con validación por DNS manual.
    const certificado = certArn
      ? acm.Certificate.fromCertificateArn(this, 'Cert', certArn)
      : new acm.Certificate(this, 'Cert', {
        domainName: dominio,
        subjectAlternativeNames: [dominioPortal, dominioKeycloak],
        validation: acm.CertificateValidation.fromDns(),
      });

    const lb = new LoadBalancer(this, 'Lb', {
      ambiente,
      vpc: networking.vpc,
      securityGroup: networking.sgAlb,
      targetFormularioPublico: ecsFargate.frontend.targetGroup,
      targetPortalInterno: ecsFargate.portal.targetGroup,
      targetBackend: ecsFargate.backend.targetGroup,
      targetKeycloak: ecsFargate.keycloak.targetGroup,
      certificado,
      dominio,
      dominioPortal,
      dominioKeycloak,
    });

    const cortafuegos = new CortafuegosWeb(this, 'CortafuegosWeb', {
      arnBalanceadorCarga: lb.alb.loadBalancerArn,
      ambiente,
    });

    const alarmas = new ObservabilidadAlarmas(this, 'AlarmasCriticas', {
      balanceadorCarga: lb.alb,
      servicioBackend: ecsFargate.backend.service,
      topicAlertas: notifications.alertasTopic,
      ambiente,
      servicios: [
        { nombre: 'backend', componente: 'api', targetGroup: ecsFargate.backend.targetGroup },
        { nombre: 'formulario-publico', componente: 'form', targetGroup: ecsFargate.frontend.targetGroup },
        { nombre: 'portal-interno', componente: 'portal', targetGroup: ecsFargate.portal.targetGroup },
        { nombre: 'keycloak', componente: 'auth', targetGroup: ecsFargate.keycloak.targetGroup },
      ],
      baseDatos: database.instance,
      registrosBackend: ecsFargate.backend.logGroup,
    });

    const dashboardTecnico = new DashboardTecnico(this, 'DashboardTecnico', {
      balanceadorCarga: lb.alb,
      servicioBackend: ecsFargate.backend.service,
      servicioPortal: ecsFargate.portal.service,
      dbInstance: database.instance,
      ambiente,
    });

    const dashboardNegocio = new DashboardNegocio(this, 'DashboardNegocio', {
      ambiente,
    });

    // ── Etiquetas Component y Name de cada recurso (ver lib/etiquetas.ts) ──
    // Solo agrega etiquetas; no cambia ninguna otra propiedad de los recursos.
    etiquetarComponente(ambiente, 'net', networking);
    // Varias subredes del mismo tipo: llevan número (política de nombres de Blend).
    // Sus tablas de rutas viven dentro de cada subred y toman el mismo nombre.
    const subredes = [...networking.vpc.publicSubnets, ...networking.vpc.privateSubnets, ...networking.vpc.isolatedSubnets];
    subredes.forEach((subred, i) => etiquetarNumerado(ambiente, 'net', i + 1, subred));
    // El único NAT y su IP viven dentro de la subred pública 1, pero no son numerados.
    for (const hijo of networking.vpc.publicSubnets[0]?.node.children ?? []) {
      if (hijo.node.id === 'NATGateway' || hijo.node.id === 'EIP') etiquetarUnico(ambiente, 'net', hijo);
    }
    etiquetarComponente(ambiente, 'lb', networking.sgAlb);
    etiquetarComponente(ambiente, 'ecs', networking.sgEcs);
    etiquetarComponente(ambiente, 'db', networking.sgRds);
    etiquetarComponente(ambiente, 'storage', storage);
    // Cada secreto pertenece a la parte que lo usa (ruta /bld/<ambiente>/sagrilaft/<componente>).
    const secretosPorComponente = [
      ['db', secrets.dbSecret],
      ['api', secrets.appSecret],
      ['zoho', secrets.zohoSecret],
      ['auth', secrets.keycloakAdminSecret],
      ['smtp', secrets.smtpSecret],
      ['listas', secrets.sagrilaftSecret],
      ['tusdatos', secrets.tusdatosSecret],
    ] as const;
    for (const [componente, secreto] of secretosPorComponente) etiquetarComponente(ambiente, componente, secreto);
    etiquetarComponente(ambiente, 'monitor', notifications);
    // Varios parámetros en un mismo componente: Name numerado, en orden alfabético de la clave.
    // Su nombre real sigue siendo la ruta con la clave (/bld/<ambiente>/sagrilaft/api/app_env).
    const parametrosPorComponente = new Map<'api' | 'auth', string[]>();
    for (const clave of Object.keys(configParams.parameterByKey).sort()) {
      const componente = componenteDeParametro(clave);
      parametrosPorComponente.set(componente, [...(parametrosPorComponente.get(componente) ?? []), clave]);
    }
    for (const [componente, claves] of parametrosPorComponente) {
      claves.forEach((clave, i) => {
        const parametro = configParams.parameterByKey[clave];
        if (claves.length === 1) etiquetarComponente(ambiente, componente, parametro);
        else etiquetarNumerado(ambiente, componente, i + 1, parametro);
      });
    }
    etiquetarComponente(ambiente, 'db', database);
    etiquetarComponente(ambiente, 'lb', lb, certificado);
    etiquetarComponente(ambiente, 'logs', lb.registrosAcceso);
    etiquetarComponente(ambiente, 'waf', cortafuegos);
    // Las alarmas llevan además su propio nombre numerado (ver ObservabilidadAlarmas).
    etiquetarComponente(ambiente, 'monitor', alarmas);
    etiquetarNumerado(ambiente, 'monitor', 1, dashboardTecnico);
    etiquetarNumerado(ambiente, 'monitor', 2, dashboardNegocio);
    // Dentro de ECS: el cluster, el rol de ejecución compartido y Cloud Map son
    // plataforma; cada servicio lleva su propio componente, igual que su repositorio ECR.
    etiquetarComponente(ambiente, 'ecs', ecsFargate);
    const serviciosPorComponente = [
      ['api', ecsFargate.backend, ecrRepos.backendRepo],
      ['form', ecsFargate.frontend, ecrRepos.formularioPublicoRepo],
      ['portal', ecsFargate.portal, ecrRepos.portalInternoRepo],
      ['auth', ecsFargate.keycloak, ecrRepos.keycloakRepo],
    ] as const;
    for (const [componente, servicio, repositorio] of serviciosPorComponente) {
      etiquetarComponente(
        ambiente,
        componente,
        servicio.service,
        servicio.taskDefinition,
        servicio.taskDefinition.taskRole,
        servicio.logGroup,
        servicio.targetGroup,
        repositorio,
      );
    }
    etiquetarComponente(
      ambiente,
      'worker',
      ecsFargate.listasWorker.service,
      ecsFargate.listasWorker.taskDefinition,
      ecsFargate.listasWorker.taskDefinition.taskRole,
      ecsFargate.listasWorker.logGroup,
    );
    // La migración reutiliza el rol del backend, que conserva Component=api.
    etiquetarComponente(ambiente, 'migration', ecsFargate.migrationTaskDefinition, ecsFargate.migrationLogGroup);

    // ── Outputs ────────────────────────────────────────────────────────────
    new CfnOutput(this, 'AlbDns', { value: lb.alb.loadBalancerDnsName, description: 'DNS del ALB: destino de los CNAME que crea Cloud en la zona compartida' });
    new CfnOutput(this, 'HostedZoneName', { value: hostedZoneName || 'no-configurada', description: 'Zona compartida (cuenta de Cloud) donde Cloud crea un CNAME por dominio hacia AlbDns' });
    new CfnOutput(this, 'DominiosEsperados', { value: `${dominio}, ${dominioPortal}, ${dominioKeycloak}`, description: 'Hostnames que deben apuntar (CNAME) al ALB' });
    new CfnOutput(this, 'S3Bucket', { value: storage.bucket.bucketName, description: 'Nombre del bucket S3 para uploads' });
    new CfnOutput(this, 'RdsEndpoint', { value: database.instance.dbInstanceEndpointAddress, description: 'Host RDS PostgreSQL' });
    new CfnOutput(this, 'KeycloakDbName', { value: SAGRILAFT_DB_NAME, description: 'Base de datos RDS usada por Keycloak en ECS' });
    new CfnOutput(this, 'DbSecretArn', { value: secrets.dbSecret.secretArn, description: 'ARN del secreto con la contrasena de la BD' });
    new CfnOutput(this, 'AppSecretArn', { value: secrets.appSecret.secretArn, description: 'ARN del secreto SECRET_KEY de la aplicacion' });
    new CfnOutput(this, 'ZohoSecretArn', { value: secrets.zohoSecret.secretArn, description: 'ARN del secreto de credenciales Zoho' });
    new CfnOutput(this, 'SmtpSecretArn', { value: secrets.smtpSecret.secretArn, description: 'ARN del secreto de credenciales SMTP/SES' });
    new CfnOutput(this, 'TusdatosSecretArn', { value: secrets.tusdatosSecret.secretArn, description: 'ARN del secreto de Tusdatos (token, o usuario y clave del sandbox) para la modalidad externa de listas' });
    new CfnOutput(this, 'SagrilaftSecretArn', { value: secrets.sagrilaftSecret.secretArn, description: 'ARN del secreto de credenciales de la API de listas de cautela (tusdatos.co)' });
    new CfnOutput(this, 'KeycloakAdminSecretArn', { value: secrets.keycloakAdminSecret.secretArn, description: 'ARN del secreto admin de Keycloak' });
    new CfnOutput(this, 'RuntimeConfigPrefix', { value: `${ruta(ambiente, 'api')}/`, description: 'Prefijo SSM de la configuracion no sensible del backend (claves en minusculas, p. ej. app_env)' });
    new CfnOutput(this, 'BedrockModelId', { value: bedrockModelId, description: 'Modelo o inference profile Bedrock inyectado al backend desde SSM' });
    new CfnOutput(this, 'SnsAlertasTopicArn', { value: notifications.alertasTopic.topicArn, description: 'ARN del Topic SNS para alertas al equipo interno' });
    new CfnOutput(this, 'SesEmailOrigen', { value: sesEmailOrigen, description: 'Email autorizado como origen en SES' });
    new CfnOutput(this, 'EcrBackendUri', { value: ecrRepos.backendRepo.repositoryUri, description: 'URI del repositorio ECR Backend' });
    new CfnOutput(this, 'EcrFormularioPublicoUri', { value: ecrRepos.formularioPublicoRepo.repositoryUri, description: 'URI del repositorio ECR Formulario Publico' });
    new CfnOutput(this, 'EcrPortalInternoUri', { value: ecrRepos.portalInternoRepo.repositoryUri, description: 'URI del repositorio ECR Portal Interno' });
    new CfnOutput(this, 'EcrKeycloakUri', { value: ecrRepos.keycloakRepo.repositoryUri, description: 'URI del repositorio ECR Keycloak' });
    new CfnOutput(this, 'EcsClusterName', { value: ecsFargate.cluster.clusterName, description: 'Cluster ECS/Fargate productivo' });
    new CfnOutput(this, 'EcsDesiredCount', { value: String(desiredCount), description: 'Desired count configurado para servicios ECS' });
    new CfnOutput(this, 'EcsSecurityGroupId', { value: networking.sgEcs.securityGroupId, description: 'Security Group para servicios ECS Fargate' });
    new CfnOutput(this, 'EcsTaskExecutionRoleArn', { value: ecsFargate.executionRole.roleArn, description: 'Task Execution Role ECS para pull ECR, logs y secrets/SSM' });
    new CfnOutput(this, 'EcsBackendTaskRoleArn', { value: ecsFargate.backendTaskRole.roleArn, description: 'Task Role ECS para backend' });
    new CfnOutput(this, 'EcsFrontendServiceName', { value: ecsFargate.frontend.service.serviceName, description: 'Servicio ECS formulario publico conectado al ALB' });
    new CfnOutput(this, 'EcsPortalServiceName', { value: ecsFargate.portal.service.serviceName, description: 'Servicio ECS portal interno conectado al ALB' });
    new CfnOutput(this, 'EcsBackendServiceName', { value: ecsFargate.backend.service.serviceName, description: 'Servicio ECS backend' });
    new CfnOutput(this, 'EcsKeycloakServiceName', { value: ecsFargate.keycloak.service.serviceName, description: 'Servicio ECS Keycloak conectado al ALB' });
    new CfnOutput(this, 'EcsBackendTargetGroupArn', { value: ecsFargate.backend.targetGroup.targetGroupArn, description: 'Target Group ECS backend' });
    new CfnOutput(this, 'EcsMigrationTaskDefinitionArn', { value: ecsFargate.migrationTaskDefinition.taskDefinitionArn, description: 'Task Definition ECS para ejecutar migraciones Alembic puntuales' });
    new CfnOutput(this, 'EcsMigrationImageTag', { value: migrationImageTag, description: 'Tag efectivo de la imagen de migracion; no acredita su ejecucion' });
    new CfnOutput(this, 'EcsMigrationLogGroupName', { value: ecsFargate.migrationLogGroup.logGroupName, description: 'Log Group CloudWatch de migraciones Alembic' });
  }
}
