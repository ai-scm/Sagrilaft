import { Duration, RemovalPolicy, Stack } from 'aws-cdk-lib';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecr from 'aws-cdk-lib/aws-ecr';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as elbv2 from 'aws-cdk-lib/aws-elasticloadbalancingv2';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as sns from 'aws-cdk-lib/aws-sns';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
import * as ssm from 'aws-cdk-lib/aws-ssm';
import { Construct } from 'constructs';

import { SAGRILAFT_DB_NAME } from '../deployment-constants';
import { nombre, ruta, rutaAplicacion } from '../nomenclatura';
import { arnRolBedrock, espacioPrivado } from './config-parameters';

export interface EcsFargateProps {
  readonly ambiente: string;
  readonly imageTag: string;
  readonly migrationImageTag: string;
  readonly desiredCount: number;
  readonly backendMaxCapacity: number;
  readonly vpc: ec2.Vpc;
  readonly serviceSubnetType: ec2.SubnetType;
  readonly securityGroup: ec2.SecurityGroup;
  readonly bucket: s3.Bucket;
  readonly db: rds.DatabaseInstance;
  readonly alertasTopic: sns.Topic;
  readonly backendRepo: ecr.Repository;
  readonly formularioPublicoRepo: ecr.Repository;
  readonly portalInternoRepo: ecr.Repository;
  readonly keycloakRepo: ecr.Repository;
  readonly dbSecret: secretsmanager.Secret;
  readonly appSecret: secretsmanager.Secret;
  readonly zohoSecret: secretsmanager.ISecret;
  readonly keycloakAdminSecret: secretsmanager.Secret;
  readonly smtpSecret: secretsmanager.Secret;
  readonly sagrilaftSecret: secretsmanager.Secret;
  readonly tusdatosSecret: secretsmanager.Secret;
  /** Tareas del trabajador de listas (0 en bootstrap). */
  readonly listasWorkerCount: number;
  readonly configParameterNames: string[];
  readonly configParameterNameByKey: Record<string, string>;
  readonly configParameterByKey: Record<string, ssm.IStringParameter>;
  readonly grantSecretsRead: (grantee: iam.IGrantable) => void;
  readonly grantEcrPull: (grantee: iam.IGrantable) => void;
}

interface AppService {
  readonly taskDefinition: ecs.FargateTaskDefinition;
  readonly service: ecs.FargateService;
  readonly targetGroup: elbv2.ApplicationTargetGroup;
  readonly logGroup: logs.LogGroup;
}

/**
 * ECS/Fargate productivo: cluster, task definitions, services y target groups.
 * Usa VPC, subnets y Security Groups de la red compartida.
 *
 * El ALB enruta directamente a estos services.
 */
export class EcsFargate extends Construct {
  public readonly cluster: ecs.Cluster;
  /** Grupo de logs de Container Insights, creado aquí para que nazca con sus etiquetas. */
  public readonly containerInsightsLogGroup: logs.LogGroup;
  public readonly executionRole: iam.Role;
  public readonly frontendTaskRole: iam.Role;
  public readonly portalTaskRole: iam.Role;
  public readonly backendTaskRole: iam.Role;
  public readonly keycloakTaskRole: iam.Role;
  public readonly migrationTaskDefinition: ecs.FargateTaskDefinition;
  public readonly migrationLogGroup: logs.LogGroup;
  public readonly frontend: AppService;
  public readonly portal: AppService;
  public readonly backend: AppService;
  public readonly keycloak: AppService;
  public readonly listasWorker: { readonly taskDefinition: ecs.FargateTaskDefinition; readonly service: ecs.FargateService; readonly logGroup: logs.LogGroup };

