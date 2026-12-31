import { createHash } from 'node:crypto';
import { useState } from 'react';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/App.jsx';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { useApiClient } from '@/hooks/useApiClient.js';
import { checkExperiment, checkMemberRun, experimentStatus, verifiedMember } from '@/features/experiments/experimentContract.js';
import { createPublicationIntegrity } from '@/features/experiments/publicationIntegrity.js';
import { createApiClient } from '@/services/apiClient.js';
import upstream from '@contracts/examples/synthetic_api_v1.json';
import records from './fixtures/ux06-synthetic.json';
import scenarios from './fixtures/ux06-controls.json';

const { fixed, members, empty } = records;
const BASE = 'http://127.0.0.1:8000';
const GROUP_PATH = '/api/v1/experiments';
const groupPath = fixed.complete.request.path;
const experimentId = fixed.complete.response.body.experiment_id;
const member11 = fixed.complete.response.body.members[10];
const studio = '/studio/experiments';
const copy = (record) => structuredClone(record.response.body);
const exchange = (record) => new Response(JSON.stringify(record.response.body),
  { headers: { 'content-type': 'application/json', ...record.response.headers }, status: record.response.status });
const legacy = (name) => upstream.cases.find((item) => item.name.endsWith(name));

function json(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', ...headers } });
}

function problem(status, code, headers) {
  return json({ status, code, message: 'Synthetic test response.', request_id: 'ux06-test', issues: [] }, status, headers);
}

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

function harness(route = studio, options = {}) {
  const requests = [];
  const capabilities = copy(fixed.available);
  const ledger = new Map();
  const state = { capabilities, route, ...options };
  const allMembers = Object.values(members).flatMap(Object.values);
  const emptyMembers = Object.values(empty).filter((item) => item.operation_id.startsWith('list') ||
    item.operation_id === 'getRun');
  const fetch = vi.fn(async (url, init) => {
    const target = new URL(url);
    const { pathname } = target;
    requests.push({ target, pathname, init });
    if (pathname === GROUP_PATH && init.method === 'POST') {
      const key = init.headers['Idempotency-Key'];
      const previous = ledger.get(key);
      if (previous && previous !== init.body) return problem(409, 'IDEMPOTENCY_CONFLICT');
      ledger.set(key, init.body);
    }
    const override = await state.respond?.(target, init);
    if (override) return override;
    if (target.pathname === '/health') return exchange(legacy('process_liveness'));
    if (pathname.endsWith('/capabilities')) return json(state.capabilities);
    if (pathname.endsWith('/datasets')) return exchange(fixed.catalog);
    if (pathname === fixed.dataset.request.path) return exchange(fixed.dataset);
    if (pathname.endsWith('/resolve')) return exchange(state.empty ? empty.resolve : fixed.resolve);
    if (pathname === GROUP_PATH) return exchange(state.empty ? empty.receipt : fixed.receipt);
    if (pathname === groupPath) return exchange(fixed.complete);
    if (pathname === empty.running.request.path) return exchange(empty.running);
    const run = [...allMembers, ...emptyMembers].find((item) => item.request.path === pathname);
    if (run) return exchange(run);
    if (['products', 'observations', 'associations', 'dispositions', 'exports', 'algorithms', 'presets', 'runs']
      .some((part) => pathname.endsWith('/' + part))) return json({ items: [], next_cursor: null });
    return problem(404, 'NOT_FOUND');
  });
  vi.stubGlobal('fetch', fetch);

  function Controls() {
    const location = useLocation();
    const navigate = useNavigate();
    const { switchMode, applyLiveBaseUrl, refreshSystemStatus } = useApiClient();
    return <div>
      <button onClick={() => navigate(-1)}>History back</button>
      <button onClick={() => navigate(1)}>History forward</button>
      <button onClick={() => applyLiveBaseUrl(BASE)}>Reapply A</button>
      <button onClick={() => applyLiveBaseUrl('http://127.0.0.1:8001')}>Switch to B</button>
      <button onClick={() => switchMode('SYNTHETIC_MOCK')}>Switch to mock</button>
      <button onClick={() => switchMode('LIVE_HTTP')}>Switch to HTTP</button>
      <button onClick={refreshSystemStatus}>Refresh test capabilities</button>
      <button onClick={() => navigate(location.pathname + location.search)}>Copy current URL</button>
      <button onClick={() => navigate(studio)}>Open Studio test route</button>
    </div>;
  }
  function Session() {
    const [session, setSession] = useState(0);
    return <>
      <AppRoutes key={session} /><Controls />
      <button onClick={() => setSession((n) => n + 1)}>Restart experiment session</button>
    </>;
  }

  render(<ApiClientProvider initialMode="LIVE_HTTP" initialLiveBaseUrl={BASE}>
    <MemoryRouter initialEntries={[route]}><Session /></MemoryRouter>
  </ApiClientProvider>);
  return Object.assign(state, {
    requests, posts: () => requests.filter((req) => req.pathname === GROUP_PATH),
    details: () => requests.filter((req) => req.pathname === groupPath),
    childReads: () => requests.filter((req) => req.pathname.startsWith('/api/v1/runs/')),
    ledger,
  });
}

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); sessionStorage.clear(); });

async function prepare(user, dataset = fixed.resolve.response.body.dataset_id) {
  const selector = await screen.findByLabelText('Synthetic dataset');
  await waitFor(() => expect(selector).toBeEnabled());
  await user.selectOptions(selector, dataset);
  await user.click(screen.getByRole('button', { name: 'Review configuration' }));
  await screen.findByText(/Configuration verdict · ADMISSIBLE/);
  return screen.getByRole('button', { name: 'Submit 16 configurations' });
}

async function openGroup(user, id = experimentId) {
  const input = await screen.findByLabelText('Experiment ID');
  await user.clear(input);
  await user.type(input, id);
  const button = screen.getByRole('button', { name: 'Open experiment', exact: true });
  await waitFor(() => expect(button).toBeEnabled());
  await user.click(button);
  return screen.findByRole('heading', { name: /Inspect cell/ });
}

function broken202(kind, value, headers = fixed.receipt.response.headers) {
  const next = { ...headers };
  if (kind === 'missing') delete next.location;
  if (kind === 'location') next.location = value;
  return new Response(kind === 'raw' ? value : JSON.stringify(value?.member_count
    ? value : fixed.receipt.response.body), { status: 202, headers: next });
}

const receiptVariants = [
  ['F02a timeout', () => Promise.reject(new TypeError('connection lost'))],
  ['F02c ambiguous 500', () => problem(500, 'INTERNAL_ERROR')],
  ['F10a missing Location', () => broken202('missing')],
  ['F10b different ID', () => broken202('location', scenarios.admission.find((c) => c.id === 'F10b').location)],
  ['F10c foreign Location', () => broken202('location', scenarios.admission.find((c) => c.id === 'F10c').location)],
  ['F10d unreadable JSON', () => broken202('raw', '{')],
  ['F10e wrong count', () => broken202('schema', { ...copy(fixed.receipt), member_count: 15 })],
  ['F10e query suffix', () => broken202('location', groupPath + '?unexpected=1')],
  ['F10e fragment suffix', () => broken202('location', groupPath + '#unexpected')],
];

