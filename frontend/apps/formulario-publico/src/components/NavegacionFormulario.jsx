/**
 * Barra de navegación del formulario multipágina.
 * Controla: Anterior, Guardar Borrador, Siguiente / Radicar.
 *
 * La navegación se bloquea completamente cuando:
 * - `bloqueadoPorAnalisis`: hay documentos siendo procesados por IA.
 *
 * `hayPasoAnterior` permite ocultar «Anterior» cuando la navegación guiada de
 * corrección ya está en el primer paso de la ruta. Si no se pasa, se usa step > 1.
 */
export default function NavegacionFormulario({
  step, totalSteps, saving, lastSaved,
  onPrev, onNext, onSaveDraft, onSubmit,
  bloqueadoPorAnalisis = false,
  bloqueadoPorDisclaimer = false,
  hayPasoAnterior,
}) {
  const mostrarAnterior = hayPasoAnterior ?? step > 1;
  const navegacionBloqueada = bloqueadoPorAnalisis;
  const envioBloqueado = saving || bloqueadoPorDisclaimer;
  const estiloBotonBloqueado = navegacionBloqueada
    ? { opacity: 0.5, cursor: 'not-allowed', pointerEvents: 'none' }
    : undefined;

  return (
    <div className="form-card">
      {lastSaved && lastSaved.fecha && (
        <div style={{ fontSize: '0.78rem', color: 'var(--gray-400)', textAlign: 'right', marginBottom: '8px' }}>
          {lastSaved.tipo === 'local' 
            ? `Guardado localmente: ${lastSaved.fecha.toLocaleTimeString('es-CO')}` 
            : `Sincronizado en la nube: ${lastSaved.fecha.toLocaleTimeString('es-CO')}`}
        </div>
      )}
      <div className="form-actions">
        <div>
          {mostrarAnterior && (
            <button
              type="button"
              className="btn btn-outline"
              onClick={onPrev}
              disabled={navegacionBloqueada}
              style={estiloBotonBloqueado}
            >
              ← Anterior
            </button>
          )}
        </div>
        <div className="form-actions-right">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onSaveDraft}
            disabled={saving}
          >
            {saving ? '⏳ Guardando...' : '💾 Guardar Borrador'}
          </button>

          {step < totalSteps ? (
            <button
              type="button"
              className="btn btn-primary"
              onClick={onNext}
              disabled={navegacionBloqueada}
              style={estiloBotonBloqueado}
            >
              Siguiente →
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-success"
              onClick={onSubmit}
              disabled={envioBloqueado}
              style={bloqueadoPorDisclaimer ? { opacity: 0.5, cursor: 'not-allowed' } : undefined}
            >
              {saving ? '⏳ Enviando...' : '✅ Radicar Formulario'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
