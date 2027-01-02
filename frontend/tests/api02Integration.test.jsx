import { openWorkspaceSettings, closeWorkspaceSettings } from './helpers/workspaceSettings.js';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { AppRoutes } from '@/App.jsx';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import legacy from '@contracts/examples/synthetic_api_v1.json';
import api02 from '@contracts/examples/synthetic_api_v1_api02.json';

const fixture = (name, source = legacy) => structuredClone(source.cases.find(item => item.name.endsWith(name)));
const resolved = () => fixture('applicable_and_runnable', api02).response.body;
const firstPage = () => fixture('populated_snapshot', api02).response.body;
const finalPage = () => fixture('final_page_legacy_origin', api02).response.body;
const initial = 'http://127.0.0.1:8000';
const other = 'http://127.0.0.1:8001';
const dataset = resolved().dataset_id;

function json(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', ...headers } });
}

function problem(status, code) {
  return json({ status, code, message: 'Controlled test response.', request_id: 'ux05-test', issues: [] }, status);
}

function History() {
  const navigate = useNavigate();
  return <><button onClick={() => navigate(-1)}>History back</button><button onClick={() => navigate(1)}>History forward</button></>;
}

function setup(route, override, { resolver = true, discovery = true, runnable = true } = {}) {
  const cap = fixture('deployment_capabilities').response.body;
  cap.features = cap.features.filter(item => !['association:haversine', 'run-submission'].includes(item.key));
  for (const [key, available] of [
    ['configuration-resolution', resolver], ['run-discovery', discovery],
    ['association:haversine', runnable], ['run-submission', runnable],
  ]) {
    cap.features.push({key,status:available ? 'AVAILABLE' : 'DISABLED', reason:null});
  }
  const algorithms = fixture('algorithms').response.body;
  const haversine = algorithms.items.find(item => item.id === 'HAVERSINE_BASELINE');
  algorithms.items.push({...haversine, version:'alg-01-v1', availability:'EXECUTABLE'});
  const datasets = fixture('dataset_discovery').response.body;
  datasets.items = [{...datasets.items[0], id:dataset}];
  const fetch = vi.fn(async (raw, options) => {
    const url = new URL(raw);
    const response = await override(url, options);
    if (response) return response;
    if (url.pathname === '/health') return json(fixture('process_liveness').response.body);
    if (url.pathname.endsWith('/capabilities')) return json(cap);
    if (url.pathname.endsWith('/datasets')) return json(datasets);
    if (url.pathname.endsWith('/algorithms')) return json(algorithms);
    if (url.pathname.endsWith('/presets')) return json(fixture('presets').response.body);
    if (url.pathname.endsWith('/evidence') || url.pathname.endsWith('/exports') ||
        url.pathname.endsWith('/associations') || url.pathname.endsWith('/dispositions')) {
      return json({items:[], next_cursor:null});
    }
    if (url.pathname.startsWith('/api/v1/runs/')) {
      const body = fixture('run_completed').response.body;
      body.run.run_id = decodeURIComponent(url.pathname.split('/').at(-1));
      return json(body);
    }
    return problem(404,'NOT_FOUND');
  });
  vi.stubGlobal('fetch', fetch);
  render(<ApiClientProvider initialMode="LIVE_HTTP" initialLiveBaseUrl={initial}>
    <MemoryRouter initialEntries={[route]}><AppRoutes /><History /></MemoryRouter>
  </ApiClientProvider>);
  return fetch;
}

afterEach(() => vi.unstubAllGlobals());

async function enterResolver(user) {
  await user.click(await screen.findByLabelText('Resolve ALG-01 research preset v1'));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Resolve Configuration' })).toBeEnabled());
}

const submit = () => screen.getByRole('button', {name:'Submit Run',exact:true});
const requestCount = (fetch, endpoint) => fetch.mock.calls.filter(([url]) => new URL(url).pathname === endpoint).length;

