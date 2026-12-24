import { useDiligenciamiento } from '../context/DiligenciamientoContext';

const estilos = {
  contenedor: {
    position: 'fixed',
    left: '50%',
    bottom: '24px',
    transform: 'translateX(-50%)',
    zIndex: 1000,
    width: 'calc(100% - 32px)',
    maxWidth: '560px',
    background: '#fff',
    border: '1.5px solid var(--warning, #d97706)',
    borderRadius: 'var(--radius-lg)',
    boxShadow: 'var(--shadow-xl)',
    padding: '16px 20px',
    display: 'flex',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: '12px',
  },
  texto: { flex: '1 1 260px', margin: 0, fontSize: '0.95rem', color: 'var(--gray-800)', lineHeight: 1.45 },
};

function _minutos(n) {
  return n === 1 ? '1 minuto' : `${n} minutos`;
}

/**
 * Aviso 5 minutos antes de que venza la sesión. Cualquier actividad (o el botón) la
 * renueva; si ya no se puede renovar más (tope), lo dice y no ofrece el botón.
 */
export default function AvisoVencimientoSesion() {
  const { vigencia } = useDiligenciamiento();
  if (!vigencia?.avisoVisible) return null;

  const { minutos, enTope, seguirTrabajando } = vigencia;

  return (
    <div style={estilos.contenedor} role="alert" aria-live="assertive">
      <p style={estilos.texto}>
        {enTope
          ? `Por seguridad, esta sesión no puede extenderse más y se cerrará en ${_minutos(minutos)}. Lo que ya guardó no se pierde: vuelva a ingresar con su código de petición y PIN.`
          : `Su sesión se cerrará en ${_minutos(minutos)} por inactividad. Lo que ya guardó no se pierde.`}
      </p>
      {!enTope && (
        <button type="button" className="btn btn-primary" onClick={seguirTrabajando}>
          Seguir trabajando
        </button>
      )}
    </div>
  );
}