describe('group admission and exact recovery', () => {
  it.each(receiptVariants)('%s', async (_name, invalidDelivery) => {
    const user = userEvent.setup();
    let attempts = 0;
    const api = harness(studio, { respond: ({ pathname }) =>
      pathname === GROUP_PATH && attempts++ === 0 ? invalidDelivery() : undefined });
    const submit = await prepare(user);
    await user.click(submit);
    await screen.findByText('Admission unconfirmed.');
    expect(api.details()).toHaveLength(0);
    expect(api.posts()).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: 'Recover submission' }));
    await screen.findByText(/All 16 runs completed/);
    const [first, replay] = api.posts();
    expect(JSON.parse(first.init.body)).toEqual(fixed.receipt.request.body);
    expect(replay.init.body).toBe(first.init.body);
    expect(replay.init.headers['Idempotency-Key']).toBe(first.init.headers['Idempotency-Key']);
    expect(api.ledger.size).toBe(1);
    expect(api.details()).toHaveLength(1);
  });

  it('F02b retires the stopped wait and retains one key through two settlement responses', async () => {
    const user = userEvent.setup();
    const held = deferred();
    let attempts = 0;
    const api = harness(studio, { respond: ({ pathname }) => {
      if (pathname !== GROUP_PATH) return;
      attempts += 1;
      if (attempts === 1) return held.promise;
      if (attempts < 4) return problem(503, 'TEMPORARY_LIMITATION', attempts === 2 ? { 'retry-after': '12' } : {});
    } });
    const submit = await prepare(user);
    fireEvent.click(submit);
    fireEvent.click(submit);
    await waitFor(() => expect(api.posts()).toHaveLength(1));
    await user.click(screen.getByRole('button', { name: 'Stop waiting' }));
    expect(api.posts()[0].init.signal.aborted).toBe(true);
    await act(async () => held.resolve(exchange(fixed.receipt)));
    expect(api.details()).toHaveLength(0);
    const recover = () => screen.getByRole('button', { name: 'Recover submission' });
    vi.useFakeTimers();
    await act(async () => { fireEvent.click(recover()); await vi.advanceTimersByTimeAsync(0); });
    expect(screen.getByText(/Waiting for the API retry interval/)).toBeInTheDocument();
    expect(recover()).toBeDisabled();
    await act(async () => vi.advanceTimersByTimeAsync(11999));
    expect(recover()).toBeDisabled();
    await act(async () => vi.advanceTimersByTimeAsync(1));
    expect(recover()).toBeEnabled();
    vi.useRealTimers();
    await user.click(recover());
    await waitFor(() => expect(recover()).toBeEnabled());
    await user.click(recover());
    await screen.findByText(/All 16 runs completed/);
    expect(api.posts()).toHaveLength(4);
    expect(new Set(api.posts().map(({ init }) => init.body)).size).toBe(1);
    expect(api.ledger.size).toBe(1);
  });

  it('F02d requires explicit return to the original available scope and rejects the delayed 202', async () => {
    const user = userEvent.setup();
    const held = deferred();
    let attempts = 0;
    const api = harness(studio, { respond: ({ pathname }) => pathname === GROUP_PATH && attempts++ === 0 ? held.promise : undefined });
    await user.click(await prepare(user));
    await waitFor(() => expect(api.posts()).toHaveLength(1));
    await user.click(screen.getByRole('button', { name: 'Switch to B' }));
    await screen.findByText(/unconfirmed submission belongs to another connection/);
    await act(async () => held.resolve(exchange(fixed.receipt)));
    expect(api.details()).toHaveLength(0);
    expect(api.posts()).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: 'Reapply A' }));
    const confirm = await screen.findByRole('button', { name: 'Confirm original connection' });
    expect(screen.getByRole('button', { name: 'Recover submission' })).toBeDisabled();
    await user.click(confirm);
    await user.click(screen.getByRole('button', { name: 'Recover submission' }));
    await screen.findByText(/All 16 runs completed/);
    expect(api.posts()).toHaveLength(2);
    expect(api.ledger.size).toBe(1);
  });

  it('F02e retries the known GET after a validated receipt', async () => {
    const user = userEvent.setup();
    let reads = 0;
    const api = harness(studio, { respond: ({ pathname }) =>
      pathname === groupPath && reads++ === 0 ? problem(503, 'TEMPORARY_LIMITATION') : undefined });
    await user.click(await prepare(user));
    await screen.findByText(/Experiment details unavailable/);
    expect(api.posts()).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: 'Refresh experiment' }));
    await screen.findByText(/All 16 runs completed/);
    expect(api.details()).toHaveLength(2);
    expect(api.posts()).toHaveLength(1);
  }, 10000);
});

describe('group member activation and history', () => {
  it.each(scenarios.navigation.flatMap((item) => item.variants.map((variant) => [item.id, variant])))(
    '%s %s', async (_id, variant) => {
      const user = userEvent.setup();
      let lost = false;
      const deferredEvidence = deferred();
      let holdOnePage = false;
      let priorEvidenceRequest;
      const api = harness(studio, { respond: (target, init) => {
        if (target.pathname === groupPath && lost) {
          if (variant === 'grouped-409') return problem(409, 'CAPABILITY_UNAVAILABLE');
          if (variant === 'changed-member') {
            const changed = copy(fixed.complete);
            changed.members[10].run_id = 'run:00000000-0000-4000-8000-ffffffffffff';
            changed.members[10].scientific_result.ref = changed.members[10].run_id + ':scientific-result';
            return json(changed, 200, fixed.complete.response.headers);
          }
        }
        if (holdOnePage && target.pathname.endsWith('/evidence')) {
          holdOnePage = false;
          priorEvidenceRequest = init;
          return deferredEvidence.promise;
        }
      } });
      await openGroup(user);
      await user.click(await screen.findByRole('button', { name: 'Inspect in Runs' }));
      const nav = () => screen.getByRole('navigation', { name: 'Experiment member' });
      await screen.findByRole('navigation', { name: 'Experiment member' });
      await user.click(within(nav()).getByRole('link', { name: 'Evidence' }));
      await screen.findByRole('navigation', { name: 'Experiment member' });
      await user.click(within(nav()).getByRole('link', { name: 'Explorer' }));
      await screen.findByRole('navigation', { name: 'Experiment member' });
      expect(api.details()).toHaveLength(4);
      await user.click(screen.getByRole('button', { name: 'History back' }));
      await screen.findByRole('navigation', { name: 'Experiment member' });
      await user.click(screen.getByRole('button', { name: 'History forward' }));
      await screen.findByRole('navigation', { name: 'Experiment member' });
      expect(api.details()).toHaveLength(6);

      if (variant === 'resolver-disabled') {
        api.capabilities.features.find((entry) => entry.key === 'configuration-resolution').status = 'DISABLED';
        await user.click(screen.getByRole('button', { name: 'Refresh test capabilities' }));
        await screen.findByRole('navigation', { name: 'Experiment member' });
        expect(api.details()).toHaveLength(7);
        return;
      }

      holdOnePage = true;
      await user.click(within(nav()).getByRole('link', { name: 'Evidence' }));
      await waitFor(() => expect(priorEvidenceRequest).toBeDefined());
      const detailBefore = api.details().length;
      lost = true;
      if (variant === 'endpoint-reapply') {
        await user.click(screen.getByRole('button', { name: 'Reapply A' }));
      } else if (variant === 'missing-provider-record') {
        await user.click(screen.getByRole('button', { name: 'Restart experiment session' }));
      } else if (variant === 'A-B-A') {
        await user.click(screen.getByRole('button', { name: 'Switch to B' }));
        await user.click(screen.getByRole('button', { name: 'Reapply A' }));
      } else if (variant === 'mode-switch') {
        await user.click(screen.getByRole('button', { name: 'Switch to mock' }));
        await user.click(screen.getByRole('button', { name: 'Switch to HTTP' }));
      } else if (variant === 'missing-route-state') {
        await user.click(screen.getByRole('button', { name: 'Copy current URL' }));
      } else if (variant === 'grouped-disabled') {
        api.capabilities.features.find((entry) => entry.key === 'grouped-sensitivity').status = 'DISABLED';
        await user.click(screen.getByRole('button', { name: 'Refresh test capabilities' }));
      } else {
        await user.click(screen.getByRole('button', { name: 'History back' }));
      }
      await screen.findByText('Experiment member access is unavailable.');
      expect(priorEvidenceRequest.signal.aborted).toBe(true);
      const reads = api.childReads().length;
      await act(async () => deferredEvidence.resolve(exchange(members['11'].evidence)));
      expect(api.childReads()).toHaveLength(reads);
      expect(screen.queryByRole('navigation', { name: 'Experiment member' })).not.toBeInTheDocument();
      expect(api.details().length).toBeGreaterThanOrEqual(detailBefore);

      if (variant !== 'missing-route-state') {
        lost = false;
        await user.click(screen.getByRole('button', { name: 'History back' }));
        await screen.findByText('Experiment member access is unavailable.');
        expect(api.childReads()).toHaveLength(reads);
      }
      await user.click(await screen.findByRole('button', { name: 'Inspect run independently' }));
      expect(api.childReads()).toHaveLength(reads);
      await user.click(screen.getByRole('link', { name: 'Confirm ordinary run' }));
      await waitFor(() => expect(api.childReads().length).toBeGreaterThan(reads));
      expect(screen.queryByRole('navigation', { name: 'Experiment member' })).not.toBeInTheDocument();
    }, 10000);
});

