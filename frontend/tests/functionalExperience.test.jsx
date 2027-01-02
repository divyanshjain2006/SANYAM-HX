import { openWorkspaceSettings, closeWorkspaceSettings } from './helpers/workspaceSettings.js';
import { readFileSync } from 'node:fs';
import { URL as FileURL } from 'node:url';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BrowserRouter, MemoryRouter, useLocation, useNavigate } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import exchanges from '@contracts/examples/synthetic_api_v1.json';
import { AppRoutes } from '@/App.jsx';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';

const fixtures = Object.fromEntries(exchanges.cases.map(({ name, response }) => [name, response.body]));
const exampleId = fixtures.synthetic_run_completed.run.run_id;
const localEndpoint = 'http://127.0.0.1:8000';
const button = (name) => screen.getByRole('button', { name });
const link = (name) => screen.getByRole('link', { name });

function renderRoutes(path, props) {
  return render(
    <ApiClientProvider {...props}>
      <MemoryRouter initialEntries={[path]}><HistoryControls /><AppRoutes /></MemoryRouter>
    </ApiClientProvider>
  );
}

function HistoryControls() {
  const navigate = useNavigate();
  const location = useLocation();
  return <>
    <button onClick={() => navigate(-1)}>History Back</button>
    <button onClick={() => navigate(1)}>History Forward</button>
    <div aria-label="History entry">{JSON.stringify(location)}</div>
  </>;
}

