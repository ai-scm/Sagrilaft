import { Construct } from 'constructs';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cw_actions from 'aws-cdk-lib/aws-cloudwatch-actions';
import * as elbv2 from 'aws-cdk-lib/aws-elasticloadbalancingv2';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as sns from 'aws-cdk-lib/aws-sns';
import { Duration, Size } from 'aws-cdk-lib';

/** Servicio publicado detrás del ALB que se vigila por sus copias sanas. */
export interface ServicioVigilado {
  /** Nombre corto en español; se usa en el id y en el texto del aviso. */
  readonly nombre: string;
  readonly targetGroup: elbv2.ApplicationTargetGroup;
}

/**
 * Umbrales de la base de datos. Medido del 3 al 16 de noviembre de 2026: CPU promedio
 * 4 % y 11 conexiones como máximo. Los umbrales avisan mucho antes de un problema real.
 */
export const UMBRAL_CPU_BASE_DATOS = 80;
/**
 * db.t3.small admite unas 190 conexiones. Cada copia del backend puede abrir hasta 120
 * (4 procesos x 30), así que 120 ya indica algo anormal (fuga de conexiones o picos).
 */
export const UMBRAL_CONEXIONES_BASE_DATOS = 120;
/** Producción tiene 100 GB de disco; fuera de producción, 20 GB que crecen hasta 50. */
export function umbralEspacioLibreBaseDatos(ambiente: string): Size {
  return ambiente === 'prod' ? Size.gibibytes(10) : Size.gibibytes(2);
}

/**
 * Filtros sobre los registros del backend. El backend solo responde 502 cuando falla
 * Zoho Sign (sin créditos, credenciales o caída del proveedor; ver backend/main.py),
 * y escribe «Error al enviar notificación a ...» cuando un correo a la contraparte no sale.
 * El filtro busca el fragmento sin la «ón» final: CloudWatch busca fragmentos de texto,
 * así que encuentra igual el mensaje con tilde, y el filtro queda sin tildes.
 */
export const FILTRO_FIRMA_FALLIDA = '[nivel, cliente, guion, peticion, codigo=502, ...]';
export const FILTRO_CORREO_FALLIDO = '"Error al enviar notificaci"';

/**
 * Trabajador de listas. Escribe «Falló una pasada del trabajador de listas: <tipo>» cada vez
 * que una vuelta de trabajo falla (ver backend/infrastructure/listas/trabajador_servicio.py).
 * El filtro deja fuera la palabra con tilde, por la misma razón que el de correo.
 */
export const FILTRO_TRABAJADOR_LISTAS_FALLANDO = '"una pasada del trabajador de listas"';
/** Fallas del trabajador en 15 minutos a partir de las cuales se avisa. */
export const UMBRAL_FALLAS_TRABAJADOR_LISTAS = 5;
/** Con este saldo o menos se avisa; es el mismo umbral de aviso del backend (alerta_creditos). */
export const UMBRAL_CREDITOS_TUSDATOS = 100;

/** Trabajador de consultas de listas (servicio ECS sin balanceador). */
export interface TrabajadorListasVigilado {
  readonly servicio: ecs.FargateService;
  readonly registros: logs.ILogGroup;
  /** Copias configuradas. Con 0 (listas deshabilitadas) no se vigila que esté corriendo. */
  readonly copias: number;
}

export interface ObservabilidadAlarmasProps {
  /** Balanceador de carga para monitorear errores de la capa de red y ruteo */
  readonly balanceadorCarga: elbv2.ApplicationLoadBalancer;
  
  /** Servicio Backend principal para monitorear consumo de CPU/Memoria */
  readonly servicioBackend: ecs.FargateService;

  /** Topic de notificaciones (SNS) al que están suscritos los ingenieros/soporte */
  readonly topicAlertas: sns.ITopic;

  /** Entorno actual (staging, prod). En staging no despachamos alarmas por defecto para evitar ruido. */
  readonly ambiente: string;

  /** Servicios detrás del ALB (backend, formulario, portal, Keycloak). */
  readonly servicios: ServicioVigilado[];

  /** Base de datos PostgreSQL de la aplicación y de Keycloak. */
  readonly baseDatos: rds.DatabaseInstance;

  /** Registros del backend, de donde salen las métricas de firma y correo fallidos. */
  readonly registrosBackend: logs.ILogGroup;

  /** Trabajador de listas: que esté corriendo, que no falle seguido, y créditos de Tusdatos. */
  readonly trabajadorListas: TrabajadorListasVigilado;
}

