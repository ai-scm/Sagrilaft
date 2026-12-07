/**
 * Hook: useCorreccionPendiente
 *
 * Analiza el estado de corrección de un formulario EN_CORRECCION y expone
 * las primitivas que necesitan el formulario y sus campos para presentar
 * la información de forma contextualizada.
 *
 * SRP  : única responsabilidad = derivar el estado de corrección activa.
 * OCP  : extender campos no requiere cambiar este hook, solo el catálogo.
 * DIP  : consume CATALOGO_CORRECCIONES como abstracción; no conoce componentes.
 */

import { useMemo, useCallback } from 'react';
import { PASO_POR_CAMPO } from '@shared/data/catalogoCorrecciones';
import { calcularPasosConCorreccion } from '../../utils/rutaCorreccion';
import {
  MODO_TRABAJO_ACTUALIZACION_REABIERTA,
  ESTADO_FORM_EN_CORRECCION as ESTADO_EN_CORRECCION,
} from '@shared/utils/constantes';

/**
 * @typedef {Object} CorreccionPendiente
 * @property {boolean}  activa                   - true cuando el formulario está en corrección
 * @property {string}   especificaciones          - texto libre con la descripción del área
 * @property {Set<string>} camposIdentificados    - IDs de campos que requieren corrección
 * @property {number|null} pasoInicialCorreccion  - paso donde se ubica el primer campo marcado
 * @property {number[]} pasosConCorreccion        - pasos (ordenados) con al menos un campo marcado
 * @property {boolean}  navegacionGuiada          - true cuando la navegación debe limitarse a los pasos marcados
 * @property {function(string): boolean} esCampoConCorreccion - true si el campo está marcado
 */

/**
 * Parsea `campos_a_corregir` con compatibilidad hacia atrás:
 * - JSON nuevo: { tipo?, especificaciones, campos: [...] }
 * - Texto plano (registros pre-migración): se trata como especificación sin campos marcados
 */
function _parsearCorreccion(raw) {
  if (!raw) return { tipo: 'correccion', especificaciones: '', campos: [] };
  try {
    const parsed = JSON.parse(raw);
    return {
      tipo:             parsed.tipo ?? 'correccion',
      especificaciones: parsed.especificaciones ?? '',
      campos:           Array.isArray(parsed.campos) ? parsed.campos : [],
    };
  } catch {
    // Compatibilidad con el formato de texto plano anterior
    return { tipo: 'correccion', especificaciones: raw, campos: [] };
  }
}

/**
 * @param {string} estadoFormulario  - valor del enum EstadoFormulario del backend
 * @param {string|null} camposACorregirRaw - valor crudo de campos_a_corregir (JSON o texto)
 * @returns {CorreccionPendiente}
 */
export function useCorreccionPendiente(estadoFormulario, camposACorregirRaw) {
  const correccion = useMemo(() => {
    if (estadoFormulario !== ESTADO_EN_CORRECCION) {
      return { especificaciones: '', campos: [] };
    }
    return _parsearCorreccion(camposACorregirRaw);
  }, [estadoFormulario, camposACorregirRaw]);

  // Solo cuentan los campos que siguen en el catálogo: si una devolución vieja
  // marcó un campo que ya se quitó del formulario, el usuario no podría
  // corregirlo y el contador quedaría pendiente para siempre.
  const camposIdentificados = useMemo(
    () => new Set(correccion.campos.filter(id => id in PASO_POR_CAMPO)),
    [correccion.campos],
  );

  const pasosConCorreccion = useMemo(
    () => calcularPasosConCorreccion(camposIdentificados),
    [camposIdentificados],
  );

  const pasoInicialCorreccion = pasosConCorreccion[0] ?? null;

  const esCampoConCorreccion = useCallback(
    (nombreCampo) => camposIdentificados.has(nombreCampo),
    [camposIdentificados],
  );

  const activa = estadoFormulario === ESTADO_EN_CORRECCION;
  const esActualizacionReabierta = correccion.tipo === MODO_TRABAJO_ACTUALIZACION_REABIERTA;

  return {
    activa,
    esActualizacionReabierta,
    // En una actualización reabierta la contraparte puede revisar todo el
    // expediente, así que solo se guía la navegación en una corrección normal.
    navegacionGuiada:      activa && !esActualizacionReabierta && pasosConCorreccion.length > 0,
    especificaciones:      correccion.especificaciones,
    camposIdentificados,
    pasosConCorreccion,
    pasoInicialCorreccion,
    esCampoConCorreccion,
  };
}