function installFixtureBackend({ verdict = 'BLOCKED' } = {}) {
  const capabilities = fixtures.synthetic_deployment_capabilities;
  const features = [
    ...capabilities.features,
    { key: 'synthetic-fixtures', status: 'AVAILABLE', reason: 'Read-only fixtures.' },
    { key: 'run-submission', status: 'DISABLED', reason: 'Numerical processing unavailable.' },
  ];
  const review = fixtures.synthetic_admissible_configuration;
  const runPath = `/api/v1/runs/${exampleId}`;
  const bodies = {
    '/health': { status: 'ok' },
    '/api/v1/capabilities': { ...capabilities, features },
    '/api/v1/datasets': fixtures.synthetic_dataset_discovery,
    '/api/v1/products': fixtures.synthetic_product_discovery,
    '/api/v1/observations': fixtures.synthetic_observations_first_page,
    '/api/v1/algorithms': fixtures.synthetic_algorithms,
    '/api/v1/presets': fixtures.synthetic_presets,
    '/api/v1/configurations/validate': {
      ...review,
      verdict,
      issues: verdict === 'BLOCKED' ? [{
        code: 'CAPABILITY_UNAVAILABLE', message: 'Numerical execution is unavailable.',
      }] : [],
    },
    [runPath]: fixtures.synthetic_run_completed,
    [`${runPath}/associations`]: fixtures.synthetic_many_to_many,
    [`${runPath}/dispositions`]: fixtures.synthetic_dispositions,
    [`${runPath}/evidence`]: fixtures.synthetic_manifest_metadata,
    [`${runPath}/exports`]: fixtures.synthetic_export_metadata,
  };
  const fetch = vi.fn(async (url) => {
    const path = decodeURIComponent(new URL(url).pathname);
    if (!(path in bodies)) throw new Error('Unexpected HTTP request');
    return new Response(JSON.stringify(bodies[path]), {
      headers: { 'content-type': 'application/json' },
    });
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

afterEach(() => vi.unstubAllGlobals());

function runRequests(fetch, endpoint) {
  return fetch.mock.calls.map(([url]) => new URL(url)).filter((url) =>
    url.origin === endpoint && decodeURIComponent(url.pathname).includes(exampleId));
}

it.each(['BLOCKED', 'ADMISSIBLE'])('shows the authoritative %s review without offering unavailable processing', async (verdict) => {
  const fetch = installFixtureBackend({ verdict });
  renderRoutes('/studio', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  expect(await screen.findByText('Backend connected')).toBeVisible();
  expect(screen.getByText(/Synthetic demonstration data/)).toBeVisible();
  expect(screen.getByText(/Numerical processing is not available/)).toBeVisible();
  await screen.findByLabelText(/max_centroid_distance_m/);
  fireEvent.click(button('Validate Configuration'));
  const review = await screen.findByTestId('validation-review-result');
  expect(within(review).getByText(verdict, { exact: true })).toBeVisible();
  expect(screen.queryByRole('button', { name: /Submit (Simulated )?Run/ })).toBeNull();
  expect(screen.queryByTestId('run-submit-receipt')).toBeNull();
  expect(fetch.mock.calls.some(([url]) => url.endsWith('/api/v1/runs'))).toBe(false);
});

it('opens read-only run results and evidence without typing an ID, then isolates a changed endpoint', async () => {
  const fetch = installFixtureBackend();
  renderRoutes('/', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  fireEvent.click(await screen.findByRole('link', { name: 'Explore example results' }));
  expect(await screen.findByText(/Opening this run starts no calculations/)).toBeVisible();
  await screen.findByRole('heading', { name: 'Candidate Associations (6 of 6 loaded)' });
  expect(screen.getByRole('heading', { name: 'Observation Dispositions (6 of 6 loaded)' })).toBeVisible();
  fireEvent.click(screen.getByText('Run and configuration provenance'));
  const identifier = screen.getByLabelText(/Run ID .*Show full identifier/i);
  fireEvent.click(identifier);
  expect(screen.getByText(exampleId, { exact: true })).toBeVisible();
  fireEvent.click(link('Open in Evidence Inspector'));
  expect(await screen.findByText(/Read-only evidence and export metadata/)).toBeVisible();
  expect(link('Back to run results')).toHaveAttribute('href', '/runs?example=1');
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: 'http://127.0.0.1:9999' } });
  fireEvent.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  await screen.findByText('Backend connected');
  expect(screen.getByText(/synthetic example is unavailable/)).toBeVisible();
  expect(fetch.mock.calls.some(([url]) => url.includes('9999') && url.includes('/runs'))).toBe(false);
});

it('retains LIVE_HTTP after failure and retries the same endpoint when reapplied', async () => {
  const fetch = installFixtureBackend();
  const serve = fetch.getMockImplementation();
  fetch.mockImplementation(async () => { throw new TypeError('Connection refused'); });
  renderRoutes('/', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  expect(await screen.findByText('Backend unreachable')).toBeVisible();
  expect(screen.queryByRole('link', { name: 'Explore example results' })).toBeNull();
  openWorkspaceSettings();
  expect(screen.getByLabelText('API transport mode')).toHaveValue('LIVE_HTTP');
  fetch.mockImplementation(serve);
  fireEvent.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  expect(await screen.findByText('Backend connected')).toBeVisible();
  expect(await screen.findByRole('link', { name: 'Explore example results' })).toBeVisible();
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'SYNTHETIC_MOCK' } });
  closeWorkspaceSettings();
  expect(screen.getByText('Offline demo')).toBeVisible();
  expect(screen.queryByText('Backend connected')).toBeNull();
});

it('blocks mock-generated run lookups and polling across Back, Forward and reload', async () => {
  const fetch = installFixtureBackend();
  const unrelated = 'http://127.0.0.1:9999';
  const app = renderRoutes('/runs', { initialLiveBaseUrl: unrelated });
  fireEvent.click(button(/^Authoritative completed run fixture/));
  await screen.findByTestId('run-summary');
  fireEvent.click(link('Overview'));
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'LIVE_HTTP' } });
  closeWorkspaceSettings();
  await screen.findByText('Backend connected');
  fireEvent.click(button('History Back'));
  await screen.findByText(/Confirm the run ID for this connection/);
  expect(button('Enable Polling')).toBeDisabled();
  const entry = JSON.parse(screen.getByLabelText('History entry').textContent);
  expect(entry.state.runSelection).toEqual({ scope: 'SYNTHETIC_MOCK::', runId: exampleId });
  fireEvent.click(button('History Forward'));
  await screen.findByRole('heading', { name: /Explore active-fire observations/ });
  app.unmount();
  renderRoutes(entry, { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: unrelated });
  await screen.findByText('Backend connected');
  expect(screen.getByText(/Confirm the run ID for this connection/)).toBeVisible();
  expect(runRequests(fetch, unrelated)).toEqual([]);
  fireEvent.click(button('Load Run'));
  await screen.findByTestId('run-summary');
  expect(runRequests(fetch, unrelated).length).toBeGreaterThan(0);
});

