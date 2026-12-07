/**
 * Barra de progreso del formulario multipágina.
 *
 * En modo EN_CORRECCION, los pasos que contienen campos marcados muestran
 * un punto naranja mientras tengan campos pendientes y un borde verde cuando
 * ya se corrigieron todos.
 *
 * Si la navegación está guiada (`rutaCorreccion`), los pasos fuera de la ruta
 * se muestran bloqueados: no requieren cambios y no se puede saltar a ellos.
 */

import { useCorreccion } from '../context/CorreccionContext';
import { ETIQUETAS_PASOS } from '../data/formularioConfig';

function _textoTitulo({ bloqueado, pendientes, tieneCorrecciones }) {
  if (bloqueado) return 'Este paso no requiere correcciones';
  if (!tieneCorrecciones) return undefined;
  if (pendientes === 0) return 'Correcciones de este paso completadas';
  return `${pendientes} ${pendientes === 1 ? 'campo pendiente' : 'campos pendientes'} de corrección`;
}

export default function ProgressBar({ currentStep, totalSteps, pasosVisibles, rutaCorreccion = null, onStepClick }) {
  const { activa, pasosConCorreccion, pendientesPorPaso } = useCorreccion();
  const pasos = pasosVisibles?.length ? pasosVisibles : Array.from({ length: totalSteps }, (_, i) => i + 1);
  const indiceActual = Math.max(pasos.indexOf(currentStep), 0);
  const totalVisible = pasos.length;
  const numeroPasoVisible = indiceActual + 1;

  const percentage = (numeroPasoVisible / totalVisible) * 100;

  return (
    <div className="progress-container">
      <div className="progress-header">
        <span className="progress-title">Progreso del formulario</span>
        <span className="progress-step-info">Paso {numeroPasoVisible} de {totalVisible}</span>
      </div>

      <div className="progress-bar-track">
        <div
          className="progress-bar-fill"
          style={{ width: `${percentage}%` }}
        />
      </div>

      <div className="progress-steps">
        {pasos.map((stepNum) => {
          const label = ETIQUETAS_PASOS[stepNum - 1];
          const isActive    = stepNum === currentStep;
          const isCompleted = pasos.indexOf(stepNum) < indiceActual;
          const tieneCorrecciones = activa && pasosConCorreccion.includes(stepNum);
          const pendientes  = pendientesPorPaso.get(stepNum) ?? 0;
          const conPendientes = tieneCorrecciones && pendientes > 0;
          const subsanado   = tieneCorrecciones && pendientes === 0;
          const bloqueado   = Boolean(rutaCorreccion) && !rutaCorreccion.includes(stepNum) && !isActive;

          return (
            <div
              key={stepNum}
              className={[
                'progress-step-dot',
                isActive      ? 'active'                  : '',
                isCompleted   ? 'completed'               : '',
                conPendientes ? 'tiene-correcciones'      : '',
                subsanado     ? 'correcciones-subsanadas' : '',
                bloqueado     ? 'bloqueado'               : '',
              ].filter(Boolean).join(' ')}
              title={_textoTitulo({ bloqueado, pendientes, tieneCorrecciones })}
              aria-disabled={bloqueado || undefined}
              onClick={() => !bloqueado && onStepClick && onStepClick(stepNum)}
            >
              <div className="dot">
                {conPendientes && <span className="dot-correccion-badge" aria-hidden="true" />}
              </div>
              <span className="step-label">{label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
