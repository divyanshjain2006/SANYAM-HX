import { useLayoutEffect, useRef, useState } from 'react';
import { useApiClient } from '@/hooks/useApiClient.js';
import { ApiClientError, isAbortError } from '@/services/apiErrors.js';
import { generateIdempotencyKey } from '@/services/apiClient.js';
import { hasApi02Capability } from '@/services/api02.js';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';

const STATUSES = ['PLANNED', 'RUNNING', 'COMPLETED', 'FAILED', 'ABORTED'];
const EMPTY = { rows: [], cursor: null, emitted: [], loading: false, error: null };
const ORIGINS = { ALG01_COMPUTED: 'Reported ALG-01 computation', FIXTURE_SIMULATION: 'Fixture simulation' };

function checkedPage(snapshot, page) {
  const ids = new Set(snapshot.rows.map(row => row.run_id));
  const { dataset_id, status } = snapshot.filters;
  for (const row of page.items) {
    if ((dataset_id && row.dataset_id !== dataset_id) || (status && row.status !== status) || ids.has(row.run_id)) {
      throw new ApiClientError({ code: 'DISCOVERY_INTEGRITY_FAILURE', message: 'The discovery page contains inconsistent run records.' });
    }
    ids.add(row.run_id);
  }
  if (page.next_cursor !== null && snapshot.emitted.includes(page.next_cursor)) {
    throw new ApiClientError({ code: 'DISCOVERY_INTEGRITY_FAILURE', message: 'The server repeated a discovery continuation cursor.' });
  }
  return {
    ...snapshot,
    rows: [...snapshot.rows, ...page.items],
    cursor: page.next_cursor,
    emitted: page.next_cursor === null ? snapshot.emitted : [...snapshot.emitted, page.next_cursor],
    loading: false,
    error: null,
  };
}

export function RunDiscovery({ selectRun }) {
  const api = useApiClient();
  const enabled = hasApi02Capability(api.client, api.systemStatus, 'run-discovery');
  const revocation = api.discoveryRevocationError;
  return (
    <section className="panel stack-sm" aria-labelledby="run-discovery-heading">
      <h3 className="panel__title" id="run-discovery-heading">Discover durable synthetic runs</h3>
      {enabled || revocation ? (
        <DiscoverySearch key={`${api.transportScopeKey}::${api.refreshEpoch}`} selectRun={selectRun} />
      ) :
        <p>{api.systemStatus.loading ? 'Checking run discovery availability…' : 'Run discovery is unavailable on this endpoint.'}</p>}
    </section>
  );
}