it('keeps same-scope run and evidence navigation but blocks a delayed run on another endpoint', async () => {
  const fetch = installFixtureBackend();
  const unrelated = 'http://127.0.0.1:9999';
  const serve = fetch.getMockImplementation();
  let interruptedSignal;
  let release;
  const delayed = new Promise((resolve) => { release = resolve; });
  renderRoutes('/runs', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: `${localEndpoint}/` });
  await screen.findByText('Backend connected');
  const field = screen.getByLabelText('Processing Run ID');
  fireEvent.change(field, { target: { value: exampleId } });
  fireEvent.click(button('Load Run'));
  await screen.findByTestId('run-summary');
  const completedEntry = JSON.parse(screen.getByLabelText('History entry').textContent);
  expect(completedEntry.state.runSelection.scope).toBe(`LIVE_HTTP::${localEndpoint}`);
  // The example navigation remains capability-gated even when this fixture was entered explicitly.
  fireEvent.click(link('Open in Evidence Inspector'));
  await screen.findByText(/Read-only evidence and export metadata/);
  fireEvent.click(button('History Back'));
  await screen.findByTestId('run-summary');

  fetch.mockImplementation((url, init) => {
    if (url.startsWith(localEndpoint) && decodeURIComponent(url).endsWith(exampleId)) {
      interruptedSignal = init.signal;
      return delayed.then(() => serve(url, init));
    }
    return serve(url, init);
  });
  fireEvent.click(button('Refresh Status'));
  await waitFor(() => expect(interruptedSignal).toBeDefined());
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: unrelated } });
  fireEvent.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  await screen.findByText('Backend connected');
  expect(interruptedSignal.aborted).toBe(true);
  await act(async () => { release(); await delayed; });
  expect(screen.queryByTestId('run-summary')).toBeNull();
  expect(runRequests(fetch, unrelated)).toEqual([]);
});

it('retains the scope of generated Runs and Evidence links across remount and Back', async () => {
  const fetch = installFixtureBackend();
  const endpoint = 'http://127.0.0.1:8997';
  const unrelated = 'http://127.0.0.1:9999';
  const app = renderRoutes('/runs', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: endpoint });
  await screen.findByText('Backend connected');
  fireEvent.change(screen.getByLabelText('Processing Run ID'), { target: { value: exampleId } });
  fireEvent.click(button('Load Run'));
  fireEvent.click(await screen.findByRole('link', { name: 'Candidate associations' }));
  expect(screen.getByTestId('run-summary')).toBeVisible();
  fireEvent.click(await screen.findByRole('link', { name: 'Open in Evidence Inspector' }));
  await screen.findByText('input-manifest', { exact: true });
  const entry = JSON.parse(screen.getByLabelText('History entry').textContent);
  expect(entry.state.runSelection).toEqual({ scope: `LIVE_HTTP::${endpoint}`, runId: exampleId });
  app.unmount();

  renderRoutes(entry, { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: endpoint });
  fireEvent.click(await screen.findByRole('link', { name: 'Back to run results' }));
  await screen.findByTestId('run-summary');
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: unrelated } });
  fireEvent.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  await screen.findByText('Backend connected');
  fireEvent.click(button('History Back'));
  await screen.findByText(/selecting Load Evidence & Exports/);
  expect(runRequests(fetch, unrelated)).toEqual([]);
});

