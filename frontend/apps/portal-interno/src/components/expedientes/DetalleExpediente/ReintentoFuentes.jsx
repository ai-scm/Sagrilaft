// «Reintentar fuentes pendientes»: pide a Tusdatos que vuelva a consultar, sin costo, las fuentes que
// no pudo consultar. No es una consulta nueva (eso es «Forzar actualización», que sí gasta crédito).
// `estado` viene del detalle de la consulta (`reintento_fuentes`); sin fuentes pendientes no se muestra.
// Las primeras 72 horas reintenta Tusdatos (cada 15 minutos) y el servidor da el botón no disponible;
// después no hay máximo, pero entre dos recargas de la misma persona hay una espera.

function fecha(valor) {
  return new Date(valor).toLocaleString();
}

function explicacion({ recarga_proveedor_hasta: hasta, recargas_pedidas: pedidas }) {
  const contador = pedidas ? ` Recargas pedidas para esta persona: ${pedidas}.` : '';
  if (hasta && new Date(hasta) > new Date()) {
    return `Tusdatos las reintenta sola, cada 15 minutos y sin costo, hasta el ${fecha(hasta)}. Desde entonces podrá pedir aquí `
      + `una recarga cuando lo necesite.${contador}`;
  }
  return `Tusdatos ya no las reintenta sola. Puede pedir una recarga, sin costo, cuando lo necesite (una cada 30 minutos `
    + `por persona consultada).${contador}`;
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
