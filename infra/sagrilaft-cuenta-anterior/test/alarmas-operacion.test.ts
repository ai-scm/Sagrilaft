import { deepStrictEqual, equal, ok } from 'node:assert/strict';
import { test } from 'node:test';
import { App } from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';

import {
  FILTRO_CORREO_FALLIDO,
  FILTRO_FIRMA_FALLIDA,
  FILTRO_TRABAJADOR_LISTAS_FALLANDO,
  UMBRAL_CONEXIONES_BASE_DATOS,
  UMBRAL_CPU_BASE_DATOS,
  UMBRAL_CREDITOS_TUSDATOS,
  UMBRAL_FALLAS_TRABAJADOR_LISTAS,
} from '../lib/constructs/observabilidad-alarmas';
import { SagrilaftStack } from '../lib/sagrilaft-stack';

// Por defecto el trabajador de listas corre con 1 copia, como en staging y producción.
function synth(environment: 'staging' | 'prod', listasWorkerCount = '1') {
  const app = new App({ context: {
    environment,
    imageTag: 'alarmas-test',
    proveedorListasCautela: 'deshabilitado',
    listasWorkerCount,
    snsAlertasSub: 'pruebas@example.com',
  } });
  const stack = new SagrilaftStack(app, 'TestStack', {
    env: { account: '123456789012', region: 'us-east-1' },
  });
  return Template.fromStack(stack).toJSON().Resources as Record<string, any>;
}

function alarmas(resources: Record<string, any>) {
  return Object.entries(resources)
    .filter(([, r]) => r.Type === 'AWS::CloudWatch::Alarm')
    .map(([id, r]) => ({ id, ...r.Properties }));
}

function alarma(resources: Record<string, any>, fragmentoId: string) {
  const encontradas = alarmas(resources).filter((a) => a.id.includes(fragmentoId));
  equal(encontradas.length, 1, `se esperaba una alarma con id ${fragmentoId}`);
  return encontradas[0];
}

const SERVICIOS = ['Backend', 'FormularioPublico', 'PortalInterno', 'Keycloak'];

// Al leer la plantilla desplegada, AWS cambia cada tilde por `?` y el preflight de
// deploy_release.py lo toma como un cambio no autorizado. Por eso todas las alarmas
// y filtros se escriben sin tildes.
const soloAscii = (texto: string) => /^[\x20-\x7E]*$/.test(texto);

for (const environment of ['staging', 'prod'] as const) {
  test(`${environment}: las alarmas y los filtros no llevan tildes ni caracteres especiales`, () => {
    const resources = synth(environment);
    for (const a of alarmas(resources)) {
      ok(soloAscii(a.AlarmDescription), `${a.id}: ${a.AlarmDescription}`);
    }
    const filtros = Object.entries(resources).filter(([, r]) => r.Type === 'AWS::Logs::MetricFilter');
    equal(filtros.length, 3);
    for (const [id, f] of filtros) ok(soloAscii(f.Properties.FilterPattern), `${id}: ${f.Properties.FilterPattern}`);
  });
}