it('binds zero and a decimal to server values, supports preview without admission, and displays immutable provenance', async () => {
  const user = userEvent.setup();
  const fetch = setup('/studio', (url, init) => {
    if (url.pathname.endsWith('/resolve')) {
      const request = JSON.parse(init.body);
      expect(request).toEqual({
        dataset_id: dataset, preset:{id:'alg01-research-baseline',version:'1'},
        overrides:{max_centroid_distance_m:0, max_acquisition_delta_s:12.5},
      });
      const reply = resolved();
      reply.review.configuration.parameters.max_centroid_distance_m = 0;
      reply.review.configuration.max_acquisition_delta_s = 12.5;
      return json(reply);
    }
  }, {runnable:false,discovery:false});
  await enterResolver(user);
  await user.type(screen.getByLabelText('Maximum centroid distance (m)'), '0');
  await user.type(screen.getByLabelText('Maximum acquisition time difference (s)'), '12.5');
  await user.click(screen.getByRole('button',{name:'Resolve Configuration'}));
  expect(await screen.findByText(resolved().dataset_revision.sha256)).toBeVisible();
  expect(screen.getByText('12.5 s')).toBeVisible();
  expect(screen.queryByRole('button',{name:'Submit Run',exact:true})).not.toBeInTheDocument();
  expect(requestCount(fetch,'/api/v1/runs')).toBe(0);
});

it.each([
  ['method version', r => {r.review.configuration.algorithm_version = 'draft-1';}],
  ['effective override', r => {r.review.configuration.parameters.max_centroid_distance_m = 1000;}],
  ['echoed dataset', r => {r.dataset_id = 'dataset:other';}],
  ['echoed preset', r => {r.preset.version = 'other';}],
])('rejects a schema-valid %s mismatch', async (_label, mutate) => {
  const user = userEvent.setup();
  setup('/studio', url => {
    if (url.pathname.endsWith('/resolve')) {
      const reply = resolved();
      mutate(reply);
      return json(reply);
    }
  });
  await enterResolver(user);
  await user.type(screen.getByLabelText('Maximum centroid distance (m)'), '2000');
  await user.click(screen.getByRole('button',{name:'Resolve Configuration'}));
  expect(await screen.findByText('RESOLUTION_INTEGRITY_FAILURE')).toBeVisible();
  expect(screen.queryByTestId('validation-review-result')).not.toBeInTheDocument();
});

it.each(['config content','revision digest','revision reference','rejected','edited','endpoint'])(
  'preflight blocks submission on %s and clears obsolete eligibility', async reason => {
    const user = userEvent.setup();
    const held = Promise.withResolvers();
    let calls = 0;
    const fetch = setup('/studio', url => {
      if (url.pathname.endsWith('/resolve')) return ++calls === 1 ? json(resolved()) : held.promise;
    });
    await enterResolver(user);
    await user.click(screen.getByRole('button',{name:'Resolve Configuration'}));
    const button = await screen.findByRole('button', {name:'Submit Run',exact:true});
    fireEvent.click(button);
    fireEvent.click(button);
    await waitFor(() => expect(calls).toBe(2));
    const reply = resolved();
    if (reason === 'config content') reply.review.configuration.parameters.earth_radius_m += 1;
    if (reason === 'revision digest') reply.dataset_revision.sha256 = 'f'.repeat(64);
    if (reason === 'revision reference') reply.dataset_revision.ref += '-other';
    if (reason === 'edited') await user.type(screen.getByLabelText('Maximum centroid distance (m)'), '12');
    if (reason === 'endpoint') await applyEndpoint(user, other);
    await act(async () => held.resolve(reason === 'rejected' ? problem(503,'TEMPORARY_LIMITATION') : json(reply)));
    expect(requestCount(fetch,'/api/v1/runs')).toBe(0);
    expect(screen.queryByRole('button',{name:'Submit Run',exact:true})).not.toBeInTheDocument();
  }
);

