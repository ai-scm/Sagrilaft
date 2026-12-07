import { renderHook } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import { useCorreccionPendiente } from './useCorreccionPendiente';

describe('useCorreccionPendiente', () => {
  it('ignora campos marcados que ya no existen en el catálogo', () => {
    const raw = JSON.stringify({
      especificaciones: 'Corregir',
      campos: ['clasificacion_actividad', 'razon_social'],
    });
    const { result } = renderHook(() => useCorreccionPendiente('en_correccion', raw));
    expect([...result.current.camposIdentificados]).toEqual(['razon_social']);
    expect(result.current.pasosConCorreccion).toEqual([2]);
  });
});