it.each([
  ['PLANNED', Array(16).fill('PLANNED'), 'PLANNED'],
  ['RUNNING', [...Array(15).fill('COMPLETED'), 'RUNNING'], 'RUNNING'],
  ['COMPLETED', Array(16).fill('COMPLETED'), 'COMPLETED'],
  ['PARTIAL', [...Array(15).fill('COMPLETED'), 'FAILED'], 'PARTIAL'],
  ['FAILED', [...Array(15).fill('ABORTED'), 'FAILED'], 'FAILED'],
  ['ABORTED', Array(16).fill('ABORTED'), 'ABORTED'],
])('retains %s lifecycle independently of unavailable counts', (_label, states, expected) => {
  expect(experimentStatus(states.map((run_status) => ({ run_status })))).toBe(expected);
});

it('distinguishes a verified zero from unpublished cells and displays provenance for the fixed configuration', async () => {
  const user = userEvent.setup();
  harness(studio, { empty: true });
  const id = empty.running.response.body.experiment_id;
  await openGroup(user, id);
  await user.click(screen.getByRole('button', { name: 'Compare published results' }));
  const table = screen.getByRole('table', { name: /Approved configurations/ });
  await waitFor(() => expect(within(table).getAllByRole('row')[1]).toHaveTextContent('COMPLETED0'));
  expect(within(table).getAllByRole('row')).toHaveLength(17);
  expect(within(table).getAllByRole('row')[2]).toHaveTextContent('Pending');
  expect(within(table).getAllByRole('row')[11]).toHaveTextContent('11 · Baseline');
  await user.click(screen.getByRole('button', { name: 'Sensitivity heatmap' }));
  expect(screen.getByText(/zero only · available subset/)).toBeVisible();
  expect(screen.getByRole('region', { name: /Scrollable sensitivity heatmap/ })).toBeVisible();
  expect(screen.getByText('Independent evaluation evidence unavailable.')).toBeVisible();
});

it('checks ordered membership, immutable inputs, and publication metadata before presenting server values', async () => {
  const group = copy(fixed.complete);
  expect(checkExperiment(group, experimentId)).toBe(group);
  for (const mutate of [
    (value) => value.manifest.cells.reverse(),
    (value) => { value.members[10].run_id = value.members[11].run_id; },
    (value) => { value.status = 'PARTIAL'; },
    (value) => { value.manifest.dataset_revision.sha256 = 'f'.repeat(64); },
  ]) {
    const changed = copy(fixed.complete);
    mutate(changed);
    expect(() => checkExperiment(changed, experimentId, group)).toThrow();
  }
  const run = copy(members['11'].run);
  expect(checkMemberRun(run, group, member11)).toBe(run);
  const evidence = copy(members['11'].evidence);
  const service = {
    getRun: vi.fn(async () => run),
    listEvidence: vi.fn()
      .mockResolvedValueOnce({ items: evidence.items.slice(0, 1), next_cursor: 'ux06-page2' })
      .mockResolvedValueOnce({ items: evidence.items.slice(1), next_cursor: null }),
  };
  const { signal } = new AbortController();
  const snapshot = await verifiedMember(service, group, member11, signal);
  expect(snapshot.view).toBe(run);
  expect(snapshot.evidenceItems).toEqual(evidence.items);
  expect(service.listEvidence).toHaveBeenLastCalledWith(member11.run_id, { cursor: 'ux06-page2' }, { signal });
  run.run.source_commit = 'f'.repeat(40);
  await expect(verifiedMember(service, group, member11, signal)).rejects.toMatchObject({ code: 'EXPERIMENT_INTEGRITY' });
});

it.each([[400, 'INVALID_REQUEST'], [404, 'NOT_FOUND'], [409, 'CAPABILITY_UNAVAILABLE'],
  [413, 'REQUEST_TOO_LARGE'], [415, 'UNSUPPORTED_MEDIA_TYPE'], [422, 'INVALID_PARAMETER'],
  [429, 'RATE_LIMITED'], [500, 'INTERNAL_ERROR'], [503, 'TEMPORARY_LIMITATION']])(
  'maps API-03 Problem %i %s', async (status, code) => {
    const client = createApiClient({ mode: 'LIVE_HTTP', baseUrl: BASE, fetchImpl: async () => problem(status, code) });
    await expect(client.submitExperiment(JSON.stringify(fixed.receipt.request.body), 'exact-fixture-body'))
      .rejects.toMatchObject({ status, code });
  });

it.each(['missing', 'disabled', 'duplicate', 'foreign'])(
  'requires an unambiguous available synthetic grouping capability (%s)', async (variant) => {
    const capabilities = copy(fixed.available);
    const feature = capabilities.features.find((entry) => entry.key === 'grouped-sensitivity');
    if (variant === 'missing') capabilities.features = capabilities.features.filter((entry) => entry !== feature);
    if (variant === 'disabled') feature.status = 'DISABLED';
    if (variant === 'duplicate') capabilities.features.push({ ...feature });
    if (variant === 'foreign') capabilities.environment = 'HOSTED';
    const app = harness(studio, { capabilities });
    await screen.findByText('Grouped sensitivity is unavailable on this connection.');
    expect(screen.getByRole('button', { name: 'Open experiment' })).toBeDisabled();
    expect(app.requests.filter(({ pathname }) => pathname.startsWith(GROUP_PATH))).toHaveLength(0);
  });

it('rejects changed fresh resolution before dispatching the saved preset', async () => {
  const user = userEvent.setup();
  let calls = 0;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (!pathname.endsWith('/resolve') || calls++ === 0) return;
    const changed = copy(fixed.resolve);
    changed.dataset_revision.sha256 = 'e'.repeat(64);
    return json(changed);
  } });
  await user.click(await prepare(user));
  await screen.findByText(/The configuration changed/);
  expect(api.posts()).toHaveLength(0);
  expect(screen.queryByRole('button', { name: 'Submit 16 configurations' })).not.toBeInTheDocument();
});

it('serializes polling, suspends when paused, and stops at a terminal snapshot', async () => {
  const user = userEvent.setup();
  const held = deferred();
  let reads = 0;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (pathname !== groupPath) return;
    reads += 1;
    if (reads === 1) return exchange(fixed.running);
    if (reads === 2) return held.promise;
  } });
  await openGroup(user);
  expect(api.details()).toHaveLength(1);
  await user.click(screen.getByRole('button', { name: 'Pause updates' }));
  expect(screen.getByRole('button', { name: 'Resume updates' })).toBeVisible();
  vi.useFakeTimers();
  await act(async () => vi.advanceTimersByTimeAsync(5000));
  expect(api.details()).toHaveLength(1);
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Resume updates' })); await vi.advanceTimersByTimeAsync(0); });
  expect(api.details()).toHaveLength(2);
  await act(async () => vi.advanceTimersByTimeAsync(5000));
  expect(api.details()).toHaveLength(2);
  await act(async () => { held.resolve(exchange(fixed.complete)); await vi.advanceTimersByTimeAsync(0); });
  expect(screen.getByText(/All 16 runs completed/)).toBeVisible();
  await act(async () => vi.advanceTimersByTimeAsync(15000));
  expect(api.details()).toHaveLength(2);
});

it('withdraws group metrics on a whole-response integrity failure', async () => {
  const user = userEvent.setup();
  let reads = 0;
  const api = harness(studio, { respond: ({ pathname }) => pathname === groupPath && reads++ > 0
    ? problem(500, 'INTERNAL_ERROR') : undefined });
  await openGroup(user);
  await user.click(screen.getByRole('button', { name: 'Compare published results' }));
  await screen.findByText(/16 of 16 configurations/);
  await user.click(screen.getByRole('button', { name: 'Refresh experiment' }));
  await screen.findByText(/Experiment details unavailable/);
  expect(screen.queryByRole('table', { name: /Approved configurations/ })).not.toBeInTheDocument();
  expect(api.posts()).toHaveLength(0);
});