it('dispatches once across overlapping clicks and retries an ambiguous POST with identical body and key', async () => {
  const user = userEvent.setup();
  const preflight = Promise.withResolvers();
  const posting = Promise.withResolvers();
  let resolves = 0;
  const attempts = [];
  setup('/studio', (url, options) => {
    if (url.pathname.endsWith('/resolve')) return ++resolves === 1 ? json(resolved()) : preflight.promise;
    if (url.pathname === '/api/v1/runs') {
      attempts.push([options.body, options.headers['Idempotency-Key']]);
      return attempts.length === 1 ? posting.promise : problem(409,'CAPABILITY_UNAVAILABLE');
    }
  });
  await enterResolver(user);
  await user.click(screen.getByRole('button',{name:'Resolve Configuration'}));
  await screen.findByRole('button',{name:'Submit Run',exact:true});
  const preview = await openEffectiveConfiguration(user);
  expect(preview).toEqual(resolved().review.configuration);
  fireEvent.click(submit());
  fireEvent.click(screen.getByRole('button',{name:'Submitting…'}));
  await act(async () => preflight.resolve(json(resolved())));
  expect(attempts).toHaveLength(1);
  expect(JSON.parse(attempts[0][0]).configuration).toEqual(preview);
  fireEvent.click(screen.getByRole('button',{name:'Submitting…'}));
  await act(async () => posting.resolve(problem(503,'TEMPORARY_LIMITATION')));
  await user.click(await screen.findByRole('button',{name:'Retry Submission (Same Key)'}));
  await screen.findByText('CAPABILITY_UNAVAILABLE');
  expect(attempts).toHaveLength(2);
  expect(attempts[1]).toEqual(attempts[0]);
  expect(attempts[0][1]).toBeTruthy();
  expect(resolves).toBe(2);
});

async function startSearch(user) {
  await user.type(await screen.findByLabelText('Exact dataset ID'), firstPage().items[0].dataset_id);
  await user.selectOptions(screen.getByLabelText('Run status'),'COMPLETED');
  await user.click(screen.getByRole('button',{name:'Search Runs'}));
  return screen.findByRole('button',{name:/Load more runs/i});
}
const rowButtons = () => screen.queryAllByRole('button',{name:/Inspect run run:/i});

async function applyEndpoint(user, url) {
  openWorkspaceSettings();
  const field = screen.getByLabelText(/API Base URL/i);
  await user.clear(field);
  await user.type(field,url);
  await user.click(screen.getByRole('button',{name:'Apply Endpoint'}));
  closeWorkspaceSettings();
}

