import { Construct } from 'constructs';
import * as wafv2 from 'aws-cdk-lib/aws-wafv2';

import { nombre } from '../nomenclatura';

/**
 * Países desde los que se puede entrar a SAGRILAFT (códigos ISO 3166-1 alfa-2). Lo que llegue
 * de cualquier otro país se bloquea en el firewall, antes del balanceador. Confirmados por
 * Legal y por Seguridad (diciembre de 2026): se bloquea de una vez y se agrega un país solo
 * si después se necesita.
 *
 * Aplica a todo lo que entra por el balanceador: el formulario, el portal y el inicio de
 * sesión. No toca lo que sale de SAGRILAFT (Bedrock, Tusdatos, correo, Zoho) ni el tráfico
 * interno. Cómo agregar un país: docs/operacion/RUNBOOK_OPERATIVO.md (sección del firewall).
 */
export const PAISES_PERMITIDOS = ['CO', 'PE', 'BR', 'MX', 'CL', 'AR', 'EC', 'US'] as const;

/** Ruta de los avisos de Zoho Sign: la única llamada de un servicio externo hacia SAGRILAFT. */
export const RUTA_AVISOS_ZOHO_SIGN = '/api/webhooks/zoho-sign';

/** Subidas de documentos permitidas por IP en cada ventana de 5 minutos. */
export const LIMITE_SUBIDAS_DOCUMENTOS = 60;

/** Respuesta cuando se pasa el límite de subidas: el mismo mensaje que usa el backend. */
const CUERPO_DEMASIADAS_SUBIDAS = 'DemasiadasSubidas';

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

    const esPost = {
      byteMatchStatement: {
        fieldToMatch: { method: {} },
        positionalConstraint: 'EXACTLY',
        searchString: 'POST',
        textTransformations: [{ priority: 0, type: 'NONE' }],
      },
    };

    // Subida de un documento: POST a una ruta que termina en /documentos.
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

    // Aviso de Zoho Sign: POST exacto a su ruta. Zoho no publica desde qué direcciones manda
    // los avisos de Zoho Sign, así que no se puede garantizar que salgan de un país
    // permitido. Se exceptúa solo de la regla de países: la ruta exige la firma HMAC de Zoho
    // y sigue pasando por todas las demás reglas.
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
      name: nombre(props.ambiente, 'waf'),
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
        // Regla 5: límite de subidas de documentos por IP. Una contraparte sube seis
        // documentos y alguno puede repetir: 60 en 5 minutos sobra para el uso normal y
        // corta a quien intente llenar el almacenamiento. El backend tiene su propio límite,
        // pero lo cuenta cada copia por separado; aquí el conteo es global.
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