for (const environment of ['staging', 'prod'] as const) {
  const resources = synth(environment);

  test(`${environment}: hay 3 alarmas originales + 8 de servicios + 3 de base de datos + 2 de operación + 3 de listas`, () => {
    equal(alarmas(resources).length, 19);
  });

  test(`${environment}: las alarmas originales conservan su id (no se recrean)`, () => {
    for (const id of ['AlarmaErroresServidor', 'AlarmaSaturacionCpu', 'AlarmaSaturacionMemoria']) {
      alarma(resources, `AlarmasCriticas${id}`);
    }
  });

  for (const servicio of SERVICIOS) {
    test(`${environment}: ${servicio} avisa si se queda 3 minutos sin copias sanas`, () => {
      const a = alarma(resources, `AlarmaSinCopiasSanas${servicio}`);
      equal(a.MetricName, 'HealthyHostCount');
      equal(a.Statistic, 'Minimum');
      equal(a.Period, 60);
      equal(a.EvaluationPeriods, 3);
      equal(a.Threshold, 1);
      equal(a.ComparisonOperator, 'LessThanThreshold');
      equal(a.TreatMissingData, 'breaching');
      ok(a.Dimensions.some((d: any) => d.Name === 'TargetGroup'));
      ok(a.Dimensions.some((d: any) => d.Name === 'LoadBalancer'));
    });

    test(`${environment}: ${servicio} avisa si una copia falla 5 minutos seguidos`, () => {
      const a = alarma(resources, `AlarmaCopiasNoSanas${servicio}`);
      equal(a.MetricName, 'UnHealthyHostCount');
      equal(a.EvaluationPeriods, 5);
      equal(a.ComparisonOperator, 'GreaterThanOrEqualToThreshold');
    });
  }

  test(`${environment}: disco libre de la base de datos`, () => {
    const a = alarma(resources, 'AlarmaEspacioBaseDatos');
    equal(a.MetricName, 'FreeStorageSpace');
    equal(a.Namespace, 'AWS/RDS');
    equal(a.Threshold, (environment === 'prod' ? 10 : 2) * 1024 ** 3);
    equal(a.ComparisonOperator, 'LessThanThreshold');
  });

  test(`${environment}: CPU y conexiones de la base de datos`, () => {
    const cpu = alarma(resources, 'AlarmaCpuBaseDatos');
    equal(cpu.MetricName, 'CPUUtilization');
    equal(cpu.Namespace, 'AWS/RDS');
    equal(cpu.Threshold, UMBRAL_CPU_BASE_DATOS);
    equal(cpu.EvaluationPeriods, 3);
    const conexiones = alarma(resources, 'AlarmaConexionesBaseDatos');
    equal(conexiones.MetricName, 'DatabaseConnections');
    equal(conexiones.Threshold, UMBRAL_CONEXIONES_BASE_DATOS);
  });

  test(`${environment}: firma y correo fallidos salen de los registros del backend`, () => {
    const filtros = Object.values(resources).filter((r: any) => r.Type === 'AWS::Logs::MetricFilter');
    const porMetrica = Object.fromEntries(filtros.map((f: any) => [
      f.Properties.MetricTransformations[0].MetricName, f.Properties,
    ]));
    equal(porMetrica.FirmaZohoFallida.FilterPattern, FILTRO_FIRMA_FALLIDA);
    equal(porMetrica.CorreoContraparteFallido.FilterPattern, FILTRO_CORREO_FALLIDO);
    for (const f of [porMetrica.FirmaZohoFallida, porMetrica.CorreoContraparteFallido]) {
      equal(f.MetricTransformations[0].MetricNamespace, `Sagrilaft/Operacion/${environment}`);
      equal(f.MetricTransformations[0].DefaultValue, 0);
      const grupo = resources[f.LogGroupName.Ref];
      equal(grupo.Properties.LogGroupName, `/sagrilaft/${environment}/ecs/backend`);
    }
    equal(alarma(resources, 'AlarmaFirmaFallida').MetricName, 'FirmaZohoFallida');
    equal(alarma(resources, 'AlarmaCorreoFallido').MetricName, 'CorreoContraparteFallido');
  });

  test(`${environment}: trabajador de listas detenido (Container Insights, sin datos cuenta como falla)`, () => {
    const a = alarma(resources, 'AlarmaTrabajadorListasDetenido');
    equal(a.Namespace, 'ECS/ContainerInsights');
    equal(a.MetricName, 'RunningTaskCount');
    equal(a.Statistic, 'Minimum');
    equal(a.Period, 60);
    equal(a.EvaluationPeriods, 5);
    equal(a.Threshold, 1);
    equal(a.ComparisonOperator, 'LessThanThreshold');
    equal(a.TreatMissingData, 'breaching');
    const servicio = a.Dimensions.find((d: any) => d.Name === 'ServiceName');
    ok(servicio, 'falta la dimension ServiceName');
    ok(JSON.stringify(servicio.Value).includes('ListasWorkerService'), 'debe vigilar el servicio del trabajador');
    ok(a.Dimensions.some((d: any) => d.Name === 'ClusterName'));
  });

  test(`${environment}: trabajador de listas fallando sale de sus propios registros`, () => {
    const filtro = Object.values(resources).find((r: any) =>
      r.Type === 'AWS::Logs::MetricFilter'
      && r.Properties.MetricTransformations[0].MetricName === 'TrabajadorListasFallido') as any;
    ok(filtro, 'falta el filtro del trabajador');
    equal(filtro.Properties.FilterPattern, FILTRO_TRABAJADOR_LISTAS_FALLANDO);
    equal(filtro.Properties.MetricTransformations[0].MetricNamespace, `Sagrilaft/Operacion/${environment}`);
    equal(filtro.Properties.MetricTransformations[0].DefaultValue, 0);
    equal(resources[filtro.Properties.LogGroupName.Ref].Properties.LogGroupName,
      `/sagrilaft/${environment}/ecs/listas-worker`);
    const a = alarma(resources, 'AlarmaTrabajadorListasFallando');
    equal(a.MetricName, 'TrabajadorListasFallido');
    equal(a.Statistic, 'Sum');
    equal(a.Period, 900);
    equal(a.EvaluationPeriods, 1);
    equal(a.Threshold, UMBRAL_FALLAS_TRABAJADOR_LISTAS);
    equal(a.ComparisonOperator, 'GreaterThanOrEqualToThreshold');
    equal(a.TreatMissingData, 'notBreaching');
  });

  test(`${environment}: créditos de Tusdatos bajos (sin datos queda en verde)`, () => {
    const a = alarma(resources, 'AlarmaCreditosTusdatosBajos');
    equal(a.Namespace, 'Sagrilaft/Listas');
    equal(a.MetricName, 'TusdatosCreditosRestantes');
    deepStrictEqual(a.Dimensions, [{ Name: 'Proveedor', Value: 'Tusdatos' }]);
    equal(a.Statistic, 'Minimum');
    equal(a.Threshold, UMBRAL_CREDITOS_TUSDATOS);
    equal(a.ComparisonOperator, 'LessThanOrEqualToThreshold');
    equal(a.TreatMissingData, 'notBreaching');
  });

  test(`${environment}: ${environment === 'prod' ? 'todas avisan por SNS al fallar y al recuperarse' : 'ninguna envía avisos'}`, () => {
    for (const a of alarmas(resources).filter((x) => x.id.startsWith('AlarmasCriticas'))) {
      if (environment === 'prod') {
        equal(a.AlarmActions?.length, 1, `${a.id} sin AlarmActions`);
        deepStrictEqual(a.OKActions, a.AlarmActions, `${a.id} sin OKActions`);
      } else {
        equal(a.AlarmActions, undefined, `${a.id} no debe avisar en staging`);
      }
    }
  });

  test(`${environment}: cada alarma nueva explica qué pasa en lenguaje llano`, () => {
    for (const a of alarmas(resources).filter((x) => x.id.startsWith('AlarmasCriticas'))) {
      const texto = JSON.stringify(a.AlarmDescription);
      ok(texto.length > 60, `${a.id} sin descripción útil`);
    }
  });
}

for (const environment of ['staging', 'prod'] as const) {
  test(`${environment}: con el trabajador de listas en 0 copias no se vigila que este corriendo`, () => {
    const resources = synth(environment, '0');
    equal(alarmas(resources).filter((a) => a.id.includes('AlarmaTrabajadorListasDetenido')).length, 0);
    alarma(resources, 'AlarmaTrabajadorListasFallando');
    alarma(resources, 'AlarmaCreditosTusdatosBajos');
    equal(alarmas(resources).length, 18);
  });
}
