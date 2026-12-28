import { PartialPageNotice } from '@/components/PartialPageNotice.jsx';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { isAbortError } from '@/services/apiErrors.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';

import { EXAMPLE_RUN_ID, EXAMPLE_RUN_QUERY } from '@/hooks/useExampleRun.js';
import { useRunSelection } from '@/hooks/useRunSelection.js';
import { Identifier } from '@/components/Identifier.jsx';
import { RunExecutionOrigin } from '@/components/RunExecutionOrigin.jsx';
import { useGroupedRun } from '@/features/experiments/experimentContext.js';

export function EvidencePage() {
  const { client, isSynthetic, scenarioId } = useApiClient();
  const { runId: activeRunId, draftId, blocked, isGrouped, wantsExample, exampleLoading,
    exampleAvailable, selectRun, discoveryId, linkTo } = useRunSelection();
  const isExample = exampleAvailable && activeRunId === EXAMPLE_RUN_ID;

  const [reload, setReload] = useState(0);

  function handleSubmit(e) {
    e.preventDefault();
    const trimmed = String(new FormData(e.currentTarget).get('runId')).trim();
    if (!trimmed) return;
    if (!isGrouped && trimmed === activeRunId) {
      setReload((previous) => previous + 1);
    } else {
      selectRun(trimmed);
    }
  }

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
              name="runId"
              type="text"
              className="mono"
              key={draftId}
              defaultValue={draftId}
              placeholder="run:xxxxxxxx-xxxx-4xxx-xxxx-xxxxxxxxxxxx"
            />
          </div>
          <button type="submit" className="btn btn--primary" style={{ alignSelf: 'end' }}>
            Load Evidence &amp; Exports
          </button>
        </form>
      </section>

      {exampleLoading ? <p role="status" className="field__hint">Checking example availability…</p> : null}
      {!activeRunId && !exampleLoading ? (
        <div className="panel panel--elevated">
          <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
            {wantsExample ? 'The synthetic example is unavailable on this connection.'
              : blocked
                ? 'Confirm the run ID for this connection by selecting Load Evidence & Exports.'
                : 'Enter a known run ID, or follow the evidence link from Processing Runs.'}
          </p>
        </div>
      ) : null}

      {activeRunId ? (
        <EvidenceRecords
          key={JSON.stringify([client.scopeKey, isSynthetic ? scenarioId : null, activeRunId, discoveryId, reload])}
          client={client}
          activeRunId={activeRunId}
          isSynthetic={isSynthetic}
          isExample={isExample}
          linkTo={linkTo}
        />
      ) : null}
    </div>
  );
}

function EvidenceRecords({ client, activeRunId, isSynthetic, isExample, linkTo }) {
  const publication = useGroupedRun()?.publication;
  const [effective, setEffective] = useState({ loading: true, error: null, runView: null });

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };

    Promise.all([
      client.getRun(activeRunId, options),
      publication ? { items: publication.evidenceItems, next_cursor: null } : client.listEvidence(activeRunId, {}, options),
      client.listExports(activeRunId, {}, options),
    ])
      .then(([runView, evidence, exports]) => {
        if (controller.signal.aborted) return;
        setEffective({
          loading: false,
          error: null,
          runView,
          evidenceItems: evidence.items || [],
          evidenceCursor: evidence.next_cursor,
          exportItems: exports.items || [],
          exportCursor: exports.next_cursor,
        });
      })
      .catch((error) => {
        if (controller.signal.aborted || isAbortError(error)) return;
        setEffective({ loading: false, error, runView: null });
        controller.abort();
      });

    return () => controller.abort();
  }, [client, activeRunId, publication]);

  return (
    <>
      {effective.error ? (
        <ErrorBanner error={effective.error} contextLabel="Failed to load evidence or export metadata" />
      ) : null}

      {effective.loading ? (
        <p role="status" className="field__hint">Loading provenance and export metadata…</p>
      ) : null}

      {effective.runView ? (
        <>
          <div className="row-wrap">
            <Link {...(isExample ? { to: `/runs?${EXAMPLE_RUN_QUERY}` }
              : linkTo('/runs'))} className="btn btn--sm">Back to run results</Link>
            <Link {...linkTo('/explorer')} className="btn btn--sm">
              Inspect observations and geometry
            </Link>
            {isExample && effective.runView.run.data_origin === 'SYNTHETIC' ? (
              <span className="field__hint">Read-only evidence and export metadata for the synthetic demonstration.</span>
            ) : null}
          </div>
          <RunExecutionOrigin runView={effective.runView} evidenceItems={effective.evidenceItems}
            builtInMock={isSynthetic} unavailable={effective.runView.run.run_id !== activeRunId} />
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
                <dd><Identifier value={effective.runView.run.run_id} label="Run ID" /></dd>
                <dt>Recipe ID</dt>
                <dd><Identifier value={effective.runView.run.recipe_id} label="Recipe ID" /></dd>
                <dt>Config ID</dt>
                <dd><Identifier value={effective.runView.run.config_id} label="Config ID" /></dd>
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
    </>
  );
}
