/**
 * Valores de contexto que comparten las pruebas.
 *
 * Staging y prod exigen un certificado emitido por Cloud en la misma cuenta y región del
 * stack (ver sagrilaft-stack.ts). Las pruebas usan la cuenta ficticia 123456789012.
 */
export const CUENTA_PRUEBA = '123456789012';
export const CERTIFICADO_PRUEBA =
  `arn:aws:acm:us-east-1:${CUENTA_PRUEBA}:certificate/00000000-0000-0000-0000-000000000000`;
