import { Construct } from 'constructs';
import { Duration, RemovalPolicy, Stack, StackProps } from 'aws-cdk-lib';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cw_actions from 'aws-cdk-lib/aws-cloudwatch-actions';
import * as codebuild from 'aws-cdk-lib/aws-codebuild';
import * as codepipeline from 'aws-cdk-lib/aws-codepipeline';
import * as actions from 'aws-cdk-lib/aws-codepipeline-actions';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as sns from 'aws-cdk-lib/aws-sns';
import * as subscriptions from 'aws-cdk-lib/aws-sns-subscriptions';

import { etiquetarComponente, etiquetarNumerado, etiquetarSistema, PROYECTO_BLEND } from './etiquetas';
import { nombre } from './nomenclatura';

/**
 * Nombres fijados por el ticket de la cuenta nueva (tmp/ticket-cuenta-nueva). Los roles,
 * el proyecto y el bucket deben llamarse exactamente así para que los permisos que crea
 * Cloud los cubran: el PassRole del bootstrap alcanza bld-prod-sagrilaft-*, el rol de
 * CodePipeline solo puede StartBuild sobre bld-prod-sagrilaft-build y los roles tienen
 * acceso S3 solo a bld-prod-sagrilaft-artifacts.
 */
const PROYECTO_CODEBUILD = 'bld-prod-sagrilaft-build';
const BUCKET_ARTEFACTOS = 'bld-prod-sagrilaft-artifacts';

export interface PipelineStackProps extends StackProps {
  /** Solo 'prod': el pipeline vive únicamente en la cuenta nueva. */
  readonly ambiente: string;
  /** ARN de la conexión con GitHub (repo ai-scm/Sagrilaft), aprobada por un admin de la org. */
  readonly githubConnectionArn: string;
  readonly githubOwner: string;
  readonly githubRepo: string;
  /** Rama que vigila el pipeline; un push a ella dispara una ejecución. */
  readonly githubBranch: string;
  /** Rol de CodePipeline que crea Cloud según el ticket; se importa por ARN, no se crea. */
  readonly codepipelineRoleArn: string;
  /** Rol de CodeBuild que crea Cloud según el ticket; se importa por ARN, no se crea. */
  readonly codebuildRoleArn: string;
  /** Canal técnico (pipeline y AWS): correo fijo, no cambia cuando cambien los de la app. */
  readonly alertasPipelineEmail: string;
  /** Canal de la aplicación (ALERTAS_CORTE): correo al que la fase desplegar suscribe el topic del stack de la app. */
  readonly alertasCorteEmail: string;
}

/**
 * PipelineStack: CI/CD de producción en la cuenta nueva con CodePipeline y CodeBuild.
 *
 * Un solo proyecto de CodeBuild (bld-prod-sagrilaft-build) que corre tres fases según la
 * variable FASE que le pasa cada acción: construir, desplegar y cerrar. La fase desplegar
 * reutiliza scripts/despliegue/deploy_release.py tal cual (candado, preparar, migración,
 * activar, validación manual); no rearma esos pasos.
 *
 * Los dos roles los crea Cloud (ticket) y aquí solo se importan por ARN (mutable: false),
 * así CDK no intenta modificarlos. Todos los permisos salen de las políticas del ticket.
 */
