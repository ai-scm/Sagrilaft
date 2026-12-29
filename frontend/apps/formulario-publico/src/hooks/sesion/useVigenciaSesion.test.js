import { renderHook, act } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { useVigenciaSesion } from './useVigenciaSesion';
import { api } from '../../services/api';

vi.mock('../../services/api', () => ({ api: { renovarSesion: vi.fn() } }));

const MINUTO = 60 * 1000;

function montar(venceEnMinutos, extra = {}) {
  const alRenovar = vi.fn();
  const alVencer = vi.fn();
  const props = { formularioId: 'f-1', venceMs: Date.now() + venceEnMinutos * MINUTO, activa: true, alRenovar, alVencer, ...extra };
  const hook = renderHook((p) => useVigenciaSesion(p), { initialProps: props });
  return { ...hook, alRenovar, alVencer, props };
}

const actuar = () => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));

describe('useVigenciaSesion', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('no renueva con una pestaña abierta sin uso', async () => {
    montar(60);
    await act(async () => { vi.advanceTimersByTime(20 * MINUTO); });
    expect(api.renovarSesion).not.toHaveBeenCalled();
  });

  it('la actividad renueva, como mucho una vez cada 5 minutos', async () => {
    api.renovarSesion.mockResolvedValue(Date.now() + 60 * MINUTO);
    const { alRenovar } = montar(60);

    await act(async () => { actuar(); });  // recién ingresó: todavía no toca
    expect(api.renovarSesion).not.toHaveBeenCalled();

    await act(async () => { vi.advanceTimersByTime(5 * MINUTO); actuar(); actuar(); actuar(); });
    expect(api.renovarSesion).toHaveBeenCalledTimes(1);
    expect(api.renovarSesion).toHaveBeenCalledWith('f-1');
    expect(alRenovar).toHaveBeenCalled();

    await act(async () => { vi.advanceTimersByTime(2 * MINUTO); actuar(); });
    expect(api.renovarSesion).toHaveBeenCalledTimes(1);
  });

  it('el aviso aparece 5 minutos antes del vencimiento de la llave actual', async () => {
    const { result } = montar(12);
    expect(result.current.avisoVisible).toBe(false);

    await act(async () => { vi.advanceTimersByTime(7 * MINUTO - 1000); });
    expect(result.current.avisoVisible).toBe(false);

    await act(async () => { vi.advanceTimersByTime(2000); });
    expect(result.current.avisoVisible).toBe(true);
    expect(result.current.minutos).toBe(5);
  });

  it('un vencimiento nuevo (renovación) quita el aviso y lo recalcula', async () => {
    const { result, rerender, props } = montar(4);
    expect(result.current.avisoVisible).toBe(true);

    rerender({ ...props, venceMs: Date.now() + 60 * MINUTO });
    expect(result.current.avisoVisible).toBe(false);
  });

  it('al vencer avisa para cerrar la sesión', async () => {
    const { alVencer } = montar(1);
    await act(async () => { vi.advanceTimersByTime(MINUTO + 10); });
    expect(alVencer).toHaveBeenCalledTimes(1);
  });

  it('si ya venció mientras la pestaña estaba en segundo plano, cierra al volver', async () => {
    const { alVencer } = montar(10);
    vi.setSystemTime(Date.now() + 11 * MINUTO);  // equipo suspendido: los temporizadores no corrieron
    await act(async () => { document.dispatchEvent(new Event('visibilitychange')); });
    expect(alVencer).toHaveBeenCalled();
  });

  it('en el tope (la renovación ya no alarga la llave) lo indica y deja de renovar', async () => {
    api.renovarSesion.mockResolvedValue(Date.now() + 4 * MINUTO);
    const { result } = montar(4);

    await act(async () => { await result.current.seguirTrabajando(); });
    expect(result.current.enTope).toBe(true);

    await act(async () => { vi.advanceTimersByTime(6 * MINUTO); actuar(); });
    expect(api.renovarSesion).toHaveBeenCalledTimes(1);
  });

  it('sin sesión activa no hace nada', async () => {
    const { alVencer, result } = montar(1, { activa: false });
    await act(async () => { vi.advanceTimersByTime(2 * MINUTO); actuar(); });
    expect(alVencer).not.toHaveBeenCalled();
    expect(api.renovarSesion).not.toHaveBeenCalled();
    expect(result.current.avisoVisible).toBe(false);
  });
});
