import { openWorkspaceSettings } from './helpers/workspaceSettings.js';
import { act, fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import exchanges from '@contracts/examples/synthetic_api_v1.json';
import { FRONTEND_SCENARIO_IDS } from '@mocks/frontendSyntheticScenarios.js';
import { AppRoutes } from '@/App.jsx';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { useRunPolling } from '@/hooks/useRunPolling.js';
import { ObservationMap } from '@/maps/ObservationMap.jsx';
import { createApiClient, getRunSubmissionRetrySignature, TRANSPORT_MODES } from '@/services/apiClient.js';
import { createSyntheticTransport } from '@/services/syntheticTransport.js';

const fixture = (name) => exchanges.cases.find((item) => item.name === name);
const fixtureBody = (name) => fixture(name).response.body;
const button = (name) => screen.getByRole('button', { name });
const runId = fixtureBody('synthetic_run_completed').run.run_id;

function deferred() {
  let resolve;
  const promise = new Promise((complete) => { resolve = complete; });
  return { promise, resolve };
}

function json(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), {
    status, headers: { 'content-type': 'application/json', ...headers },
  });
}

function renderApp(path, props = {}) {
  return render(
    <ApiClientProvider {...props}>
      <MemoryRouter initialEntries={[path]}>
        <AppRoutes />
      </MemoryRouter>
    </ApiClientProvider>
  );
}

function liveClient(fetchImpl) {
  return createApiClient({
    mode: TRANSPORT_MODES.LIVE_HTTP, baseUrl: 'http://127.0.0.1:8000', fetchImpl,
  });
}

function problem(overrides = {}) {
  return {
    status: 503, code: 'TEMPORARY_LIMITATION', message: 'Service busy',
    request_id: 'probe-request', issues: [], ...overrides,
  };
}

function studioHttp({ environment, dataOrigin, status = 'AVAILABLE' }) {
  const caps = fixtureBody('synthetic_deployment_capabilities');
  const datasets = fixtureBody('synthetic_dataset_discovery');
  const fetchImpl = vi.fn(async (url) => {
    switch (new URL(url).pathname) {
      case '/health': return json({ status: 'ok' });
      case '/api/v1/capabilities':
        return json({
          ...caps, environment,
          features: caps.features.map((feature) =>
            feature.key === 'association:haversine' ? { ...feature, status } : feature),
        });
      case '/api/v1/datasets':
        return json({ ...datasets, items: datasets.items.map((item) => ({ ...item, data_origin: dataOrigin })) });
      case '/api/v1/presets': return json(fixtureBody('synthetic_presets'));
      case '/api/v1/algorithms': return json(fixtureBody('synthetic_algorithms'));
      case '/api/v1/configurations/validate':
        return json(fixtureBody('synthetic_admissible_configuration'));
      case '/api/v1/runs': {
        const { body, status: acceptedStatus, headers } = fixture('synthetic_run_accepted').response;
        return json({ ...body, data_origin: dataOrigin }, acceptedStatus, headers);
      }
      default: throw new Error('Unexpected mocked request');
    }
  });
  return liveClient(fetchImpl);
}

