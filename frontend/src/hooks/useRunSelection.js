import { useGroupedRun } from '@/features/experiments/experimentContext.js';
import { groupRunTarget } from '@/features/experiments/groupRunLocation.js';
import { useLocation, useNavigate } from 'react-router-dom';
import { hasApi02Capability } from '@/services/api02.js';
import { useApiClient } from '@/hooks/useApiClient.js';
import { EXAMPLE_RUN_ID, useExampleRun } from '@/hooks/useExampleRun.js';

export function runSelectionTarget(pathname, scope, runId, poll = false, discoveryId) {
  const query = new URLSearchParams({ runId });
  if (poll) query.set('poll', '1');
  return {
    to: { pathname, search: `?${query}` },
    state: { runSelection: { scope, runId, ...(discoveryId ? { discoveryId } : {}) } },
  };
}

export function useRunSelection() {
  const { client, isSynthetic, systemStatus, discovery, transportScopeKey } = useApiClient();
  const groupedRun = useGroupedRun();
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
  const discoveryId = selection?.discoveryId;
  const discoveryVerified = !discoveryId || (
    discovery?.id === discoveryId && discovery.endpointGeneration === transportScopeKey &&
    discovery.runId === requestedId && hasApi02Capability(client, systemStatus, 'run-discovery')
  );
  const ordinaryVerified = discoveryVerified && Boolean(scope) && requestedIds.length === 1 &&
    selection?.scope === scope && selection.runId === requestedId;
  const verified = groupedRun ? groupedRun.selection.runId === requestedId : ordinaryVerified;
  const blocked = requestedIds.length > 1 || (Boolean(requestedId) && !verified);
  const wantsExample = requestedIds.length === 0 && query.get('example') === '1';
  const runId = requestedIds.length > 0 ? (verified ? requestedId : '')
    : (wantsExample ? exampleAvailable : isSynthetic) ? EXAMPLE_RUN_ID : '';

  function selectRun(id, { poll = false, replace = false, fromDiscovery } = {}) {
    if (groupedRun && id && groupedRun.selection.runId !== id) {
      // A different ID starts an ordinary draft. Confirm it in the ordinary view.
      navigate({ pathname: location.pathname, search: `?${new URLSearchParams({ runId: id })}` });
      return;
    }
    const { to, state } = groupedRun && groupedRun.selection.runId === id
      ? groupRunTarget(location.pathname, groupedRun.selection, poll)
      : runSelectionTarget(location.pathname, scope, id, poll, fromDiscovery);
    navigate(to, { state, replace });
  }

  function linkTo(pathname, poll = false) {
    return groupedRun ? groupRunTarget(pathname, groupedRun.selection, poll)
      : runSelectionTarget(pathname, scope, runId, poll, discoveryId);
  }

  return {
    runId,
    draftId: wantsExample ? '' : requestedId || runId,
    blocked,
    isGrouped: Boolean(groupedRun),
    poll: verified && query.get('poll') === '1',
    wantsExample,
    exampleAvailable,
    exampleLoading: wantsExample && !runId && systemStatus.loading,
    selectRun,
    linkTo,
    discoveryId: verified ? discoveryId : undefined,
  };
}