/**
 * ObservabilidadAlarmas: Centraliza la creación de alarmas críticas (MVP)
 * para garantizar la salud y disponibilidad del sistema en Producción.
 * 
 * Principios SOLID: 
 * - Single Responsibility: Solo se encarga de definir métricas y lanzar notificaciones.
 * Lenguaje Ubicuo: 
 * - Nombres claros en español que reflejan el propósito de negocio (ej. AlarmaErroresServidor).
 */
export class ObservabilidadAlarmas extends Construct {
  /** Todas las alarmas, para pruebas y para el tablero. */
  public readonly alarmas: cloudwatch.Alarm[] = [];

  constructor(scope: Construct, id: string, props: ObservabilidadAlarmasProps) {
    super(scope, id);

    const accionNotificarEquipo = new cw_actions.SnsAction(props.topicAlertas);
    const esProduccion = props.ambiente === 'prod';

    // 1. Alarma de Errores 5xx del Load Balancer (Indicador crítico de caída)
    const metricaErrores5xx = props.balanceadorCarga.metrics.httpCodeTarget(
      elbv2.HttpCodeTarget.TARGET_5XX_COUNT,
      { period: Duration.minutes(5), statistic: 'Sum' }
    );

    const alarmaErroresServidor = new cloudwatch.Alarm(this, 'AlarmaErroresServidor', {
      metric: metricaErrores5xx,
      threshold: 5,
      evaluationPeriods: 1, // 1 periodo de 5 minutos
      alarmDescription: 'Alarma critica: se detectaron 5 o mas errores HTTP 5xx en el servidor backend durante los ultimos 5 minutos.',
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });

    // 2. Alarma de Uso de CPU del Backend
    const metricaCpuBackend = props.servicioBackend.metricCpuUtilization({
      period: Duration.minutes(5),
      statistic: 'Average',
    });

    const alarmaSaturacionCpu = new cloudwatch.Alarm(this, 'AlarmaSaturacionCpu', {
      metric: metricaCpuBackend,
      threshold: 85,
      evaluationPeriods: 1,
      alarmDescription: 'Alarma de rendimiento: el uso de CPU del servicio backend supero el 85 por ciento de su capacidad.',
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });

    // 3. Alarma de Uso de Memoria del Backend
    const metricaMemoriaBackend = props.servicioBackend.metricMemoryUtilization({
      period: Duration.minutes(5),
      statistic: 'Average',
    });

    const alarmaSaturacionMemoria = new cloudwatch.Alarm(this, 'AlarmaSaturacionMemoria', {
      metric: metricaMemoriaBackend,
      threshold: 85,
      evaluationPeriods: 1,
      alarmDescription: 'Alarma de rendimiento: el uso de memoria RAM del servicio backend supero el 85 por ciento de su capacidad.',
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });

    this.alarmas.push(alarmaErroresServidor, alarmaSaturacionCpu, alarmaSaturacionMemoria);

    this.crearAlarmasServicios(props);
    this.crearAlarmasBaseDatos(props);
    this.crearAlarmasOperacion(props);
    this.crearAlarmasListas(props);

    // Conectar las alarmas al Topic SNS solo si estamos en Producción.
    // Esto evita fatiga de alarmas en Staging donde es normal que los desarrolladores causen errores 500.
    // Cada alarma avisa al entrar en ALARM y otra vez al recuperarse (OK).
    if (esProduccion) {
      for (const alarma of this.alarmas) {
        alarma.addAlarmAction(accionNotificarEquipo);
        alarma.addOkAction(accionNotificarEquipo);
      }
    }
  }

