import { useState } from 'react';
import { api } from '../services/api';
import { useDiligenciamiento } from '../context/DiligenciamientoContext';

/** Descarga un archivo ya recibido (blob) con su nombre. */
function _guardarArchivo(archivo, nombre) {
  const url = URL.createObjectURL(archivo);
  const enlace = document.createElement('a');
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/**
 * Vista de confirmación tras enviar exitosamente el formulario.
 *
 * El PDF se pide con la sesión (cookie) y por el id del formulario. Con S3 el backend
 * responde un enlace temporal que descarga el archivo; en local, el archivo mismo.
 */
export default function SubmittedView({ formularioId, codigoPeticion }) {
  const { salir } = useDiligenciamiento();
  const [descargando, setDescargando] = useState(false);
  const [errorPdf, setErrorPdf] = useState(null);

  const descargarPdf = async () => {
    setDescargando(true);
    setErrorPdf(null);
    try {
      const pdf = await api.obtenerPdf(formularioId);
      if (pdf.url) window.location.assign(pdf.url);  // el enlace de S3 llega como descarga
      else _guardarArchivo(pdf.archivo, pdf.nombre);
    } catch (err) {
      setErrorPdf(err?.status === 401
        ? 'Su sesión terminó, por eso no se puede descargar el PDF. Si lo necesita, solicítelo al área responsable.'
        : 'No se pudo descargar el PDF. Intente nuevamente.');
    } finally {
      setDescargando(false);
    }
  };

  return (
    <div className="app-container">
      <header className="app-header">
        <h1>FORMULARIO DE VINCULACIÓN DE CONTRAPARTE</h1>
        <p className="subtitle">SAGRILAFT - Sistema de Autocontrol de Riesgo de LA/FT</p>
        {codigoPeticion && <div className="codigo-peticion">Código: {codigoPeticion}</div>}
      </header>
      <main className="main-content">
        <div className="form-card" style={{ textAlign: 'center', padding: '60px 40px' }}>
          <div style={{ marginBottom: '16px', display: 'flex', justifyContent: 'center' }}>
            <img src="/check_final.gif" alt="¡Éxito!" style={{ width: '80px', height: '80px', objectFit: 'contain' }} />
          </div>
          <h2 style={{ color: 'var(--gray-900)', marginBottom: '12px' }}>¡Formulario Enviado!</h2>
          <p style={{ color: 'var(--gray-500)', fontSize: '0.95rem', maxWidth: '500px', margin: '0 auto' }}>
            Su formulario ha sido recibido exitosamente. Se realizarán las validaciones
            correspondientes y será notificado del resultado, ya puede cerrar esta pestaña.
          </p>
          {codigoPeticion && (
            <>
              <div style={{
                marginTop: '24px', padding: '16px 24px',
                background: 'var(--primary-50)', borderRadius: 'var(--radius-md)',
                display: 'inline-block',
                marginBottom: '24px'
              }}>
                <span style={{ fontSize: '0.82rem', color: 'var(--gray-500)' }}>Código de seguimiento</span>
                <div style={{ fontSize: '1.3rem', fontWeight: '700', color: 'var(--primary-700)', marginTop: '4px' }}>
                  {codigoPeticion}
                </div>
              </div>

              <div>
                <button
                  type="button"
                  onClick={descargarPdf}
                  disabled={descargando || !formularioId}
                  className="btn btn-primary"
                  style={{ display: 'inline-flex', alignItems: 'center', gap: '8px' }}
                >
                  <svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-3 3m0 0l-3-3m3 3V4" />
                  </svg>
                  {descargando ? 'Preparando PDF...' : 'Descargar formulario en PDF'}
                </button>
                {errorPdf && (
                  <p role="alert" style={{ color: 'var(--error)', fontSize: '0.9rem', marginTop: '12px' }}>{errorPdf}</p>
                )}
              </div>
            </>
          )}
          <div style={{ marginTop: '24px' }}>
            <button type="button" className="btn btn-secondary" onClick={salir}>
              Salir
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
