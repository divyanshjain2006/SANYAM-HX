import { StatusBadge } from '@/components/StatusBadge.jsx';
import { shortId } from '@/utils/formatters.js';

export function AssociationsPanel({
  associations = [],
  loading = false,
  error = null,
  selectedObservationId = null,
  onSelectObservation,
}) {
  if (loading) {
    return <p className="field__hint">Loading candidate associations…</p>;
  }

  if (error) {
    return (
      <div className="notice-box notice-box--warn" role="status">
        <strong>Associations unavailable ({error.code}):</strong> {error.message}
      </div>
    );
  }

  if (associations.length === 0) {
    return (
      <p className="field__hint">
        No candidate association edges returned for the active run.
      </p>
    );
  }

  const relevant = selectedObservationId
    ? associations.filter(
        (e) =>
          e.modis_observation_id === selectedObservationId ||
          e.viirs_observation_id === selectedObservationId
      )
    : associations;

  const listToShow = relevant.length > 0 ? relevant : associations;

  return (
    <div className="stack-sm" data-testid="associations-panel">
      <div className="notice-box notice-box--info" style={{ fontSize: '0.82rem' }}>
        <strong>Many-to-many evidence graph:</strong> Candidate edges represent spatial/temporal
        compatibility under the selected algorithm, never confirmed physical fire events.{' '}
        <span className="mono">association_probability</span> is <span className="mono">null</span> in
        draft P0.
      </div>

      {selectedObservationId && relevant.length > 0 ? (
        <div className="field__hint">
          Showing {relevant.length} edge(s) connected to{' '}
          <span className="mono">{shortId(selectedObservationId)}</span> (out of {associations.length}{' '}
          total run edges).
        </div>
      ) : null}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Outcome</th>
              <th>MODIS Endpoint</th>
              <th>VIIRS Endpoint</th>
              <th>Distance / Δt</th>
              <th>Prob. (P0)</th>
              <th>Reasons &amp; Evidence</th>
            </tr>
          </thead>
          <tbody>
            {listToShow.map((edge) => (
              <tr key={edge.edge_id}>
                <td>
                  <StatusBadge status={edge.outcome} />
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn--sm mono"
                    onClick={() => onSelectObservation?.(edge.modis_observation_id)}
                  >
                    {shortId(edge.modis_observation_id)}
                  </button>
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn--sm mono"
                    onClick={() => onSelectObservation?.(edge.viirs_observation_id)}
                  >
                    {shortId(edge.viirs_observation_id)}
                  </button>
                </td>
                <td className="mono">
                  {edge.centroid_distance_m === null
                    ? `dist: null (${edge.missing_reasons?.['/centroid_distance_m'] || 'MISSING'})`
                    : `${edge.centroid_distance_m} m`}
                  <br />
                  Δt: {edge.acquisition_delta_s === null ? 'null' : `${edge.acquisition_delta_s} s`}
                </td>
                <td className="mono">
                  {edge.association_probability === null ? 'null' : edge.association_probability}
                  <div className="field__hint">
                    {edge.missing_reasons?.['/association_probability'] || ''}
                  </div>
                </td>
                <td>
                  <div className="mono">{edge.reason_codes.join(', ')}</div>
                  <div className="field__hint mono">
                    refs: {edge.evidence_refs.map((r) => shortId(r, 12)).join(', ')}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
