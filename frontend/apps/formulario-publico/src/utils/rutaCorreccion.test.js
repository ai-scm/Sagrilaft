import { describe, it, expect } from 'vitest';
import {
  calcularPasosConCorreccion,
  contarPendientesPorPaso,
  calcularRutaCorreccion,
  pasoSiguienteEn,
  pasoAnteriorEn,
  siguientePasoPendiente,
} from './rutaCorreccion';

const TODOS = [1, 2, 3, 4, 5, 6, 7, 8];

describe('rutaCorreccion', () => {
  it('ordena los pasos marcados e ignora campos fuera del catálogo', () => {
    expect(calcularPasosConCorreccion(['origen_fondos', 'razon_social', 'no_existe'])).toEqual([2, 8]);
    expect(calcularPasosConCorreccion([])).toEqual([]);
  });

  it('cuenta pendientes por paso', () => {
    const conteo = contarPendientesPorPaso(['razon_social', 'tipo_solicitud', 'origen_fondos']);
    expect(conteo.get(2)).toBe(2);
    expect(conteo.get(8)).toBe(1);
    expect(conteo.has(5)).toBe(false);
  });

  it('la ruta incluye los pasos marcados y siempre el último paso visible', () => {
    expect(calcularRutaCorreccion({ pasosConCorreccion: [2, 6], pasosVisibles: TODOS })).toEqual([2, 6, 8]);
    expect(calcularRutaCorreccion({ pasosConCorreccion: [8], pasosVisibles: TODOS })).toEqual([8]);
  });

  it('sin pasos marcados visibles no restringe la navegación', () => {
    expect(calcularRutaCorreccion({ pasosConCorreccion: [], pasosVisibles: TODOS })).toBeNull();
    const sinPaso4 = TODOS.filter(p => p !== 4);
    expect(calcularRutaCorreccion({ pasosConCorreccion: [4], pasosVisibles: sinPaso4 })).toBeNull();
    expect(calcularRutaCorreccion({ pasosConCorreccion: [4, 6], pasosVisibles: sinPaso4 })).toEqual([6, 8]);
  });

  it('calcula paso siguiente y anterior dentro de la ruta', () => {
    const ruta = [2, 6, 8];
    expect(pasoSiguienteEn(ruta, 2)).toBe(6);
    expect(pasoSiguienteEn(ruta, 3)).toBe(6);
    expect(pasoSiguienteEn(ruta, 8)).toBeNull();
    expect(pasoAnteriorEn(ruta, 6)).toBe(2);
    expect(pasoAnteriorEn(ruta, 2)).toBeNull();
  });

  it('el siguiente paso pendiente avanza y vuelve al inicio', () => {
    const pendientes = new Map([[2, 1], [6, 3]]);
    expect(siguientePasoPendiente(pendientes, 2)).toBe(6);
    expect(siguientePasoPendiente(pendientes, 6)).toBe(2);
    expect(siguientePasoPendiente(pendientes, 8)).toBe(2);
    expect(siguientePasoPendiente(new Map(), 2)).toBeNull();
  });
});
