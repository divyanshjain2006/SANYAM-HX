import { PartialPageNotice } from '@/components/PartialPageNotice.jsx';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { isAbortError } from '@/services/apiErrors.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';

const SYNTHETIC_RUN_ID = 'run:00000000-0000-4000-8000-000000000004';

export function EvidencePage() {
  const { client, isSynthetic } = useApiClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlRunId = searchParams.get('runId') || '';
  const initialRunId = urlRunId || (isSynthetic ? SYNTHETIC_RUN_ID : '');

  const [runIdInput, setRunIdInput] = useState(initialRunId);
  const [activeRunId, setActiveRunId] = useState(initialRunId);

  const scopeKey = `${client.scopeKey}::${activeRunId}`;
  const [state, setState] = useState({
    scopeKey,
    loading: Boolean(initialRunId),
    error: null,
    runView: null,
    evidenceItems: [],
    exportItems: [],
  });

  useEffect(() => {
    if (!activeRunId) return undefined;

    let active = true;
    const controller = new AbortController();

    Promise.all([
      client.getRun(activeRunId, { signal: controller.signal }),
      client.listEvidence(activeRunId, {}, { signal: controller.signal }),
      client.listExports(activeRunId, {}, { signal: controller.signal }),
    ])
      .then(([rv, evPage, exPage]) => {
        if (!active || controller.signal.aborted) return;
        setState({
          scopeKey,
          loading: false,
          error: null,
          runView: rv,
          evidenceItems: evPage.items || [],
          evidenceCursor: evPage.next_cursor,
          exportItems: exPage.items || [],
          exportCursor: exPage.next_cursor,
        });
      })
      .catch((err) => {
        if (active && !isAbortError(err) && !controller.signal.aborted) {
          setState({
            scopeKey,
            loading: false,
            error: err,
            runView: null,
            evidenceItems: [],
            exportItems: [],
          });
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [client, activeRunId, scopeKey]);

  function handleSubmit(e) {
    e.preventDefault();
    const trimmed = runIdInput.trim();
    if (!trimmed) return;
    setActiveRunId(trimmed);
    setSearchParams({ runId: trimmed });
  }

  const effective =
    state.scopeKey === scopeKey
      ? state
      : {
          scopeKey,
          loading: Boolean(activeRunId),
          error: null,
          runView: null,
          evidenceItems: [],
          exportItems: [],
        };

  return (
    <div className="stack-md">
      <div className="page-header">
        <h2>Evidence &amp; Export Metadata Inspector</h2>
        <p>
          Inspect immutable input/output manifests, SHA-256 digests, processing provenance, export
          format status, and scientific limitations.
        </p>
      </div>

      <section className="panel stack-sm" aria-labelledby="evidence-run-select">
        <h3 id="evidence-run-select" className="panel__title">
          Select Run for Provenance &amp; Export Inspection
        </h3>
        <form onSubmit={handleSubmit} className="row-wrap">
          <div className="field" style={{ flex: '1 1 320px' }}>
            <label htmlFor="evidence-run-id">Processing Run ID</label>
            <input
              id="evidence-run-id"
              type="text"
              className="mono"
              value={runIdInput}
              onChange={(e) => setRunIdInput(e.target.value)}
              placeholder="run:xxxxxxxx-xxxx-4xxx-xxxx-xxxxxxxxxxxx"
            />
          </div>
          <button type="submit" className="btn btn--primary" style={{ alignSelf: 'end' }}>
            Load Evidence &amp; Exports
          </button>
        </form>
      </section>

      {!activeRunId ? (
        <div className="panel panel--elevated">
          <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
            Enter a processing run ID above (or navigate from Processing Runs) to inspect provenance,
            evidence references, and export metadata.
          </p>
        </div>
      ) : null}

      {effective.error ? (
        <ErrorBanner error={effective.error} contextLabel="Failed to load evidence or export metadata" />
      ) : null}

      {effective.loading ? (
        <p className="field__hint">Loading provenance and export metadata…</p>
      ) : null}

      {effective.runView ? (
        <>
          <ScientificNoticeList notices={effective.runView.warnings} title="Run provenance warnings" />

          <div className="grid-2">
            <section className="panel stack-sm" aria-labelledby="provenance-heading">
              <div className="panel__header">
                <h3 id="provenance-heading" className="panel__title">
                  Scientific Provenance &amp; Manifests
                </h3>
                <StatusBadge status={effective.runView.run.data_origin} />
              </div>

              <dl className="kv-list">
                <dt>Run ID</dt>
                <dd className="mono">{effective.runView.run.run_id}</dd>
                <dt>Recipe ID</dt>
                <dd className="mono">{effective.runView.run.recipe_id}</dd>
                <dt>Config ID</dt>
                <dd className="mono">{effective.runView.run.config_id || 'null'}</dd>
                <dt>Schema Version</dt>
                <dd className="mono">{effective.runView.run.schema_version}</dd>
                <dt>Manifest</dt>
                <dd className="mono">
                  {effective.runView.run.manifest.ref}
                  <div className="field__hint">sha256: {effective.runView.run.manifest.sha256}</div>
                </dd>
                <dt>Source Commit</dt>
                <dd className="mono">
                  {effective.runView.run.source_commit ||
                    `null (${effective.runView.run.missing_reasons?.['/source_commit'] || 'NOT_APPLICABLE'})`}
                </dd>
                <dt>Algorithm Versions</dt>
                <dd className="mono">{JSON.stringify(effective.runView.run.algorithm_versions)}</dd>
              </dl>

              <div>
                <strong>Input Artifacts ({effective.runView.run.inputs.length})</strong>
                <ul style={{ margin: '6px 0 0 0', paddingLeft: '18px' }}>
                  {effective.runView.run.inputs.map((inp) => (
                    <li key={inp.ref} className="mono">
                      {inp.ref} — sha256: {inp.sha256}
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <strong>Output Artifacts ({effective.runView.run.outputs.length})</strong>
                {effective.runView.run.outputs.length === 0 ? (
                  <div className="field__hint">No output artifacts published.</div>
                ) : (
                  <ul style={{ margin: '6px 0 0 0', paddingLeft: '18px' }}>
                    {effective.runView.run.outputs.map((out) => (
                      <li key={out.ref} className="mono">
                        {out.ref} — sha256: {out.sha256}
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              {effective.runView.run.limitations?.length > 0 ? (
                <div className="notice-box notice-box--warn">
                  <strong>Recorded Run Limitations:</strong>
                  <ul style={{ margin: '4px 0 0 0', paddingLeft: '18px' }}>
                    {effective.runView.run.limitations.map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </section>

            <section className="panel stack-sm" aria-labelledby="evidence-refs-heading">
              <div className="panel__header">
                <h3 id="evidence-refs-heading" className="panel__title">
                  Evidence References ({effective.evidenceItems.length} loaded)
                </h3>
              </div>
              <PartialPageNotice cursor={effective.evidenceCursor} collection="Evidence references" />
              {effective.evidenceItems.length === 0 ? (
                <p className="field__hint">No evidence records returned.</p>
              ) : (
                <div className="stack-sm">
                  {effective.evidenceItems.map((ev) => (
                    <div key={ev.id} className="panel panel--elevated stack-sm">
                      <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                        <strong className="mono">{ev.id}</strong>
                        <StatusBadge status="SOFTWARE_TESTED" label={ev.kind} />
                      </div>
                      <div>{ev.description}</div>
                      <dl className="kv-list">
                        <dt>Artifact Ref</dt>
                        <dd className="mono">{ev.artifact.ref}</dd>
                        <dt>Artifact SHA-256</dt>
                        <dd className="mono">{ev.artifact.sha256}</dd>
                        <dt>Data Origin</dt>
                        <dd>{ev.data_origin}</dd>
                      </dl>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <section className="panel stack-sm" aria-labelledby="exports-heading">
            <div className="panel__header">
              <h3 id="exports-heading" className="panel__title">
                Export Format Metadata ({effective.exportItems.length} loaded)
              </h3>
              <StatusBadge status="NOT_GENERATED" label="Downloads not supported in Phase 1" />
            </div>

            <PartialPageNotice cursor={effective.exportCursor} collection="Export metadata" />
            <div className="notice-box notice-box--info" style={{ fontSize: '0.84rem' }}>
              <strong>Export policy:</strong> Actual export file generation and artifact downloads
              require a separate approved export delivery contract. Only metadata statuses are exposed
              here.
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Format</th>
                    <th>Status</th>
                    <th>Media Type / CRS</th>
                    <th>Artifact</th>
                    <th>Unit Note</th>
                    <th>Limitations</th>
                  </tr>
                </thead>
                <tbody>
                  {effective.exportItems.map((exp) => (
                    <tr key={exp.format}>
                      <td className="mono">
                        <strong>{exp.format}</strong>
                      </td>
                      <td>
                        <StatusBadge status={exp.status} />
                      </td>
                      <td className="mono">
                        {exp.media_type || 'null'} / {exp.crs || 'null'}
                      </td>
                      <td className="mono">
                        {exp.artifact
                          ? `${exp.artifact.ref} (${exp.artifact.sha256})`
                          : 'null (unavailable)'}
                      </td>
                      <td>{exp.unit_note}</td>
                      <td>{exp.limitations.join('; ')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