  /**
   * 4. y 5. Copias de cada servicio según el balanceador.
   * - Sin copias sanas durante 3 minutos: el servicio está caído para los usuarios
   *   (si es Keycloak, nadie del equipo interno puede iniciar sesión).
   * - Alguna copia no sana durante 5 minutos: una copia falla sus revisiones de salud;
   *   si hay otra sana el servicio sigue, pero con menos capacidad o un despliegue trabado.
   */
  private crearAlarmasServicios(props: ObservabilidadAlarmasProps): void {
    for (const servicio of props.servicios) {
      const id = servicio.nombre.replace(/(^|-)(\w)/g, (_, __, letra: string) => letra.toUpperCase());

      this.alarmas.push(new cloudwatch.Alarm(this, `AlarmaSinCopiasSanas${id}`, {
        metric: servicio.targetGroup.metrics.healthyHostCount({
          period: Duration.minutes(1),
          statistic: 'Minimum',
        }),
        threshold: 1,
        evaluationPeriods: 3,
        comparisonOperator: cloudwatch.ComparisonOperator.LESS_THAN_THRESHOLD,
        // Sin datos también es grave: el balanceador dejó de informar sobre el servicio.
        treatMissingData: cloudwatch.TreatMissingData.BREACHING,
        alarmDescription:
          `Servicio caido: ${servicio.nombre} lleva 3 minutos sin ninguna copia sana. ` +
          'Los usuarios ven errores. Revisar en ECS por que se detienen las tareas ' +
          '(eventos del servicio y sus registros) y el runbook, seccion de alarmas.',
      }));

      this.alarmas.push(new cloudwatch.Alarm(this, `AlarmaCopiasNoSanas${id}`, {
        metric: servicio.targetGroup.metrics.unhealthyHostCount({
          period: Duration.minutes(1),
          statistic: 'Maximum',
        }),
        threshold: 1,
        evaluationPeriods: 5,
        comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
        alarmDescription:
          `Copia con fallas: ${servicio.nombre} tiene al menos una copia que no pasa la ` +
          'revision de salud desde hace 5 minutos. Si es durante un despliegue, puede estar ' +
          'trabado; si no, revisar los registros de esa copia.',
      }));
    }
  }

