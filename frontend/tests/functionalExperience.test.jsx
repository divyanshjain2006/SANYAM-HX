import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, useLocation, useNavigate } from 'react-router-dom';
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
  const identifier = screen.getByLabelText(/Run ID .*Show full identifier/i);
  fireEvent.click(identifier);
  expect(screen.getByText(exampleId, { exact: true })).toBeVisible();
  fireEvent.click(link('Open in Evidence Inspector'));
  expect(await screen.findByText(/Read-only evidence and export metadata/)).toBeVisible();
  expect(link('Back to run results')).toHaveAttribute('href', '/runs?example=1');
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: 'http://127.0.0.1:9999' } });
  fireEvent.click(button('Apply Endpoint'));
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
  expect(screen.getByLabelText('API transport mode')).toHaveValue('LIVE_HTTP');
  fetch.mockImplementation(serve);
  fireEvent.click(button('Apply Endpoint'));
  expect(await screen.findByText('Backend connected')).toBeVisible();
  expect(await screen.findByRole('link', { name: 'Explore example results' })).toBeVisible();
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'SYNTHETIC_MOCK' } });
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
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'LIVE_HTTP' } });
  await screen.findByText('Backend connected');
  fireEvent.click(button('History Back'));
  await screen.findByText(/Confirm the run ID for this connection/);
  expect(button('Enable Polling')).toBeDisabled();
  const entry = JSON.parse(screen.getByLabelText('History entry').textContent);
  expect(entry.state.runSelection).toEqual({ scope: 'SYNTHETIC_MOCK::', runId: exampleId });
  fireEvent.click(button('History Forward'));
  await screen.findByRole('heading', { name: /Overview & System Readiness/ });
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
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: unrelated } });
  fireEvent.click(button('Apply Endpoint'));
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
  fireEvent.change(screen.getByLabelText('API Base URL:'), { target: { value: unrelated } });
  fireEvent.click(button('Apply Endpoint'));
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
  await screen.findByRole('heading', { name: 'Processing-Run Explorer' });
  expect(JSON.parse(screen.getByLabelText('History entry').textContent).state.runSelection)
    .toEqual({ scope: 'SYNTHETIC_MOCK::', runId: exampleId });
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'LIVE_HTTP' } });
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