async function validateStudio() {
  await screen.findByLabelText(/max_centroid_distance_m/);
  fireEvent.click(button('Validate Configuration'));
  return screen.findByTestId('validation-review-result');
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

it('P0-01 labels a synthetic HTTP deployment and requires opting into simulation', async () => {
  const customClient = studioHttp({ environment: 'SYNTHETIC_MOCK', dataOrigin: 'SYNTHETIC' });
  renderApp('/studio', { customClient });
  const review = await validateStudio();
  expect(review).toHaveTextContent('AVAILABLE (Simulated fixture only)');
  expect(review).toHaveTextContent('EXPERIMENTAL');
  expect(screen.getByTestId('transport-mode-banner')).toHaveTextContent('SYNTHETIC DEPLOYMENT OVER HTTP');
  expect(button('Submit Simulated Run')).toBeDisabled();
  expect(screen.queryByRole('button', { name: 'Submit Run', exact: true })).toBeNull();
  fireEvent.click(screen.getByRole('checkbox', { name: /Run a simulation/ }));
  fireEvent.click(button('Submit Simulated Run'));
  expect(await screen.findByTestId('run-submit-receipt')).toHaveTextContent('SYNTHETIC');
});

it.each([
  ['HOSTED', 'REAL', 'AVAILABLE', 'AVAILABLE (Real-data research execution)', true],
  ['LOCAL', 'REAL', 'DISABLED', 'Blocked (DISABLED)', false],
  ['SYNTHETIC_MOCK', 'REAL', 'AVAILABLE', 'Unknown or inconsistent', false],
  ['LOCAL', 'SYNTHETIC', 'AVAILABLE', 'Unknown or inconsistent', false],
  ['UNKNOWN', 'REAL', 'AVAILABLE', 'Unknown or inconsistent', false],
])('P0-01 checks %s, %s and %s before enabling execution', async (environment, dataOrigin, status, label, enabled) => {
  renderApp('/studio', { customClient: studioHttp({ environment, dataOrigin, status }) });
  const review = await validateStudio();
  await within(review).findByText(label, { exact: !label.startsWith('Unknown') });
  if (enabled) expect(button('Submit Run')).toBeEnabled();
  else expect(screen.queryByRole('button', { name: 'Submit Run', exact: true })).toBeNull();
});

it('P1-03 retries the accepted payload with its original key after edit, restore, revalidation and navigation', async () => {
  const base = createSyntheticTransport();
  const submissions = [];
  const client = createApiClient({
    syntheticTransport: {
      ...base,
      async execute(req, options) {
        const result = await base.execute(req, options);
        if (req.operationId === 'submitRun') {
          submissions.push({ key: req.headers['Idempotency-Key'], body: req.body });
          if (submissions.length === 1) throw new Error('Response lost after fixture acceptance');
        }
        return result;
      },
    },
  });
  const user = userEvent.setup();
  renderApp('/studio', { customClient: client });
  await validateStudio();
  await user.click(button('Submit Simulated Run'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Response lost after fixture acceptance');

  const centroid = screen.getByLabelText(/max_centroid_distance_m/);
  fireEvent.change(centroid, { target: { value: '1500' } });
  fireEvent.change(centroid, { target: { value: '2000' } });
  await validateStudio();
  expect(button('Retry Submission (Same Key)')).toBeEnabled();

  await user.click(within(screen.getByRole('navigation', { name: 'Primary navigation' }))
    .getByRole('link', { name: 'Overview', exact: true }));
  await user.click(within(screen.getByRole('navigation', { name: 'Primary navigation' }))
    .getByRole('link', { name: 'Research Studio' }));
  await validateStudio();
  await user.click(button('Retry Submission (Same Key)'));
  expect(await screen.findByTestId('run-submit-receipt')).toHaveTextContent(submissions[0].key);
  expect(submissions).toHaveLength(2);
  expect(submissions[1]).toEqual(submissions[0]);
});

it('P1-03 replays the original accepted attempt after HTTP revalidation reorders configuration members', async () => {
  const approved = fixture('synthetic_run_accepted').response;
  const review = fixtureBody('synthetic_admissible_configuration');
  const reordered = Object.fromEntries(Object.entries(review.configuration).reverse());
  reordered.parameters = Object.fromEntries(Object.entries(review.configuration.parameters).reverse());
  const attempts = new Map();
  const submissions = [];
  const loseFirstResponse = deferred();
  let reviews = 0;
  const client = liveClient(async (url, init) => {
    const { pathname } = new URL(url);
    if (init.method === 'GET') {
      const exchange = exchanges.cases.find(({ request }) =>
        request.method === 'GET' && request.path === pathname);
      return json(exchange.response.body, exchange.response.status, exchange.response.headers);
    }
    if (pathname === '/api/v1/configurations/validate') {
      return json({ ...review, configuration: ++reviews === 1 ? review.configuration : reordered });
    }
    expect(pathname).toBe('/api/v1/runs');
    const key = init.headers['Idempotency-Key'];
    submissions.push({ key, body: JSON.parse(init.body), raw: init.body });
    if (!attempts.has(key)) {
      const runId = attempts.size === 0 ? approved.body.run_id : 'run:00000000-0000-4000-8000-000000000098';
      attempts.set(key, { ...approved.body, run_id: runId });
    }
    if (submissions.length === 1) {
      await loseFirstResponse.promise;
      throw new TypeError('Response lost after acceptance');
    }
    const receipt = attempts.get(key);
    return json(receipt, approved.status, { Location: `/api/v1/runs/${receipt.run_id}` });
  });
  renderApp('/studio', { customClient: client });
  await validateStudio();
  fireEvent.click(screen.getByRole('checkbox', { name: /Run a simulation/ }));
  const submit = button('Submit Simulated Run');
  act(() => {
    fireEvent.click(submit);
    fireEvent.click(submit);
  });
  expect(submissions).toHaveLength(1);
  expect(attempts.size).toBe(1);
  await act(async () => loseFirstResponse.resolve());
  await screen.findByText(/Acceptance is unknown/);

  const centroid = screen.getByLabelText(/max_centroid_distance_m/);
  fireEvent.change(centroid, { target: { value: '1500' } });
  fireEvent.change(centroid, { target: { value: '2000' } });
  await validateStudio();
  const navigation = within(screen.getByRole('navigation', { name: 'Primary navigation' }));
  fireEvent.click(navigation.getByRole('link', { name: 'Overview', exact: true }));
  fireEvent.click(navigation.getByRole('link', { name: 'Research Studio', exact: true }));
  await validateStudio();
  fireEvent.click(screen.getByRole('checkbox', { name: /Run a simulation/ }));
  // A broken lookup offers a new submission instead of Retry. Send it to expose the duplicate.
  const retry = screen.queryByRole('button', { name: 'Retry Submission (Same Key)', exact: true });
  fireEvent.click(retry ?? button('Submit Simulated Run'));
  const receipt = await screen.findByTestId('run-submit-receipt');
  expect(submissions).toHaveLength(2);
  expect(submissions[1].body).toEqual(submissions[0].body);
  expect(submissions[1].key).toBe(submissions[0].key);
  expect(submissions[1].raw).toBe(submissions[0].raw);
  expect(receipt).toHaveTextContent(approved.body.run_id);
  expect(attempts.size).toBe(1);

  fireEvent.click(button('Start New Attempt (Fresh Key)'));
  fireEvent.click(button('Submit Simulated Run'));
  const freshReceipt = await screen.findByTestId('run-submit-receipt');
  expect(submissions[2].key).not.toBe(submissions[0].key);
  expect(submissions[2].body).toEqual(submissions[0].body);
  expect(attempts.size).toBe(2);
  expect(freshReceipt).toHaveTextContent(attempts.get(submissions[2].key).run_id);
});

it('P1-03 ignores only JSON object-member order in the retry lookup', () => {
  const scope = 'LIVE_HTTP::http://127.0.0.1:8000';
  const signature = (payload) => getRunSubmissionRetrySignature(scope, 'LOCAL', payload);
  const payload = {
    dataset_id: 'dataset:retry',
    configuration: { parameters: { distance: 1, radius: 2 }, filters: [{ name: 'a', enabled: true }, 'b'] },
    experiment_label: 'Café',
  };
  const original = JSON.stringify(payload);
  const reordered = {
    experiment_label: 'Café',
    configuration: { filters: [{ enabled: true, name: 'a' }, 'b'], parameters: { radius: 2, distance: 1 } },
    dataset_id: 'dataset:retry',
  };
  const key = signature(payload);
  expect(signature(reordered)).toBe(key);
  expect(JSON.stringify(payload)).toBe(original);
  expect(signature({
    ...payload, configuration: { ...payload.configuration, filters: ['b', payload.configuration.filters[0]] },
  })).not.toBe(key);
  expect(signature({ ...payload, configuration: { ...payload.configuration, extra: null } })).not.toBe(key);
  expect(signature({ ...payload, experiment_label: 'Another label' })).not.toBe(key);
  expect(signature({ ...payload, experiment_label: 'Cafe\u0301' })).not.toBe(key);
  const values = [1, 2, '1', '2', true, false, null].map((value) => signature({ value }));
  expect(new Set(values).size).toBe(values.length);
  expect(getRunSubmissionRetrySignature('LIVE_HTTP::http://127.0.0.1:8001', 'LOCAL', payload)).not.toBe(key);
  expect(getRunSubmissionRetrySignature(scope, 'HOSTED', payload)).not.toBe(key);
  expect(getRunSubmissionRetrySignature('SYNTHETIC_MOCK::', 'SYNTHETIC_MOCK', payload)).not.toBe(key);
});

it('P1-05 disables continuation on identical refresh and discards delayed obsolete pages', async () => {
  const original = createApiClient();
  const lateContinuation = deferred();
  const refresh = deferred();
  const initial = fixtureBody('synthetic_observations_first_page');
  const obsolete = fixtureBody('synthetic_observations_continued');
  const request = vi.fn()
    .mockResolvedValueOnce(initial)
    .mockReturnValueOnce(lateContinuation.promise)
    .mockReturnValueOnce(refresh.promise)
    .mockResolvedValueOnce({ items: [], next_cursor: null });
  renderApp('/explorer', { customClient: { ...original, listObservations: request } });
  await screen.findByRole('heading', { name: /2 loaded/ });
  fireEvent.click(button('Load next page'));
  expect(request.mock.calls[1][0].cursor).toBe(initial.next_cursor);

  fireEvent.click(button('Execute Observation Query'));
  expect(request.mock.calls[1][1].signal.aborted).toBe(true);
  expect(request.mock.calls[2][0]).toEqual(request.mock.calls[0][0]);
  const pagination = screen.getByRole('button', { name: 'Loading…' });
  expect(pagination).toBeDisabled();
  fireEvent.click(pagination);
  expect(request).toHaveBeenCalledTimes(3);

  await act(async () => refresh.resolve({ items: initial.items, next_cursor: 'new_generation' }));
  await act(async () => lateContinuation.resolve(obsolete));
  expect(screen.getByRole('heading', { name: /2 loaded/ })).toBeInTheDocument();
  fireEvent.click(button('Load next page'));
  expect(request.mock.calls[3][0].cursor).toBe('new_generation');
  await waitFor(() => expect(button('No more pages')).toBeDisabled());
});

it.each([
  [404, problem(), 'application/json', 'INVALID_PROBLEM_RESPONSE'],
  [503, { status: 503 }, 'application/json', 'INVALID_PROBLEM_RESPONSE'],
  [503, problem({ request_id: '' }), 'application/json', 'INVALID_PROBLEM_RESPONSE'],
  [503, problem({ issues: [{ message: { bad: true } }] }), 'application/json', 'INVALID_PROBLEM_RESPONSE'],
  [503, problem(), 'text/html', 'INVALID_PROBLEM_MEDIA_TYPE'],
])('P1-07 preserves wire %s and filters an invalid Problem', async (status, body, media, code) => {
  const client = liveClient(async () => json(body, status, { 'content-type': media, 'Retry-After': '1' }));
  await expect(client.getRun(runId)).rejects.toMatchObject({
    status, code, requestId: null, issues: [], retryAfter: null,
  });
});

it('P1-07 preserves valid Problem details and cancellation during an error body read', async () => {
  const client = liveClient(vi.fn()
    .mockImplementationOnce(async () => json(problem(), 503, {
      'content-type': 'application/problem+json', 'Retry-After': '2',
    }))
    .mockResolvedValueOnce({
      ok: false, status: 503, headers: new Headers({ 'content-type': 'application/json' }),
      text: async () => { throw new DOMException('Aborted', 'AbortError'); },
    }));
  await expect(client.getRun(runId)).rejects.toMatchObject({
    status: 503, code: 'TEMPORARY_LIMITATION', requestId: 'probe-request', retryAfter: 2,
  });
  await expect(client.getRun(runId)).rejects.toMatchObject({ code: 'REQUEST_ABORTED', isAborted: true });
});

it.each([true, false])('P1-07 polling retries only an approved transient Problem (%s)', async (validProblem) => {
  vi.useFakeTimers();
  const fetch = vi.fn(async () => json(
    validProblem ? problem() : { status: 503 }, 503, { 'Retry-After': '2' }
  ));
  const client = liveClient(fetch);
  const { result } = renderHook(() => useRunPolling(client, runId, { enabled: true, intervalMs: 100 }));
  await act(async () => vi.advanceTimersByTimeAsync(0));
  expect(result.current.error.status).toBe(503);
  expect(result.current.isPolling).toBe(validProblem);
  await act(async () => vi.advanceTimersByTimeAsync(1999));
  expect(fetch).toHaveBeenCalledTimes(1);
  await act(async () => vi.advanceTimersByTimeAsync(1));
  expect(fetch).toHaveBeenCalledTimes(validProblem ? 2 : 1);
});

it.each(['http://127.0.0.1:8000/gateway/', ''])('P1-08 recovers from invalid startup only after applying %s', async (recovery) => {
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
    String(url).endsWith('/health') ? json({ status: 'ok' }) : json(fixtureBody('synthetic_deployment_capabilities'))
  );
  renderApp('/runs', { initialLiveBaseUrl: 'https://invalid.example/?private-setting=1' });
  openWorkspaceSettings();
  fireEvent.change(screen.getByLabelText('API transport mode'), { target: { value: 'LIVE_HTTP' } });
  const error = screen.getByTestId('endpoint-error');
  expect(error).not.toHaveTextContent('private-setting');
  expect(fetch).not.toHaveBeenCalled();
  expect(screen.getByLabelText(/API Base URL/)).toHaveValue('');
  fireEvent.change(screen.getByLabelText(/API Base URL/), { target: { value: recovery } });
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(button('Apply Endpoint'));
  const prefix = recovery.replace(/\/$/, '');
  await waitFor(() => expect(fetch).toHaveBeenCalledWith(`${prefix}/health`, expect.objectContaining({
    credentials: 'omit', redirect: 'error',
  })));
  expect(screen.queryByTestId('endpoint-error')).toBeNull();
});

it.each([
  ['http://127.0.0.1:8000/', 'http://127.0.0.1:8000/health'],
  ['', '/health'],
])('P1-08 honors valid or intentionally blank startup configuration %s', async (initialLiveBaseUrl, expected) => {
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
    String(url).endsWith('/health') ? json({ status: 'ok' }) : json(fixtureBody('synthetic_deployment_capabilities'))
  );
  renderApp('/runs', { initialMode: 'LIVE_HTTP', initialLiveBaseUrl });
  await waitFor(() => expect(fetch).toHaveBeenCalledWith(expected, expect.any(Object)));
  expect(screen.queryByTestId('endpoint-error')).toBeNull();
});

it('P1-09 validates labeled requests, preserves replay and rejects extra fields', async () => {
  const client = createApiClient();
  const validBody = { ...fixture('synthetic_run_accepted').request.body, experiment_label: 'Review probe' };
  const key = 'fixture-labeled-attempt-01';
  await expect(client.submitRun({ ...validBody, extra_field: 'invalid' }, key))
    .rejects.toMatchObject({ status: 422, code: 'INVALID_PARAMETER' });
  const receipt = await client.submitRun(validBody, key);
  expect(receipt.status).toBe('PLANNED');
  await expect(client.submitRun(validBody, key)).resolves.toEqual(receipt);
  await expect(client.submitRun({ ...validBody, experiment_label: 'Other label' }, key))
    .rejects.toMatchObject({ status: 409, code: 'IDEMPOTENCY_CONFLICT' });
});

it('P1-09 strict matching rejects unmatched method, path, query, header and body even in the 503 scenario', async () => {
  const transport = createSyntheticTransport({
    strictExchangeOnly: true, initialScenario: FRONTEND_SCENARIO_IDS.TRANSIENT_503,
  });
  const run = { operationId: 'getRun', ...fixture('synthetic_run_completed').request };
  const submit = { operationId: 'submitRun', ...fixture('synthetic_run_accepted').request };
  for (const request of [
    { ...run, path: '/api/v1/runs/run:00000000-0000-4000-8000-000000000055' },
    { ...run, method: 'POST' },
    { ...submit, headers: { 'Idempotency-Key': 'invalid-matching-key' } },
    { ...submit, headers: { ...submit.headers, 'X-Extra': 'fixture-only' } },
    { ...submit, body: { ...submit.body, experiment_label: 'Unapproved variant' } },
  ]) {
    await expect(transport.execute(request)).rejects.toMatchObject({ code: 'UNMATCHED_MOCK_REQUEST' });
  }
  await expect(transport.execute({ ...run, query: { unexpected: '' } }))
    .rejects.toMatchObject({ code: 'INVALID_REQUEST' });
  await expect(transport.execute(run)).resolves.toMatchObject({
    status: 200, data: { run: { status: 'COMPLETED' } },
  });
  const interactive = createSyntheticTransport({ initialScenario: FRONTEND_SCENARIO_IDS.TRANSIENT_503 });
  await expect(interactive.execute(run)).rejects.toMatchObject({ status: 503, retryAfter: 5 });
  await expect(interactive.execute({ ...run, path: run.path.replace(/4$/, '5') }))
    .rejects.toMatchObject({ code: 'UNMATCHED_MOCK_REQUEST' });
});

it('P1-09 strict transport serves all 26 approved exchanges without substituting scenarios', async () => {
  for (const exchange of exchanges.cases) {
    const isPending = ['synthetic_run_planned', 'synthetic_results_pending'].includes(exchange.name);
    const transport = createSyntheticTransport({
      strictExchangeOnly: true,
      initialScenario: isPending ? FRONTEND_SCENARIO_IDS.PLANNED_POLLING : FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE,
    });
    const result = transport.execute({ operationId: exchange.operation_id, ...exchange.request });
    if (exchange.response.status >= 400) {
      await expect(result, exchange.name).rejects.toMatchObject({
        status: exchange.response.status, code: exchange.response.body.code,
      });
    } else {
      await expect(result, exchange.name).resolves.toMatchObject({
        status: exchange.response.status, data: exchange.response.body,
      });
    }
  }
});

it('P2-01 describes seam contact without relabeling a single polygon as split', () => {
  const observation = { observation_id: 'obs:seam', descriptor_id: 'descriptor:test', position: [179, 0] };
  const coordinates = [[[179, 0], [180, 0], [180, 1], [179, 0]]];
  render(<ObservationMap observations={[observation]} geometriesByObsId={{
    'obs:seam': { quality: 'NATIVE_PIXEL_CORNERS', geometry: { type: 'Polygon', coordinates } },
  }} />);
  expect(screen.getByText(/Geometry touches or crosses the antimeridian/)).toBeInTheDocument();
  expect(screen.queryByText(/Antimeridian-split geometry detected/)).toBeNull();
  expect(coordinates[0][1][0]).toBe(180);
});

it('P0-02 opens a Leaflet tooltip and treats markup-like content as literal text', async () => {
  const observation = { observation_id: 'obs:text', descriptor_id: 'descriptor:test', position: [0, 0] };
  const { container } = render(<ObservationMap observations={[observation]} productsByDescriptor={{
    'descriptor:test': { instrument: 'MODIS', platform: '<b>literal platform</b>' },
  }} />);
  fireEvent.mouseOver(container.querySelector('.sanyam-obs-marker'));
  const tooltip = await screen.findByRole('tooltip');
  expect(tooltip).toHaveTextContent('<b>literal platform</b>');
  expect(tooltip.querySelector('b')).toBeNull();
});

it('P2-03 marks all four affected collections as partial and scopes the notices to the run', async () => {
  const original = createApiClient();
  const baseCheck = original.getRun;
  const partial = (list) => async (id, query, options) => ({
    ...await list(id, query, options), next_cursor: 'next_scoped_page',
  });
  const customClient = {
    ...original,
    getRun: vi.fn(baseCheck),
    listAssociations: partial(original.listAssociations),
    listDispositions: partial(original.listDispositions),
    listEvidence: (id, _query, options) => partial(original.listEvidence)(id, {}, options),
    listExports: partial(original.listExports),
  };
  const explorer = renderApp('/explorer', { customClient });
  fireEvent.click(await screen.findByRole('tab', { name: /Associations \(6\)/ }));
  expect(within(screen.getByRole('tabpanel')).getByText(/Candidate associations are partial/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('tab', { name: /Dispositions \(6\)/ }));
  expect(within(screen.getByRole('tabpanel')).getByText(/Observation dispositions are partial/)).toBeInTheDocument();
  fireEvent.click(button('Clear Overlay'));
  expect(screen.queryByText(/Observation dispositions are partial/)).toBeNull();
  explorer.unmount();

  const incomplete = renderApp('/evidence', { customClient });
  expect(await screen.findByText(/Evidence references are partial/)).toBeInTheDocument();
  expect(await screen.findByRole('alert')).toHaveTextContent('repeated continuation cursor');
  expect(screen.queryByRole('button', { name: /Copy .*manifest/ })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Processing Run ID'), { target: { value: 'run:missing' } });
  fireEvent.click(button('Load Evidence & Exports'));
  expect(screen.queryByText(/Evidence references are partial/)).toBeNull();
  await screen.findByRole('alert');
  incomplete.unmount();

  renderApp('/evidence', { customClient: { ...customClient, listEvidence: original.listEvidence } });
  expect(await screen.findByRole('heading', { name: /Evidence References \(1 loaded\)/ })).toBeInTheDocument();
  expect(screen.getByText(/Export metadata are partial/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Processing Run ID'), { target: { value: 'run:missing' } });
  fireEvent.click(button('Load Evidence & Exports'));
  expect(screen.queryByText(/Evidence references are partial/)).toBeNull();
  expect(screen.queryByText(/Export metadata are partial/)).toBeNull();
  await screen.findByRole('alert');
});
