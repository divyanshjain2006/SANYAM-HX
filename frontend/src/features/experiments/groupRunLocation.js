export function groupRunTarget(pathname, selection, poll = false) {
  const query = new URLSearchParams({ runId: selection.runId, selection: 'group' });
  if (poll) query.set('poll', '1');
  return {
    to: { pathname, search: `?${query}` },
    state: { groupSelection: selection },
  };
}

export function isGroupedRoute(location) {
  return new URLSearchParams(location.search).getAll('selection').includes('group') ||
    Object.hasOwn(location.state ?? {}, 'groupSelection');
}

export function groupGrant(location, grants, generation) {
  const query = new URLSearchParams(location.search);
  const state = location.state?.groupSelection;
  if (!state || query.getAll('runId').length !== 1 ||
      query.getAll('selection').length !== 1 || query.get('selection') !== 'group' ||
      query.get('runId') !== state.runId || location.state.runSelection) return null;
  return grants.find((grant) => grant.generation === generation &&
    ['id', 'experimentId', 'ordinal', 'runId'].every((field) => state[field] === grant.selection[field])) ?? null;
}
