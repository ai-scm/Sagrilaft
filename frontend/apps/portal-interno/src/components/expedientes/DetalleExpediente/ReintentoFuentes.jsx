// «Reintentar fuentes pendientes»: pide a Tusdatos que vuelva a consultar, sin costo, las fuentes que
// no pudo consultar. No es una consulta nueva (eso es «Forzar actualización», que sí gasta crédito).
// `estado` viene del detalle de la consulta (`reintento_fuentes`); sin fuentes pendientes no se muestra.
// Mientras Tusdatos recarga sola (las primeras 72 horas) el servidor lo devuelve no disponible, con el motivo.

function fecha(valor) {
  return new Date(valor).toLocaleString();
}

function explicacion({ recarga_proveedor_hasta: hasta, recargas_usadas: usadas, recargas_maximas: maximas }) {
  const cupo = `Cada reintento cuenta dentro de las ${maximas} recargas de este reporte (van ${usadas}), sumando las que pide el sistema solo.`;
  if (usadas >= maximas) return cupo;
  if (hasta && new Date(hasta) > new Date()) {
    return `Tusdatos reintenta sola, cada 15 minutos y sin costo, las fuentes pendientes hasta el ${fecha(hasta)}. Desde entonces el sistema `
      + `las pide solo, una vez al día, y aquí podrá adelantar la siguiente. ${cupo}`;
  }
  return `Tusdatos ya no reintenta sola estas fuentes; el sistema las pide solo, una vez al día. Puede adelantar la siguiente aquí. ${cupo}`;
}

export default function ReintentoFuentes({ estado, ocupado, onReintentar }) {
  if (!estado) return null;
  return <div className="listas-reintento" aria-label="Fuentes pendientes">
    <p className="listas-nota">
      <strong>Fuentes pendientes:</strong> {estado.fuentes_pendientes.join(', ')}. {explicacion(estado)}
    </p>
    {!estado.disponible && estado.motivo && <p className="listas-nota">{estado.motivo}.</p>}
    <button type="button" className="btn-modal btn-modal-secondary" disabled={ocupado || !estado.disponible} onClick={onReintentar}>
      Reintentar fuentes pendientes
    </button>
  </div>;
}
