import { PartialPageNotice } from '@/components/PartialPageNotice.jsx';
import { useLayoutEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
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
import { inspectEvidence } from '@/services/evidenceInspection.js';
import { VerifiedArtifact } from '@/components/VerifiedArtifact.jsx';

export function EvidencePage() {
  const { client, isSynthetic, scenarioId, transportScopeKey, refreshEpoch,
    systemStatus, discovery, evidenceDeclarations } = useApiClient();
  const grouped = useGroupedRun();
  const location = useLocation();
  const { runId: activeRunId, draftId, blocked, isGrouped, wantsExample, exampleLoading,
    exampleAvailable, selectRun, discoveryId, linkTo } = useRunSelection();
  const isExample = exampleAvailable && activeRunId === EXAMPLE_RUN_ID;

  const [reload, setReload] = useState(0);
  const runIdInput = useRef(null);

  // Sync navigation drafts without replacing the focused input on submission.
  useLayoutEffect(() => {
    runIdInput.current.value = draftId;
  }, [draftId]);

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
              ref={runIdInput}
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

      {activeRunId && systemStatus.error ? (
        <ErrorBanner error={systemStatus.error} contextLabel="Evidence access could not be confirmed" />
      ) : null}
      {activeRunId && !systemStatus.error ? (
        <EvidenceRecords
          key={JSON.stringify([transportScopeKey, isSynthetic ? scenarioId : null, activeRunId, discoveryId,
            refreshEpoch, reload, location.key])}
          ledger={evidenceDeclarations}
          ledgerKey={JSON.stringify([client.scopeKey, isSynthetic ? scenarioId : null, activeRunId])}
          grouped={grouped}
          datasetId={grouped?.datasetId ?? (discoveryId ? discovery?.datasetId : undefined)}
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

function EvidenceRecords({ client, activeRunId, isSynthetic, isExample, linkTo, datasetId,
  grouped, ledger, ledgerKey }) {
  const [result, setResult] = useState(null);
  const [copyStatus, setCopyStatus] = useState(null);
  const inspection = useRef(null);
  const lastCopy = useRef(null);
  const publication = grouped?.publication;
  const inputInspection = grouped?.inputInspection;
  const groupSelection = grouped?.selection;

  useLayoutEffect(() => {
    const controller = new AbortController();
    const integrity = client.publicationIntegrity;
    const revision = integrity?.getState().revision;
    const attempt = { client, groupSelection, publication, inputInspection, datasetId };
    inspection.current = attempt;
    const isCurrent = () => inspection.current === attempt && !controller.signal.aborted &&
      (!integrity || integrity.getState().revision === revision);

    inspectEvidence({
      client, runId: activeRunId, datasetId, ledger, ledgerKey, signal: controller.signal, isCurrent,
      grouped: groupSelection ? { publication, inputInspection } : null,
    }).then((snapshot) => {
      if (isCurrent() && snapshot) setResult({ attempt, isCurrent, snapshot });
    }).catch((error) => {
      if (isCurrent() && !isAbortError(error)) setResult({ attempt, isCurrent, error });
    });
    return () => {
      inspection.current = null;
      controller.abort();
    };
  }, [client, activeRunId, datasetId, ledger, ledgerKey, groupSelection, publication, inputInspection]);

  const current = result?.attempt.client === client &&
    result.attempt.groupSelection === groupSelection &&
    result.attempt.publication === publication && result.attempt.inputInspection === inputInspection &&
    result.attempt.datasetId === datasetId &&
    result.isCurrent() ? result : null;
  const effective = current?.snapshot;
  const empty = effective?.evidenceItems.length === 0;
  const run = effective?.view.run;
  const copy = effective?.canCopy ? async (text) => {
    if (!current.isCurrent()) return;
    const activation = {};
    lastCopy.current = activation;
    setCopyStatus(null);
    try {
      await navigator.clipboard.writeText(text);
      if (current.isCurrent() && lastCopy.current === activation) setCopyStatus({ current, message: 'Copied.' });
    } catch {
      if (current.isCurrent() && lastCopy.current === activation) {
        setCopyStatus({ current, fallback: text, message: 'Clipboard unavailable. Select the verified text to copy it.' });
      }
    }
  } : null;

  return (
    <>
      {current?.error ? (
        <>
          {current.error.incompleteEvidence ? <PartialPageNotice cursor collection="Evidence references" /> : null}
          <ErrorBanner error={current.error} contextLabel="Failed to load evidence or export metadata" />
        </>
      ) : null}

      <p role="status" className={current ? 'visually-hidden' : 'field__hint'}>
        {!current ? 'Loading provenance and export metadata…' :
          empty && !effective.publicationError ? 'Evidence inspection complete. No evidence records returned.' : null}
      </p>

      {effective ? (
        <>
          <div className="row-wrap">
            <Link {...(isExample ? { to: `/runs?${EXAMPLE_RUN_QUERY}` }
              : linkTo('/runs'))} className="btn btn--sm">Back to run results</Link>
            <Link {...linkTo('/explorer')} className="btn btn--sm">
              Inspect observations and geometry
            </Link>
            {isExample && run.data_origin === 'SYNTHETIC' ? (
              <span className="field__hint">Read-only evidence and export metadata for the synthetic demonstration.</span>
            ) : null}
          </div>
          <RunExecutionOrigin runView={effective.view} evidenceItems={effective.evidenceItems}
            builtInMock={isSynthetic && effective.canShowOutputs}
            unavailable={Boolean(effective.publicationError)} />
          {effective.publicationError ? (
            <ErrorBanner error={effective.publicationError} contextLabel="Published output verification unavailable" />
          ) : null}
          <ScientificNoticeList notices={effective.view.warnings} title="Run provenance warnings" />

          {copyStatus?.current === current ? (
            <div className="stack-sm">
              <p role="status" className="field__hint">{copyStatus.message}</p>
              {copyStatus.fallback ? (
                <label className="field">Verified text for manual copy
                  <input className="mono" type="text" readOnly value={copyStatus.fallback}
                    onFocus={(event) => event.currentTarget.select()} />
                </label>
              ) : null}
            </div>
          ) : null}
          <div className="grid-2 evidence-layout">
            <section className="panel stack-sm" aria-labelledby="provenance-heading">
              <div className="panel__header">
                <h3 id="provenance-heading" className="panel__title">
                  Scientific Provenance &amp; Manifests
                </h3>
                <StatusBadge status={run.data_origin} />
              </div>

              <dl className="kv-list">
                <dt>Run ID</dt>
                <dd><Identifier value={run.run_id} label="Run ID" /></dd>
                <dt>Recipe ID</dt>
                <dd><Identifier value={run.recipe_id} label="Recipe ID" /></dd>
                <dt>Config ID</dt>
                <dd><Identifier value={run.config_id} label="Config ID" /></dd>
                <dt>Dataset revision</dt>
                <dd><Identifier value={effective.view.dataset_id} label="Dataset revision ID" /></dd>
                <dt>Run status</dt>
                <dd><StatusBadge status={run.status} /></dd>
                <dt>Schema Version</dt>
                <dd className="mono">{run.schema_version}</dd>
                <dt>Declared run manifest</dt>
                <dd><VerifiedArtifact artifact={effective.visibleManifest} label="run manifest" /></dd>
                <dt>Source Commit</dt>
                <dd className="mono">
                  {run.source_commit ||
                    `null (${run.missing_reasons?.['/source_commit'] || 'NOT_APPLICABLE'})`}
                </dd>
                <dt>Created</dt>
                <dd><time dateTime={run.created_at}>{run.created_at}</time></dd>
                <dt>Dependency versions</dt>
                <dd>{run.dependency_versions && Object.keys(run.dependency_versions).length
                  ? JSON.stringify(run.dependency_versions) : 'Unavailable'}</dd>
                <dt>Algorithm Versions</dt>
                <dd className="mono">{JSON.stringify(run.algorithm_versions)}</dd>
              </dl>

              <div>
                <strong>Declared Input Artifacts ({effective.visibleInputs.length})</strong>
                <ul style={{ margin: '6px 0 0 0', paddingLeft: '18px' }}>
                  {effective.visibleInputs.map((inp) => (
                    <li key={inp.ref} className="mono">
                      {inp.ref} — sha256: {inp.sha256}
                    </li>
                  ))}
                </ul>
              </div>

              {effective.canShowOutputs ? <div>
                <strong>Output Artifacts ({effective.visibleOutputs.length})</strong>
                {effective.visibleOutputs.length === 0 ? (
                  <div className="field__hint">{run.outputs.length
                    ? 'Output artifact verification unavailable.' : 'No output artifacts published.'}</div>
                ) : (
                  <ul style={{ margin: '6px 0 0 0', paddingLeft: '18px' }}>
                    {effective.visibleOutputs.map((out) => (
                      <li key={out.ref} className="mono">
                        {out.ref} — sha256: {out.sha256}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              : <p className="field__hint">Published output details unavailable.</p>}

              {run.limitations?.length > 0 ? (
                <div className="notice-box notice-box--warn">
                  <strong>Recorded Run Limitations:</strong>
                  <ul style={{ margin: '4px 0 0 0', paddingLeft: '18px' }}>
                    {run.limitations.map((lim, i) => (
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
              {empty ? (
                <p className="field__hint">No evidence records returned.</p>
              ) : (
                <div className="table-wrap" role="region" aria-label="Evidence records table" tabIndex={0}>
                  <table>
                    <caption className="visually-hidden">Evidence records for this run</caption>
                    <thead><tr><th scope="col">Record and origin</th><th scope="col">Artifact metadata</th></tr></thead>
                    <tbody>
                      {effective.evidenceItems.map((row) => (
                        <tr key={row.id}>
                          <th scope="row">
                            {row.artifact ? <div className="mono">{row.id}</div> : null}
                            <div>{row.kind}</div>
                            <StatusBadge status={row.data_origin} />
                            {row.artifact ? <p>{row.description}</p> : null}
                          </th>
                          <td><VerifiedArtifact artifact={row.artifact} label={row.id} copy={copy} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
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
            {grouped ? <p className="field__hint">Export metadata is unavailable in this grouped view.</p> : null}
            <div className="notice-box notice-box--info" style={{ fontSize: '0.84rem' }}>
              <strong>Export policy:</strong> Actual export file generation and artifact downloads
              require a separate approved export delivery contract. Only metadata statuses are exposed
              here.
            </div>

            <div className="table-wrap" role="region" aria-label="Export metadata table" tabIndex={0}>
              <table>
                <caption className="visually-hidden">Declared export format metadata</caption>
                <thead>
                  <tr>
                    <th scope="col">Format</th>
                    <th scope="col">Status</th>
                    <th scope="col">Media Type / CRS</th>
                    <th scope="col">Artifact</th>
                    <th scope="col">Unit Note</th>
                    <th scope="col">Limitations</th>
                  </tr>
                </thead>
                <tbody>
                  {effective.exportItems.map((exp) => (
                    <tr key={exp.format}>
                      <th scope="row">
                        <div className="mono">{exp.format}</div>
                        <div className="field__hint">Schema {exp.schema_version}</div>
                      </th>
                      <td>
                        <StatusBadge status={exp.status} label={exp.status === 'AVAILABLE' ? 'Metadata available' : undefined} />
                      </td>
                      <td className="mono">
                        {exp.media_type ?? 'Unavailable'} / {exp.crs ?? 'Unavailable'}
                      </td>
                      <td className="mono">
                        <VerifiedArtifact artifact={exp.artifact} label={`${exp.format} export`} copy={copy} />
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