  constructor(scope: Construct, id: string, props: EcsFargateProps) {
    super(scope, id);

    // Container Insights guarda sus métricas en un grupo de logs con nombre fijo de AWS.
    // Si no existe, ECS lo crea solo y sin etiquetas. Creándolo aquí antes que el clúster,
    // ECS usa este, que ya nace con las etiquetas de Blend. Retención de 1 día: la misma
    // que AWS le pone cuando lo crea solo.
    this.containerInsightsLogGroup = new logs.LogGroup(this, 'ContainerInsightsLogGroup', {
      logGroupName: `/aws/ecs/containerinsights/${nombre(props.ambiente, 'ecs')}/performance`,
      retention: logs.RetentionDays.ONE_DAY,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    this.cluster = new ecs.Cluster(this, 'Cluster', {
      vpc: props.vpc,
      clusterName: nombre(props.ambiente, 'ecs'),
      containerInsightsV2: ecs.ContainerInsights.ENABLED,
      defaultCloudMapNamespace: {
        name: espacioPrivado(props.ambiente),
      },
    });
    this.cluster.node.addDependency(this.containerInsightsLogGroup);

    this.executionRole = this.buildExecutionRole(props);
    this.frontendTaskRole = this.buildFrontendRole('FrontendTaskRole', 'form', props);
    this.portalTaskRole = this.buildFrontendRole('PortalTaskRole', 'portal', props);
    this.backendTaskRole = this.buildBackendRole(props);
    this.keycloakTaskRole = this.buildKeycloakRole(props);

    const migration = this.buildMigrationTaskDefinition(props);
    this.migrationTaskDefinition = migration.taskDefinition;
    this.migrationLogGroup = migration.logGroup;

    this.backend = this.buildBackendService(props);
    this.keycloak = this.buildKeycloakService(props);
    this.frontend = this.buildFrontendService(props);
    this.portal = this.buildPortalService(props);
    this.listasWorker = this.buildListasWorkerService(props);
    this.nombrarPoliticasDeRoles(props);
  }

  /**
   * Cada rol tiene una política interna con sus permisos. CDK le pone un nombre propio
   * (`EcsFargate...DefaultPolicy1A2B`); aquí lleva el mismo nombre de su rol.
   */
  private nombrarPoliticasDeRoles(props: EcsFargateProps): void {
    const roles: Array<[iam.IRole, string]> = [
      [this.executionRole, 'ecs'],
      [this.frontendTaskRole, 'form'],
      [this.portalTaskRole, 'portal'],
      [this.backendTaskRole, 'api'],
      [this.keycloakTaskRole, 'auth'],
      [this.listasWorker.taskDefinition.taskRole, 'worker'],
    ];
    for (const [rol, componente] of roles) {
      const politica = rol.node.tryFindChild('DefaultPolicy') as iam.Policy | undefined;
      if (politica) (politica.node.defaultChild as iam.CfnPolicy).policyName = nombre(props.ambiente, componente);
    }
  }

  /**
   * Trabajador de consultas de listas: procesa las consultas admitidas (simulado o
   * externo/Tusdatos) por etapas. Sin puerto ni balanceador; comparte imagen, rol y
   * configuración con el backend, pero tiene su propio rol. Los turnos y concesiones
   * viven en PostgreSQL, así que un despliegue con dos tareas a la vez no duplica
   * lanzamientos.
   */
  private buildListasWorkerService(props: EcsFargateProps) {
    const logGroup = this.buildLogGroup('ListasWorkerLogGroup', props.ambiente, 'worker', logs.RetentionDays.ONE_MONTH);
    const taskDefinition = new ecs.FargateTaskDefinition(this, 'ListasWorkerTaskDefinition', {
      cpu: 256,
      memoryLimitMiB: 512,
      executionRole: this.executionRole,
      taskRole: this.buildListasWorkerRole(props),
      family: nombre(props.ambiente, 'worker'),
    });
    taskDefinition.addContainer('listas-worker', {
      image: ecs.ContainerImage.fromEcrRepository(props.backendRepo, props.imageTag),
      logging: ecs.LogDrivers.awsLogs({ logGroup, streamPrefix: 'listas-worker' }),
      environment: this.backendEnvironment(props, logGroup, { RUN_MODE: 'listas-worker' }),
      secrets: this.backendSecrets(props, 'ListasWorker'),
      command: [
        'sh',
        '-c',
        [
          'export DATABASE_URL="postgresql+psycopg://${DB_USER}:${DB_PASSWORD}@${DATABASE_HOST}:5432/${DATABASE_NAME}"',
          'exec python -m infrastructure.listas.trabajador_servicio',
        ].join('; '),
      ],
      stopTimeout: Duration.seconds(60),
    });
    const service = this.buildService('ListasWorkerService', 'worker', props, taskDefinition, props.listasWorkerCount, undefined);
    service.node.addDependency(props.db);
    return { taskDefinition, service, logGroup };
  }

  private buildBackendService(props: EcsFargateProps): AppService {
    const logGroup = this.buildLogGroup('BackendLogGroup', props.ambiente, 'api', logs.RetentionDays.ONE_MONTH);
    // 2 GB: con 1 GB los 4 workers ocupan ~62% en reposo, y cada subida de documento
    // (hasta 15 MB, leída a memoria y enviada a Bedrock) suma varias veces su tamaño.
    // Unas pocas subidas grandes simultáneas podían agotar la memoria y tumbar la copia
    // entera. El GB extra cuesta ~3,2 USD al mes por copia (decisión 2026-11-23).
    const taskDefinition = new ecs.FargateTaskDefinition(this, 'BackendTaskDefinition', {
      cpu: 512,
      memoryLimitMiB: 2048,
      executionRole: this.executionRole,
      taskRole: this.backendTaskRole,
      family: nombre(props.ambiente, 'api'),
    });

    const container = taskDefinition.addContainer('backend', {
      image: ecs.ContainerImage.fromEcrRepository(props.backendRepo, props.imageTag),
      logging: ecs.LogDrivers.awsLogs({ logGroup, streamPrefix: 'backend' }),
      environment: this.backendEnvironment(props, logGroup, { RUN_MODE: 'server' }),
      secrets: this.backendSecrets(props, 'Backend'),
      command: [
        'sh',
        '-c',
        [
          'export DATABASE_URL="postgresql+psycopg://${DB_USER}:${DB_PASSWORD}@${DATABASE_HOST}:5432/${DATABASE_NAME}"',
          'exec sh entrypoint.sh',
        ].join('; '),
      ],
      healthCheck: {
        command: ['CMD-SHELL', 'python -c "import urllib.request; urllib.request.urlopen(\'http://localhost:8000/health\')"'],
        interval: Duration.seconds(30),
        timeout: Duration.seconds(10),
        retries: 3,
        startPeriod: Duration.seconds(120),
      },
    });
    container.addPortMappings({ containerPort: 8000 });

    // El target group necesita 5 chequeos consecutivos exitosos cada 30s (~150s)
    // para marcar la tarea como "Healthy" (ver buildTargetGroup). Sin grace period,
    // ECS evalúa la salud desde el segundo 1 y el Circuit Breaker puede matar una
    // tarea sana antes de que el target group llegue a confirmarlo (encontrado
    // 2026-09-21 al redesplegar staging: el contenedor respondía 200 OK y de
    // todos modos fue terminado por el rollback).
    const targetGroup = this.buildTargetGroup('BackendTargetGroup', props, 'api', 8000, '/health');
    const service = this.buildService('BackendService', 'api', props, taskDefinition, props.desiredCount, undefined, {
      healthCheckGracePeriod: Duration.seconds(180),
    });
    service.attachToApplicationTargetGroup(targetGroup);
    service.node.addDependency(props.db);
    this.configureBackendAutoScaling(service, props);

    return { taskDefinition, service, targetGroup, logGroup };
  }

  /**
   * Auto Scaling solo para el backend: es el único servicio con carga variable real
   * (extracción con Bedrock, generación de PDF). Frontend/Portal son estáticos y
   * Keycloak no escala aquí por la complejidad de clustering entre nodos dinámicos.
   *
   * Se omite durante el bootstrap (desiredCount=0) para no interferir con el primer
   * despliegue sin tráfico, y si backendMaxCapacity no deja rango por encima de
   * desiredCount (autoscaling deshabilitado a propósito, ej. entornos de prueba).
   */
  private configureBackendAutoScaling(service: ecs.FargateService, props: EcsFargateProps): void {
    if (props.desiredCount === 0 || props.backendMaxCapacity <= props.desiredCount) {
      return;
    }

    const scaling = service.autoScaleTaskCount({
      minCapacity: props.desiredCount,
      maxCapacity: props.backendMaxCapacity,
    });

    scaling.scaleOnCpuUtilization('CpuScaling', {
      policyName: nombre(props.ambiente, 'api', 1),
      targetUtilizationPercent: 60,
      scaleInCooldown: Duration.seconds(300),
      scaleOutCooldown: Duration.seconds(60),
    });

    scaling.scaleOnMemoryUtilization('MemoryScaling', {
      policyName: nombre(props.ambiente, 'api', 2),
      targetUtilizationPercent: 70,
      scaleInCooldown: Duration.seconds(300),
      scaleOutCooldown: Duration.seconds(60),
    });

    // Con autoescalado, el número de copias lo decide el autoescalado (mínimo y
    // máximo arriba). Si la plantilla fija DesiredCount, CloudFormation lo vuelve a
    // aplicar en cada despliegue y apaga las copias que el autoescalado había
    // agregado (pasó en prod el 2026-11-18: 2 -> 1). Sin la propiedad, un servicio
    // existente conserva su número; uno nuevo arranca con 1, igual al mínimo.
    (service.node.defaultChild as ecs.CfnService).addPropertyDeletionOverride('DesiredCount');
  }

  private buildMigrationTaskDefinition(props: EcsFargateProps): { taskDefinition: ecs.FargateTaskDefinition; logGroup: logs.LogGroup } {
    const logGroup = this.buildLogGroup('MigrationLogGroup', props.ambiente, 'migration', logs.RetentionDays.ONE_MONTH);
    const taskDefinition = new ecs.FargateTaskDefinition(this, 'MigrationTaskDefinition', {
      cpu: 512,
      memoryLimitMiB: 1024,
      executionRole: this.executionRole,
      taskRole: this.backendTaskRole,
      family: nombre(props.ambiente, 'migration'),
    });

    taskDefinition.addContainer('migration', {
      image: ecs.ContainerImage.fromEcrRepository(props.backendRepo, props.migrationImageTag),
      logging: ecs.LogDrivers.awsLogs({ logGroup, streamPrefix: 'migration' }),
      environment: this.backendEnvironment(props, logGroup, {
        RUN_MODE: 'migrate',
        GIT_SHA: props.migrationImageTag,
      }),
      secrets: this.backendSecrets(props, 'Migration'),
      command: [
        'sh',
        '-c',
        [
          'export DATABASE_URL="postgresql+psycopg://${DB_USER}:${DB_PASSWORD}@${DATABASE_HOST}:5432/${DATABASE_NAME}"',
          'exec sh entrypoint.sh',
        ].join('; '),
      ],
    });

    taskDefinition.node.addDependency(props.db);
    return { taskDefinition, logGroup };
  }

  private buildKeycloakService(props: EcsFargateProps): AppService {
    const logGroup = this.buildLogGroup('KeycloakLogGroup', props.ambiente, 'auth', logs.RetentionDays.TWO_WEEKS);
    const taskDefinition = new ecs.FargateTaskDefinition(this, 'KeycloakTaskDefinition', {
      cpu: 512,
      memoryLimitMiB: 1024,
      executionRole: this.executionRole,
      taskRole: this.keycloakTaskRole,
      family: nombre(props.ambiente, 'auth'),
    });

    const container = taskDefinition.addContainer('keycloak', {
      image: ecs.ContainerImage.fromEcrRepository(props.keycloakRepo, props.imageTag),
      logging: ecs.LogDrivers.awsLogs({ logGroup, streamPrefix: 'keycloak' }),
      command: ['start', '--import-realm'],
      environment: {
        KC_DB: 'postgres',
        KC_DB_URL: `jdbc:postgresql://${props.db.dbInstanceEndpointAddress}:5432/${SAGRILAFT_DB_NAME}`,
        KC_PROXY_HEADERS: 'xforwarded',
        KC_HTTP_ENABLED: 'true',
        KC_HOSTNAME_STRICT: 'false',
      },
      secrets: {
        KEYCLOAK_ADMIN: ecs.Secret.fromSecretsManager(props.keycloakAdminSecret, 'username'),
        KEYCLOAK_ADMIN_PASSWORD: ecs.Secret.fromSecretsManager(props.keycloakAdminSecret, 'password'),
        KC_HOSTNAME: this.ssmSecret('KEYCLOAK_HOSTNAME', props),
        KC_DB_USERNAME: ecs.Secret.fromSecretsManager(props.dbSecret, 'username'),
        KC_DB_PASSWORD: ecs.Secret.fromSecretsManager(props.dbSecret, 'password'),
      },
      healthCheck: {
        command: ['CMD-SHELL', 'bash -ec "</dev/tcp/127.0.0.1/8080"'],
        interval: Duration.seconds(30),
        timeout: Duration.seconds(10),
        retries: 10,
        startPeriod: Duration.seconds(180),
      },
    });
    container.addPortMappings({ containerPort: 8080 });

    const targetGroup = this.buildTargetGroup('KeycloakTargetGroup', props, 'auth', 8080, '/');
    const service = this.buildService('KeycloakService', 'auth', props, taskDefinition, props.desiredCount, 'auth', {
      healthCheckGracePeriod: Duration.seconds(300),
    });
    service.attachToApplicationTargetGroup(targetGroup);
    service.node.addDependency(props.db);

    return { taskDefinition, service, targetGroup, logGroup };
  }

  private buildFrontendService(props: EcsFargateProps): AppService {
    return this.buildStaticFrontendService({
      idPrefix: 'Frontend',
      serviceName: 'frontend',
      componente: 'form',
      repo: props.formularioPublicoRepo,
      taskRole: this.frontendTaskRole,
      props,
    });
  }

  private buildPortalService(props: EcsFargateProps): AppService {
    return this.buildStaticFrontendService({
      idPrefix: 'Portal',
      serviceName: 'portal',
      componente: 'portal',
      repo: props.portalInternoRepo,
      taskRole: this.portalTaskRole,
      props,
    });
  }

  private buildStaticFrontendService(input: {
    readonly idPrefix: string;
    readonly serviceName: string;
    /** Componente de la política de nombres de Blend (form, portal). */
    readonly componente: string;
    readonly repo: ecr.Repository;
    readonly taskRole: iam.Role;
    readonly props: EcsFargateProps;
  }): AppService {
    const { idPrefix, serviceName, componente, repo, taskRole, props } = input;
    const logGroup = this.buildLogGroup(`${idPrefix}LogGroup`, props.ambiente, componente, logs.RetentionDays.TWO_WEEKS);
    const taskDefinition = new ecs.FargateTaskDefinition(this, `${idPrefix}TaskDefinition`, {
      cpu: 256,
      memoryLimitMiB: 512,
      executionRole: this.executionRole,
      taskRole,
      family: nombre(props.ambiente, componente),
    });

    const container = taskDefinition.addContainer(serviceName, {
      image: ecs.ContainerImage.fromEcrRepository(repo, props.imageTag),
      logging: ecs.LogDrivers.awsLogs({ logGroup, streamPrefix: serviceName }),
      healthCheck: {
        command: ['CMD-SHELL', 'wget -qO- http://localhost:8080/ >/dev/null || exit 1'],
        interval: Duration.seconds(30),
        timeout: Duration.seconds(10),
        retries: 3,
        startPeriod: Duration.seconds(30),
      },
    });
    container.addPortMappings({ containerPort: 8080 });

    // 180s no fue suficiente en la práctica: se observó una tarea sana con 3/5
    // chequeos ELB exitosos (~131s de vida) terminada por el Circuit Breaker antes
    // de completar los 5 consecutivos (~150s) que exige el target group. Se sube a
    // 300s (mismo valor ya probado exitosamente en Keycloak) para dar margen real.
    const targetGroup = this.buildTargetGroup(`${idPrefix}TargetGroup`, props, componente, 8080, '/');
    const service = this.buildService(`${idPrefix}Service`, componente, props, taskDefinition, props.desiredCount, undefined, {
      healthCheckGracePeriod: Duration.seconds(300),
    });
    service.attachToApplicationTargetGroup(targetGroup);

    return { taskDefinition, service, targetGroup, logGroup };
  }

  private buildService(
    id: string,
    componente: string,
    props: EcsFargateProps,
    taskDefinition: ecs.FargateTaskDefinition,
    desiredCount: number,
    cloudMapName: string | undefined,
    options: { readonly healthCheckGracePeriod?: Duration } = {},
  ): ecs.FargateService {
    return new ecs.FargateService(this, id, {
      serviceName: nombre(props.ambiente, componente),
      cluster: this.cluster,
      taskDefinition,
      desiredCount,
      assignPublicIp: false,
      securityGroups: [props.securityGroup],
      vpcSubnets: { subnetType: props.serviceSubnetType },
      healthCheckGracePeriod: options.healthCheckGracePeriod,
      minHealthyPercent: 100,
      maxHealthyPercent: 200,
      enableExecuteCommand: true,
      // Las tareas heredan las etiquetas del servicio (App, Env, Component...): sin esto,
      // el costo de Fargate no aparece en Cost Explorer al filtrar por App=SAGRILAFT.
      propagateTags: ecs.PropagatedTagSource.SERVICE,
      circuitBreaker: { rollback: true },
      cloudMapOptions: cloudMapName ? { name: cloudMapName } : undefined,
    });
  }

  private backendEnvironment(
    props: EcsFargateProps,
    logGroup: logs.LogGroup,
    extra: Record<string, string> = {},
  ): Record<string, string> {
    const dbEndpoint = props.db.dbInstanceEndpointAddress;
    return {
      UPLOAD_DIR: '/app/uploads',
      DATABASE_HOST: dbEndpoint,
      DATABASE_NAME: SAGRILAFT_DB_NAME,
      KEYCLOAK_DB_URL: `jdbc:postgresql://${dbEndpoint}:5432/${SAGRILAFT_DB_NAME}`,
      SNS_TOPIC_ARN: props.alertasTopic.topicArn,
      CW_LOG_GROUP_BACKEND: logGroup.logGroupName,
      MAX_UPLOAD_SIZE_MB: '15',
      GIT_SHA: props.imageTag,
      ...extra,
    };
  }

  private backendSecrets(props: EcsFargateProps, idPrefix: string): Record<string, ecs.Secret> {
    return {
      APP_ENV: this.ssmSecret('APP_ENV', props, idPrefix),
      AWS_REGION: this.ssmSecret('AWS_REGION', props, idPrefix),
      FRONTEND_URL: this.ssmSecret('FRONTEND_URL', props, idPrefix),
      PORTAL_INTERNO_URL: this.ssmSecret('PORTAL_INTERNO_URL', props, idPrefix),
      STORAGE_BACKEND: this.ssmSecret('STORAGE_BACKEND', props, idPrefix),
      S3_BUCKET: this.ssmSecret('S3_BUCKET', props, idPrefix),
      BEDROCK_MODEL_ID: this.ssmSecret('BEDROCK_MODEL_ID', props, idPrefix),
      BEDROCK_ROLE_ARN: this.ssmSecret('BEDROCK_ROLE_ARN', props, idPrefix),
      BEDROCK_MAX_TOKENS: this.ssmSecret('BEDROCK_MAX_TOKENS', props, idPrefix),
      BEDROCK_TEMPERATURE: this.ssmSecret('BEDROCK_TEMPERATURE', props, idPrefix),
      BEDROCK_CONNECT_TIMEOUT_SECONDS: this.ssmSecret('BEDROCK_CONNECT_TIMEOUT_SECONDS', props, idPrefix),
      BEDROCK_READ_TIMEOUT_SECONDS: this.ssmSecret('BEDROCK_READ_TIMEOUT_SECONDS', props, idPrefix),
      BEDROCK_MAX_ATTEMPTS: this.ssmSecret('BEDROCK_MAX_ATTEMPTS', props, idPrefix),
      BEDROCK_PDF_MAX_PAGES: this.ssmSecret('BEDROCK_PDF_MAX_PAGES', props, idPrefix),
      BEDROCK_DEFAULT_CONFIDENCE: this.ssmSecret('BEDROCK_DEFAULT_CONFIDENCE', props, idPrefix),
      BEDROCK_RESPONSE_LOG_CHARS: this.ssmSecret('BEDROCK_RESPONSE_LOG_CHARS', props, idPrefix),
      UVICORN_WORKERS: this.ssmSecret('UVICORN_WORKERS', props, idPrefix),
      TRUSTED_PROXY_IPS: this.ssmSecret('TRUSTED_PROXY_IPS', props, idPrefix),
      PROVEEDOR_LISTAS_CAUTELA: this.ssmSecret('PROVEEDOR_LISTAS_CAUTELA', props, idPrefix),
      SAGRILAFT_API_URL: this.ssmSecret('SAGRILAFT_API_URL', props, idPrefix),
      LISTAS_CUSTODIA_BACKEND: this.ssmSecret('LISTAS_CUSTODIA_BACKEND', props, idPrefix),
      LISTAS_CUSTODIA_S3_PREFIJO: this.ssmSecret('LISTAS_CUSTODIA_S3_PREFIJO', props, idPrefix),
      LISTAS_TUSDATOS_URL: this.ssmSecret('LISTAS_TUSDATOS_URL', props, idPrefix),
      KEYCLOAK_URL: this.ssmSecret('KEYCLOAK_URL', props, idPrefix),
      KEYCLOAK_REALM: this.ssmSecret('KEYCLOAK_REALM', props, idPrefix),
      KEYCLOAK_CLIENT_ID: this.ssmSecret('KEYCLOAK_CLIENT_ID', props, idPrefix),
      KEYCLOAK_ISSUER_URL: this.ssmSecret('KEYCLOAK_ISSUER_URL', props, idPrefix),
      SMTP_HOST: this.ssmSecret('SMTP_HOST', props, idPrefix),
      SMTP_PORT: this.ssmSecret('SMTP_PORT', props, idPrefix),
      SMTP_FROM: this.ssmSecret('SMTP_FROM', props, idPrefix),
      SMTP_REPLY_TO: this.ssmSecret('SMTP_REPLY_TO', props, idPrefix),
      SES_EMAIL_ORIGEN: this.ssmSecret('SES_EMAIL_ORIGEN', props, idPrefix),
      SES_NOTIFICACIONES_ENABLED: this.ssmSecret('SES_NOTIFICACIONES_ENABLED', props, idPrefix),
      ALERTAS_EMAIL_DESTINATARIO: this.ssmSecret('ALERTAS_EMAIL_DESTINATARIO', props, idPrefix),
      SNS_NOTIFICACIONES_ENABLED: this.ssmSecret('SNS_NOTIFICACIONES_ENABLED', props, idPrefix),
      ZOHO_REDIRECT_URI: this.ssmSecret('ZOHO_REDIRECT_URI', props, idPrefix),
      ZOHO_WEBHOOK_SIGNATURE_HEADER: this.ssmSecret('ZOHO_WEBHOOK_SIGNATURE_HEADER', props, idPrefix),
      ZOHO_SIGN_TESTING: this.ssmSecret('ZOHO_SIGN_TESTING', props, idPrefix),
      ZOHO_REFRESH_MARGIN_SECONDS: this.ssmSecret('ZOHO_REFRESH_MARGIN_SECONDS', props, idPrefix),
      ZOHO_TOKEN_EXPIRATION_DEFAULT_SECONDS: this.ssmSecret('ZOHO_TOKEN_EXPIRATION_DEFAULT_SECONDS', props, idPrefix),
      ZOHO_HTTP_MAX_ATTEMPTS: this.ssmSecret('ZOHO_HTTP_MAX_ATTEMPTS', props, idPrefix),
      ZOHO_HTTP_INITIAL_RETRY_WAIT_SECONDS: this.ssmSecret('ZOHO_HTTP_INITIAL_RETRY_WAIT_SECONDS', props, idPrefix),
      ZOHO_HTTP_BACKOFF_FACTOR: this.ssmSecret('ZOHO_HTTP_BACKOFF_FACTOR', props, idPrefix),
      ZOHO_TOKEN_TIMEOUT_SECONDS: this.ssmSecret('ZOHO_TOKEN_TIMEOUT_SECONDS', props, idPrefix),
      ZOHO_STATUS_TIMEOUT_SECONDS: this.ssmSecret('ZOHO_STATUS_TIMEOUT_SECONDS', props, idPrefix),
      ZOHO_CANCEL_TIMEOUT_SECONDS: this.ssmSecret('ZOHO_CANCEL_TIMEOUT_SECONDS', props, idPrefix),
      ZOHO_CREATE_REQUEST_TIMEOUT_SECONDS: this.ssmSecret('ZOHO_CREATE_REQUEST_TIMEOUT_SECONDS', props, idPrefix),
      ZOHO_SUBMIT_REQUEST_TIMEOUT_SECONDS: this.ssmSecret('ZOHO_SUBMIT_REQUEST_TIMEOUT_SECONDS', props, idPrefix),
      ZOHO_DOWNLOAD_TIMEOUT_SECONDS: this.ssmSecret('ZOHO_DOWNLOAD_TIMEOUT_SECONDS', props, idPrefix),
      ZOHO_SIGN_REQUEST_EXPIRATION_DAYS: this.ssmSecret('ZOHO_SIGN_REQUEST_EXPIRATION_DAYS', props, idPrefix),
      SECRET_KEY: ecs.Secret.fromSecretsManager(props.appSecret, 'secret_key'),
      DB_USER: ecs.Secret.fromSecretsManager(props.dbSecret, 'username'),
      DB_PASSWORD: ecs.Secret.fromSecretsManager(props.dbSecret, 'password'),
      KEYCLOAK_DB_USER: ecs.Secret.fromSecretsManager(props.dbSecret, 'username'),
      KEYCLOAK_DB_PASSWORD: ecs.Secret.fromSecretsManager(props.dbSecret, 'password'),
      ZOHO_CLIENT_ID: ecs.Secret.fromSecretsManager(props.zohoSecret, 'client_id'),
      ZOHO_CLIENT_SECRET: ecs.Secret.fromSecretsManager(props.zohoSecret, 'client_secret'),
      ZOHO_REFRESH_TOKEN: ecs.Secret.fromSecretsManager(props.zohoSecret, 'refresh_token'),
      ZOHO_WEBHOOK_SECRET: ecs.Secret.fromSecretsManager(props.zohoSecret, 'webhook_secret'),
      SMTP_USER: ecs.Secret.fromSecretsManager(props.smtpSecret, 'username'),
      SMTP_PASSWORD: ecs.Secret.fromSecretsManager(props.smtpSecret, 'password'),
      SAGRILAFT_API_KEY: ecs.Secret.fromSecretsManager(props.sagrilaftSecret, 'api_key'),
      LISTAS_TUSDATOS_TOKEN: ecs.Secret.fromSecretsManager(props.tusdatosSecret, 'token'),
      LISTAS_TUSDATOS_USUARIO: ecs.Secret.fromSecretsManager(props.tusdatosSecret, 'usuario'),
      LISTAS_TUSDATOS_CLAVE: ecs.Secret.fromSecretsManager(props.tusdatosSecret, 'clave'),
    };
  }

  private buildExecutionRole(props: EcsFargateProps): iam.Role {
    const role = new iam.Role(this, 'TaskExecutionRole', {
      roleName: nombre(props.ambiente, 'ecs'),
      assumedBy: new iam.ServicePrincipal('ecs-tasks.amazonaws.com'),
      managedPolicies: [
        iam.ManagedPolicy.fromAwsManagedPolicyName('service-role/AmazonECSTaskExecutionRolePolicy'),
      ],
    });

    props.grantEcrPull(role);
    props.grantSecretsRead(role);
    this.grantParameterRead(role, props.ambiente);

    return role;
  }

  private buildFrontendRole(id: string, componente: string, props: EcsFargateProps): iam.Role {
    const role = this.buildTaskRole(id, nombre(props.ambiente, componente));
    this.grantParameterRead(role, props.ambiente);
    return role;
  }

  private buildBackendRole(props: EcsFargateProps): iam.Role {
    const role = this.buildTaskRole('BackendTaskRole', nombre(props.ambiente, 'api'));

    role.addToPolicy(new iam.PolicyStatement({
      sid: 'EcsExec',
      effect: iam.Effect.ALLOW,
      actions: [
        'ssmmessages:CreateControlChannel',
        'ssmmessages:CreateDataChannel',
        'ssmmessages:OpenControlChannel',
        'ssmmessages:OpenDataChannel',
      ],
      resources: ['*'],
    }));

    props.bucket.grantReadWrite(role);
    props.grantSecretsRead(role);
    this.grantParameterRead(role, props.ambiente);

    role.addToPolicy(new iam.PolicyStatement({
      sid: 'Ses',
      effect: iam.Effect.ALLOW,
      actions: ['ses:SendRawEmail', 'ses:SendEmail'],
      resources: ['*'],
    }));

    props.alertasTopic.grantPublish(role);
    role.addToPolicy(new iam.PolicyStatement({
      sid: 'SnsHealthCheck',
      effect: iam.Effect.ALLOW,
      actions: ['sns:GetTopicAttributes'],
      resources: [props.alertasTopic.topicArn],
    }));

    // Bedrock solo a través del rol de Bedrock (lo crea Cloud, limitado al modelo aprobado).
    // El backend no tiene permisos propios de Bedrock: si alguien entra al contenedor,
    // no puede usar otros modelos.
    role.addToPolicy(new iam.PolicyStatement({
      sid: 'AsumirRolBedrock',
      effect: iam.Effect.ALLOW,
      actions: ['sts:AssumeRole'],
      resources: [arnRolBedrock(props.ambiente)],
    }));

    role.addToPolicy(new iam.PolicyStatement({
      sid: 'CloudWatchMetrics',
      effect: iam.Effect.ALLOW,
      actions: ['cloudwatch:PutMetricData'],
      resources: ['*'],
      conditions: {
        StringEquals: { 'cloudwatch:namespace': 'SAGRILAFT' },
      },
    }));

    return role;
  }

  private buildKeycloakRole(props: EcsFargateProps): iam.Role {
    const role = this.buildTaskRole('KeycloakTaskRole', nombre(props.ambiente, 'auth'));
    props.dbSecret.grantRead(role);
    props.keycloakAdminSecret.grantRead(role);
    this.grantParameterRead(role, props.ambiente);
    return role;
  }

  /**
   * Rol mínimo del trabajador de listas: solo la custodia en S3 (informes y PDF del
   * proveedor bajo listas/custodia/). Secretos y parámetros los inyecta el rol de
   * ejecución; las métricas salen por los logs (EMF). ECS Exec añade sus permisos.
   */
  private buildListasWorkerRole(props: EcsFargateProps): iam.Role {
    const role = this.buildTaskRole('ListasWorkerTaskRole', nombre(props.ambiente, 'worker'));
    props.bucket.grantReadWrite(role, 'listas/custodia/*');
    return role;
  }

  private buildTaskRole(id: string, roleName: string): iam.Role {
    return new iam.Role(this, id, {
      roleName,
      assumedBy: new iam.ServicePrincipal('ecs-tasks.amazonaws.com'),
    });
  }

  private buildLogGroup(id: string, ambiente: string, componente: string, retention: logs.RetentionDays): logs.LogGroup {
    return new logs.LogGroup(this, id, {
      logGroupName: ruta(ambiente, componente),
      retention,
      removalPolicy: RemovalPolicy.DESTROY,
    });
  }

  private buildTargetGroup(
    id: string,
    props: EcsFargateProps,
    componente: string,
    port: number,
    healthPath: string,
  ): elbv2.ApplicationTargetGroup {
    return new elbv2.ApplicationTargetGroup(this, id, {
      vpc: props.vpc,
      targetType: elbv2.TargetType.IP,
      protocol: elbv2.ApplicationProtocol.HTTP,
      port,
      targetGroupName: nombre(props.ambiente, componente),
      deregistrationDelay: Duration.seconds(30),
      healthCheck: {
        path: healthPath,
        healthyHttpCodes: '200-399',
      },
    });
  }

  private ssmSecret(key: string, props: EcsFargateProps, idPrefix = ''): ecs.Secret {
    const parameter = props.configParameterByKey[key];
    if (!parameter) {
      throw new Error(`Parametro SSM no encontrado para ${key}`);
    }

    return new ParametroSsm(parameter.parameterArn);
  }

  /**
   * Lectura de la configuración del ambiente con un solo permiso por ruta
   * (`/bld/<ambiente>/sagrilaft/*`). Listar los 50 parámetros uno por uno no cabía en la
   * política del rol, y CDK creaba políticas extra con nombres fuera del formato de Blend.
   */
  private grantParameterRead(role: iam.Role, ambiente: string): void {
    role.addToPolicy(new iam.PolicyStatement({
      sid: 'RuntimeConfigParameters',
      effect: iam.Effect.ALLOW,
      actions: ['ssm:GetParameter', 'ssm:GetParameters'],
      resources: [
        `arn:aws:ssm:${Stack.of(this).region}:${Stack.of(this).account}:parameter${rutaAplicacion(ambiente)}/*`,
      ],
    }));
  }

  private toId(key: string): string {
    return key.toLowerCase().replace(/_/g, '-');
  }
}

/**
 * Parámetro de SSM que se entrega a un contenedor sin agregar un permiso por parámetro.
 * El permiso lo da una sola vez grantParameterRead, por ruta.
 */
class ParametroSsm extends ecs.Secret {
  public readonly hasField = false;

  constructor(public readonly arn: string) {
    super();
  }

  public grantRead(grantee: iam.IGrantable): iam.Grant {
    return iam.Grant.drop(grantee, 'la lectura de parámetros se da por ruta en grantParameterRead');
  }
}
