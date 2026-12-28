import { useEffect, useState } from 'react';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { Identifier } from '@/components/Identifier.jsx';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { createLatestRequestGuard } from '@/services/apiClient.js';
import { isAbortError } from '@/services/apiErrors.js';
import { usePublicationIntegrityState } from '@/features/experiments/experimentContext.js';

function comparisonFields(view) {
  return [
    <Identifier value={view.run.run_id} label="Run ID" />,
    <StatusBadge status={view.run.status} />,
    view.run.data_origin,
    view.dataset_id,
    [view.configuration.algorithm, view.configuration.algorithm_version].join(' · '),
    <Identifier value={view.run.config_id} label="Configuration ID" />,
    view.summary?.association_count ?? 'Unavailable',
    view.summary?.disposition_count ?? 'Unavailable',
  ];
}

export function RunComparison({ client, primary, requirePublication = false }) {
  const [guard] = useState(() => createLatestRequestGuard());
  const [state, setState] = useState({ view: null, loading: false, error: null });
  const verificationState = usePublicationIntegrityState(client.publicationIntegrity);
  const comparison = !requirePublication || state.revision === verificationState?.revision ? state.view : null;
  useEffect(() => () => guard.abort(), [guard]);

  async function loadComparison(event) {
    event.preventDefault();
    const runId = String(new FormData(event.currentTarget).get('comparisonId')).trim();
    if (!runId) return;
    const { seq, signal, isCurrent } = guard.next();
    setState({ view: null, loading: true, error: null });
    try {
      const view = await client.getRun(runId, { signal });
      const proof = requirePublication ? await client.verifyPublication(view, signal) : null;
      if (isCurrent(seq)) setState({ view, revision: proof?.revision, loading: false, error: null });
    } catch (error) {
      if (isCurrent(seq) && !isAbortError(error)) setState({ view: null, loading: false, error });
    }
  }

  const left = comparisonFields(primary);
  const right = comparison ? comparisonFields(comparison) : [];

  return (
    <section className="panel stack-sm" aria-labelledby="compare-runs-heading">
      <h3 className="panel__title" id="compare-runs-heading">Compare run records</h3>
      <p className="field__hint">Look up a second known run on this endpoint. Summary counts describe each run's records and do not measure scientific accuracy.</p>
      <form onSubmit={loadComparison} className="row-wrap comparison-form">
        <div className="field">
          <label htmlFor="comparison-run-id">Comparison run ID</label>
          <input id="comparison-run-id" name="comparisonId" type="text" className="mono" required />
        </div>
        <button className="btn" type="submit">Load comparison</button>
      </form>
      {state.loading && <p className="field__hint" role="status">Loading comparison run…</p>}
      {state.error && <ErrorBanner error={state.error} contextLabel="Comparison run unavailable" />}
      {comparison && (
        <>
          {comparison.dataset_id !== primary.dataset_id && (
            <p className="notice-box notice-box--info">These runs use different dataset revisions. Their counts describe different observation sets.</p>
          )}
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Run comparison table">
            <table className="comparison-table">
              <thead><tr><th scope="col">Field</th><th scope="col">Current run</th><th scope="col">Comparison run</th></tr></thead>
              <tbody>
                {['Run ID', 'Status', 'Data origin', 'Dataset revision', 'Algorithm', 'Configuration ID', 'Candidate edges', 'Dispositions'].map((label, index) => (
                  <tr key={label}><th scope="row">{label}</th><td>{left[index]}</td><td>{right[index]}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
