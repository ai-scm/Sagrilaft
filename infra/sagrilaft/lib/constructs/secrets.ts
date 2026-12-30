  import * as cdk from 'aws-cdk-lib';
  import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
  import { Construct } from 'constructs';

  import { ruta } from '../nomenclatura';

  export interface SecretsProps {
    readonly ambiente: string;
    /**
     * true si el secreto de Zoho (`/bld/<ambiente>/sagrilaft/zoho`) ya fue creado
     * manualmente por fuera de CDK (ej. para cargar credenciales reales de
     * Zoho antes del primer bootstrap del stack). En ese caso se IMPORTA en
     * vez de crearse — un secreto que ya existe no puede "crearse" de nuevo
     * vía CloudFormation (falla con AlreadyExists, mismo patron que la
     * identidad de dominio SES).
     *
     * @default false
     */
    readonly zohoSecretYaExiste?: boolean;
  }

  /**
   * Secrets: Credenciales gestionadas por AWS Secrets Manager.
   *
   * Los secretos generados nacen con valores seguros; los secretos de integraciones
   * externas nacen vacios y deben rellenarse en Secrets Manager antes del deploy app.
   * Los roles ECS reciben permisos de lectura (grantRead) desde el stack principal.
   */
  export class Secrets extends Construct {
    public readonly dbSecret: secretsmanager.Secret;
    public readonly appSecret: secretsmanager.Secret;
    public readonly zohoSecret: secretsmanager.ISecret;
    public readonly keycloakAdminSecret: secretsmanager.Secret;
    public readonly smtpSecret: secretsmanager.Secret;
    public readonly sagrilaftSecret: secretsmanager.Secret;
    public readonly tusdatosSecret: secretsmanager.Secret;

    constructor(scope: Construct, id: string, props: SecretsProps) {
      super(scope, id);

      const { ambiente, zohoSecretYaExiste } = props;

      this.dbSecret = new secretsmanager.Secret(this, 'DbSecret', {
        secretName: ruta(ambiente, 'db'),
        removalPolicy: cdk.RemovalPolicy.RETAIN,
        generateSecretString: {
          secretStringTemplate: '{"username": "sagrilaft_user"}',
          generateStringKey: 'password',
          excludePunctuation: true,
          passwordLength: 32,
        },
      });

      this.appSecret = new secretsmanager.Secret(this, 'AppSecret', {
        secretName: ruta(ambiente, 'api'),
        removalPolicy: cdk.RemovalPolicy.RETAIN,
        generateSecretString: {
          secretStringTemplate: '{}',
          generateStringKey: 'secret_key',
          excludePunctuation: true,
          passwordLength: 64,
        },
      });

      this.zohoSecret = zohoSecretYaExiste
        ? secretsmanager.Secret.fromSecretNameV2(
          this, 'ZohoCredentialsSecret', ruta(ambiente, 'zoho'),
        )
        : new secretsmanager.Secret(this, 'ZohoCredentialsSecret', {
          secretName: ruta(ambiente, 'zoho'),
          removalPolicy: cdk.RemovalPolicy.RETAIN,
          secretStringValue: cdk.SecretValue.unsafePlainText(JSON.stringify({
            client_id: '',
            client_secret: '',
            refresh_token: '',
            webhook_secret: '',
          })),
        });

      this.keycloakAdminSecret = new secretsmanager.Secret(this, 'KeycloakAdminSecret', {
        secretName: ruta(ambiente, 'auth'),
        removalPolicy: cdk.RemovalPolicy.RETAIN,
        generateSecretString: {
          secretStringTemplate: '{"username": "admin"}',
          generateStringKey: 'password',
          excludePunctuation: true,
          passwordLength: 32,
        },
      });

      this.smtpSecret = new secretsmanager.Secret(this, 'SmtpCredentialsSecret', {
        secretName: ruta(ambiente, 'smtp'),
        removalPolicy: cdk.RemovalPolicy.RETAIN,
        secretStringValue: cdk.SecretValue.unsafePlainText(JSON.stringify({
          username: '',
          password: '',
        })),
      });

      // Circuito anterior (retirado): el backend ya no lo usa para arrancar. Se conserva
      // para no borrar en el despliegue un secreto que pudo haberse rellenado; las
      // credenciales vigentes de Tusdatos están en tusdatosSecret.
      this.sagrilaftSecret = new secretsmanager.Secret(this, 'SagrilaftCredentialsSecret', {
        secretName: ruta(ambiente, 'listas'),
        removalPolicy: cdk.RemovalPolicy.RETAIN,
        secretStringValue: cdk.SecretValue.unsafePlainText(JSON.stringify({
          api_key: '',
        })),
      });

      // Credenciales de Tusdatos para la modalidad externa de listas (LISTAS_TUSDATOS_*).
      // Producción usa `token` (API Token Bearer); el sandbox usa `usuario` y `clave`.
      // Nace vacío: el backend no arranca en modo externo hasta rellenar uno de los dos.
      this.tusdatosSecret = new secretsmanager.Secret(this, 'TusdatosCredentialsSecret', {
        secretName: ruta(ambiente, 'tusdatos'),
        removalPolicy: cdk.RemovalPolicy.RETAIN,
        secretStringValue: cdk.SecretValue.unsafePlainText(JSON.stringify({
          token: '',
          usuario: '',
          clave: '',
        })),
      });
    }

    /** Otorga permisos de lectura de todos los secretos a un rol IAM. */
    public grantReadAll(grantee: cdk.aws_iam.IGrantable): void {
      this.dbSecret.grantRead(grantee);
      this.appSecret.grantRead(grantee);
      this.zohoSecret.grantRead(grantee);
      this.keycloakAdminSecret.grantRead(grantee);
      this.smtpSecret.grantRead(grantee);
      this.sagrilaftSecret.grantRead(grantee);
      this.tusdatosSecret.grantRead(grantee);
    }
  }