export class PipelineStack extends Stack {
  constructor(scope: Construct, id: string, props: PipelineStackProps) {
    super(scope, id, props);
    const { ambiente } = props;

    // Roles creados por Cloud: se importan, nunca se crean ni se modifican.
    const rolPipeline = iam.Role.fromRoleArn(this, 'RolCodePipeline', props.codepipelineRoleArn, { mutable: false });
    const rolCodeBuild = iam.Role.fromRoleArn(this, 'RolCodeBuild', props.codebuildRoleArn, { mutable: false });

    // Bucket de artefactos: cifrado S3 normal (sin KMS, decisión tomada), versionado
    // (los roles usan GetObjectVersion/GetBucketVersioning), privado y que no se borra.
    const artefactos = new s3.Bucket(this, 'Artefactos', {
      bucketName: BUCKET_ARTEFACTOS,
      versioned: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      enforceSSL: true,
      removalPolicy: RemovalPolicy.RETAIN,
    });

    // Un único proyecto, tres fases. Límite de 60 minutos: un cdk deploy lento no lo corta,
    // pero un cuelgue eterno sí. privileged: construye imágenes Docker en la fase construir.
    const proyecto = new codebuild.PipelineProject(this, 'ProyectoBuild', {
      projectName: PROYECTO_CODEBUILD,
      role: rolCodeBuild,
      timeout: Duration.minutes(60),
      buildSpec: codebuild.BuildSpec.fromSourceFilename('buildspec.yml'),
      environment: {
        buildImage: codebuild.LinuxBuildImage.STANDARD_7_0,
        privileged: true,
      },
      // Configuración fija y no secreta. Los secretos reales (BD, Zoho, etc.) los lee la
      // aplicación desde Secrets Manager en tiempo de ejecución, no el build.
      environmentVariables: {
        CUENTA_AWS: { value: this.account },
        AMBIENTE: { value: ambiente },
        // Correo del canal técnico (pipeline y AWS): fijo, de Bryan.
        ALERTAS_PIPELINE_EMAIL: { value: props.alertasPipelineEmail },
        // Correo del canal de la aplicación: la fase desplegar lo pasa como snsAlertasSub.
        ALERTAS_CORTE: { value: props.alertasCorteEmail },
      },
    });

    const fuente = new codepipeline.Artifact('Fuente');
    const construido = new codepipeline.Artifact('Construido');

    // Cada acción usa el rol de CodePipeline del ticket; así CDK no crea roles por acción
    // (que no se llamarían bld-prod-sagrilaft-* y el bootstrap no podría pasar).
    const accionConFase = (nombreAccion: string, fase: string, entrada: codepipeline.Artifact,
                           salidas?: codepipeline.Artifact[], entradasExtra?: codepipeline.Artifact[]) =>
      new actions.CodeBuildAction({
        actionName: nombreAccion,
        project: proyecto,
        role: rolPipeline,
        input: entrada,
        extraInputs: entradasExtra,
        outputs: salidas,
        environmentVariables: { FASE: { value: fase } },
      });

    new codepipeline.Pipeline(this, 'Pipeline', {
      pipelineName: nombre(ambiente, 'cicd'),
      role: rolPipeline,
      artifactBucket: artefactos,
      restartExecutionOnUpdate: false,
      stages: [
        {
          stageName: 'Fuente',
          actions: [
            new actions.CodeStarConnectionsSourceAction({
              actionName: 'GitHub',
              owner: props.githubOwner,
              repo: props.githubRepo,
              branch: props.githubBranch,
              connectionArn: props.githubConnectionArn,
              output: fuente,
              triggerOnPush: true,
              role: rolPipeline,
              // Entrega el código como un clon completo (con .git), no como ZIP: los scripts
              // (deploy_release.py, build_and_push_ecr_images.py) necesitan git.
              codeBuildCloneOutput: true,
            }),
          ],
        },
        {
          // Pruebas + construir y subir imágenes a ECR + armar el plan de despliegue.
          stageName: 'Construir',
          actions: [accionConFase('Construir', 'construir', fuente, [construido])],
        },
        {
          // Aprobación antes de tocar producción.
          stageName: 'AprobarInstalacion',
          actions: [new actions.ManualApprovalAction({
            actionName: 'AprobarInstalacion',
            additionalInformation: 'Revisar el build y aprobar para instalar en producción.',
            role: rolPipeline,
          })],
        },
        {
          // Reutiliza deploy_release.py: candado, preparar, migración, activar, smoke
          // automático y cierre (suelta el candado). En prod el modo es automatic: el
          // instalador prueba solo y no hay pausa manual (esa es exclusiva de staging).
          // Entrada principal: el código (clon con .git). Entrada extra: el plan que armó Construir.
          stageName: 'Desplegar',
          actions: [accionConFase('Desplegar', 'desplegar', fuente, undefined, [construido])],
        },
      ],
    });

    // Canal técnico aparte: segundo topic de monitoreo (bld-prod-sagrilaft-monitor-2),
    // separado del canal de la aplicación (bld-prod-sagrilaft-monitor). Así, cuando cambien
    // los correos de la aplicación, las alertas técnicas no se ven afectadas.
    const canalTecnico = new sns.Topic(this, 'CanalTecnico', {
      topicName: nombre(ambiente, 'monitor', 2),
      displayName: `Sagrilaft Alertas tecnicas (${ambiente})`,
    });
    canalTecnico.addSubscription(new subscriptions.EmailSubscription(props.alertasPipelineEmail, { json: false }));

    // Alarma de fallos del build → canal técnico. La publica CloudWatch; no usa sns:Publish
    // de ningún rol del pipeline. Avisa al entrar en ALARM y al recuperarse (OK).
    const alarmaFallos = new cloudwatch.Alarm(this, 'AlarmaBuildFallido', {
      metric: new cloudwatch.Metric({
        namespace: 'AWS/CodeBuild',
        metricName: 'FailedBuilds',
        dimensionsMap: { ProjectName: PROYECTO_CODEBUILD },
        statistic: 'Sum',
        period: Duration.minutes(5),
      }),
      threshold: 1,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription: 'Un build del pipeline de producción falló. Revisar CodePipeline y los registros de CodeBuild.',
    });
    (alarmaFallos.node.defaultChild as cloudwatch.CfnAlarm).alarmName = nombre(ambiente, 'cicd', 1);
    alarmaFallos.addAlarmAction(new cw_actions.SnsAction(canalTecnico));
    alarmaFallos.addOkAction(new cw_actions.SnsAction(canalTecnico));

    // Etiquetas de Blend (MD de nomenclatura) vía las mismas funciones del resto de la infra.
    etiquetarSistema(this, ambiente, PROYECTO_BLEND);
    etiquetarComponente(ambiente, 'cicd', artefactos, proyecto);
    etiquetarNumerado(ambiente, 'monitor', 2, canalTecnico);
    etiquetarNumerado(ambiente, 'cicd', 1, alarmaFallos);
  }
}
