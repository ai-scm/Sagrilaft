import { Stack } from 'aws-cdk-lib';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import { Construct } from 'constructs';

import { nombre } from '../nomenclatura';

export interface NetworkingProps {
  readonly ambiente: string;
  readonly habilitarNatEgress: boolean;
}

/**
 * Networking: VPC con subnets públicas/privadas y Security Groups.
 * El modulo CDK de red se usa aqui solo para VPC, subnets, endpoints y SG.
 *
 * Topología:
 *   Internet → ALB (sgAlb, puertos 80/443)
 *     → ECS Fargate (sgEcs, puertos app solo desde ALB)
 *       → RDS (sgRds, puerto 5432 solo desde ECS)
 */
export class Networking extends Construct {
  public readonly vpc: ec2.Vpc;
  public readonly sgAlb: ec2.SecurityGroup;
  public readonly sgEcs: ec2.SecurityGroup;
  public readonly sgRds: ec2.SecurityGroup;
  public readonly ecsSubnetType: ec2.SubnetType;

  constructor(scope: Construct, id: string, props: NetworkingProps) {
    super(scope, id);

    const usaEgressExterno = props.habilitarNatEgress;
    this.ecsSubnetType = usaEgressExterno
      ? ec2.SubnetType.PRIVATE_WITH_EGRESS
      : ec2.SubnetType.PRIVATE_ISOLATED;

    this.vpc = new ec2.Vpc(this, 'Vpc', {
      availabilityZones: [`${Stack.of(this).region}a`, `${Stack.of(this).region}b`],
      natGateways: usaEgressExterno ? 1 : 0,
      subnetConfiguration: [
        {
          name: 'public',
          subnetType: ec2.SubnetType.PUBLIC,
          cidrMask: 24,
        },
        {
          name: 'private',
          subnetType: usaEgressExterno ? ec2.SubnetType.PRIVATE_WITH_EGRESS : ec2.SubnetType.PRIVATE_ISOLATED,
          cidrMask: 24,
        },
      ],
    });

    this.sgAlb = new ec2.SecurityGroup(this, 'SgAlb', {
      vpc: this.vpc,
      securityGroupName: nombre(props.ambiente, 'lb'),
      description: 'ALB',
    });
    this.sgAlb.addIngressRule(ec2.Peer.anyIpv4(), ec2.Port.tcp(80), 'HTTP');
    this.sgAlb.addIngressRule(ec2.Peer.anyIpv4(), ec2.Port.tcp(443), 'HTTPS');

    this.sgEcs = new ec2.SecurityGroup(this, 'SgEcs', {
      vpc: this.vpc,
      securityGroupName: nombre(props.ambiente, 'ecs'),
      description: 'ECS Fargate services',
      allowAllOutbound: true,
    });
    this.sgEcs.addIngressRule(this.sgAlb, ec2.Port.tcp(8080), 'desde ALB to frontends/Keycloak ECS');
    this.sgEcs.addIngressRule(this.sgAlb, ec2.Port.tcp(8000), 'desde ALB to backend ECS');
    this.sgEcs.addIngressRule(this.sgEcs, ec2.Port.tcp(8080), 'trafico interno ECS hacia frontends/Keycloak');
    this.sgEcs.addIngressRule(this.sgEcs, ec2.Port.tcp(8000), 'trafico interno ECS hacia backend');

    this.sgRds = new ec2.SecurityGroup(this, 'SgRds', {
      vpc: this.vpc,
      securityGroupName: nombre(props.ambiente, 'db'),
      description: 'RDS postgres',
    });
    this.sgRds.addIngressRule(this.sgEcs, ec2.Port.tcp(5432), 'desde ECS Fargate');

    // Gratuito: S3 nunca pasa por el NAT (evita su cobro por GB).
    this.vpc.addGatewayEndpoint('S3GatewayEndpoint', {
      service: ec2.GatewayVpcEndpointAwsService.S3,
      subnets: [{ subnetType: this.ecsSubnetType }],
    });

    // Con NAT, las tareas ya llegan a las APIs de AWS por esa salida (cifrado TLS).
    // Los endpoints de interfaz cuestan 0,01 USD/h por endpoint y por zona
    // (10 × 2 zonas ≈ 146 USD/mes por ambiente), así que solo se crean en una red
    // aislada, donde son la única ruta. Ver docs/produccion/ESTIMACION_COSTOS_AWS.md.
    if (usaEgressExterno) {
      return;
    }

    const sgVpcEndpoints = new ec2.SecurityGroup(this, 'SgVpcEndpoints', {
      vpc: this.vpc,
      securityGroupName: nombre(props.ambiente, 'net'),
      description: 'VPC endpoints para ECS Fargate sin NAT',
    });
    sgVpcEndpoints.addIngressRule(this.sgEcs, ec2.Port.tcp(443), 'ECS hacia endpoints privados AWS');
    sgVpcEndpoints.addIngressRule(this.sgEcs, ec2.Port.tcp(587), 'ECS hacia SES SMTP privado');

    [
      ['EcrApiEndpoint', ec2.InterfaceVpcEndpointAwsService.ECR],
      ['EcrDockerEndpoint', ec2.InterfaceVpcEndpointAwsService.ECR_DOCKER],
      ['CloudWatchLogsEndpoint', ec2.InterfaceVpcEndpointAwsService.CLOUDWATCH_LOGS],
      ['SecretsManagerEndpoint', ec2.InterfaceVpcEndpointAwsService.SECRETS_MANAGER],
      ['SsmEndpoint', ec2.InterfaceVpcEndpointAwsService.SSM],
      ['SsmMessagesEndpoint', ec2.InterfaceVpcEndpointAwsService.SSM_MESSAGES],
      ['SesApiEndpoint', ec2.InterfaceVpcEndpointAwsService.EMAIL],
      ['SesSmtpEndpoint', ec2.InterfaceVpcEndpointAwsService.EMAIL_SMTP],
      ['BedrockRuntimeEndpoint', new ec2.InterfaceVpcEndpointService(`com.amazonaws.${Stack.of(this).region}.bedrock-runtime`, 443)],
      // El backend pide aquí el rol de Bedrock antes de llamar al modelo.
      ['StsEndpoint', ec2.InterfaceVpcEndpointAwsService.STS],
    ].forEach(([id, service]) => {
      this.vpc.addInterfaceEndpoint(id as string, {
        service: service as ec2.IInterfaceVpcEndpointService,
        privateDnsEnabled: true,
        open: false,
        securityGroups: [sgVpcEndpoints],
        subnets: { subnetType: this.ecsSubnetType },
      });
    });
  }
}