it('keeps filters and cursor exact, distinguishes incomplete retry and verifies science only through detail', async () => {
  const user = userEvent.setup();
  const query = [];
  setup('/runs', url => {
    if (url.pathname !== '/api/v1/runs') return;
    query.push(Object.fromEntries(url.searchParams));
    return query.length === 1 ? json(firstPage()) :
      query.length === 2 ? problem(503,'TEMPORARY_LIMITATION') : json(finalPage());
  }, {resolver:false});
  const load = await startSearch(user);
  load.focus();
  await user.keyboard('[Space]');
  expect(await screen.findByText('Results are incomplete. Retry to continue.')).toHaveFocus();
  expect(rowButtons()).toHaveLength(2);
  expect(screen.queryByText('Verified ALG-01 computation')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button',{name:'Retry run discovery'}));
  await waitFor(() => expect(rowButtons()).toHaveLength(3));
  expect(query[0]).toEqual({dataset_id:firstPage().items[0].dataset_id,status:'COMPLETED',limit:'50'});
  expect(query[1]).toEqual({...query[0],cursor:firstPage().next_cursor});
  expect(query[2]).toEqual(query[1]);
});

it.each([
  ['409', () => problem(409,'CAPABILITY_UNAVAILABLE')],
  ['410', () => problem(410,'CURSOR_EXPIRED')],
  ['400', () => problem(400,'INVALID_CURSOR')],
  ['500', () => problem(500,'INTERNAL_ERROR')],
  ['wrong filters', () => json({items:[{...finalPage().items[0],status:'PLANNED'}],next_cursor:null})],
  ['wrong dataset', () => json({items:[{...finalPage().items[0],dataset_id:'dataset:other'}],next_cursor:null})],
  ['duplicate within page', () => json({items:[finalPage().items[0],finalPage().items[0]],next_cursor:null})],
  ['duplicate across pages', () => json({items:[firstPage().items[0]],next_cursor:null})],
  ['cursor cycle', () => json({...finalPage(),next_cursor:firstPage().next_cursor})],
])('withdraws list and derived detail before restart on %s', async (_reason, failure) => {
  const user = userEvent.setup();
  const held = Promise.withResolvers();
  let signal;
  setup('/runs', (url, options) => {
    if (url.pathname === '/api/v1/runs') return url.searchParams.has('cursor') ? failure() : json(firstPage());
    if (decodeURIComponent(url.pathname).endsWith(firstPage().items[0].run_id)) {
      signal = options.signal;
      return held.promise;
    }
  });
  await startSearch(user);
  await user.click(rowButtons()[0]);
  await waitFor(() => expect(signal).toBeDefined());
  await user.click(screen.getByRole('button',{name:'Load more runs'}));
  expect(await screen.findByText(/Run discovery failed/)).toBeVisible();
  expect(rowButtons()).toHaveLength(0);
  expect(screen.queryByRole('button',{name:'Load more runs'})).not.toBeInTheDocument();
  expect(await screen.findByText(/Confirm the run ID for this connection/)).toBeVisible();
  await waitFor(() => expect(signal.aborted).toBe(true));
  await act(async () => held.resolve(json(fixture('run_completed').response.body)));
  expect(screen.queryByText('Attempt Lifecycle & Provenance')).not.toBeInTheDocument();
});

it('keeps discovery lineage through polling and Evidence/Explorer links but retires A history after A→B→A', async () => {
  const user = userEvent.setup();
  const fetch = setup('/runs', url => {
    if (url.pathname === '/api/v1/runs') return json(firstPage());
    const selected = firstPage().items[0];
    if (decodeURIComponent(url.pathname) === `/api/v1/runs/${selected.run_id}`) {
      const body = fixture('run_completed').response.body;
      body.dataset_id = selected.dataset_id;
      body.run.run_id = selected.run_id;
      return json(body);
    }
  });
  await startSearch(user);
  await user.click(rowButtons()[0]);
  await user.click(await screen.findByRole('button',{name:'Enable Polling'}));
  await user.click(await screen.findByRole('link',{name:'Open in Evidence Inspector'}));
  await user.click(await screen.findByRole('link',{name:'Inspect observations and geometry'}));
  expect(await screen.findByRole('button',{name:/clear overlay/i})).toBeVisible();
  await user.click(screen.getByRole('button',{name:'History back'}));
  await screen.findByRole('link',{name:'Back to run results'});
  await applyEndpoint(user,other);
  await applyEndpoint(user,initial);
  const target = '/api/v1/runs/' + firstPage().items[0].run_id;
  const count = fetch.mock.calls.filter(([url]) => decodeURIComponent(new URL(url).pathname) === target).length;
  await user.click(screen.getByRole('button',{name:'History back'}));
  expect(await screen.findByText(/Confirm the run ID for this connection/)).toBeVisible();
  expect(fetch.mock.calls.filter(([url]) => decodeURIComponent(new URL(url).pathname) === target)).toHaveLength(count);
});

it('ignores a discovery response that arrives after a fresh search', async () => {
  const user = userEvent.setup();
  const pending = Promise.withResolvers();
  let calls = 0;
  setup('/runs', url => {
    if (url.pathname === '/api/v1/runs') return ++calls === 1 ? pending.promise : json({items:[],next_cursor:null});
  });
  const button = await screen.findByRole('button',{name:'Search Runs'});
  await user.click(button);
  await user.click(button);
  expect(await screen.findByText('The API returned no matching runs.')).toBeVisible();
  await act(async () => pending.resolve(json(firstPage())));
  expect(rowButtons()).toHaveLength(0);
  expect(screen.getByText('The API returned no matching runs.')).toBeVisible();
});

async function openEffectiveConfiguration(user) {
  const disclosure = await screen.findByText('Effective configuration JSON', { selector: 'summary' });
  await user.click(disclosure);
  expect(disclosure.parentElement).toHaveAttribute('open');
  return JSON.parse(disclosure.parentElement.querySelector('pre').textContent);
}

it.each([
  ['applicable_binding_disabled', 'BLOCKED'],
  ['missing_required_geometry', 'INCOMPATIBLE'],
])('shows the server verdict %s without granting submission', async (name, verdict) => {
  const user = userEvent.setup();
  const fixtureReply = fixture(name, api02).response.body;
  const fetch = setup('/studio', url => {
    if (url.pathname.endsWith('/resolve')) return json({ ...fixtureReply, dataset_id: dataset });
  });
  await enterResolver(user);
  await user.click(screen.getByRole('button', {name:'Resolve Configuration'}));
  expect(await screen.findByText('Server configuration verdict · ' + verdict)).toBeVisible();
  const effective = fixtureReply.review.configuration;
  expect(Boolean(screen.queryByText('Not materialized'))).toBe(effective === null);
  if (effective) {
    expect(await openEffectiveConfiguration(user)).toEqual(effective);
    expect(screen.getByText(`${effective.parameters.earth_radius_m} m`)).toBeVisible();
    expect(screen.getByText(effective.time_policy, { selector: 'dd' })).toBeVisible();
  }
  expect(screen.queryByRole('button', {name:'Submit Run', exact:true})).not.toBeInTheDocument();
  expect(requestCount(fetch, '/api/v1/runs')).toBe(0);
});

it('keeps a nonterminal empty page distinct and rejects a cycle beyond the latest cursor', async () => {
  const user = userEvent.setup();
  const pages = [
    {items:[], next_cursor:'opaque-A'},
    {items:[firstPage().items[0]], next_cursor:'opaque-B'},
    {items:[finalPage().items[0]], next_cursor:'opaque-A'},
  ];
  const cursors = [];
  setup('/runs', url => {
    if (url.pathname !== '/api/v1/runs') return;
    cursors.push(url.searchParams.get('cursor'));
    return json(pages[cursors.length - 1]);
  });
  await user.click(await screen.findByRole('button',{name:'Search Runs'}));
  expect(await screen.findByText('This page is empty. More results are available.')).toBeVisible();
  expect(screen.queryByText('The API returned no matching runs.')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button',{name:'Load more runs'}));
  await screen.findByRole('button',{name:/Inspect run run:/i});
  await user.click(screen.getByRole('button',{name:'Load more runs'}));
  expect(await screen.findByText('DISCOVERY_INTEGRITY_FAILURE')).toBeVisible();
  expect(rowButtons()).toHaveLength(0);
  expect(cursors).toEqual([null,'opaque-A','opaque-B']);
});

function withDiscoveryStatus(status) {
  const capabilities = fixture('deployment_capabilities').response.body;
  capabilities.features.push({ key:'run-discovery', status, reason:null });
  return json(capabilities);
}

it('keeps discovery blocked through navigation and history until fresh AVAILABLE and an explicit search', async () => {
  const user = userEvent.setup();
  const held = Promise.withResolvers();
  let listCalls = 0;
  let refreshReply;
  const fetch = setup('/runs', url => {
    if (url.pathname.endsWith('/capabilities')) return refreshReply?.();
    if (url.pathname === '/api/v1/runs') {
      listCalls += 1;
      return listCalls === 2 ? problem(409,'CAPABILITY_UNAVAILABLE') : json(firstPage());
    }
  });
  const search = () => screen.getByRole('button',{name:'Search Runs'});
  const refresh = () => screen.getByRole('button',{name:'Refresh capability'});
  await user.click(await startSearch(user));
  await screen.findByText('CAPABILITY_UNAVAILABLE');
  expect(search()).toBeDisabled();
  expect(rowButtons()).toHaveLength(0);

  await user.click(screen.getByRole('link',{name:'Research Studio'}));
  await user.click(screen.getByRole('link',{name:'Processing Runs'}));
  expect(search()).toBeDisabled();
  await user.click(screen.getByRole('button',{name:'History back'}));
  await user.click(screen.getByRole('button',{name:'History forward'}));
  expect(search()).toBeDisabled();
  await user.click(search());
  expect(listCalls).toBe(2);
  expect(requestCount(fetch,'/api/v1/capabilities')).toBe(1);

  refreshReply = () => problem(503,'TEMPORARY_LIMITATION');
  await user.click(refresh());
  await waitFor(() => expect(refresh()).toBeEnabled());
  expect(search()).toBeDisabled();
  refreshReply = () => withDiscoveryStatus('DISABLED');
  await user.click(refresh());
  await waitFor(() => expect(refresh()).toBeEnabled());
  expect(search()).toBeDisabled();

  refreshReply = () => held.promise;
  await user.click(refresh());
  expect(refresh()).toBeDisabled();
  expect(search()).toBeDisabled();
  await act(async () => held.resolve(withDiscoveryStatus('AVAILABLE')));
  expect(search()).toBeEnabled();
  expect(screen.queryByText('CAPABILITY_UNAVAILABLE')).not.toBeInTheDocument();
  expect(listCalls).toBe(2);
  await user.click(search());
  await waitFor(() => expect(rowButtons()).toHaveLength(2));
  expect(listCalls).toBe(3);
});

it('ignores a retired AVAILABLE capability after A→B→A and keeps the other endpoint usable', async () => {
  const user = userEvent.setup();
  const retired = Promise.withResolvers();
  let aChecks = 0;
  const lists = [];
  setup('/runs', url => {
    if (url.pathname.endsWith('/capabilities') && url.origin === initial) {
      aChecks += 1;
      if (aChecks === 2) return retired.promise;
      if (aChecks === 3) return withDiscoveryStatus('DISABLED');
    }
    if (url.pathname === '/api/v1/runs') {
      lists.push(url);
      if (url.origin === initial) return problem(409,'CAPABILITY_UNAVAILABLE');
      return json(url.searchParams.has('cursor') ? finalPage() : firstPage());
    }
  });
  await user.click(await screen.findByRole('button',{name:'Search Runs'}));
  await user.click(await screen.findByRole('button',{name:'Refresh capability'}));
  await waitFor(() => expect(aChecks).toBe(2));
  await applyEndpoint(user,other);
  await user.click(await screen.findByRole('button',{name:'Search Runs'}));
  await user.click(await screen.findByRole('button',{name:'Load more runs'}));
  await waitFor(() => expect(rowButtons()).toHaveLength(3));
  await applyEndpoint(user,initial);
  await waitFor(() => expect(aChecks).toBe(3));
  await act(async () => retired.resolve(withDiscoveryStatus('AVAILABLE')));
  expect(await screen.findByText('Run discovery is unavailable on this endpoint.')).toBeVisible();
  expect(screen.queryByRole('button',{name:'Search Runs'})).not.toBeInTheDocument();
  expect(lists.map(url => url.origin)).toEqual([initial,other,other]);
  expect(lists[2].searchParams.get('cursor')).toBe(firstPage().next_cursor);
});

it('ignores held discovery data after same-endpoint reapply and then across A→B→A', async () => {
  const user = userEvent.setup();
  const held = [Promise.withResolvers(), Promise.withResolvers()];
  let searchCount = 0;
  const signals = [];
  setup('/runs', (url, options) => {
    if (url.pathname !== '/api/v1/runs') return;
    signals.push(options.signal);
    return held[searchCount++].promise;
  });
  await user.click(await screen.findByRole('button',{name:'Search Runs'}));
  await waitFor(() => expect(searchCount).toBe(1));
  await applyEndpoint(user,initial);
  await waitFor(() => expect(signals[0].aborted).toBe(true));
  await user.click(await screen.findByRole('button',{name:'Search Runs'}));
  await waitFor(() => expect(searchCount).toBe(2));
  await applyEndpoint(user,other);
  await applyEndpoint(user,initial);
  await waitFor(() => expect(signals[1].aborted).toBe(true));
  await act(async () => held.forEach(item => item.resolve(json(firstPage()))));
  expect(await screen.findByText('Search for runs on this endpoint.')).toBeVisible();
  expect(rowButtons()).toHaveLength(0);
});
