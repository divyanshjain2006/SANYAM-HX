import { WorkspacePageHeader } from '@/components/WorkspacePageHeader.jsx';
import { useCallback, useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { useRunPolling } from '@/hooks/useRunPolling.js';
import { usePublicationEvidence } from '@/hooks/usePublicationEvidence.js';
import { createLatestRequestGuard } from '@/services/apiClient.js';
import { FRONTEND_SCENARIO_IDS, FRONTEND_SCENARIO_LABELS } from '@mocks/frontendSyntheticScenarios.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';
import { PaginationControls } from '@/components/PaginationControls.jsx';
import { AssociationsPanel } from '@/features/explorer/AssociationsPanel.jsx';
import { DispositionsPanel } from '@/features/explorer/DispositionsPanel.jsx';
import { isAbortError } from '@/services/apiErrors.js';
import { EXAMPLE_RUN_ID, EXAMPLE_RUN_QUERY } from '@/hooks/useExampleRun.js';
import { useRunSelection } from '@/hooks/useRunSelection.js';
import { RunDiscovery } from '@/features/runs/RunDiscovery.jsx';
import { Identifier } from '@/components/Identifier.jsx';
import { RunComparison } from '@/components/RunComparison.jsx';
import { RunExecutionOrigin } from '@/components/RunExecutionOrigin.jsx';
import { hasPublicationEvidence } from '@/services/executionOrigin.js';

const LIFECYCLE_STATES = ['PLANNED', 'RUNNING', 'COMPLETED', 'FAILED', 'ABORTED'];

export function RunsPage() {
  const { client, isSynthetic, scenarioId, selectScenario } = useApiClient();
  const { search, state: historyState } = useLocation();
  const { runId: activeRunId, draftId, blocked, isGrouped, poll: pollEnabled, wantsExample,
    exampleAvailable, exampleLoading, selectRun, linkTo, discoveryId } = useRunSelection();
  const isReadOnlyExample = exampleAvailable && activeRunId === EXAMPLE_RUN_ID &&
    (!isSynthetic || !pollEnabled || wantsExample);

  const { runView, loading, error, isPolling, refresh } = useRunPolling(
    client,
    activeRunId,
    { enabled: pollEnabled && !isReadOnlyExample, intervalMs: 900, extraScopeKey: isSynthetic ? scenarioId : discoveryId ?? '' }
  );

  const outputScopeKey = `${client.scopeKey}::${isSynthetic ? scenarioId : ''}::${activeRunId}::${discoveryId ?? ''}::${runView?.run?.status || 'NONE'}`;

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

  function handleInspectRun(e) {
    e.preventDefault();
    const trimmed = String(new FormData(e.currentTarget).get('runId')).trim();
    if (!trimmed) return;
    selectRun(trimmed, { poll: pollEnabled });
  }

  function handleScenarioQuickPick(nextScenario) {
    let targetRun = EXAMPLE_RUN_ID;
    let shouldPoll = false;
    if (nextScenario === FRONTEND_SCENARIO_IDS.RUN_FAILED) {
      targetRun = 'run:00000000-0000-4000-8000-000000000091';
    } else if (nextScenario === FRONTEND_SCENARIO_IDS.RUN_ABORTED) {
      targetRun = 'run:00000000-0000-4000-8000-000000000092';
    } else if (nextScenario === FRONTEND_SCENARIO_IDS.PLANNED_POLLING) {
      shouldPoll = true;
    }
    selectRun(targetRun, { poll: shouldPoll });
    selectScenario(nextScenario);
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
  const claimedComputed = run?.status === 'COMPLETED' &&
    run.execution_parameters?.execution_origin_v1 === 'ALG01_COMPUTED';
  const resultReadError = effectiveAssoc.error || effectiveDisp.error;
  const runReadUnavailable = Boolean(error || run?.run_id !== activeRunId);
  const publicationUnavailable = runReadUnavailable || Boolean(resultReadError);
  const publication = usePublicationEvidence(client, runView,
    loading || runReadUnavailable || (!isGrouped && Boolean(resultReadError)));
  const publicationVerified = hasPublicationEvidence(runView, publication.items);
  const canReadResultPages = !isGrouped || publicationVerified;
  const resultUnavailable = run?.status === 'COMPLETED' &&
    (error?.status === 500 || resultReadError?.status === 500);
  const publicationReadFailed = resultUnavailable ||
    ((isGrouped || claimedComputed) && Boolean(error || resultReadError || publication.error));
  const showResults = !resultUnavailable && (isGrouped
    ? publicationVerified && !resultReadError
    : !claimedComputed || publicationVerified);

  useEffect(() => {
    if (!activeRunId || !canReadResultPages) return undefined;
    const timer = setTimeout(() => {
      loadAssocPage({ cursor: null, append: false, pageNumber: 1, targetScope: outputScopeKey });
      loadDispPage({ cursor: null, append: false, pageNumber: 1, targetScope: outputScopeKey });
    }, 0);

    return () => {
      clearTimeout(timer);
      assocGuard.abort();
      dispGuard.abort();
    };
  }, [activeRunId, canReadResultPages, outputScopeKey, loadAssocPage, loadDispPage, assocGuard, dispGuard]);

  useEffect(() => {
    if (publicationReadFailed) {
      assocGuard.abort();
      dispGuard.abort();
    }
  }, [publicationReadFailed, assocGuard, dispGuard]);

  async function refreshRun() {
    const refreshed = await refresh();
    if (refreshed && !isGrouped && publicationReadFailed) {
      void loadAssocPage();
      void loadDispPage();
    }
  }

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
      <WorkspacePageHeader title="Processing Runs"
        actions={<Link to="/studio" className="btn">Configure a run</Link>}>
        Inspect an attempt’s lifecycle, published results, and reproducibility details.
      </WorkspacePageHeader>

      <RunDiscovery selectRun={selectRun} />

      <section className="panel stack-sm" aria-labelledby="run-selector-heading">
        <div className="panel__header">
          <h3 id="run-selector-heading" className="panel__title">
            Run Selection &amp; Lifecycle Controls
          </h3>
          {isPolling ? <StatusBadge status="RUNNING" label="Polling active…" /> : null}
        </div>

        {exampleAvailable && !isReadOnlyExample ? (
          <div><Link to={`/runs?${EXAMPLE_RUN_QUERY}`} className="btn btn--sm">Explore example results</Link></div>
        ) : null}

        <form onSubmit={handleInspectRun} className="row-wrap">
          <div className="field" style={{ flex: '1 1 320px' }}>
            <label htmlFor="run-id-input">Processing Run ID</label>
            <input
              id="run-id-input"
              name="runId"
              type="text"
              className="mono"
              key={draftId}
              defaultValue={draftId}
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
            onClick={refreshRun}
            disabled={loading || !activeRunId}
          >
            Refresh Status
          </button>
          <button
            type="button"
            className="btn"
            style={{ alignSelf: 'end' }}
            disabled={!activeRunId || isReadOnlyExample}
            onClick={() => selectRun(activeRunId, { poll: !pollEnabled, replace: true, fromDiscovery: discoveryId })}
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

      {exampleLoading ? <p role="status" className="field__hint">Checking example availability…</p> : null}
      {!activeRunId && !exampleLoading ? (
        <div className="panel panel--elevated">
          <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
            {wantsExample
              ? 'The synthetic example is unavailable on this connection.'
              : blocked
                ? 'Confirm the run ID for this connection by selecting Load Run.'
                : 'No processing run selected. Enter a known run ID to inspect its results.'}
          </p>
        </div>
      ) : null}

      {error ? (
        <ErrorBanner error={error} onRetry={refreshRun} contextLabel="Failed to read processing run" />
      ) : null}
      {loading ? <p role="status" className="field__hint">Loading processing run…</p> : null}

      {run ? (
        <>
          <section className="panel stack-md" aria-labelledby="run-lifecycle-heading">
            <div className="panel__header">
              <h3 id="run-lifecycle-heading" className="panel__title">
                Lifecycle and results
              </h3>
              <div className="row-wrap">
                <StatusBadge status={run.data_origin} />
                <StatusBadge status={run.status} />
                <Link
                  {...(isReadOnlyExample ? { to: `/evidence?${EXAMPLE_RUN_QUERY}` }
                    : linkTo('/evidence'))}
                  className="btn btn--sm"
                >
                  Open in Evidence Inspector
                </Link>
              </div>
            </div>

            {isReadOnlyExample && run.data_origin === 'SYNTHETIC' ? (
              <p className="notice-box notice-box--info">Read-only synthetic demonstration results from a prepared fixture. Opening this run starts no calculations.</p>
            ) : null}
            <RunExecutionOrigin runView={runView} builtInMock={isSynthetic} evidenceItems={publication.items}
              unavailable={publicationUnavailable || Boolean(publication.error)} />
            <ErrorBanner error={publication.error || publication.verificationError || (!showResults ? resultReadError : null)}
              onRetry={refreshRun} contextLabel="Failed to verify publication evidence" />
            {showResults && <nav className="row-wrap" aria-label="Run results sections">
              <Link to={{ search, hash: '#run-assoc-heading' }} state={historyState}
                onClick={() => document.getElementById('run-assoc-heading')?.scrollIntoView?.()}>
                Candidate associations
              </Link>
              <Link to={{ search, hash: '#run-disp-heading' }} state={historyState}
                onClick={() => document.getElementById('run-disp-heading')?.scrollIntoView?.()}>
                Observation dispositions
              </Link>
            </nav>}

            <ol className="lifecycle-steps" aria-label="Approved run lifecycle states">
              {LIFECYCLE_STATES.map((st) => (
                <li
                  key={st}
                  aria-current={run.status === st ? 'step' : undefined}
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
              <details className="technical-details">
                <summary>Run and configuration provenance</summary>
                <dl className="kv-list">
                  <dt>Run ID</dt>
                  <dd><Identifier value={run.run_id} label="Run ID" /></dd>
                  <dt>Dataset ID</dt>
                  <dd className="mono">{runView.dataset_id}</dd>
                  <dt>Config ID</dt>
                  <dd><Identifier value={run.config_id} label="Config ID" /></dd>
                  <dt>Recipe ID</dt>
                  <dd><Identifier value={run.recipe_id} label="Recipe ID" /></dd>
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
              </details>

              {showResults && <div className="panel panel--elevated stack-sm run-result-summary">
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
              </div>}
            </div>
          </section>

          {showResults && <RunComparison key={`${client.scopeKey}::${activeRunId}`} client={client}
            primary={runView} requirePublication={isGrouped} />}

          {showResults && <div className="grid-2">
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
          </div>}
        </>
      ) : null}
    </div>
  );
}