function DiscoverySearch({ selectRun }) {
  const {
    client, transportScopeKey, appSession, setDiscovery, revokeDiscovery,
    discoveryRevocationError, systemStatus, refreshSystemStatus,
  } = useApiClient();
  const [snapshot, setSnapshot] = useState(EMPTY);
  const request = useRef(null);
  const announcement = useRef(null);

  useLayoutEffect(() => () => request.current?.abort(), []);

  async function load(source, cursor = null) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setSnapshot({ ...source, loading: true, error: null });
    try {
      const page = await client.listRuns({ ...source.filters, limit: 50, cursor }, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setSnapshot(checkedPage(source, page));
    } catch (error) {
      if (controller.signal.aborted || isAbortError(error)) return;
      const invalidCursor = error.code === 'INVALID_CURSOR' || error.status === 410;
      const transient = error.status === 503 || error.code === 'LIVE_NETWORK_ERROR';
      if (error.status === 409) {
        revokeDiscovery(error);
        setSnapshot(EMPTY);
      } else if (transient) {
        setSnapshot({ ...source, loading: false, error, retryCursor: cursor });
      } else {
        setDiscovery(null);
        setSnapshot({ ...EMPTY, filters: source.filters, error, invalidCursor });
      }
    }
  }

  function start(filters) {
    const id = generateIdempotencyKey(appSession);
    setDiscovery({ id, endpointGeneration: transportScopeKey, runId: null });
    load({ ...EMPTY, id, filters });
  }

  function search(event) {
    event.preventDefault();
    if (discoveryRevocationError) return;
    const form = new FormData(event.currentTarget);
    const dataset = String(form.get('dataset')).trim();
    const status = String(form.get('status'));
    start({ ...(dataset ? { dataset_id: dataset } : {}), ...(status ? { status } : {}) });
  }

  function inspect(runId) {
    const { dataset_id: datasetId } = snapshot.rows.find((row) => row.run_id === runId);
    setDiscovery({ id: snapshot.id, endpointGeneration: transportScopeKey, runId, datasetId });
    selectRun(runId, { fromDiscovery: snapshot.id });
  }

  function focusAnd(action) {
    announcement.current?.focus();
    action();
  }

  const { rows, cursor, loading, error, invalidCursor } = snapshot;
  const disabled = Boolean(discoveryRevocationError);
  let message = 'Search for runs on this endpoint.';
  if (disabled) message = systemStatus.loading ? 'Checking run discovery availability…' : 'Run discovery is unavailable.';
  else if (loading) message = rows.length ? 'Loading more runs…' : 'Loading runs…';
  else if (error) message = rows.length ? 'Results are incomplete. Retry to continue.' :
      invalidCursor ? 'This run snapshot is unavailable. Restart to load a fresh snapshot.' : 'No results are available for this request.';
  else if (snapshot.id) message = rows.length ? `Loaded ${rows.length} runs${cursor ? ' · more available' : ''}.` :
    cursor ? 'This page is empty. More results are available.' : 'The API returned no matching runs.';

  return (
    <>
      <form className="row-wrap" onSubmit={search}>
        <div className="field">
          <label htmlFor="discovery-dataset">Exact dataset ID</label>
          <input id="discovery-dataset" name="dataset" />
        </div>
        <div className="field">
          <label htmlFor="discovery-status">Run status</label>
          <select id="discovery-status" name="status">
            <option value="">All statuses</option>
            {STATUSES.map(status => <option key={status}>{status}</option>)}
          </select>
        </div>
        <button className="btn btn--primary" disabled={disabled}>Search Runs</button>
      </form>
      <p role="status" ref={announcement} tabIndex={-1}>{message}</p>
      <ErrorBanner error={discoveryRevocationError || error} contextLabel="Run discovery failed" />
      {disabled ? (
        <button className="btn btn--sm" disabled={systemStatus.loading} onClick={() => focusAnd(refreshSystemStatus)}>
          Refresh capability
        </button>
      ) : null}
      {invalidCursor ? <button className="btn btn--sm" onClick={() => focusAnd(() => start(snapshot.filters))}>Restart run discovery</button> : null}
      {error && Object.hasOwn(snapshot, 'retryCursor') ?
        <button className="btn btn--sm" onClick={() => focusAnd(() => load(snapshot, snapshot.retryCursor))}>Retry run discovery</button> : null}
      {rows.length ? (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Discovered runs">
          <table>
            <thead><tr><th scope="col">Run ID</th><th scope="col">Dataset</th><th scope="col">Snapshot status</th>
              <th scope="col">Created (UTC)</th><th scope="col">Method</th><th scope="col">Reported origin</th><th scope="col">Details</th></tr></thead>
            <tbody>{rows.map(row => (
              <tr key={row.run_id}>
                <th scope="row">{row.run_id}</th><td>{row.dataset_id}</td><td>{row.status}</td>
                <td>{row.created_at}</td><td>{row.algorithm} / {row.algorithm_version}</td>
                <td>{ORIGINS[row.execution_origin] ?? 'Unmarked'}</td>
                <td><button className="btn btn--sm" aria-label={`Inspect run ${row.run_id}`} onClick={() => inspect(row.run_id)}>Inspect</button></td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      ) : null}
      {cursor && !error ? <button className="btn btn--sm" disabled={loading}
        onClick={() => focusAnd(() => load(snapshot, cursor))}>Load more runs</button> : null}
    </>
  );
}
