import { Duration, RemovalPolicy } from 'aws-cdk-lib';
import * as s3 from 'aws-cdk-lib/aws-s3';
import { Construct } from 'constructs';

import { nombre } from '../nomenclatura';

export interface StorageProps {
  readonly ambiente: string;
  readonly dominioPortal: string;
}

/**
 * Storage: Bucket S3 con estructura de carpetas por empresa.
 *
 * Estructura:
 *   s3://bucket/<nit>/adjuntos/     ← docs subidos al formulario
 *   s3://bucket/<nit>/formularios/  ← PDF del formulario radicado
 *   s3://bucket/<nit>/manuales/     ← cargas manuales del portal
 *   s3://bucket/<nit>/reportes/     ← reportes finales
 *   s3://bucket/tmp/                ← documentos de borradores sin radicar
 *
 * El backend genera presigned URLs para descargas desde el portal interno.
 */

/** Carpeta donde el backend guarda los documentos de un borrador hasta que se radica. */
export const PREFIJO_TEMPORALES = 'tmp/';

/**
 * Días que se conservan los documentos de un borrador sin radicar.
 *
 * Es igual al plazo que tiene la contraparte para radicar: el acceso vence a los 15 días
 * hábiles (DIAS_HABILES_VIGENCIA_ACCESO en backend/domain/utils/fechas.py), que son como
 * máximo 21 días de calendario. S3 redondea el borrado a la medianoche UTC siguiente, así
 * que nunca borra un documento mientras el acceso sigue vigente. Si cambia uno de los dos
 * plazos hay que cambiar el otro; tests/contracts/test_conservacion_temporales.py lo revisa.
 *
 * En producción el bucket guarda versiones: el mismo plazo se aplica a las copias viejas
 * que quedan en tmp/ cuando un documento se radica, se reemplaza o se borra. La regla solo
 * mira tmp/, así que no toca los documentos definitivos de CLIENTES/ ni PROVEEDORES/.
 */
export const DIAS_CONSERVACION_TEMPORALES = 21;
export class Storage extends Construct {
  public readonly bucket: s3.Bucket;

  constructor(scope: Construct, id: string, props: StorageProps) {
    super(scope, id);

    this.bucket = new s3.Bucket(this, 'Uploads', {
      bucketName: nombre(props.ambiente, 'storage'),
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      versioned: props.ambiente === 'prod',
      removalPolicy: RemovalPolicy.RETAIN,
      cors: [
        {
          allowedMethods: [s3.HttpMethods.GET, s3.HttpMethods.HEAD],
          allowedOrigins: [
            `https://${props.dominioPortal}`, // Dominio inyectado por ambiente
            'http://localhost:3000',          // Desarrollo local de React
            'http://localhost:5173'           // Desarrollo local de Vite
          ],
          allowedHeaders: ['*'],
          exposedHeaders: [
            'Content-Disposition',
            'Content-Type',
            'Content-Length',
            'ETag'
          ],
          maxAge: 3000,
        }
      ],
      lifecycleRules: [
        {
          id: 'expire-tmp',
          prefix: PREFIJO_TEMPORALES,
          expiration: Duration.days(DIAS_CONSERVACION_TEMPORALES),
          noncurrentVersionExpiration: Duration.days(DIAS_CONSERVACION_TEMPORALES),
        },
      ],
    });
  }
}
