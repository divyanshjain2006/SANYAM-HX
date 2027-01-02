import { openWorkspaceSettings, closeWorkspaceSettings } from './helpers/workspaceSettings.js';
import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import exchanges from '@contracts/examples/synthetic_api_v1.json';
import { AppRoutes } from '@/App.jsx';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';

const fixtures = Object.fromEntries(exchanges.cases.map(({ name, response }) => [name, response.body]));
const dataset = fixtures.synthetic_dataset_discovery.items[0];
const datasetPath = '/api/v1/datasets';
const detailPath = `${datasetPath}/${dataset.id}`;
const algorithmPath = '/api/v1/algorithms';
const presetPath = '/api/v1/presets';
const reviewPath = '/api/v1/configurations/validate';
const sourceA = 'http://127.0.0.1:8791';
const sourceB = 'http://127.0.0.1:8792';
const cursor = 'SeRvEr_-OpAqUe1234567890_'.repeat(75);
const button = (name) => screen.getByRole('button', { name, exact: true });
const page = (items, next_cursor = null) => ({ items, next_cursor });
const body = {
  '/health': fixtures.synthetic_process_liveness,
  '/api/v1/capabilities': fixtures.synthetic_deployment_capabilities,
  '/api/v1/products': fixtures.synthetic_product_discovery,
  '/api/v1/observations': fixtures.synthetic_empty_filtered_page,
  [datasetPath]: fixtures.synthetic_dataset_discovery,
  [detailPath]: fixtures.synthetic_dataset_detail,
  [algorithmPath]: fixtures.synthetic_algorithms,
  [presetPath]: fixtures.synthetic_presets,
  [reviewPath]: fixtures.synthetic_admissible_configuration,
};

