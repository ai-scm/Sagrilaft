// Historial de eventos de una consulta (lo que el sistema registró mientras avanzaba). El servidor lo
// envía solo para las consultas indeterminadas, que no tienen resultado ni constancia; aquí solo se muestra.
export default function HistorialEventos({ eventos }) {
  if (!eventos?.length) return null;
  return <details className="listas-eventos" open>
    <summary>Historial de eventos</summary>
    <p className="listas-nota">Lo que registró el sistema mientras procesaba esta consulta, en orden. No se puede modificar.</p>
    <ol>{eventos.map((e, i) => <li key={`${e.tipo}-${i}`}>
      <time dateTime={e.creado_en}>{new Date(e.creado_en).toLocaleString()}</time> · {e.descripcion}
      {!!e.datos.length && <span className="listas-eventos__datos"> ({e.datos.join(' · ')})</span>}
    </li>)}</ol>
  </details>;
}