it('scopes a Studio receipt when opening the monitoring route', async () => {
  const fetch = installFixtureBackend();
  const unrelated = 'http://127.0.0.1:9999';
  renderRoutes('/studio', { initialLiveBaseUrl: unrelated });
  await screen.findByLabelText(/max_centroid_distance_m/);
  fireEvent.click(button('Validate Configuration'));
  fireEvent.click(await screen.findByRole('button', { name: 'Submit Simulated Run' }));
  fireEvent.click(await screen.findByRole('button', { name: /Monitor Run/ }));
  await screen.findByRole('heading', { name: 'Processing Runs' });
  expect(JSON.parse(screen.getByLabelText('History entry').textContent).state.runSelection)
    .toEqual({ scope: 'SYNTHETIC_MOCK::', runId: exampleId });
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'LIVE_HTTP' } });
  closeWorkspaceSettings();
  await screen.findByText('Backend connected');
  expect(screen.getByText(/Confirm the run ID for this connection/)).toBeVisible();
  expect(button('Enable Polling')).toBeDisabled();
  expect(runRequests(fetch, unrelated)).toEqual([]);
});

it.each([
  ['/runs', /selecting Load Run/],
  ['/evidence', /selecting Load Evidence & Exports/],
  ['/explorer', /selecting Apply Overlay Run/],
])('requires explicit confirmation of an unverified URL on %s before requesting run data', async (route, message) => {
  const fetch = installFixtureBackend();
  renderRoutes({ pathname: route, search: `?runId=${encodeURIComponent(exampleId)}&poll=1` },
    { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  await screen.findByText('Backend connected');
  expect(screen.getByText(message)).toBeVisible();
  expect(runRequests(fetch, localEndpoint)).toEqual([]);
});

it('renders a single accessible loading status during the first run lookup', async () => {
  const fetch = installFixtureBackend();
  const serve = fetch.getMockImplementation();
  let release;
  const delayed = new Promise((resolve) => { release = resolve; });
  fetch.mockImplementation((url, init) => decodeURIComponent(url).endsWith(exampleId)
    ? delayed.then(() => serve(url, init)) : serve(url, init));
  renderRoutes('/runs?example=1', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('Loading processing run…'));
  expect(screen.getAllByText('Loading processing run…')).toHaveLength(1);
  release();
  expect(await screen.findByTestId('run-summary')).toBeVisible();
  expect(screen.queryByText('Loading processing run…')).toBeNull();
});

it('shows scoped catalog and fixture counts and retains the chosen theme across routes', async () => {
  renderRoutes('/');
  expect(await screen.findByText('Published synthetic run summary')).toBeVisible();
  expect(screen.getByText('Published synthetic run summary').closest('dd')).toHaveTextContent('6');
  expect(screen.getByRole('link', { name: 'View example results' })).toHaveAttribute('href', '/runs?example=1');
  openWorkspaceSettings();
  expect(button('Close settings')).toHaveFocus();
  fireEvent.click(button('Dark'));
  expect(button('Dark')).toHaveAttribute('aria-pressed', 'true');
  closeWorkspaceSettings();
  expect(button('Settings')).toHaveFocus();
  fireEvent.click(link('Historical Activity'));
  expect(await screen.findByRole('heading', { name: 'Historical Activity' })).toBeVisible();
  expect(screen.getByRole('main')).toHaveFocus();
  expect(button('Switch to light theme').closest('[data-theme]')).toHaveAttribute('data-theme', 'dark');
});

it('renders a UTC leap-month calendar with missing activity instead of zero and makes no aggregate requests', async () => {
  const fetch = installFixtureBackend();
  renderRoutes('/historical', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  await screen.findByText('Backend connected');
  fireEvent.change(screen.getByLabelText('Month (UTC)'), { target: { value: '2024-02' } });
  fireEvent.change(screen.getByLabelText('Study region (draft)'), { target: { value: 'Central Australia' } });
  fireEvent.change(screen.getByLabelText('Sensor (draft)'), { target: { value: 'VIIRS' } });
  const calendar = screen.getByRole('table', { name: 'February 2024 · UTC' });
  expect(within(calendar).getAllByText('Activity data unavailable')).toHaveLength(29);
  expect(within(calendar).getByText('29')).toBeVisible();
  expect(within(calendar).queryByText('0', { exact: true })).toBeNull();
  expect(fetch.mock.calls.map(([url]) => new URL(url).pathname).sort()).toEqual(['/api/v1/capabilities', '/health']);
});

it('stages a rectangular region bound before executing the existing observation query', async () => {
  const fetch = installFixtureBackend();
  renderRoutes('/explorer', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  await screen.findByRole('heading', { name: /Accessible Observation List \(2 loaded\)/ });
  const observationQueries = () => fetch.mock.calls.map(([url]) => new URL(url))
    .filter((url) => url.pathname === '/api/v1/observations');
  const before = observationQueries().length;
  const region = screen.getByLabelText('Study region bounds');
  const bounds = region.options[1].value;
  fireEvent.change(region, { target: { value: bounds } });
  expect(screen.getByLabelText(/^CRS84 BBox/)).toHaveValue(bounds);
  expect(observationQueries()).toHaveLength(before);
  fireEvent.click(button('Execute Observation Query'));
  await waitFor(() => expect(observationQueries().at(-1).searchParams.get('bbox')).toBe(bounds));
});

it('previews the exact live review body and keeps sensitivity values local', async () => {
  const fetch = installFixtureBackend();
  renderRoutes('/studio', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  const centroid = await screen.findByLabelText(/max_centroid_distance_m/);
  fireEvent.change(centroid, { target: { value: '1250' } });
  expect(screen.queryByLabelText(/Include incompatible/)).toBeNull();
  fireEvent.click(screen.getByText('Review request preview'));
  const preview = JSON.parse(screen.getByText(/"\/parameters"/).textContent);
  expect(preview.selection.overrides['/parameters'].max_centroid_distance_m).toBe(1250);
  fireEvent.click(screen.getByText('Sensitivity grid draft'));
  fireEvent.change(screen.getByLabelText('Centroid thresholds (m)'), { target: { value: '1000, 2000, 2000' } });
  fireEvent.change(screen.getByLabelText('Acquisition thresholds (s)'), { target: { value: '900, 1800' } });
  expect(screen.getByText('4 unique threshold combinations in this draft.')).toBeVisible();
  fireEvent.change(screen.getByLabelText('Acquisition thresholds (s)'), { target: { value: '900,' } });
  expect(screen.getByLabelText('Acquisition thresholds (s)')).toHaveAttribute('aria-invalid', 'true');
  fireEvent.click(button('Validate Configuration'));
  expect(await screen.findByTestId('validation-review-result')).toHaveTextContent('BLOCKED');
  const [, request] = fetch.mock.calls.find(([url]) => url.endsWith('/configurations/validate'));
  expect(JSON.parse(request.body)).toEqual(preview);
});

it('loads a comparison only on explicit request and aborts it when switching endpoints', async () => {
  const fetch = installFixtureBackend();
  renderRoutes('/runs?example=1', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  await screen.findByTestId('run-summary');
  const serve = fetch.getMockImplementation();
  const previous = runRequests(fetch, localEndpoint).filter((url) => decodeURIComponent(url.pathname).endsWith(exampleId)).length;
  const comparison = screen.getByLabelText('Comparison run ID');
  fireEvent.change(comparison, { target: { value: exampleId } });
  expect(runRequests(fetch, localEndpoint).filter((url) => decodeURIComponent(url.pathname).endsWith(exampleId))).toHaveLength(previous);
  fireEvent.click(button('Load comparison'));
  const table = await screen.findByRole('region', { name: 'Run comparison table' });
  expect(within(table).getByRole('row', { name: 'Candidate edges 6 6' })).toBeVisible();

  let pendingSignal;
  let release;
  const delayed = new Promise((resolve) => { release = resolve; });
  fetch.mockImplementation((url, init) => {
    if (url.startsWith(localEndpoint) && decodeURIComponent(url).endsWith(exampleId)) {
      pendingSignal = init.signal;
      return delayed.then(() => serve(url, init));
    }
    return serve(url, init);
  });
  fireEvent.click(button('Load comparison'));
  await screen.findByText('Loading comparison run…');
  const unrelated = 'http://127.0.0.1:9999';
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: unrelated } });
  fireEvent.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  await screen.findByText('Backend connected');
  expect(pendingSignal.aborted).toBe(true);
  await act(async () => { release(); await delayed; });
  expect(screen.queryByRole('region', { name: 'Run comparison table' })).toBeNull();
  expect(runRequests(fetch, unrelated)).toEqual([]);
});

it('separates loaded and visible observations through empty continuation pages', async () => {
  const fetch = installFixtureBackend();
  const serve = fetch.getMockImplementation();
  const firstPage = fixtures.synthetic_observations_first_page;
  const queries = [];
  fetch.mockImplementation((url, init) => {
    const target = new URL(url);
    if (target.pathname !== '/api/v1/observations') return serve(url, init);
    const cursor = target.searchParams.get('cursor');
    queries.push(cursor);
    const page = cursor === null ? firstPage : {
      items: [], next_cursor: cursor === firstPage.next_cursor ? 'still_more' : null,
    };
    return new Response(JSON.stringify(page), { headers: { 'content-type': 'application/json' } });
  });
  renderRoutes('/explorer', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  await screen.findByRole('heading', { name: 'Accessible Observation List (2 loaded)' });
  fireEvent.click(screen.getByRole('checkbox', { name: 'MODIS', exact: true }));
  fireEvent.click(screen.getByRole('checkbox', { name: 'VIIRS', exact: true }));
  expect(screen.getByText('Display filters hide all loaded observations')).toBeVisible();
  expect(screen.getByText(/Showing 0 after display filters. API page 1 returned 2/)).toBeVisible();
  expect(screen.queryByText(/Zero observations matched/)).toBeNull();
  expect(queries).toEqual([null]);

  fireEvent.click(button('Load next page'));
  expect(await screen.findByText(/API page 2 returned 0/)).toBeVisible();
  expect(button('Load next page')).toBeEnabled();
  fireEvent.click(button('Load next page'));
  expect(await screen.findByText(/API page 3 returned 0/)).toBeVisible();
  expect(button('No more pages')).toBeDisabled();
  expect(screen.getByRole('heading', { name: 'Accessible Observation List (2 loaded)' })).toBeVisible();
  expect(screen.queryByText(/Zero observations matched/)).toBeNull();
  expect(queries).toEqual([null, firstPage.next_cursor, 'still_more']);
});

it('distinguishes a pending first page and an empty page with a cursor from an exhausted empty query', async () => {
  const fetch = installFixtureBackend();
  const serve = fetch.getMockImplementation();
  let releaseFirst;
  const pendingFirst = new Promise((resolve) => { releaseFirst = resolve; });
  const emptyPage = (cursor) => new Response(JSON.stringify({ items: [], next_cursor: cursor }), {
    headers: { 'content-type': 'application/json' },
  });
  fetch.mockImplementation((url, init) => {
    const target = new URL(url);
    if (target.pathname !== '/api/v1/observations') return serve(url, init);
    return target.searchParams.has('cursor') ? emptyPage(null) : pendingFirst;
  });
  renderRoutes('/explorer', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl: localEndpoint });
  expect(await screen.findByText(/Waiting for the first API page/)).toBeVisible();
  expect(screen.queryByText(/End of cursor stream|Zero observations matched/)).toBeNull();
  releaseFirst(emptyPage('empty_then_more'));
  expect(await screen.findByText('No observations returned so far')).toBeVisible();
  expect(screen.queryByText(/Zero observations matched/)).toBeNull();
  fireEvent.click(button('Load next page'));
  expect(await screen.findByText('Zero observations matched the current query')).toBeVisible();
  expect(screen.getByText(/End of cursor stream/)).toBeVisible();
});

it('moves keyboard focus to main without losing a scoped comparison or dispatching a request', async () => {
  const fetch = installFixtureBackend();
  const serve = fetch.getMockImplementation();
  const secondary = 'run:00000000-0000-4000-8000-000000000021';
  fetch.mockImplementation((url, init) => {
    if (!decodeURIComponent(url).endsWith(secondary)) return serve(url, init);
    const fixture = fixtures.synthetic_run_completed;
    return new Response(JSON.stringify({ ...fixture, run: { ...fixture.run, run_id: secondary } }), {
      headers: { 'content-type': 'application/json' },
    });
  });
  const initialUrl = window.location.href;
  const initialHistoryState = window.history.state;
  window.history.replaceState(null, '', '/runs');
  const app = render(
    <ApiClientProvider initialMode="LIVE_HTTP" initialLiveBaseUrl={localEndpoint}>
      <BrowserRouter><AppRoutes /></BrowserRouter>
    </ApiClientProvider>
  );
  try {
    fireEvent.change(screen.getByLabelText('Processing Run ID'), { target: { value: exampleId } });
    fireEvent.click(button('Load Run'));
    await screen.findByTestId('run-summary');
    fireEvent.change(screen.getByLabelText('Comparison run ID'), { target: { value: secondary } });
    fireEvent.click(button('Load comparison'));
    await screen.findByRole('region', { name: 'Run comparison table' });
    await screen.findByRole('heading', { name: /Observation Dispositions \(6 of 6 loaded\)/ });
    const state = window.history.state;
    const href = window.location.href;
    const requestCount = fetch.mock.calls.length;
    expect(state.usr.runSelection).toEqual({ scope: `LIVE_HTTP::${localEndpoint}`, runId: exampleId });
    link('Skip to main content').focus();
    await userEvent.keyboard('{Enter}');
    expect(screen.getByRole('main')).toHaveFocus();
    expect(window.location.href).toBe(href);
    expect(window.history.state).toEqual(state);
    expect(screen.getByRole('region', { name: 'Run comparison table' })).toBeVisible();
    expect(screen.getByLabelText('Comparison run ID')).toHaveValue(secondary);
    expect(fetch).toHaveBeenCalledTimes(requestCount);
  } finally {
    app.unmount();
    window.history.replaceState(initialHistoryState, '', initialUrl);
  }
});

it('keeps skip-link text contrast at or above 4.5:1 in both themes', async () => {
  function luminance(rgb) {
    const [red, green, blue] = rgb.match(/\d+/g).map((channel) => {
      const value = Number(channel) / 255;
      return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
  }

  const style = document.createElement('style');
  style.textContent = ['index.css', 'workspace.css'].map((file) =>
    readFileSync(new FileURL(`../src/${file}`, import.meta.url), 'utf8')).join('\n');
  document.head.append(style);
  try {
    renderRoutes('/historical');
    const skip = await screen.findByRole('link', { name: 'Skip to main content' });
    function skipContrast() {
      const { color, backgroundColor } = getComputedStyle(skip);
      const contrast = [luminance(color), luminance(backgroundColor)];
      return (Math.max(...contrast) + 0.05) / (Math.min(...contrast) + 0.05);
    }
    expect(skipContrast()).toBeGreaterThanOrEqual(4.5);
    fireEvent.click(button('Switch to dark theme'));
    expect(skipContrast()).toBeGreaterThanOrEqual(4.5);
  } finally {
    style.remove();
  }
});
