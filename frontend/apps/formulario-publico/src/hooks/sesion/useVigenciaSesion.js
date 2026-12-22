/**
 * Hook: useVigenciaSesion
 *
 * Mantiene viva la sesión mientras la persona trabaja y la cierra cuando deja de hacerlo.
 *
 * - Renovación por actividad: al escribir, tocar o hacer clic se renueva la llave, como
 *   mucho una vez cada 5 minutos. Una pestaña abierta sin uso no se renueva sola.
 * - Aviso: 5 minutos antes del vencimiento de la llave actual aparece un aviso con un
 *   botón para seguir trabajando.
 * - Vencimiento: a la hora de vencer (o al volver a la pestaña si ya venció) se cierra.
 * - Tope: si al renovar la llave no se alarga (12 horas desde el ingreso o fin del
 *   acceso), se avisa que hay que volver a ingresar y no se insiste en renovar.
 *
 * Un 401 en cualquier petición lo atiende el manejador global (DiligenciamientoContext).
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../services/api';
import {
  AVISO_ANTES_MS,
  llegoAlTope,
  minutosRestantes,
  tocaRenovar,
} from '../../utils/vencimientoSesion';

const EVENTOS_DE_ACTIVIDAD = ['pointerdown', 'keydown', 'input'];

export function useVigenciaSesion({ formularioId, venceMs, activa, alRenovar, alVencer }) {
  const ultimaRenovacion = useRef(Date.now());
  const renovando = useRef(false);
  const [enTope, setEnTope] = useState(false);
  const [avisoVisible, setAvisoVisible] = useState(false);
  const [ahora, setAhora] = useState(() => Date.now());

  // Cada vencimiento nuevo es una llave recién emitida (ingreso, recarga o renovación).
  useEffect(() => {
    ultimaRenovacion.current = Date.now();
  }, [venceMs]);

  useEffect(() => {
    if (!activa) setEnTope(false);
  }, [activa]);

  const renovar = useCallback(async () => {
    if (!formularioId || renovando.current) return;
    renovando.current = true;
    try {
      const nuevo = await api.renovarSesion(formularioId);
      ultimaRenovacion.current = Date.now();
      if (nuevo) {
        setEnTope(llegoAlTope(nuevo));
        alRenovar(nuevo);
      }
    } catch {
      // 401: lo atiende el manejador global. Un fallo de red se reintenta con la
      // próxima actividad; la llave actual sigue sirviendo hasta su vencimiento.
    } finally {
      renovando.current = false;
    }
  }, [formularioId, alRenovar]);

  // Renovación por actividad, como mucho cada 5 minutos.
  useEffect(() => {
    if (!activa || enTope) return undefined;
    const alActuar = () => {
      if (tocaRenovar(ultimaRenovacion.current)) renovar();
    };
    EVENTOS_DE_ACTIVIDAD.forEach(evento => window.addEventListener(evento, alActuar, { capture: true, passive: true }));
    return () => {
      EVENTOS_DE_ACTIVIDAD.forEach(evento => window.removeEventListener(evento, alActuar, { capture: true }));
    };
  }, [activa, enTope, renovar]);

  // Aviso 5 minutos antes y cierre al vencer, calculados con el vencimiento actual.
  useEffect(() => {
    if (!activa || !venceMs) {
      setAvisoVisible(false);
      return undefined;
    }
    const restante = venceMs - Date.now();
    if (restante <= 0) {
      alVencer();
      return undefined;
    }
    setAvisoVisible(restante <= AVISO_ANTES_MS);
    const temporizadorAviso = setTimeout(() => setAvisoVisible(true), Math.max(0, restante - AVISO_ANTES_MS));
    const temporizadorVence = setTimeout(alVencer, restante);
    return () => {
      clearTimeout(temporizadorAviso);
      clearTimeout(temporizadorVence);
    };
  }, [activa, venceMs, alVencer]);

  // Con la pestaña en segundo plano o el equipo suspendido los temporizadores se atrasan:
  // al volver se revisa enseguida.
  useEffect(() => {
    if (!activa || !venceMs) return undefined;
    const alVolver = () => {
      if (document.visibilityState !== 'visible') return;
      const restante = venceMs - Date.now();
      if (restante <= 0) alVencer();
      else setAvisoVisible(restante <= AVISO_ANTES_MS);
    };
    document.addEventListener('visibilitychange', alVolver);
    return () => document.removeEventListener('visibilitychange', alVolver);
  }, [activa, venceMs, alVencer]);

  // Cuenta regresiva del aviso.
  useEffect(() => {
    if (!avisoVisible) return undefined;
    setAhora(Date.now());
    const intervalo = setInterval(() => setAhora(Date.now()), 1000);
    return () => clearInterval(intervalo);
  }, [avisoVisible]);

  return {
    avisoVisible: activa && avisoVisible,
    minutos: venceMs ? minutosRestantes(venceMs, ahora) : 0,
    enTope,
    seguirTrabajando: renovar,
  };
}