  /** 6., 7. y 8. Base de datos: disco, CPU y conexiones. */
  private crearAlarmasBaseDatos(props: ObservabilidadAlarmasProps): void {
    const umbralDisco = umbralEspacioLibreBaseDatos(props.ambiente);

    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaEspacioBaseDatos', {
      metric: props.baseDatos.metricFreeStorageSpace({
        period: Duration.minutes(5),
        statistic: 'Minimum',
      }),
      threshold: umbralDisco.toBytes(),
      evaluationPeriods: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.LESS_THAN_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.BREACHING,
      alarmDescription:
        'Poco disco: a la base de datos le quedan menos de 10 GB libres en produccion ' +
        '(2 GB en staging). ' +
        'Si se llena, deja de guardar formularios. Ampliar el disco en RDS (no reinicia) y ' +
        'revisar que tabla crecio.',
    }));

    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaCpuBaseDatos', {
      metric: props.baseDatos.metricCPUUtilization({
        period: Duration.minutes(5),
        statistic: 'Average',
      }),
      threshold: UMBRAL_CPU_BASE_DATOS,
      evaluationPeriods: 3,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription:
        `Base de datos saturada: la CPU lleva 15 minutos por encima del ${UMBRAL_CPU_BASE_DATOS} por ciento. ` +
        'Las pantallas se vuelven lentas. Revisar en RDS (Performance Insights) que consulta la ocupa.',
    }));

    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaConexionesBaseDatos', {
      metric: props.baseDatos.metricDatabaseConnections({
        period: Duration.minutes(5),
        statistic: 'Maximum',
      }),
      threshold: UMBRAL_CONEXIONES_BASE_DATOS,
      evaluationPeriods: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription:
        `Demasiadas conexiones: la base de datos tiene ${UMBRAL_CONEXIONES_BASE_DATOS} o mas conexiones ` +
        'abiertas desde hace 10 minutos (lo normal son unas 10). Cerca de 190 empieza a ' +
        'rechazar nuevas. Revisar si alguna copia del backend o Keycloak esta atascada.',
    }));
  }

  /** 9. y 10. Firma con Zoho Sign y correo a la contraparte, contados en los registros. */
  private crearAlarmasOperacion(props: ObservabilidadAlarmasProps): void {
    const espacioNombres = `Sagrilaft/Operacion/${props.ambiente}`;

    const firma = new logs.MetricFilter(this, 'FiltroFirmaFallida', {
      logGroup: props.registrosBackend,
      filterPattern: logs.FilterPattern.literal(FILTRO_FIRMA_FALLIDA),
      metricNamespace: espacioNombres,
      metricName: 'FirmaZohoFallida',
      metricValue: '1',
      defaultValue: 0,
    });

    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaFirmaFallida', {
      metric: firma.metric({ period: Duration.minutes(5), statistic: 'Sum' }),
      threshold: 1,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription:
        'Firma fallida: Zoho Sign rechazo o no respondio al enviar, cancelar o descargar una firma. ' +
        'Causas habituales: la cuenta se quedo sin creditos de API, credenciales vencidas o ' +
        'Zoho caido. El usuario vio el motivo en pantalla. Revisar la cuenta de Zoho y el runbook, seccion Zoho.',
    }));

    const correo = new logs.MetricFilter(this, 'FiltroCorreoFallido', {
      logGroup: props.registrosBackend,
      filterPattern: logs.FilterPattern.literal(FILTRO_CORREO_FALLIDO),
      metricNamespace: espacioNombres,
      metricName: 'CorreoContraparteFallido',
      metricValue: '1',
      defaultValue: 0,
    });

    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaCorreoFallido', {
      metric: correo.metric({ period: Duration.minutes(5), statistic: 'Sum' }),
      threshold: 1,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription:
        'Correo no enviado: fallo el envio de un correo a una contraparte (credenciales, ' +
        'devolucion, rechazo o reapertura). La contraparte no recibio el aviso. Revisar en los ' +
        'registros del backend los mensajes "Error al enviar notificacion" y el estado de SES; ' +
        'reenviar desde el portal si hace falta.',
    }));
  }

  /** 11., 12. y 13. Trabajador de listas y créditos de Tusdatos. */
  private crearAlarmasListas(props: ObservabilidadAlarmasProps): void {
    const trabajador = props.trabajadorListas;

    // Con las listas deshabilitadas el trabajador queda en 0 copias a propósito: no se vigila.
    if (trabajador.copias > 0) {
      this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaTrabajadorListasDetenido', {
        metric: new cloudwatch.Metric({
          namespace: 'ECS/ContainerInsights',
          metricName: 'RunningTaskCount',
          dimensionsMap: {
            ClusterName: trabajador.servicio.cluster.clusterName,
            ServiceName: trabajador.servicio.serviceName,
          },
          period: Duration.minutes(1),
          statistic: 'Minimum',
        }),
        threshold: 1,
        evaluationPeriods: 5,
        comparisonOperator: cloudwatch.ComparisonOperator.LESS_THAN_THRESHOLD,
        // Sin datos también es grave: no hay ninguna copia que informe.
        treatMissingData: cloudwatch.TreatMissingData.BREACHING,
        alarmDescription:
          'Trabajador de listas detenido: lleva 5 minutos sin ninguna copia corriendo. ' +
          'El portal sigue aceptando consultas de listas, pero quedan pendientes y nadie las procesa. ' +
          'Revisar en ECS los eventos del servicio listas-worker y los registros de la ultima tarea.',
      }));
    }

    const fallas = new logs.MetricFilter(this, 'FiltroTrabajadorListasFallando', {
      logGroup: trabajador.registros,
      filterPattern: logs.FilterPattern.literal(FILTRO_TRABAJADOR_LISTAS_FALLANDO),
      metricNamespace: `Sagrilaft/Operacion/${props.ambiente}`,
      metricName: 'TrabajadorListasFallido',
      metricValue: '1',
      defaultValue: 0,
    });

    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaTrabajadorListasFallando', {
      metric: fallas.metric({ period: Duration.minutes(15), statistic: 'Sum' }),
      threshold: UMBRAL_FALLAS_TRABAJADOR_LISTAS,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription:
        `Trabajador de listas fallando: ${UMBRAL_FALLAS_TRABAJADOR_LISTAS} o mas vueltas fallidas en 15 minutos. ` +
        'Las consultas de listas se atrasan o no terminan. Buscar "una pasada del trabajador de listas" ' +
        'en los registros de listas-worker: el mensaje dice el tipo de error (base de datos, Tusdatos o S3).',
    }));

    // El backend solo publica el saldo con el servicio real de Tusdatos (el sandbox siempre
    // informa 0) y solo cuando hay consultas: sin datos la alarma queda en verde.
    this.alarmas.push(new cloudwatch.Alarm(this, 'AlarmaCreditosTusdatosBajos', {
      metric: new cloudwatch.Metric({
        namespace: 'Sagrilaft/Listas',
        metricName: 'TusdatosCreditosRestantes',
        dimensionsMap: { Proveedor: 'Tusdatos' },
        period: Duration.minutes(5),
        statistic: 'Minimum',
      }),
      threshold: UMBRAL_CREDITOS_TUSDATOS,
      evaluationPeriods: 1,
      comparisonOperator: cloudwatch.ComparisonOperator.LESS_THAN_OR_EQUAL_TO_THRESHOLD,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription:
        `Creditos de Tusdatos bajos: quedan ${UMBRAL_CREDITOS_TUSDATOS} o menos. Al acabarse, las consultas ` +
        'de listas fallan. Comprar creditos en Tusdatos; ver docs/listas/TUSDATOS.md, seccion Creditos.',
    }));
  }
}
