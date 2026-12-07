import { describe, it, expect } from 'vitest';
import { CARGOS_JUNTA_DIRECTIVA } from './formularioConfig';

describe('CARGOS_JUNTA_DIRECTIVA', () => {
  it('ya no ofrece Gerente General / Representante Legal', () => {
    expect(CARGOS_JUNTA_DIRECTIVA).not.toContain('Gerente General / Representante Legal');
  });

  it('conserva los demás cargos', () => {
    expect(CARGOS_JUNTA_DIRECTIVA).toEqual([
      'Presidente',
      'Gerente Suplente',
      'Segundo Suplente del Gerente',
      'Junta Directiva Principal Primer Renglón',
      'Junta Directiva Principal Segundo Renglón',
      'Junta Directiva Principal Tercer Renglón',
    ]);
  });
});
