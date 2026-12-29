import { Construct } from 'constructs';
import * as wafv2 from 'aws-cdk-lib/aws-wafv2';

export const PAISES_PERMITIDOS = ['CO', 'PE', 'BR', 'MX', 'CL', 'AR', 'EC', 'US'] as const;

export const RUTA_AVISOS_ZOHO_SIGN = '/api/webhooks/zoho-sign';

export const LIMITE_SUBIDAS_DOCUMENTOS = 60;

const CUERPO_DEMASIADAS_SUBIDAS = 'DemasiadasSubidas';

export interface CortafuegosWebProps {
  /**
   * ARN del Application Load Balancer al cual se adjuntará el firewall web.
   */
  readonly arnBalanceadorCarga: string;
}

/**
 * CortafuegosWeb: Implementa las defensas perimetrales esenciales para proteger
 * la aplicación SAGRILAFT de tráfico malicioso.
 *
 * Principios SOLID:
 * - Single Responsibility: Solo se encarga de definir y asociar reglas WAF.
 * Lenguaje Ubicuo:
 * - Se nombran las reglas y constructos reflejando la intención de negocio (ej. EntradasMaliciosasConocidas).
 */
export class CortafuegosWeb extends Construct {
  constructor(scope: Construct, id: string, props: CortafuegosWebProps) {
    super(scope, id);

    const esPost = {
      byteMatchStatement: {
        fieldToMatch: { method: {} },
        positionalConstraint: 'EXACTLY',
        searchString: 'POST',
        textTransformations: [{ priority: 0, type: 'NONE' }],
      },
    };

    const esUploadDocumento = {
      andStatement: {
        statements: [
          esPost,
          {
            byteMatchStatement: {
              fieldToMatch: { uriPath: {} },
              positionalConstraint: 'ENDS_WITH',
              searchString: '/documentos',
              textTransformations: [{ priority: 0, type: 'NONE' }],
            },
          },
        ],
      },
    };
    const noEsUploadDocumento = { notStatement: { statement: esUploadDocumento } };

    const esAvisoZohoSign = {
      andStatement: {
        statements: [
          esPost,
          {
            byteMatchStatement: {
              fieldToMatch: { uriPath: {} },
              positionalConstraint: 'EXACTLY',
              searchString: RUTA_AVISOS_ZOHO_SIGN,
              textTransformations: [{ priority: 0, type: 'NONE' }],
            },
          },
        ],
      },
    };

    // 1. Definición del WebACL con la acción por defecto de Permitir (Allow)
    const aclSagrilaft = new wafv2.CfnWebACL(this, 'AclSagrilaft', {
      defaultAction: { allow: {} },
      scope: 'REGIONAL', // Para Application Load Balancer debe ser REGIONAL
      visibilityConfig: {
        cloudWatchMetricsEnabled: true,
        metricName: 'SagrilaftCortafuegosGeneral',
        sampledRequestsEnabled: true,
      },
      customResponseBodies: {
        [CUERPO_DEMASIADAS_SUBIDAS]: {
          contentType: 'APPLICATION_JSON',
          content: JSON.stringify({ detail: 'Demasiadas solicitudes. Intente más tarde.' }),
        },
      },
      rules: [
        // Regla 0: solo los países permitidos. Va primero: lo que viene de otro país se
        // bloquea sin evaluar el resto. Única excepción: los avisos de Zoho Sign.
        {
          name: 'SoloPaisesPermitidos',
          priority: 0,
          action: { block: {} },
          statement: {
            andStatement: {
              statements: [
                { notStatement: { statement: { geoMatchStatement: { countryCodes: [...PAISES_PERMITIDOS] } } } },
                { notStatement: { statement: esAvisoZohoSign } },
              ],
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: 'SoloPaisesPermitidosMetrica',
            sampledRequestsEnabled: true,
          },
        },
        // Regla 1: Core Rule Set (Protección contra vulnerabilidades comunes web como SQLi, XSS)
        {
          name: 'ProteccionVulnerabilidadesComunes',
          priority: 1,
          overrideAction: { none: {} },
          statement: {
            managedRuleGroupStatement: {
              name: 'AWSManagedRulesCommonRuleSet',
              vendorName: 'AWS',
              scopeDownStatement: noEsUploadDocumento,
              ruleActionOverrides: [
                {
                  name: 'SizeRestrictions_BODY',
                  actionToUse: { count: {} },
                },
              ],
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: 'ProteccionVulnerabilidadesComunesMetrica',
            sampledRequestsEnabled: true,
          },
        },
        // Regla 2: Known Bad Inputs (Bloqueo de IPs maliciosas conocidas, botnets, escáneres)
        {
          name: 'BloqueoEntradasMaliciosasConocidas',
          priority: 2,
          overrideAction: { none: {} },
          statement: {
            managedRuleGroupStatement: {
              name: 'AWSManagedRulesKnownBadInputsRuleSet',
              vendorName: 'AWS',
              scopeDownStatement: noEsUploadDocumento,
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: 'BloqueoEntradasMaliciosasConocidasMetrica',
            sampledRequestsEnabled: true,
          },
        },
        // Regla 3: Límite de tasa global por IP.
        {
          name: 'LimiteTasaGlobalPorIp',
          priority: 3,
          action: { block: {} },
          statement: {
            rateBasedStatement: {
              limit: 2000,
              aggregateKeyType: 'IP',
              evaluationWindowSec: 300,
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: 'LimiteTasaGlobalPorIpMetrica',
            sampledRequestsEnabled: true,
          },
        },
        // Regla 4: límite específico para la consola admin de Keycloak.
        {
          name: 'LimiteTasaAdminKeycloak',
          priority: 4,
          action: { block: {} },
          statement: {
            rateBasedStatement: {
              limit: 200,
              aggregateKeyType: 'IP',
              evaluationWindowSec: 300,
              scopeDownStatement: {
                orStatement: {
                  statements: [
                    {
                      byteMatchStatement: {
                        searchString: '/admin',
                        fieldToMatch: { uriPath: {} },
                        textTransformations: [{ priority: 0, type: 'NONE' }],
                        positionalConstraint: 'STARTS_WITH',
                      },
                    },
                    {
                      byteMatchStatement: {
                        searchString: '/realms/master',
                        fieldToMatch: { uriPath: {} },
                        textTransformations: [{ priority: 0, type: 'NONE' }],
                        positionalConstraint: 'STARTS_WITH',
                      },
                    },
                  ],
                },
              },
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: 'LimiteTasaAdminKeycloakMetrica',
            sampledRequestsEnabled: true,
          },
        },
        // Regla 5: límite de subidas de documentos por IP.
        {
          name: 'LimiteSubidasDocumentos',
          priority: 5,
          action: {
            block: {
              customResponse: { responseCode: 429, customResponseBodyKey: CUERPO_DEMASIADAS_SUBIDAS },
            },
          },
          statement: {
            rateBasedStatement: {
              limit: LIMITE_SUBIDAS_DOCUMENTOS,
              aggregateKeyType: 'IP',
              evaluationWindowSec: 300,
              scopeDownStatement: esUploadDocumento,
            },
          },
          visibilityConfig: {
            cloudWatchMetricsEnabled: true,
            metricName: 'LimiteSubidasDocumentosMetrica',
            sampledRequestsEnabled: true,
          },
        },
      ],
    });

    // 2. Asociación del WebACL al Application Load Balancer
    new wafv2.CfnWebACLAssociation(this, 'AsociacionAlb', {
      resourceArn: props.arnBalanceadorCarga,
      webAclArn: aclSagrilaft.attrArn,
    });
  }
}