it.each([
  ['PARTIAL', 'Finished with incomplete results', 15],
  ['FAILED', 'Finished without published results', 0],
  ['ABORTED', 'Stopped without published results', 0],
])('renders the %s group with unavailable cells and no substituted zeroes', async (status, expected, verified) => {
  const user = userEvent.setup();
  const group = copy(fixed.complete);
  group.status = status;
  group.members = group.members.map((member, index) => index < verified ? member : {
    ...member, run_status: status === 'ABORTED' ? 'ABORTED' : 'FAILED',
    result_state: 'UNAVAILABLE', scientific_result: null,
  });
  harness(studio, { respond: ({ pathname }) => pathname === groupPath
    ? json(group, 200, fixed.complete.response.headers) : undefined });
  await openGroup(user);
  expect(screen.getByText(new RegExp(expected))).toBeVisible();
  await user.click(screen.getByRole('button', { name: 'Compare published results' }));
  const table = screen.getByRole('table', { name: /Approved configurations/ });
  const rows = within(table).getAllByRole('row').slice(1);
  expect(rows).toHaveLength(16);
  for (const row of rows.slice(verified)) expect(row.cells[4]).toHaveTextContent(/^Unavailable$/);
  await waitFor(() => expect(screen.getByText(new RegExp(`^${verified} of 16 configurations`))).toBeVisible());
});

it('does not dispatch a malformed synthetic group receipt with contradictory origin', async () => {
  const client = createApiClient({ mode: 'LIVE_HTTP', baseUrl: BASE, fetchImpl: async () =>
    json(copy(fixed.receipt), 202, { ...fixed.receipt.response.headers, 'x-sanyam-data-origin': 'REAL' }) });
  await expect(client.submitExperiment(JSON.stringify(fixed.receipt.request.body), 'exact-fixture-body'))
    .rejects.toMatchObject({ status: 202, code: 'CONTRACT_VIOLATION' });
});

it('keeps the comparison withdrawn through a temporary read failure and honors the Retry-After floor', async () => {
  const user = userEvent.setup();
  let reads = 0;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (pathname !== groupPath) return;
    reads += 1;
    if (reads === 1) return exchange(fixed.running);
    if (reads === 2) return problem(429, 'RATE_LIMITED', { 'retry-after': '12' });
  } });
  await openGroup(user);
  vi.useFakeTimers();
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Refresh experiment' }));
    await vi.advanceTimersByTimeAsync(0);
  });
  expect(screen.getByText(/Experiment details unavailable/)).toBeVisible();
  expect(screen.queryByRole('table', { name: /Approved configurations/ })).not.toBeInTheDocument();
  expect(api.details()).toHaveLength(2);
  await act(async () => vi.advanceTimersByTimeAsync(11999));
  expect(screen.getByRole('button', { name: 'Refresh experiment' })).toBeDisabled();
  expect(api.details()).toHaveLength(2);
  await act(async () => vi.advanceTimersByTimeAsync(1));
  expect(api.details()).toHaveLength(3);
  expect(screen.getByText(/All 16 runs completed/)).toBeVisible();
});

const memberRunPath = members['11'].run.request.path;
const memberEvidencePath = members['11'].evidence.request.path;
const evidenceResponse = copy(members['11'].evidence);
const memberNavigation = () => screen.getByRole('navigation', { name: 'Experiment member' });
const memberNavLink = (name) => within(memberNavigation()).getByRole('link', { name });

async function enterGroupedRuns(user) {
  await openGroup(user);
  await user.click(await screen.findByRole('button', { name: 'Inspect in Runs' }));
  await screen.findByRole('navigation', { name: 'Experiment member' });
}

it('revalidates grouped forms in Runs, Evidence and Explorer and retires the entries across A→B→A', async () => {
  const user = userEvent.setup();
  const api = harness();
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  const steps = [
    ['Load Run', null],
    ['Load Evidence & Exports', 'Evidence'],
    ['Apply Overlay Run', 'Explorer'],
  ];
  let expectedChecks = api.details().length;
  for (const [button, link] of steps) {
    if (link) {
      await user.click(memberNavLink(link));
      await screen.findByRole('navigation', { name: 'Experiment member' });
      expect(api.details()).toHaveLength(++expectedChecks);
    }
    await user.click(screen.getByRole('button', { name: button }));
    await screen.findByRole('navigation', { name: 'Experiment member' });
    expect(api.details()).toHaveLength(++expectedChecks);
  }

  await user.click(screen.getByRole('button', { name: 'Switch to B' }));
  await user.click(screen.getByRole('button', { name: 'Reapply A' }));
  await screen.findByText('Experiment member access is unavailable.');
  for (const label of ['History back', 'History forward']) {
    await user.click(screen.getByRole('button', { name: label }));
    await screen.findByText('Experiment member access is unavailable.');
  }
  expect(api.details()).toHaveLength(expectedChecks);
  expect(screen.queryByRole('navigation', { name: 'Experiment member' })).not.toBeInTheDocument();
});

it('leaves a different ID as an ordinary draft until it is confirmed from that view', async () => {
  const user = userEvent.setup();
  const api = harness();
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  const id = fixed.complete.response.body.members[9].run_id;
  const input = screen.getByRole('textbox', { name: 'Processing Run ID' });
  await user.clear(input);
  await user.type(input, id);
  await user.click(screen.getByRole('button', { name: 'Load Run' }));
  expect(await screen.findByText(/Confirm the run ID for this connection/)).toBeVisible();
  expect(api.childReads().some((item) => item.pathname.includes(id))).toBe(false);
  await user.click(screen.getByRole('button', { name: 'Load Run' }));
  await screen.findByTestId('run-summary');
  expect(api.childReads().filter((item) => item.pathname === '/api/v1/runs/' + id)).toHaveLength(1);
  expect(screen.queryByRole('navigation', { name: 'Experiment member' })).not.toBeInTheDocument();
});

it.each([
  ['first page', 1, null],
  ['second page', 2, null],
  ['missing', 2, 'A matching output manifest was unavailable'],
  ['corrupt', 2, 'Publication evidence conflicts with the run output manifest'],
  ['cycle', 2, 'repeated continuation cursor'],
  ['malformed page', 2, 'CONTRACT_VIOLATION'],
  ['foreign run', 2, 'belongs to another run or configuration'],
])('verifies grouped Runs evidence with the manifest on the %s', async (variant, pages, failure) => {
  const user = userEvent.setup();
  const [input, output] = evidenceResponse.items;
  let inRuns = false;
  const api = harness(studio, { respond: (target) => {
    if (!inRuns || target.pathname !== memberEvidencePath) return;
    if (variant === 'first page') return json(evidenceResponse);
    if (!target.searchParams.has('cursor')) return json({ items: [input], next_cursor: 'ux06-next' });
    expect(target.searchParams.get('cursor')).toBe('ux06-next');
    if (variant === 'missing') return json({ items: [], next_cursor: null });
    if (variant === 'corrupt') return json({ items: [{
      ...output, artifact: { ...output.artifact, sha256: 'f'.repeat(64) },
    }], next_cursor: null });
    if (variant === 'cycle') return json({ items: [output], next_cursor: 'ux06-next' });
    if (variant === 'malformed page') return json({ items: null, next_cursor: null });
    if (variant === 'foreign run') return json({ items: [{
      ...output, run_id: fixed.complete.response.body.members[9].run_id,
    }], next_cursor: null });
    return json({ items: [output], next_cursor: null });
  } });
  await openGroup(user);
  const inspect = await screen.findByRole('button', { name: 'Inspect in Runs' });
  const start = api.requests.length;
  inRuns = true;
  await user.click(inspect);
  if (failure) {
    expect(await screen.findByRole('alert')).toHaveTextContent(failure);
    expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
    expect(screen.queryByText('Verified ALG-01 computation')).not.toBeInTheDocument();
    expect(screen.queryByText(/verified zero/i)).not.toBeInTheDocument();
  } else {
    const summary = await screen.findByTestId('run-summary');
    expect(within(summary).getAllByRole('definition')[0]).toHaveTextContent(
      String(members['11'].run.response.body.summary.association_count)
    );
  }
  expect(api.requests.slice(start).filter(({ pathname }) => pathname === memberEvidencePath)).toHaveLength(pages);
});

