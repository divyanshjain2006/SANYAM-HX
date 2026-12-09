import { StatusBadge } from '@/components/StatusBadge.jsx';
import { shortId } from '@/utils/formatters.js';

export function DispositionsPanel({
  dispositions = [],
  loading = false,
  error = null,
  selectedObservationId = null,
  onSelectObservation,
}) {
  if (loading) {
    return <p className="field__hint">Loading observation dispositions…</p>;
  }

  if (error) {
    return (
      <div className="notice-box notice-box--warn" role="status">
        <strong>Dispositions unavailable ({error.code}):</strong> {error.message}
      </div>
    );
  }

  if (dispositions.length === 0) {
    return <p className="field__hint">No dispositions available for this run.</p>;
  }

  return (
    <div className="stack-sm" data-testid="dispositions-panel">
      <div className="notice-box notice-box--info" style={{ fontSize: '0.82rem' }}>
        <strong>Disposition semantics:</strong> <span className="mono">UNMATCHED</span> means a
        complete eligible search found zero qualifying edges.{' '}
        <span className="mono">NOT_EVALUATED</span> means missing inputs or incomplete eligibility
        prevented evaluation.
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Observation</th>
              <th>Disposition State</th>
              <th>Reason Codes</th>
            </tr>
          </thead>
          <tbody>
            {dispositions.map((disp) => {
              const isSelected = disp.observation_id === selectedObservationId;
              return (
                <tr
                  key={disp.disposition_id}
                  className={isSelected ? 'row-selected' : ''}
                >
                  <td>
                    <button
                      type="button"
                      className="btn btn--sm mono"
                      onClick={() => onSelectObservation?.(disp.observation_id)}
                    >
                      {shortId(disp.observation_id)}
                    </button>
                  </td>
                  <td>
                    <StatusBadge status={disp.state} />
                  </td>
                  <td className="mono">{disp.reason_codes.join(', ')}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
