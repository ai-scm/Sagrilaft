import { Construct } from 'constructs';
import * as wafv2 from 'aws-cdk-lib/aws-wafv2';

import { nombre } from '../nomenclatura';

export interface CortafuegosWebProps {
  /**
   * ARN del Application Load Balancer al cual se adjuntará el firewall web.
   */
  readonly arnBalanceadorCarga: string;
  /** Ambiente (prod, staging): define el nombre del firewall. */
  readonly ambiente: string;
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

    const noEsUploadDocumento = {
      notStatement: {
        statement: {
          andStatement: {
            statements: [
              {
                byteMatchStatement: {
                  fieldToMatch: { method: {} },
                  positionalConstraint: 'EXACTLY',
                  searchString: 'POST',
                  textTransformations: [{ priority: 0, type: 'NONE' }],
                },
              },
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
        },
      },
    };

    // 1. Definición del WebACL con la acción por defecto de Permitir (Allow)
    const aclSagrilaft = new wafv2.CfnWebACL(this, 'AclSagrilaft', {
      name: nombre(props.ambiente, 'waf'),
      defaultAction: { allow: {} },
      scope: 'REGIONAL', // Para Application Load Balancer debe ser REGIONAL
      visibilityConfig: {
        cloudWatchMetricsEnabled: true,
        metricName: 'SagrilaftCortafuegosGeneral',
        sampledRequestsEnabled: true,
      },
      rules: [
        // Regla 1: Core Rule Set (Protección contra vulnerabilidades comunes web como SQLi, XSS)
        {
          name: 'ProteccionVulnerabilidadesComunes',
          priority: 1,
          overrideAction: { none: {} }, // 'none' significa que aplicamos la acción de la regla gestionada (Block)
          statement: {
            managedRuleGroupStatement: {
              name: 'AWSManagedRulesCommonRuleSet',
              vendorName: 'AWS',
              scopeDownStatement: noEsUploadDocumento,
              ruleActionOverrides: [
                {
                  // Los uploads multipart de documentos superan el umbral de
                  // inspeccion de body del CommonRuleSet y WAF responde 403 antes
                  // de llegar al backend. El limite real queda en FastAPI/nginx.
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
        // Necesaria porque slowapi (rate limiting a nivel de aplicación) mantiene su
        // contador en memoria de cada task de ECS: con 2+ tasks detrás del mismo ALB,
        // un cliente que reparte peticiones entre tasks puede multiplicar su límite real.
        // El WAF ve el tráfico agregado antes de repartirlo, así que aquí el límite es
        // efectivamente global sin importar cuántas tasks estén corriendo.
        {
          name: 'LimiteTasaGlobalPorIp',
          priority: 3,
          action: { block: {} },
          statement: {
            rateBasedStatement: {
              // 2000 peticiones / 5 min por IP (~6.7 req/s sostenido). Generoso para
              // uso normal (formulario público + portal + polling), pero corta fuerza
              // bruta y abuso volumétrico antes de llegar a los contenedores.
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
        // Cubre la carga de la consola (/admin) y el POST de credenciales
        // (/realms/master/login-actions/authenticate), que no empieza por /admin.
        // Más estricto que el global (2000/5 min) porque es el único punto donde
        // un atacante podría probar contraseñas contra un usuario administrador.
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
      ],
    });

    // 2. Asociación del WebACL al Application Load Balancer
    new wafv2.CfnWebACLAssociation(this, 'AsociacionAlb', {
      resourceArn: props.arnBalanceadorCarga,
      webAclArn: aclSagrilaft.attrArn,
    });
  }
}