it.each([
  ['empty execution parameters', {}],
  ['absent execution parameters', undefined],
  ['missing origin marker', { publication_profile: 'verified-method' }],
  ['contradictory origin', { execution_origin_v1: 'FIXTURE_SIMULATION', publication_profile: 'verified-method' }],
  ['contradictory profile', { execution_origin_v1: 'ALG01_COMPUTED', publication_profile: 'synthetic' }],
])('withholds grouped Runs outputs for %s', async (_variant, parameters) => {
  const user = userEvent.setup();
  let inRuns = false;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (!inRuns || pathname !== memberRunPath) return;
    const view = copy(members['11'].run);
    view.run.execution_parameters = parameters;
    return json(view);
  } });
  await openGroup(user);
  const inspect = await screen.findByRole('button', { name: 'Inspect in Runs' });
  const start = api.childReads().length;
  inRuns = true;
  await user.click(inspect);
  expect(await screen.findByText(/Execution origin could not be verified\./)).toBeVisible();
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  expect(screen.queryByRole('navigation', { name: 'Run results sections' })).not.toBeInTheDocument();
  expect(screen.queryByRole('heading', { name: 'Compare run records' })).not.toBeInTheDocument();
  expect(api.childReads().slice(start).map(({ pathname }) => pathname)).toEqual([memberRunPath]);
});

it('preserves the legacy Runs summary after explicit ordinary selection of the same ID', async () => {
  const user = userEvent.setup();
  let omitOrigin = false;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (!omitOrigin || pathname !== memberRunPath) return;
    const view = copy(members['11'].run);
    view.run.execution_parameters = {};
    return json(view);
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  omitOrigin = true;
  await user.click(screen.getByRole('button', { name: 'Load Run' }));
  await screen.findByText(/Execution origin could not be verified\./);
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  api.capabilities.features.find(({ key }) => key === 'grouped-sensitivity').status = 'DISABLED';
  await user.click(screen.getByRole('button', { name: 'Refresh test capabilities' }));
  await screen.findByText('Experiment member access is unavailable.');
  await user.click(screen.getByRole('button', { name: 'Inspect run independently' }));
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  await user.click(screen.getByRole('link', { name: 'Confirm ordinary run' }));
  expect(await screen.findByTestId('run-summary')).toBeVisible();
  expect(screen.getByText(/Execution origin could not be verified\./)).toBeVisible();
});

