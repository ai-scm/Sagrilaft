import { describe, it, expect } from 'vitest';
import { llegoAlTope, minutosRestantes, tocaRenovar, venceEnRelojLocal } from './vencimientoSesion';

const MINUTO = 60 * 1000;

describe('vencimientoSesion', () => {
  it('mide el vencimiento con el reloj del servidor aunque el computador esté adelantado', () => {
    const servidor = Date.parse('2026-12-21T15:00:00Z');
    const vence = '2026-12-21T16:00:00Z';
    const relojLocalAdelantado = servidor + 10 * MINUTO;

    const venceLocal = venceEnRelojLocal(vence, servidor, relojLocalAdelantado);

    expect(venceLocal - relojLocalAdelantado).toBe(60 * MINUTO);  // faltan 60 minutos, no 50
  });

  it('sin la hora del servidor usa el vencimiento tal cual', () => {
    expect(venceEnRelojLocal('2026-12-21T16:00:00Z', null)).toBe(Date.parse('2026-12-21T16:00:00Z'));
  });

  it('un vencimiento ilegible no se usa', () => {
    expect(venceEnRelojLocal(undefined, null)).toBeNull();
  });

  it('cuenta los minutos restantes hacia arriba y nunca negativos', () => {
    expect(minutosRestantes(4 * MINUTO + 1, 0)).toBe(5);
    expect(minutosRestantes(-MINUTO, 0)).toBe(0);
  });

  it('renueva como mucho cada 5 minutos', () => {
    expect(tocaRenovar(0, 5 * MINUTO - 1)).toBe(false);
    expect(tocaRenovar(0, 5 * MINUTO)).toBe(true);
  });

  it('detecta el tope cuando la llave nueva no pasa del aviso', () => {
    expect(llegoAlTope(4 * MINUTO, 0)).toBe(true);
    expect(llegoAlTope(60 * MINUTO, 0)).toBe(false);
  });
});
