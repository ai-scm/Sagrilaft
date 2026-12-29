import { equal, deepEqual, ok } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template, Match } from 'aws-cdk-lib/assertions';

import { PipelineStack } from '../lib/pipeline-stack';
import { CUENTA_PRUEBA } from './contexto-prueba';

const ARN_CONEXION = `arn:aws:codestar-connections:us-east-1:${CUENTA_PRUEBA}:connection/00000000-0000-0000-0000-000000000000`;
const ARN_ROL_PIPELINE = `arn:aws:iam::${CUENTA_PRUEBA}:role/bld-prod-sagrilaft-codepipeline`;
const ARN_ROL_CODEBUILD = `arn:aws:iam::${CUENTA_PRUEBA}:role/bld-prod-sagrilaft-codebuild`;

function synth() {
  const app = new App();
  const stack = new PipelineStack(app, 'bld-prod-sagrilaft-cicd', {
    env: { account: CUENTA_PRUEBA, region: 'us-east-1' },
    ambiente: 'prod',
    githubConnectionArn: ARN_CONEXION,
    githubOwner: 'ai-scm',
    githubRepo: 'Sagrilaft',
    githubBranch: 'main',
    codepipelineRoleArn: ARN_ROL_PIPELINE,
    codebuildRoleArn: ARN_ROL_CODEBUILD,
    alertasPipelineEmail: 'Bryan.Ariza@blend360.com',
    alertasCorteEmail: 'Bryan.Ariza@blend360.com',
  });
  return Template.fromStack(stack);
}

const recursos = (t: Template, tipo: string) => Object.values(t.toJSON().Resources as Record<string, any>)
  .filter((r) => r.Type === tipo);

test('el pipeline no crea roles propios: importa los dos del ticket', () => {
  // Todos los permisos salen de los JSON del ticket; CDK no debe crear ningún rol IAM.
  equal(recursos(synth(), 'AWS::IAM::Role').length, 0);
});

test('un solo proyecto de CodeBuild, llamado como el ticket y con 60 minutos de límite', () => {
  const proyectos = recursos(synth(), 'AWS::CodeBuild::Project');
  equal(proyectos.length, 1);
  equal(proyectos[0].Properties.Name, 'bld-prod-sagrilaft-build');
  equal(proyectos[0].Properties.TimeoutInMinutes, 60);
  equal(proyectos[0].Properties.Source.BuildSpec, 'buildspec.yml');
});

test('bucket de artefactos: nombre del ticket, versionado y cifrado S3 (sin KMS)', () => {
  const buckets = recursos(synth(), 'AWS::S3::Bucket');
  equal(buckets.length, 1);
  equal(buckets[0].Properties.BucketName, 'bld-prod-sagrilaft-artifacts');
  equal(buckets[0].Properties.VersioningConfiguration.Status, 'Enabled');
  const cifrado = buckets[0].Properties.BucketEncryption.ServerSideEncryptionConfiguration[0]
    .ServerSideEncryptionByDefault;
  equal(cifrado.SSEAlgorithm, 'AES256');
  equal(cifrado.KMSMasterKeyID, undefined);
});

test('el pipeline tiene las 4 etapas en orden, con una sola aprobación antes de instalar', () => {
  const pipelines = recursos(synth(), 'AWS::CodePipeline::Pipeline');
  equal(pipelines.length, 1);
  equal(pipelines[0].Properties.Name, 'bld-prod-sagrilaft-cicd');
  const etapas = pipelines[0].Properties.Stages.map((e: any) => e.Name);
  deepEqual(etapas, ['Fuente', 'Construir', 'AprobarInstalacion', 'Desplegar']);
});

const accion = (t: Template, etapa: string, accionNombre: string) => {
  const pipeline = recursos(t, 'AWS::CodePipeline::Pipeline')[0];
  const st = pipeline.Properties.Stages.find((e: any) => e.Name === etapa);
  return st.Actions.find((a: any) => a.Name === accionNombre);
};

test('la fuente entrega un clon completo (con .git), no un ZIP', () => {
  const github = accion(synth(), 'Fuente', 'GitHub');
  equal(github.Configuration.OutputArtifactFormat, 'CODEBUILD_CLONE_REF');
});

test('desplegar recibe el código como entrada principal y el plan como entrada extra', () => {
  const desplegar = accion(synth(), 'Desplegar', 'Desplegar');
  const entradas = desplegar.InputArtifacts.map((i: any) => i.Name);
  // La principal (primera) es el código clonado; la segunda es el plan que armó Construir.
  deepEqual(entradas, ['Fuente', 'Construido']);
});

test('canal técnico aparte: segundo topic (monitor-2) con suscripción por correo', () => {
  const t = synth();
  const topics = recursos(t, 'AWS::SNS::Topic');
  equal(topics.length, 1);
  equal(topics[0].Properties.TopicName, 'bld-prod-sagrilaft-monitor-2');
  const subs = recursos(t, 'AWS::SNS::Subscription');
  equal(subs.length, 1);
  equal(subs[0].Properties.Protocol, 'email');
  equal(subs[0].Properties.Endpoint, 'Bryan.Ariza@blend360.com');
});

test('alarma de builds fallidos conectada al canal técnico', () => {
  const t = synth();
  const alarmas = recursos(t, 'AWS::CloudWatch::Alarm');
  equal(alarmas.length, 1);
  equal(alarmas[0].Properties.AlarmName, 'bld-prod-sagrilaft-cicd-1');
  equal(alarmas[0].Properties.MetricName, 'FailedBuilds');
  equal(alarmas[0].Properties.Namespace, 'AWS/CodeBuild');
  const dim = alarmas[0].Properties.Dimensions.find((d: any) => d.Name === 'ProjectName');
  equal(dim.Value, 'bld-prod-sagrilaft-build');
  // La acción de ALARM apunta a un topic SNS (el canal técnico).
  ok(Array.isArray(alarmas[0].Properties.AlarmActions) && alarmas[0].Properties.AlarmActions.length === 1);
});

test('los recursos del pipeline llevan las etiquetas de Blend del componente cicd', () => {
  const proyecto = recursos(synth(), 'AWS::CodeBuild::Project')[0];
  const etiquetas: Record<string, string> = Object.fromEntries(
    (proyecto.Properties.Tags ?? []).map((e: any) => [e.Key, e.Value]),
  );
  equal(etiquetas.Component, 'cicd');
  equal(etiquetas.Client, 'BLD');
  equal(etiquetas.App, 'SAGRILAFT');
  equal(etiquetas.Env, 'PROD');
  equal(etiquetas['BLEND:ProjectId'], 'P2680');
  equal(etiquetas.Name, 'bld-prod-sagrilaft-cicd');
});
