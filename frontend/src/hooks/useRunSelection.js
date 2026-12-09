import { useLocation, useNavigate } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { EXAMPLE_RUN_ID, useExampleRun } from '@/hooks/useExampleRun.js';

export function runSelectionTarget(pathname, scope, runId, poll = false) {
  const query = new URLSearchParams({ runId });
  if (poll) query.set('poll', '1');
  return {
    to: { pathname, search: `?${query}` },
    state: { runSelection: { scope, runId } },
  };
}

export function useRunSelection() {
  const { client, isSynthetic, systemStatus } = useApiClient();
  const exampleAvailable = useExampleRun();
  const location = useLocation();
  const navigate = useNavigate();
  const query = new URLSearchParams(location.search);
  const requestedIds = query.getAll('runId');
  const requestedId = requestedIds[0] || '';
  const selection = location.state?.runSelection;
  const scope = client.scopeKey; // Transport and normalized base URL, stable across reloads.
  // Legacy and copied URLs can contain an ID without its originating history
  // state. Treat that ID as a draft until the user confirms it for this scope.
  const verified = Boolean(scope) && requestedIds.length === 1 &&
    selection?.scope === scope && selection.runId === requestedId;
  const blocked = requestedIds.length > 1 || (Boolean(requestedId) && !verified);
  const wantsExample = requestedIds.length === 0 && query.get('example') === '1';
  const runId = requestedIds.length > 0 ? (verified ? requestedId : '')
    : (wantsExample ? exampleAvailable : isSynthetic) ? EXAMPLE_RUN_ID : '';

  function selectRun(id, { poll = false, replace = false } = {}) {
    const { to, state } = runSelectionTarget(location.pathname, scope, id, poll);
    navigate(to, { state, replace });
  }

  return {
    runId,
    draftId: wantsExample ? '' : requestedId || runId,
    blocked,
    poll: verified && query.get('poll') === '1',
    wantsExample,
    exampleAvailable,
    exampleLoading: wantsExample && !runId && systemStatus.loading,
    selectRun,
  };
}