it('discards a delayed manifest when a newer grouped Runs read lacks a valid execution origin', async () => {
  const user = userEvent.setup();
  const pending = deferred();
  let holdEvidence = false;
  let heldSignal;
  let omitOrigin = false;
  harness(studio, { respond: ({ pathname }, { signal }) => {
    if (pathname === memberEvidencePath && holdEvidence) {
      heldSignal = signal;
      return pending.promise;
    }
    if (pathname === memberRunPath && omitOrigin) {
      const view = copy(members['11'].run);
      view.run.execution_parameters = {};
      return json(view);
    }
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  holdEvidence = true;
  const refresh = screen.getByRole('button', { name: 'Refresh Status' });
  await user.click(refresh);
  await waitFor(() => expect(heldSignal).toBeDefined());
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  omitOrigin = true;
  await user.click(refresh);
  await screen.findByText(/Execution origin could not be verified\./);
  expect(heldSignal.aborted).toBe(true);
  await act(async () => pending.resolve(json(evidenceResponse)));
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  expect(screen.queryByText(/Verified ALG-01 computation/)).not.toBeInTheDocument();
});

it('shows the published zero in grouped Runs and withdraws it when verification fails', async () => {
  const user = userEvent.setup();
  let discardManifest = false;
  harness(studio, { empty: true, respond: ({ pathname }) =>
    discardManifest && pathname === empty.evidence.request.path ? json({ items: [], next_cursor: null }) : undefined,
  });
  await openGroup(user, empty.running.response.body.experiment_id);
  await user.click(screen.getByRole('button', { name: /Inspect, cell 1,/i }));
  await user.click(await screen.findByRole('button', { name: 'Inspect in Runs' }));
  const summary = await screen.findByTestId('run-summary');
  expect(within(summary).getAllByRole('definition')[0]).toHaveTextContent(/^0$/);
  expect(screen.getByText(/Verified ALG-01 computation/)).toBeVisible();
  discardManifest = true;
  await user.click(screen.getByRole('button', { name: 'Refresh Status' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('A matching output manifest was unavailable');
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  expect(screen.queryByText(/Verified ALG-01 computation/)).not.toBeInTheDocument();
});

it.each([
  ['Evidence', 'Evidence & Export Metadata Inspector'],
  ['Explorer', 'Explorer'],
])('binds %s to the run verified on this activation', async (route, heading) => {
  const user = userEvent.setup();
  let tracking = false;
  let reads = 0;
  harness(studio, { respond: ({ pathname }) => {
    if (!tracking || pathname !== memberRunPath || ++reads === 1) return;
    const view = copy(members['11'].run);
    view.run.execution_parameters = {};
    return json(view);
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  tracking = true;
  await user.click(memberNavLink(route));
  await screen.findByRole('heading', { name: new RegExp(heading), level: 2 });
  if (route === 'Evidence') await screen.findByText(/Verified ALG-01 computation/);
  expect(reads).toBe(1);
  await user.click(memberNavLink(route));
  expect(await screen.findByText('Experiment member access is unavailable.')).toBeVisible();
  expect(screen.getByRole('alert')).toHaveTextContent('lacks a verifiable output manifest');
  expect(screen.queryByRole('heading', { name: new RegExp(heading), level: 2 })).not.toBeInTheDocument();
  expect(reads).toBe(2);
});

it('verifies a grouped comparison run before showing its secondary counts', async () => {
  const user = userEvent.setup();
  let omitOrigin = false;
  harness(studio, { respond: ({ pathname }) => {
    if (!omitOrigin || pathname !== memberRunPath) return;
    const view = copy(members['11'].run);
    view.run.execution_parameters = {};
    return json(view);
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  await user.type(screen.getByLabelText('Comparison run ID'), member11.run_id);
  const load = screen.getByRole('button', { name: 'Load comparison' });
  await user.click(load);
  await screen.findByRole('region', { name: 'Run comparison table' });
  omitOrigin = true;
  await user.click(load);
  expect(await screen.findByRole('alert')).toHaveTextContent('lacks a verifiable output manifest');
  expect(screen.queryByRole('region', { name: 'Run comparison table' })).not.toBeInTheDocument();
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  omitOrigin = false;
  await user.click(screen.getByRole('button', { name: 'Refresh Status' }));
  expect(await screen.findByTestId('run-summary')).toBeVisible();
});

it('invalidates older proofs for the same grouped scope and requires a fresh verification', async () => {
  const group = copy(fixed.complete);
  const ledger = createPublicationIntegrity();
  const member = ledger.forMember(group, member11);
  const sameMember = ledger.forMember(group, { ...member11 });
  const sibling = ledger.forMember(group, group.members[9]);
  const otherGeneration = createPublicationIntegrity().forMember(group, member11);
  const pending = deferred();
  const { signal } = new AbortController();
  const prior = await member.read(signal, async () => 'earlier proof');
  const late = sameMember.read(signal, () => pending.promise);
  const failure = new Error('Manifest conflict');
  await expect(member.read(signal, async () => { throw failure; })).rejects.toBe(failure);
  expect(sameMember.getState().error).toBe(failure);
  expect(sameMember.getState().revision).not.toBe(prior.revision);
  expect(sibling.getState().revision).toBe(prior.revision);
  expect(otherGeneration.getState().revision).toBe(prior.revision);
  const fresh = await member.read(signal, async () => 'complete fresh proof');
  pending.resolve('late proof');
  await expect(late).rejects.toMatchObject({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE' });
  expect(fresh).toEqual({ value: 'complete fresh proof', revision: sameMember.getState().revision });
  const staleLoader = vi.fn();
  await expect(member.read(signal, staleLoader, prior.revision)).rejects.toMatchObject({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE' });
  expect(staleLoader).not.toHaveBeenCalled();
});

function memberPublication(alternate = false) {
  const view = copy(members['11'].run);
  const evidenceItems = copy(members['11'].evidence).items;
  if (alternate) {
    const manifest = view.run.outputs.find(({ ref }) => ref.endsWith(':output-manifest'));
    const entries = view.run.outputs.filter((entry) => entry !== manifest);
    entries.find(({ ref }) => ref.endsWith(':associations')).sha256 = 'f'.repeat(64);
    const canonicalEntries = entries.map(({ ref, sha256 }) => ({ ref, sha256 }));
    manifest.sha256 = createHash('sha256').update(JSON.stringify(canonicalEntries)).digest('hex');
    evidenceItems.find(({ kind }) => kind === 'OUTPUT_MANIFEST').artifact.sha256 = manifest.sha256;
    view.summary.association_count = 17;
  }
  return { view, evidenceItems };
}

it.each([false, true])('quarantines concurrent complete proofs in either response order (%s)', async (alternateFirst) => {
  const group = copy(fixed.complete);
  const member = createPublicationIntegrity().forMember(group, member11);
  const first = deferred();
  const second = deferred();
  const { signal } = new AbortController();
  const firstRead = member.verify(signal, () => first.promise);
  const secondRead = member.verify(signal, () => second.promise);
  const accepted = memberPublication(alternateFirst);
  const conflicting = memberPublication(!alternateFirst);
  first.resolve(accepted);
  const prior = await firstRead;
  second.resolve(conflicting);
  await expect(secondRead).rejects.toMatchObject({ code: 'PUBLICATION_IDENTITY_CONFLICT' });
  expect(member.getState().revision).not.toBe(prior.revision);
  await expect(member.verify(signal, async () => accepted)).rejects.toMatchObject({ code: 'PUBLICATION_IDENTITY_CONFLICT' });
  await expect(member.verify(signal, async () => conflicting, { recover: true }))
    .rejects.toMatchObject({ code: 'PUBLICATION_IDENTITY_CONFLICT' });
  const normalizedRepeat = memberPublication(alternateFirst);
  normalizedRepeat.view.run.outputs.reverse();
  normalizedRepeat.evidenceItems.reverse();
  const recovery = await member.verify(signal, async () => normalizedRepeat, { recover: true });
  expect(recovery.revision).toBe(member.getState().revision);
  expect(member.getState().error).toBeNull();
  await expect(member.verify(signal, async () => accepted)).resolves.toMatchObject({ revision: recovery.revision });
});

it('retires late proofs and preserves an endpoint identity after A→B→A', async () => {
  const publications = new Map();
  const group = copy(fixed.complete);
  const initialA = createPublicationIntegrity(publications, 'A');
  const retire = initialA.activate();
  const memberA = initialA.forMember(group, member11);
  const pending = deferred();
  const { signal } = new AbortController();
  await memberA.verify(signal, async () => memberPublication());
  const late = memberA.verify(signal, () => pending.promise);
  retire();
  const otherEndpoint = createPublicationIntegrity(publications, 'B').forMember(group, member11);
  const nextA = createPublicationIntegrity(publications, 'A');
  const current = nextA.forMember(group, member11);
  pending.resolve(memberPublication(true));
  await expect(late).rejects.toMatchObject({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE' });
  expect(current.getState().error).toBeNull();
  await expect(otherEndpoint.verify(signal, async () => memberPublication(true))).resolves.toBeDefined();
  await expect(current.verify(signal, async () => memberPublication(true))).rejects.toMatchObject({ code: 'PUBLICATION_IDENTITY_CONFLICT' });
  const sibling = nextA.forMember(group, group.members[9]);
  const siblingProof = { view: copy(members['10'].run), evidenceItems: copy(members['10'].evidence).items };
  await expect(sibling.verify(signal, async () => siblingProof)).resolves.toBeDefined();
});

it('rejects a changed scientific summary even when the declared manifest digest matches', async () => {
  const member = createPublicationIntegrity().forMember(copy(fixed.complete), member11);
  const { signal } = new AbortController();
  await member.verify(signal, async () => memberPublication());
  const next = memberPublication();
  next.view.summary.association_count = 17;
  await expect(member.verify(signal, async () => next)).rejects.toMatchObject({ code: 'PUBLICATION_IDENTITY_CONFLICT' });
});

it.each(['Studio', 'Runs', 'Evidence', 'Explorer', 'Comparison'])('quarantines a complete contradiction first discovered by %s', async (route) => {
  const user = userEvent.setup();
  let alternate = false;
  harness(studio, { respond: ({ pathname }) => {
    if (!alternate) return;
    if (pathname === memberRunPath) return json(memberPublication(true).view);
    if (pathname === memberEvidencePath) return json({ items: memberPublication(true).evidenceItems, next_cursor: null });
  } });
  await openGroup(user);
  await screen.findByText('Verified publication · Candidate associations 9');
  if (route !== 'Studio') {
    await user.click(screen.getByRole('button', { name: 'Inspect in Runs' }));
    await screen.findByTestId('run-summary');
  }
  alternate = true;
  if (route === 'Studio') await user.click(screen.getByRole('button', { name: 'Refresh experiment' }));
  else if (route === 'Runs') await user.click(screen.getByRole('button', { name: 'Refresh Status' }));
  else if (route === 'Comparison') {
    await user.type(screen.getByLabelText('Comparison run ID'), member11.run_id);
    await user.click(screen.getByRole('button', { name: 'Load comparison' }));
  } else await user.click(memberNavLink(route));
  expect(await screen.findByText(/returned conflicting immutable publication data/)).toBeVisible();
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  expect(screen.queryByRole('region', { name: 'Run comparison table' })).not.toBeInTheDocument();
  expect(screen.queryByRole('region', { name: /Evidence References/ })).not.toBeInTheDocument();
  expect(screen.queryByRole('tab', { name: 'Associations (9)' })).not.toBeInTheDocument();
  expect(screen.queryByText(/Verified ALG-01 computation|Verified publication · Candidate associations/)).not.toBeInTheDocument();
});

it('requires an explicit Studio retry and matching evidence after a cross-read conflict', async () => {
  const user = userEvent.setup();
  let alternate = false;
  let denyGroup = false;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (denyGroup && pathname === groupPath) return problem(404, 'NOT_FOUND');
    if (!alternate) return;
    if (pathname === memberRunPath) return json(memberPublication(true).view);
    if (pathname === memberEvidencePath) return json({ items: memberPublication(true).evidenceItems, next_cursor: null });
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  alternate = true;
  await user.click(screen.getByRole('button', { name: 'Refresh Status' }));
  await screen.findByText(/returned conflicting immutable publication data/);
  await user.click(memberNavLink('Evidence'));
  await screen.findByText(/returned conflicting immutable publication data/);
  alternate = false;
  await user.click(screen.getByRole('button', { name: 'History back' }));
  await screen.findByText(/returned conflicting immutable publication data/);
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'History forward' }));
  await screen.findByText(/returned conflicting immutable publication data/);
  expect(screen.queryByRole('region', { name: /Evidence References/ })).not.toBeInTheDocument();
  await user.click(screen.getByRole('button', { name: 'Open Studio test route' }));
  await openGroup(user);
  await screen.findByText(/returned conflicting immutable publication data/);
  alternate = true;
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  await screen.findByText(/returned conflicting immutable publication data/);
  expect(screen.queryByText(/Verified publication · Candidate associations/)).not.toBeInTheDocument();
  alternate = false;
  denyGroup = true;
  const before = api.childReads().length;
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  await screen.findByText(/Experiment details unavailable/);
  expect(api.childReads()).toHaveLength(before);
  denyGroup = false;
  await user.click(screen.getByRole('button', { name: 'Refresh experiment' }));
  await screen.findByText(/returned conflicting immutable publication data/);
  await user.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByText('Verified publication · Candidate associations 9')).toBeVisible();
});

it.each(['complete page one', 'manifest before continuation', 'manifest on page two', 'identical repeated evidence'])(
  'uses the same complete %s proof in Studio, Runs, Evidence, Explorer and comparison', async (variant) => {
    const user = userEvent.setup();
    const [input, output] = evidenceResponse.items;
    const requests = [];
    harness(studio, { respond: (target) => {
      if (target.pathname !== memberEvidencePath) return;
      const cursor = target.searchParams.get('cursor');
      requests.push(cursor);
      if (variant === 'complete page one') return json(evidenceResponse);
      if (variant === 'manifest before continuation') {
        return json(cursor ? { items: [input], next_cursor: null } : { items: [output], next_cursor: 'group-page-two' });
      }
      return json(cursor ? { items: variant === 'identical repeated evidence' ? [input, output] : [output], next_cursor: null }
        : { items: [input], next_cursor: 'group-page-two' });
    } });
    const expected = variant === 'complete page one' ? [null] : [null, 'group-page-two'];
    await openGroup(user);
    await screen.findByText('Verified publication · Candidate associations 9');
    expect(requests.splice(0)).toEqual(expected);
    await user.click(screen.getByRole('button', { name: 'Inspect in Runs' }));
    expect(await screen.findByTestId('run-summary')).toBeVisible();
    expect(requests.splice(0)).toEqual(expected);
    await user.type(screen.getByLabelText('Comparison run ID'), member11.run_id);
    await user.click(screen.getByRole('button', { name: 'Load comparison' }));
    expect(await screen.findByRole('region', { name: 'Run comparison table' })).toBeVisible();
    expect(requests.splice(0)).toEqual(expected);
    await user.click(memberNavLink('Evidence'));
    expect(await screen.findByRole('region', { name: 'Evidence References (2 loaded)' })).toBeVisible();
    expect(requests.splice(0)).toEqual(expected);
    await user.click(memberNavLink('Explorer'));
    expect(await screen.findByRole('tab', { name: 'Associations (9)' })).toBeVisible();
    expect(requests).toEqual(expected);
  },
);

it.each([
  ['later conflict', 'conflicts with the run output manifest', 2],
  ['missing', 'A matching output manifest was unavailable', 2],
  ['cursor cycle', 'repeated continuation cursor', 2],
  ['page limit', 'incomplete at the 16-page verification limit', 16],
])('withholds the same %s proof throughout the grouped routes and history', async (variant, message, readCount) => {
  const user = userEvent.setup();
  const [input, output] = evidenceResponse.items;
  let fail = false;
  let reads = 0;
  harness(studio, { respond: (target) => {
    if (!fail || target.pathname !== memberEvidencePath) return;
    const cursor = target.searchParams.get('cursor');
    reads++;
    if (variant === 'page limit') return json({ items: cursor ? [] : [input, output], next_cursor: 'bounded-' + reads });
    if (!cursor) return json({ items: variant === 'missing' ? [input] : [input, output], next_cursor: 'invalid-page-two' });
    if (variant === 'cursor cycle') return json({ items: [], next_cursor: cursor });
    if (variant === 'missing') return json({ items: [], next_cursor: null });
    return json({ items: [{ ...output, id: 'distinct-output-conflict',
      artifact: { ...output.artifact, sha256: 'f'.repeat(64) } }], next_cursor: null });
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  fail = true;
  await user.type(screen.getByLabelText('Comparison run ID'), member11.run_id);
  await user.click(screen.getByRole('button', { name: 'Load comparison' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  expect(screen.queryByRole('region', { name: 'Run comparison table' })).not.toBeInTheDocument();
  expect(reads).toBe(readCount);
  for (const route of ['Evidence', 'Explorer']) {
    const start = reads;
    await user.click(memberNavLink(route));
    if (route === 'Evidence' && ['later conflict', 'missing'].includes(variant)) {
      expect(await screen.findByRole('button', { name: 'Copy input-manifest reference' })).toBeVisible();
      expect(screen.queryByRole('button', { name: 'Copy output-manifest reference' })).not.toBeInTheDocument();
    } else {
      await screen.findByText('Experiment member access is unavailable.');
    }
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
    expect(reads - start).toBe(readCount);
    await user.click(screen.getByRole('button', { name: 'History back' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
    expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  }
  await user.click(screen.getByRole('button', { name: 'Open Studio test route' }));
  await openGroup(user);
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  expect(screen.queryByText(/Verified publication · Candidate associations/)).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Inspect in Runs' })).not.toBeInTheDocument();
});

it.each([
  ['page one', 1],
  ['page two', 2],
  ['identical repeated evidence', 2],
])('renders one verified grouped Evidence snapshot with %s', async (variant, expectedReads) => {
  const user = userEvent.setup();
  const [input, output] = evidenceResponse.items;
  const cursors = [];
  let inEvidence = false;
  harness(studio, { respond: (target) => {
    if (!inEvidence || target.pathname !== memberEvidencePath) return;
    const cursor = target.searchParams.get('cursor');
    cursors.push(cursor);
    if (cursors.length > expectedReads) return json({ items: [{
      ...output, artifact: { ...output.artifact, sha256: 'f'.repeat(64) },
    }], next_cursor: null });
    if (variant === 'page one') return json(evidenceResponse);
    if (!cursor) return json({ items: [input], next_cursor: 'evidence-page-two' });
    return json({ items: variant === 'page two' ? [output] : [input, output], next_cursor: null });
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  inEvidence = true;
  await user.click(memberNavLink('Evidence'));
  expect(await screen.findByText(/Verified ALG-01 computation/)).toBeVisible();
  const panel = screen.getByRole('region', { name: 'Evidence References (2 loaded)' });
  expect(within(panel).getAllByText(input.id)).toHaveLength(1);
  expect(within(panel).getByText(output.id)).toBeVisible();
  expect(within(panel).getByText(output.artifact.sha256)).toBeVisible();
  expect(cursors).toEqual(expectedReads === 1 ? [null] : [null, 'evidence-page-two']);
});

it.each([
  ['conflicting output manifest on page one', 1, 'conflicts with the run output manifest'],
  ['conflicting later output manifest', 2, 'conflicts with the run output manifest'],
  ['multiple output conflicts', 2, 'conflicts with the run output manifest'],
  ['conflicting later input digest', 2, 'conflicting artifact digests'],
  ['changed record with the same ID', 2, 'conflicting records for the same ID'],
  ['missing output manifest', 2, 'A matching output manifest was unavailable'],
  ['output-only duplicate', 2, 'digest conflicts with the previous record for the same ID'],
  ['output-only duplicate reversed', 2, 'digest conflicts with the previous record for the same ID'],
  ['repeated cursor', 2, 'repeated continuation cursor'],
  ['incomplete at the page bound', 16, 'incomplete at the 16-page verification limit'],
])('withholds grouped Evidence for %s', async (variant, expectedReads, message) => {
  const user = userEvent.setup();
  let inEvidence = false;
  let reads = 0;
  const [input, output] = evidenceResponse.items;
  const conflictingOutput = { ...output, id: 'conflicting-output', artifact: { ...output.artifact, sha256: 'f'.repeat(64) } };
  harness(studio, { respond: (target) => {
    if (!inEvidence || target.pathname !== memberEvidencePath) return;
    reads += 1;
    if (variant === 'conflicting output manifest on page one') {
      return json({ items: [input, output, conflictingOutput], next_cursor: null });
    }
    if (variant === 'multiple output conflicts') {
      return reads === 1
        ? json({ items: [{ ...output, id: 'input-alias', artifact: input.artifact }], next_cursor: 'multiply-conflicting' })
        : json({ items: [conflictingOutput, input], next_cursor: null });
    }
    if (variant.startsWith('output-only duplicate')) {
      const disputed = { ...conflictingOutput, id: output.id };
      const [first, second] = variant.endsWith('reversed') ? [disputed, output] : [output, disputed];
      return reads === 1 ? json({ items: [input, first], next_cursor: 'output-duplicate' })
        : json({ items: [second], next_cursor: null });
    }
    if (variant === 'incomplete at the page bound') {
      return json({ items: reads === 1 ? [input, output] : [], next_cursor: 'evidence-next-' + reads });
    }
    if (reads === 1) return json({ items: variant === 'missing output manifest' ? [input] : [input, output], next_cursor: 'evidence-page-two' });
    if (variant === 'repeated cursor') return json({ items: [input], next_cursor: 'evidence-page-two' });
    if (variant === 'missing output manifest') return json({ items: [], next_cursor: null });
    if (variant === 'conflicting later input digest') {
      return json({ items: [{ ...input, id: 'conflicting-input', artifact: { ...input.artifact, sha256: 'f'.repeat(64) } }], next_cursor: null });
    }
    if (variant === 'changed record with the same ID') {
      return json({ items: [{ ...input, description: 'Changed provenance metadata.' }], next_cursor: null });
    }
    return json({ items: [conflictingOutput], next_cursor: null });
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  inEvidence = true;
  await user.click(memberNavLink('Evidence'));
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  expect(screen.queryByText(/Verified ALG-01 computation/)).not.toBeInTheDocument();
  if (['conflicting output manifest on page one', 'conflicting later output manifest',
    'multiple output conflicts', 'missing output manifest', 'output-only duplicate',
    'output-only duplicate reversed'].includes(variant)) {
    expect(screen.getByRole('button', { name: 'Copy input-manifest reference' })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Copy output-manifest reference' })).not.toBeInTheDocument();
  } else {
    expect(screen.queryByRole('heading', { name: /Evidence References/ })).not.toBeInTheDocument();
  }
  expect(reads).toBe(expectedReads);
});

it.each([false, true])('withholds grouped copy for a cross-role evidence ID collision (reversed: %s)', async (reverse) => {
  const user = userEvent.setup();
  const [input, output] = evidenceResponse.items;
  const duplicate = { ...output, id: input.id, artifact: { ...output.artifact, sha256: 'c'.repeat(64) } };
  const [first, second] = reverse ? [duplicate, input] : [input, duplicate];
  let inEvidence = false;
  harness(studio, { respond: (target) => {
    if (!inEvidence || target.pathname !== memberEvidencePath) return;
    return target.searchParams.has('cursor') ? json({ items: [second], next_cursor: null })
      : json({ items: [first], next_cursor: 'conflicting-id' });
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  inEvidence = true;
  await user.click(memberNavLink('Evidence'));
  expect(await screen.findByRole('alert')).toHaveTextContent('conflicting records for the same ID');
  expect(screen.queryByText(input.artifact.ref)).not.toBeInTheDocument();
  expect(screen.queryByText(input.artifact.sha256)).not.toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /Copy .*manifest/ })).not.toBeInTheDocument();
});

it.each(['capability loss', 'endpoint change', 'history back'])('discards a held grouped Evidence page after %s', async (change) => {
  const user = userEvent.setup();
  const later = deferred();
  let inEvidence = false;
  let heldSignal;
  const api = harness(studio, { respond: (target, { signal }) => {
    if (!inEvidence || target.pathname !== memberEvidencePath) return;
    if (!target.searchParams.get('cursor')) return json({ items: evidenceResponse.items, next_cursor: 'held-evidence' });
    heldSignal = signal;
    return later.promise;
  } });
  await enterGroupedRuns(user);
  await screen.findByTestId('run-summary');
  inEvidence = true;
  await user.click(memberNavLink('Evidence'));
  await waitFor(() => expect(heldSignal).toBeDefined());
  expect(screen.queryByText(/Verified ALG-01 computation/)).not.toBeInTheDocument();
  inEvidence = false;
  if (change === 'capability loss') {
    api.capabilities.features.find(({ key }) => key === 'grouped-sensitivity').status = 'DISABLED';
    await user.click(screen.getByRole('button', { name: 'Refresh test capabilities' }));
  } else {
    await user.click(screen.getByRole('button', { name: change === 'endpoint change' ? 'Switch to B' : 'History back' }));
  }
  await waitFor(() => expect(heldSignal.aborted).toBe(true));
  await act(async () => later.resolve(json({ items: [], next_cursor: 'stale-evidence' })));
  expect(screen.queryByRole('heading', { name: /Evidence References/ })).not.toBeInTheDocument();
  expect(api.requests.some(({ target }) => target.searchParams.get('cursor') === 'stale-evidence')).toBe(false);
});

it.each(['capability loss', 'A→B→A'])('aborts a pending evidence continuation on %s before it can display results', async (variant) => {
  const user = userEvent.setup();
  const secondPage = deferred();
  let inRuns = false;
  let signal;
  const api = harness(studio, { respond: (target, init) => {
    if (!inRuns || target.pathname !== memberEvidencePath) return;
    if (!target.searchParams.has('cursor')) return json({
      items: evidenceResponse.items.slice(0, 1), next_cursor: 'ux06-held',
    });
    signal = init.signal;
    return secondPage.promise;
  } });
  await openGroup(user);
  const inspect = await screen.findByRole('button', { name: 'Inspect in Runs' });
  inRuns = true;
  await user.click(inspect);
  await waitFor(() => expect(signal).toBeDefined());
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
  if (variant === 'capability loss') {
    api.capabilities.features.find((item) => item.key === 'grouped-sensitivity').status = 'DISABLED';
    await user.click(screen.getByRole('button', { name: 'Refresh test capabilities' }));
  } else {
    await user.click(screen.getByRole('button', { name: 'Switch to B' }));
    await user.click(screen.getByRole('button', { name: 'Reapply A' }));
  }
  await screen.findByText('Experiment member access is unavailable.');
  expect(signal.aborted).toBe(true);
  await act(async () => secondPage.resolve(json({
    items: evidenceResponse.items.slice(1), next_cursor: 'ux06-never-follow',
  })));
  expect(api.requests.some(({ target }) => target.searchParams.get('cursor') === 'ux06-never-follow')).toBe(false);
  expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
});

it('bounds a publication search to sixteen evidence pages with no witness', async () => {
  const [input] = evidenceResponse.items;
  const listEvidence = vi.fn(async () => {
    const page = listEvidence.mock.calls.length;
    return { items: [{ ...input, id: `input-manifest-${page}` }], next_cursor: `more-${page}` };
  });
  const group = copy(fixed.complete);
  await expect(verifiedMember({
    getRun: async () => copy(members['11'].run), listEvidence,
  }, group, group.members[10], new AbortController().signal))
    .rejects.toMatchObject({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE' });
  expect(listEvidence).toHaveBeenCalledTimes(16);
});

it('coalesces rapid refreshes into a held automatic poll and retires it on scope change', async () => {
  const user = userEvent.setup();
  const held = deferred();
  let reads = 0;
  const api = harness(studio, { respond: ({ pathname }) => {
    if (pathname !== groupPath) return;
    reads += 1;
    if (reads === 1) return exchange(fixed.running);
    if (reads === 2) return held.promise;
  } });
  await openGroup(user);
  await user.click(screen.getByRole('button', { name: 'Pause updates' }));
  vi.useFakeTimers();
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Resume updates' }));
    await vi.advanceTimersByTimeAsync(0);
  });
  expect(api.details()).toHaveLength(2);
  await act(async () => {
    const refresh = screen.getByRole('button', { name: 'Refresh experiment' });
    fireEvent.click(refresh);
    fireEvent.click(refresh);
    await vi.advanceTimersByTimeAsync(10000);
  });
  expect(api.details()).toHaveLength(2);
  expect(api.details()[1].init.signal.aborted).toBe(false);
  await act(async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Switch to B' }));
    await vi.advanceTimersByTimeAsync(0);
  });
  expect(api.details()[1].init.signal.aborted).toBe(true);
  await act(async () => { held.resolve(exchange(fixed.complete)); await vi.advanceTimersByTimeAsync(10000); });
  expect(api.details()).toHaveLength(2);
  expect(screen.queryByText(/All 16 runs completed/)).not.toBeInTheDocument();
});
