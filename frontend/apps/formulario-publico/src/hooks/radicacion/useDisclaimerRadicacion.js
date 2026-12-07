import { useCallback, useState } from 'react';

export const DISCLAIMER_RADICACION = {
  badge: 'ATENCIÓN',
  titulo: 'Confirmación obligatoria antes de radicar',
  resumen: 'Antes de continuar, ten en cuenta lo siguiente:',
  puntos: [
    'Al radicar, el formulario pasa a revisión del equipo de la empresa. Ya no podrá modificarlo, salvo que se lo devuelvan para corregir.',
    'Si el formulario es aprobado, el representante legal recibirá por correo electrónico el formulario y el Certificado SAGRILAFT para firmarlos electrónicamente.',
  ],
  confirmacion:
    'He leído y entiendo este aviso, y confirmo que deseo continuar con la radicación del formulario.',
};

/**
 * Controla la confirmación obligatoria previa a la radicación del formulario.
 *
 * Mantiene aisladas tres responsabilidades:
 * - estado del checkbox
 * - validación obligatoria
 * - limpieza del estado cuando se requiera reiniciar la confirmación
 */
export function useDisclaimerRadicacion() {
  const [aceptado, setAceptado] = useState(false);
  const [mensajeError, setMensajeError] = useState('');

  const actualizarAceptacion = useCallback((nuevoValor) => {
    setAceptado(Boolean(nuevoValor));
    if (nuevoValor) {
      setMensajeError('');
    }
  }, []);

  const validarDisclaimer = useCallback(() => {
    if (!aceptado) {
      setMensajeError('Debe confirmar que leyó el aviso antes de radicar el formulario.');
      return false;
    }

    setMensajeError('');
    return true;
  }, [aceptado]);

  const limpiarDisclaimer = useCallback(() => {
    setAceptado(false);
    setMensajeError('');
  }, []);

  return {
    aceptado,
    mensajeError,
    setAceptado: actualizarAceptacion,
    validarDisclaimer,
    limpiarDisclaimer,
  };
}
