import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { useRunPolling } from '@/hooks/useRunPolling.js';
import { createLatestRequestGuard } from '@/services/apiClient.js';
import { FRONTEND_SCENARIO_IDS, FRONTEND_SCENARIO_LABELS } from '@mocks/frontendSyntheticScenarios.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';
import { PaginationControls } from '@/components/PaginationControls.jsx';
import { AssociationsPanel } from '@/features/explorer/AssociationsPanel.jsx';
import { DispositionsPanel } from '@/features/explorer/DispositionsPanel.jsx';
import { isAbortError } from '@/services/apiErrors.js';

const LIFECYCLE_STATES = ['PLANNED', 'RUNNING', 'COMPLETED', 'FAILED', 'ABORTED'];
const SYNTHETIC_RUN_ID = 'run:00000000-0000-4000-8000-000000000004';

export function RunsPage() {
  const { client, isSynthetic, scenarioId, selectScenario } = useApiClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const urlRunId = searchParams.get('runId') || '';
  const initialRunId = urlRunId || (isSynthetic ? SYNTHETIC_RUN_ID : '');
  const initialPoll = searchParams.get('poll') === '1';

  const [runIdInput, setRunIdInput] = useState(initialRunId);
  const [activeRunId, setActiveRunId] = useState(initialRunId);
  const [pollEnabled, setPollEnabled] = useState(initialPoll);

  const { runView, loading, error, isPolling, refresh, stopPolling } = useRunPolling(
    client,
    activeRunId,
    { enabled: pollEnabled, intervalMs: 900, extraScopeKey: isSynthetic ? scenarioId : '' }
  );

  const outputScopeKey = `${client.scopeKey}::${isSynthetic ? scenarioId : ''}::${activeRunId}::${runView?.run?.status || 'NONE'}`;

  const [assocGuard] = useState(() => createLatestRequestGuard());
  const [dispGuard] = useState(() => createLatestRequestGuard());

  const [assocState, setAssocState] = useState({
    scopeKey: outputScopeKey,
    items: [],
    nextCursor: null,
    pageNumber: 1,
    loading: false,
    error: null,
  });

  const [dispState, setDispState] = useState({
    scopeKey: outputScopeKey,
    items: [],
    nextCursor: null,
    pageNumber: 1,
    loading: false,
    error: null,
  });

  const loadAssocPage = useCallback(
    async ({ cursor = null, append = false, pageNumber = 1, targetScope = outputScopeKey } = {}) => {
      if (!activeRunId) return;
      const { seq, signal, isCurrent } = assocGuard.next();
      setAssocState((prev) => ({
        scopeKey: targetScope,
        items: append && prev.scopeKey === targetScope ? prev.items : [],
        nextCursor: append && prev.scopeKey === targetScope ? prev.nextCursor : null,
        pageNumber: append ? pageNumber : 1,
        loading: true,
        error: null,
      }));
      try {
        const query = cursor ? { cursor } : {};
        const page = await client.listAssociations(activeRunId, query, { signal });
        if (!isCurrent(seq)) return;
        setAssocState((prev) => ({
          scopeKey: targetScope,
          items: append && prev.scopeKey === targetScope
            ? [...prev.items, ...(page.items || [])]
            : page.items || [],
          nextCursor: page.next_cursor ?? null,
          pageNumber,
          loading: false,
          error: null,
        }));
      } catch (err) {
        if (!isAbortError(err) && isCurrent(seq)) {
          setAssocState((prev) => ({
            scopeKey: targetScope,
            items: append && prev.scopeKey === targetScope ? prev.items : [],
            nextCursor: append && prev.scopeKey === targetScope ? prev.nextCursor : null,
            pageNumber: append && prev.scopeKey === targetScope ? prev.pageNumber : 1,
            loading: false,
            error: err,
          }));
        }
      }
    },
    [activeRunId, client, assocGuard, outputScopeKey]
  );

  const loadDispPage = useCallback(
    async ({ cursor = null, append = false, pageNumber = 1, targetScope = outputScopeKey } = {}) => {
      if (!activeRunId) return;
      const { seq, signal, isCurrent } = dispGuard.next();
      setDispState((prev) => ({
        scopeKey: targetScope,
        items: append && prev.scopeKey === targetScope ? prev.items : [],
        nextCursor: append && prev.scopeKey === targetScope ? prev.nextCursor : null,
        pageNumber: append ? pageNumber : 1,
        loading: true,
        error: null,
      }));
      try {
        const query = cursor ? { cursor } : {};
        const page = await client.listDispositions(activeRunId, query, { signal });
        if (!isCurrent(seq)) return;
        setDispState((prev) => ({
          scopeKey: targetScope,
          items: append && prev.scopeKey === targetScope
            ? [...prev.items, ...(page.items || [])]
            : page.items || [],
          nextCursor: page.next_cursor ?? null,
          pageNumber,
          loading: false,
          error: null,
        }));
      } catch (err) {
        if (!isAbortError(err) && isCurrent(seq)) {
          setDispState((prev) => ({
            scopeKey: targetScope,
            items: append && prev.scopeKey === targetScope ? prev.items : [],
            nextCursor: append && prev.scopeKey === targetScope ? prev.nextCursor : null,
            pageNumber: append && prev.scopeKey === targetScope ? prev.pageNumber : 1,
            loading: false,
            error: err,
          }));
        }
      }
    },
    [activeRunId, client, dispGuard, outputScopeKey]
  );

  useEffect(() => {
    if (!activeRunId) return undefined;
    const timer = setTimeout(() => {
      loadAssocPage({ cursor: null, append: false, pageNumber: 1, targetScope: outputScopeKey });
      loadDispPage({ cursor: null, append: false, pageNumber: 1, targetScope: outputScopeKey });
    }, 0);

    return () => {
      clearTimeout(timer);
      assocGuard.abort();
      dispGuard.abort();
    };
  }, [activeRunId, outputScopeKey, loadAssocPage, loadDispPage, assocGuard, dispGuard]);

  function handleInspectRun(e) {
    e.preventDefault();
    const trimmed = runIdInput.trim();
    if (!trimmed) return;
    setActiveRunId(trimmed);
    setSearchParams({ runId: trimmed, ...(pollEnabled ? { poll: '1' } : {}) });
  }

  function handleScenarioQuickPick(nextScenario) {
    let targetRun = SYNTHETIC_RUN_ID;
    let shouldPoll = false;
    if (nextScenario === FRONTEND_SCENARIO_IDS.RUN_FAILED) {
      targetRun = 'run:00000000-0000-4000-8000-000000000091';
    } else if (nextScenario === FRONTEND_SCENARIO_IDS.RUN_ABORTED) {
      targetRun = 'run:00000000-0000-4000-8000-000000000092';
    } else if (nextScenario === FRONTEND_SCENARIO_IDS.PLANNED_POLLING) {
      shouldPoll = true;
    }
    setSearchParams({ runId: targetRun, ...(shouldPoll ? { poll: '1' } : {}) });
    selectScenario(nextScenario);
    setRunIdInput(targetRun);
    setActiveRunId(targetRun);
    setPollEnabled(shouldPoll);
  }

  const effectiveAssoc =
    assocState.scopeKey === outputScopeKey
      ? assocState
      : { scopeKey: outputScopeKey, items: [], nextCursor: null, pageNumber: 1, loading: true, error: null };

  const effectiveDisp =
    dispState.scopeKey === outputScopeKey
      ? dispState
      : { scopeKey: outputScopeKey, items: [], nextCursor: null, pageNumber: 1, loading: true, error: null };

  const run = runView?.run || null;
  const summaryTotalEdges = runView?.summary?.association_count ?? null;
  const summaryTotalDisps = runView?.summary?.disposition_count ?? null;
  const assocIsPartial =
    !effectiveAssoc.loading &&
    !effectiveAssoc.error &&
    (Boolean(effectiveAssoc.nextCursor) ||
      (summaryTotalEdges !== null && effectiveAssoc.items.length < summaryTotalEdges));
  const dispIsPartial =
    !effectiveDisp.loading &&
    !effectiveDisp.error &&
    (Boolean(effectiveDisp.nextCursor) ||
      (summaryTotalDisps !== null && effectiveDisp.items.length < summaryTotalDisps));

  return (
    <div className="stack-md">
      <div className="page-header">
        <h2>Processing-Run Explorer</h2>
        <p>
          Inspect immutable attempt state, configuration provenance, warnings, completed summaries, and
          published associations/dispositions.
        </p>
      </div>

      <section className="panel stack-sm" aria-labelledby="run-selector-heading">
        <div className="panel__header">
          <h3 id="run-selector-heading" className="panel__title">
            Run Selection &amp; Lifecycle Controls
          </h3>
          {isPolling ? <StatusBadge status="RUNNING" label="Polling active…" /> : null}
        </div>

        <form onSubmit={handleInspectRun} className="row-wrap">
          <div className="field" style={{ flex: '1 1 320px' }}>
            <label htmlFor="run-id-input">Processing Run ID</label>
            <input
              id="run-id-input"
              type="text"
              className="mono"
              value={runIdInput}
              onChange={(e) => setRunIdInput(e.target.value)}
              placeholder="run:xxxxxxxx-xxxx-4xxx-xxxx-xxxxxxxxxxxx"
            />
          </div>
          <button type="submit" className="btn btn--primary" style={{ alignSelf: 'end' }}>
            Load Run
          </button>
          <button
            type="button"
            className="btn"
            style={{ alignSelf: 'end' }}
            onClick={() => refresh()}
            disabled={loading || !activeRunId}
          >
            Refresh Status
          </button>
          <button
            type="button"
            className="btn"
            style={{ alignSelf: 'end' }}
            disabled={!activeRunId}
            onClick={() => {
              if (pollEnabled) {
                setPollEnabled(false);
                stopPolling();
              } else {
                setPollEnabled(true);
              }
            }}
          >
            {pollEnabled ? 'Stop Polling' : 'Enable Polling'}
          </button>
        </form>

        {isSynthetic ? (
          <div className="row-wrap" style={{ paddingTop: '6px' }}>
            <span className="field__hint">Synthetic lifecycle scenarios:</span>
            {Object.entries(FRONTEND_SCENARIO_LABELS).map(([id, label]) => (
              <button
                key={id}
                type="button"
                className={`btn btn--sm ${scenarioId === id ? 'btn--primary' : ''}`}
                onClick={() => handleScenarioQuickPick(id)}
              >
                {label}
              </button>
            ))}
          </div>
        ) : null}
      </section>

      {!activeRunId ? (
        <div className="panel panel--elevated">
          <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
            No processing run selected. Enter a live run ID above or submit a configuration in Research
            Studio.
          </p>
        </div>
      ) : null}

      {error ? (
        <ErrorBanner error={error} onRetry={refresh} contextLabel="Failed to read processing run" />
      ) : null}

      {run ? (
        <>
          <section className="panel stack-md" aria-labelledby="run-lifecycle-heading">
            <div className="panel__header">
              <h3 id="run-lifecycle-heading" className="panel__title">
                Attempt Lifecycle &amp; Provenance
              </h3>
              <div className="row-wrap">
                <StatusBadge status={run.data_origin} />
                <StatusBadge status={run.status} />
                <Link
                  to={`/evidence?runId=${encodeURIComponent(run.run_id)}`}
                  className="btn btn--sm"
                >
                  Open in Evidence Inspector
                </Link>
              </div>
            </div>

            <ol className="lifecycle-steps" aria-label="Approved run lifecycle states">
              {LIFECYCLE_STATES.map((st) => (
                <li
                  key={st}
                  className={`lifecycle-step ${run.status === st ? 'lifecycle-step--active' : ''}`}
                >
                  {st}
                </li>
              ))}
            </ol>

            {runView.failure ? (
              <div className="notice-box notice-box--error" role="alert" data-testid="run-failure-box">
                <strong>Run Failure ({runView.failure.code}):</strong> {runView.failure.message}
              </div>
            ) : null}

            <ScientificNoticeList notices={runView.warnings} title="Run warnings" />

            <div className="grid-2">
              <dl className="kv-list">
                <dt>Run ID</dt>
                <dd className="mono">{run.run_id}</dd>
                <dt>Dataset ID</dt>
                <dd className="mono">{runView.dataset_id}</dd>
                <dt>Config ID</dt>
                <dd className="mono">{run.config_id || 'null'}</dd>
                <dt>Recipe ID</dt>
                <dd className="mono">{run.recipe_id}</dd>
                <dt>Algorithm</dt>
                <dd>
                  {runView.configuration.algorithm} ({runView.configuration.algorithm_version})
                </dd>
                <dt>Created / Started / Finished</dt>
                <dd className="mono">
                  created: {run.created_at}
                  <br />
                  started: {run.started_at ?? 'null'}
                  <br />
                  finished: {run.finished_at ?? 'null'}
                </dd>
              </dl>

              <div className="panel panel--elevated stack-sm">
                <strong>Completed Run Summary</strong>
                {runView.summary ? (
                  <dl className="kv-list" data-testid="run-summary">
                    <dt>Total Candidate Edges</dt>
                    <dd className="mono">{runView.summary.association_count}</dd>
                    <dt>Eligible Edges</dt>
                    <dd className="mono">{runView.summary.eligible_association_count}</dd>
                    <dt>Total Dispositions</dt>
                    <dd className="mono">{runView.summary.disposition_count}</dd>
                    <dt>Unmatched Observations</dt>
                    <dd className="mono">{runView.summary.unmatched_observation_count}</dd>
                    <dt>Not Evaluated Observations</dt>
                    <dd className="mono">{runView.summary.unevaluated_observation_count}</dd>
                  </dl>
                ) : (
                  <p style={{ margin: 0, color: 'var(--text-secondary)' }} data-testid="run-summary-null">
                    Summary counts are <span className="mono">null</span> — only published atomically
                    when status reaches <span className="mono">COMPLETED</span>.
                  </p>
                )}
              </div>
            </div>
          </section>

          <div className="grid-2">
            <section className="panel stack-sm" aria-labelledby="run-assoc-heading">
              <div className="panel__header">
                <h3 id="run-assoc-heading" className="panel__title">
                  Candidate Associations ({effectiveAssoc.items.length}
                  {summaryTotalEdges !== null ? ` of ${summaryTotalEdges}` : ''} loaded)
                </h3>
                {assocIsPartial ? (
                  <StatusBadge status="AMBIGUOUS" label="Partial page loaded" />
                ) : null}
              </div>
              {assocIsPartial ? (
                <div className="notice-box notice-box--warn" data-testid="assoc-partial-notice">
                  Showing {effectiveAssoc.items.length} of {summaryTotalEdges ?? '?'} summary edges.
                  Follow pagination cursor to inspect the complete evidence graph.
                </div>
              ) : null}
              <AssociationsPanel
                associations={effectiveAssoc.items}
                loading={effectiveAssoc.loading}
                error={effectiveAssoc.error}
              />
              {!effectiveAssoc.error ? (
                <PaginationControls
                  pageNumber={effectiveAssoc.pageNumber}
                  nextCursor={effectiveAssoc.nextCursor}
                  loading={effectiveAssoc.loading}
                  onNextPage={() =>
                    loadAssocPage({
                      cursor: effectiveAssoc.nextCursor,
                      append: true,
                      pageNumber: effectiveAssoc.pageNumber + 1,
                      targetScope: outputScopeKey,
                    })
                  }
                  onReset={() =>
                    loadAssocPage({
                      cursor: null,
                      append: false,
                      pageNumber: 1,
                      targetScope: outputScopeKey,
                    })
                  }
                />
              ) : null}
            </section>

            <section className="panel stack-sm" aria-labelledby="run-disp-heading">
              <div className="panel__header">
                <h3 id="run-disp-heading" className="panel__title">
                  Observation Dispositions ({effectiveDisp.items.length}
                  {summaryTotalDisps !== null ? ` of ${summaryTotalDisps}` : ''} loaded)
                </h3>
                {dispIsPartial ? (
                  <StatusBadge status="AMBIGUOUS" label="Partial page loaded" />
                ) : null}
              </div>
              {dispIsPartial ? (
                <div className="notice-box notice-box--warn" data-testid="disp-partial-notice">
                  Showing {effectiveDisp.items.length} of {summaryTotalDisps ?? '?'} summary
                  dispositions. Follow pagination cursor to inspect all observations.
                </div>
              ) : null}
              <DispositionsPanel
                dispositions={effectiveDisp.items}
                loading={effectiveDisp.loading}
                error={effectiveDisp.error}
              />
              {!effectiveDisp.error ? (
                <PaginationControls
                  pageNumber={effectiveDisp.pageNumber}
                  nextCursor={effectiveDisp.nextCursor}
                  loading={effectiveDisp.loading}
                  onNextPage={() =>
                    loadDispPage({
                      cursor: effectiveDisp.nextCursor,
                      append: true,
                      pageNumber: effectiveDisp.pageNumber + 1,
                      targetScope: outputScopeKey,
                    })
                  }
                  onReset={() =>
                    loadDispPage({
                      cursor: null,
                      append: false,
                      pageNumber: 1,
                      targetScope: outputScopeKey,
                    })
                  }
                />
              ) : null}
            </section>
          </div>
        </>
      ) : loading ? (
        <p className="field__hint">Loading processing run…</p>
      ) : null}
    </div>
  );
}
