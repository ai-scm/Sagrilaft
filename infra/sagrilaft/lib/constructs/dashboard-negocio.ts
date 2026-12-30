import { Construct } from 'constructs';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cdk from 'aws-cdk-lib';

export interface DashboardNegocioProps {
  ambiente: string;
}

export class DashboardNegocio extends Construct {
  public readonly dashboard: cloudwatch.Dashboard;

  constructor(scope: Construct, id: string, props: DashboardNegocioProps) {
    super(scope, id);

    this.dashboard = new cloudwatch.Dashboard(this, 'DashboardNegocio', {
      dashboardName: `Sagrilaft-Negocio-${props.ambiente}`,
    });

    // Fila 1: Embudo de Aprobación
    const widgetEmbudo = new cloudwatch.GraphWidget({
      title: 'Tasas de Éxito: Decisiones de Expedientes',
      view: cloudwatch.GraphWidgetView.BAR,
      left: [
        new cloudwatch.Metric({
          namespace: 'Sagrilaft/Negocio',
          metricName: 'ExpedientesProcesados',
          dimensionsMap: { Embudo: 'Aprobado' },
          statistic: 'Sum',
          period: cdk.Duration.days(1),
          label: 'Aprobados'
        }),
        new cloudwatch.Metric({
          namespace: 'Sagrilaft/Negocio',
          metricName: 'ExpedientesProcesados',
          dimensionsMap: { Embudo: 'Devuelto' },
          statistic: 'Sum',
          period: cdk.Duration.days(1),
          label: 'Devueltos'
        }),
        new cloudwatch.Metric({
          namespace: 'Sagrilaft/Negocio',
          metricName: 'ExpedientesProcesados',
          dimensionsMap: { Embudo: 'Rechazado' },
          statistic: 'Sum',
          period: cdk.Duration.days(1),
          label: 'Rechazados'
        })
      ],
      width: 24
    });

    this.dashboard.addWidgets(widgetEmbudo);

    // Fila 2: Costos de IA (Tokens Bedrock). El backend los emite con las dimensiones
    // Servicio+ModeloId+TipoDocumento juntas (ver bedrock_extractor.py), así que se suman
    // con SEARCH para mostrar el total sin nombrar cada combinación.
    const widgetBedrock = new cloudwatch.GraphWidget({
      title: 'Amazon Bedrock: Consumo de Tokens',
      view: cloudwatch.GraphWidgetView.TIME_SERIES,
      stacked: true,
      left: [
        new cloudwatch.MathExpression({
          expression: `SUM(SEARCH('{Sagrilaft/Negocio,ModeloId,Servicio,TipoDocumento} Servicio="Bedrock" MetricName="BedrockInputTokens"', 'Sum', 300))`,
          label: 'Tokens de entrada',
          usingMetrics: {},
          period: cdk.Duration.minutes(5)
        }),
        new cloudwatch.MathExpression({
          expression: `SUM(SEARCH('{Sagrilaft/Negocio,ModeloId,Servicio,TipoDocumento} Servicio="Bedrock" MetricName="BedrockOutputTokens"', 'Sum', 300))`,
          label: 'Tokens de salida',
          usingMetrics: {},
          period: cdk.Duration.minutes(5)
        })
      ],
      width: 24
    });

    this.dashboard.addWidgets(widgetBedrock);

    // Fila 3: SLAs de Proveedores (Latencia). Tusdatos vive en Sagrilaft/Listas con
    // dimensiones Proveedor+Operacion (ver tusdatos/cliente.py); Zoho en Sagrilaft/Negocio
    // con Servicio+Operacion (ver zoho_sign_service.py). Se usan SEARCH para promediar sobre
    // esas dimensiones sin nombrar cada operación.
    const widgetSla = new cloudwatch.GraphWidget({
      title: 'SLA Integraciones: Latencia Promedio (ms)',
      left: [
        new cloudwatch.MathExpression({
          expression: `SEARCH('{Sagrilaft/Listas,Operacion,Proveedor} Proveedor="Tusdatos" MetricName="TusdatosLatency"', 'Average', 300)`,
          label: 'Tusdatos',
          usingMetrics: {},
          period: cdk.Duration.minutes(5)
        }),
        new cloudwatch.MathExpression({
          expression: `SEARCH('{Sagrilaft/Negocio,Operacion,Servicio} Servicio="ZohoSign" MetricName="ZohoSignLatency"', 'Average', 300)`,
          label: 'Zoho Sign',
          usingMetrics: {},
          period: cdk.Duration.minutes(5)
        })
      ],
      width: 24
    });

    this.dashboard.addWidgets(widgetSla);
  }
}