function json(value, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { 'content-type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

function problem(status, code) {
  return json({ code, message: 'Controlled catalog response.', status, request_id: 'catalog-probe', issues: [] }, status);
}

function renderApp(override, route = '/studio') {
  const fetch = vi.fn((url, options) => {
    const address = new URL(url);
    const path = decodeURIComponent(address.pathname);
    return Promise.resolve(override(address, path, options) ?? (path in body
      ? json(body[path]) : problem(404, 'NOT_FOUND')));
  });
  vi.stubGlobal('fetch', fetch);
  render(<ApiClientProvider initialMode="LIVE_HTTP" initialLiveBaseUrl={sourceA}>
    <MemoryRouter initialEntries={[route]}><AppRoutes /></MemoryRouter>
  </ApiClientProvider>);
  return fetch;
}

afterEach(() => vi.unstubAllGlobals());

it('continues each catalog with the exact route-specific cursor and preserves data, preset edits and keyboard focus', async () => {
  const user = userEvent.setup();
  const touched = [];
  const cursors = new Map([[datasetPath, cursor], [algorithmPath, `alg-${cursor}`], [presetPath, `pre-${cursor}`]]);
  renderApp((url, path) => {
    if (!cursors.has(path)) return;
    const token = url.searchParams.get('cursor');
    if (token !== null) touched.push([path, token]);
    const items = body[path].items;
    // The sealed dataset catalog contains one record. Exhaust it with a final empty page.
    return json(token === null ? page(items.slice(0, 1), cursors.get(path)) : page(items.slice(1)));
  });
  await screen.findByRole('option', { name: /Synthetic fixture dataset/ });
  const threshold = await screen.findByLabelText(/max_centroid_distance_m/);
  await user.clear(threshold);
  await user.type(threshold, '1350');
  const next = button('Load more datasets');
  next.focus();
  await user.keyboard('{Enter}');
  expect(await screen.findByText('Datasets loaded · 1.')).toHaveFocus();
  expect(screen.getByLabelText('Dataset Revision')).toHaveValue(dataset.id);
  await user.click(button('Load more presets'));
  await waitFor(() => expect(within(screen.getByLabelText('Scientific Preset')).getAllByRole('option')).toHaveLength(2));
  button('Load more algorithms').focus();
  await user.keyboard(' ');
  expect(await screen.findByText('Algorithms loaded · 2.')).toHaveFocus();
  expect(screen.getByLabelText('Scientific Preset')).toHaveValue('baseline-experimental-1');
  expect(threshold).toHaveValue('1350');
  expect(touched).toEqual([datasetPath, presetPath, algorithmPath].map((path) => [path, cursors.get(path)]));
});

it.each(['/','/explorer'])('offers dataset continuation on %s without calling an observation query for an empty catalog', async (route) => {
  const user = userEvent.setup();
  const requests = [];
  renderApp((url, path) => {
    requests.push(path);
    if (path === datasetPath) return json(url.searchParams.has('cursor') ? page([dataset]) : page([], cursor));
  }, route);
  expect(await screen.findByText('Datasets loaded · 0 · More pages available.')).toBeVisible();
  expect(requests).not.toContain('/api/v1/observations');
  await user.click(button('Load more datasets'));
  expect(await screen.findByText('Datasets loaded · 1.')).toBeVisible();
  if (route === '/explorer') {
    expect(screen.getByLabelText('Dataset Revision')).toHaveValue(dataset.id);
    await waitFor(() => expect(requests).toContain('/api/v1/observations'));
  }
});

it('keeps a failed continuation distinct from an empty catalog and retries the identical cursor', async () => {
  const user = userEvent.setup();
  const tokens = [];
  const fetch = renderApp((url, path) => {
    if (path === algorithmPath) return json(page([]));
    if (path !== datasetPath) return;
    const token = url.searchParams.get('cursor');
    if (token === null) return json(page([dataset], cursor));
    tokens.push(token);
    return tokens.length === 1 ? problem(503, 'TEMPORARY_LIMITATION') : json(page([]));
  });
  expect(await screen.findByText('The API returned no algorithms.')).toBeVisible();
  await user.click(await screen.findByRole('button', { name: 'Load more datasets' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('TEMPORARY_LIMITATION (HTTP 503)');
  expect(screen.getByLabelText('Dataset Revision')).toHaveValue(dataset.id);
  expect(screen.queryByText('The API returned no datasets.')).not.toBeInTheDocument();
  await user.click(button('Retry datasets'));
  expect(await screen.findByText('Datasets loaded · 1.')).toBeVisible();
  expect(tokens).toEqual([cursor, cursor]);
  expect(fetch.mock.calls.filter(([url]) => new URL(url).pathname === datasetPath)).toHaveLength(3);
});

it('waits for an explicit restart after cursor expiry', async () => {
  const user = userEvent.setup();
  const tokens = [];
  renderApp((url, path) => {
    if (path !== datasetPath) return;
    const token = url.searchParams.get('cursor');
    tokens.push(token);
    if (token !== null) return problem(410, 'CURSOR_EXPIRED');
    return json(tokens.length === 1 ? page([dataset], cursor) : page([]));
  });
  await user.click(await screen.findByRole('button', { name: 'Load more datasets' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('CURSOR_EXPIRED (HTTP 410)');
  expect(tokens).toEqual([null, cursor]);
  await user.click(button('Restart datasets catalog'));
  expect(await screen.findByText('The API returned no datasets.')).toBeVisible();
  expect(tokens).toEqual([null, cursor, null]);
  expect(screen.getByLabelText('Dataset Revision')).toBeDisabled();
});

it('cancels a pending continuation and ignores its late response after switching endpoints', async () => {
  const user = userEvent.setup();
  const held = Promise.withResolvers();
  const signals = [];
  const fetch = renderApp((url, path, options) => {
    if (path !== datasetPath) return;
    if (url.origin === sourceB) return json(page([]));
    if (!url.searchParams.has('cursor')) return json(page([dataset], cursor));
    signals.push(options.signal);
    return held.promise;
  });
  await user.click(await screen.findByRole('button', { name: 'Load more datasets' }));
  await waitFor(() => expect(signals).toHaveLength(1));
  openWorkspaceSettings();
  const endpoint = screen.getByRole('textbox', { name: 'API Base URL:' });
  await user.clear(endpoint);
  await user.type(endpoint, sourceB);
  await user.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  expect(await screen.findByText('The API returned no datasets.')).toBeVisible();
  expect(signals[0].aborted).toBe(true);
  await act(async () => held.resolve(json(page([dataset]))));
  expect(screen.queryByRole('option', { name: /Synthetic fixture dataset/ })).not.toBeInTheDocument();
  expect(fetch.mock.calls.map(([url]) => new URL(url)).filter((url) =>
    url.origin === sourceB && url.pathname === datasetPath).map((url) => url.search)).toEqual(['']);
});

it('clears the Explorer dataset and an in-flight query when a restarted catalog removes it', async () => {
  const user = userEvent.setup();
  const secondary = { ...dataset, id: 'dataset:secondary', label: 'Secondary dataset' };
  const replacement = { ...dataset, id: 'dataset:replacement', label: 'Replacement dataset' };
  const held = Promise.withResolvers();
  const observationRequests = [];
  let restarting = false;
  let heldSignal;

  renderApp((url, path, { signal }) => {
    const token = url.searchParams.get('cursor');
    if (path === datasetPath) {
      if (token === 'expired') {
        restarting = true;
        return problem(410, 'CURSOR_EXPIRED');
      }
      if (token === 'secondary') return json(page([secondary], 'healthy'));
      if (token === 'healthy') return json(page([], 'expired'));
      if (token === 'fresh') return json(page([secondary]));
      return json(restarting ? page([replacement], 'fresh') : page([dataset], 'secondary'));
    }
    if (path !== '/api/v1/observations') return;
    const id = url.searchParams.get('dataset_id');
    observationRequests.push([id, token]);
    if (id !== secondary.id) return json(fixtures.synthetic_empty_filtered_page);
    if (token === null) return json(fixtures.synthetic_observations_first_page);
    heldSignal = signal;
    return held.promise;
  }, '/explorer');

  await user.click(await screen.findByRole('button', { name: 'Load more datasets' }));
  await screen.findByText('Datasets loaded · 2 · More pages available.');
  const select = screen.getByLabelText('Dataset Revision');
  const execute = button('Execute Observation Query');
  await user.selectOptions(select, secondary.id);
  await user.click(button('Load more datasets'));
  await waitFor(() => expect(screen.getByText('Datasets loaded · 2 · More pages available.')).toBeVisible());
  expect(select).toHaveValue(secondary.id);
  await user.click(execute);
  await screen.findByRole('heading', { name: 'Accessible Observation List (2 loaded)' });
  expect(observationRequests.at(-1)).toEqual([secondary.id, null]);

  await user.click(button('Load next page'));
  await waitFor(() => expect(heldSignal).toBeDefined());
  await user.click(button('Load more datasets'));
  const restart = await screen.findByRole('button', { name: 'Restart datasets catalog' });
  const requestsBeforeRestart = observationRequests.slice();
  await user.click(restart);
  await screen.findByRole('option', { name: /Replacement dataset/ });
  expect(select).toHaveValue('');
  expect(execute).toBeDisabled();
  expect(heldSignal.aborted).toBe(true);
  await screen.findByRole('heading', { name: 'Accessible Observation List (0 loaded)' });
  await act(async () => held.resolve(json(fixtures.synthetic_observations_continued)));
  await user.click(execute);
  expect(observationRequests).toEqual(requestsBeforeRestart);
  expect(screen.getByRole('heading', { name: 'Accessible Observation List (0 loaded)' })).toBeVisible();

  await user.click(button('Load more datasets'));
  await screen.findByRole('option', { name: /Secondary dataset/ });
  expect(select).toHaveValue('');
  expect(execute).toBeDisabled();
  await user.selectOptions(select, replacement.id);
  expect(select).toHaveValue(replacement.id);
  await user.click(execute);
  await waitFor(() => expect(observationRequests).toEqual([...requestsBeforeRestart, [replacement.id, null]]));
});

it('keeps Explorer observation state scoped to the endpoint even when the old query resolves late', async () => {
  const user = userEvent.setup();
  const replacement = { ...dataset, id: 'dataset:other-endpoint', label: 'Other endpoint dataset' };
  const held = Promise.withResolvers();
  const observationRequests = [];
  let heldSignal;

  renderApp((url, path, { signal }) => {
    if (path === datasetPath) return json(page([url.origin === sourceB ? replacement : dataset]));
    if (path !== '/api/v1/observations') return;
    observationRequests.push([url.origin, url.searchParams.get('dataset_id')]);
    if (url.origin === sourceB) return json(fixtures.synthetic_empty_filtered_page);
    heldSignal = signal;
    return held.promise;
  }, '/explorer');

  await waitFor(() => expect(heldSignal).toBeDefined());
  openWorkspaceSettings();
  const endpoint = screen.getByRole('textbox', { name: 'API Base URL:' });
  await user.clear(endpoint);
  await user.type(endpoint, sourceB);
  await user.click(button('Apply Endpoint'));
  closeWorkspaceSettings();
  await screen.findByRole('option', { name: /Other endpoint dataset/ });
  expect(screen.getByLabelText('Dataset Revision')).toHaveValue(replacement.id);
  expect(heldSignal.aborted).toBe(true);
  await act(async () => held.resolve(json(fixtures.synthetic_observations_first_page)));
  await screen.findByText('Zero observations matched the current query');
  expect(screen.getByRole('heading', { name: 'Accessible Observation List (0 loaded)' })).toBeVisible();
  expect(observationRequests).toEqual([[sourceA, dataset.id], [sourceB, replacement.id]]);
});

it('shows server provenance, source processing, descriptor verification and explicit missing metadata', async () => {
  const user = userEvent.setup();
  renderApp(() => undefined);
  await user.click(await screen.findByText('Dataset provenance and product metadata'));
  expect(await screen.findByText(dataset.manifest.sha256)).toBeVisible();
  expect(await screen.findByText(/MODIS · TERRA · FIXTURE_MODIS/)).toBeVisible();
  expect(screen.getAllByText('DETECTION_ONLY')).toHaveLength(2);
  expect(screen.getAllByText('Unavailable (NOT_APPLICABLE)')).toHaveLength(4);
  expect(screen.getAllByText('Descriptor verification')).toHaveLength(2);
  expect(await screen.findByRole('region', { name: 'Dataset detail warnings' })).toBeVisible();
});

it('keeps catalog provenance visible when the detail response is missing and recovers on retry', async () => {
  const user = userEvent.setup();
  let calls = 0;
  renderApp((_url, path) => {
    if (path === detailPath && calls++ === 0) return problem(404, 'NOT_FOUND');
  });
  await user.click(await screen.findByText('Dataset provenance and product metadata'));
  expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 404');
  expect(screen.getByText(dataset.manifest.sha256)).toBeVisible();
  expect(screen.getByText(/Dataset detail warnings are unavailable/)).toBeVisible();
  await user.click(button('Retry dataset detail'));
  expect(await screen.findByRole('region', { name: 'Dataset detail warnings' })).toBeVisible();
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('uses the server verdict independently of catalog availability and clears a held review after edit', async () => {
  const user = userEvent.setup();
  const held = Promise.withResolvers();
  const requests = [];
  renderApp((_url, path, options) => {
    if (path !== reviewPath) return;
    requests.push({ request: JSON.parse(options.body), signal: options.signal });
    if (requests.length === 1) return json(fixtures.synthetic_incompatible_configuration);
    if (requests.length === 2) return held.promise;
    return json(fixtures.synthetic_admissible_configuration);
  });
  await user.click(await screen.findByText('Selected method applicability'));
  expect(screen.getByText('Catalog execution availability').nextElementSibling).toHaveTextContent('EXECUTABLE');
  await user.click(button('Validate Configuration'));
  expect(await screen.findByText('Server configuration verdict · INCOMPATIBLE')).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Submit Run', exact: true })).not.toBeInTheDocument();
  await user.click(button('Validate Configuration'));
  await waitFor(() => expect(requests).toHaveLength(2));
  const threshold = screen.getByLabelText(/max_centroid_distance_m/);
  await user.clear(threshold);
  await user.type(threshold, '1250');
  expect(requests[1].signal.aborted).toBe(true);
  await act(async () => held.resolve(json(fixtures.synthetic_admissible_configuration)));
  expect(screen.queryByTestId('validation-review-result')).not.toBeInTheDocument();
  await user.click(button('Validate Configuration'));
  expect(await screen.findByText('Server configuration verdict · ADMISSIBLE')).toBeVisible();
  expect(requests[2].request).toMatchObject({ dataset_id: dataset.id, selection: {
    preset_id: 'baseline-experimental-1', overrides: { '/parameters': { max_centroid_distance_m: 1250 } },
  } });
});
