import { createHash } from 'node:crypto';
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { expect, it, vi } from 'vitest';
import exchanges from '@contracts/examples/synthetic_api_v1.json';
import { AppRoutes } from '@/App.jsx';
import { RunExecutionOrigin } from '@/components/RunExecutionOrigin.jsx';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { usePublicationEvidence } from '@/hooks/usePublicationEvidence.js';
import { createApiClient } from '@/services/apiClient.js';

const fixture = (name) => exchanges.cases.find((example) => example.name === name).response.body;
const legacy = fixture('synthetic_run_completed');
const configuration = { ...legacy.configuration, algorithm_version: 'alg-01-v1' };
const backendFeatures = [
  ...fixture('synthetic_deployment_capabilities').features,
  { key: 'run-submission', status: 'AVAILABLE', reason: 'Synthetic verification' },
];

function renderStudio({ features = backendFeatures, verdict = 'ADMISSIBLE', validateResponse } = {}) {
  const bodies = {
    '/health': { status: 'ok' },
    '/api/v1/capabilities': { ...fixture('synthetic_deployment_capabilities'), features },
    '/api/v1/datasets': fixture('synthetic_dataset_discovery'),
    '/api/v1/algorithms': { items: fixture('synthetic_algorithms').items.map((a) =>
      a.id === 'HAVERSINE_BASELINE' ? { ...a, version: 'alg-01-v1' } : a), next_cursor: null },
    '/api/v1/presets': fixture('synthetic_presets'),
    '/api/v1/configurations/validate': { ...fixture('synthetic_admissible_configuration'), configuration, verdict,
      issues: verdict === 'BLOCKED' ? [{ code: 'CAPABILITY_UNAVAILABLE', message: 'Dataset is not qualified.' }] : [] },
  };
  const fetchImpl = vi.fn(async (url, options) => {
    const path = new URL(url).pathname;
    if (validateResponse && path === '/api/v1/configurations/validate') return validateResponse(options.body);
    return jsonResponse(bodies[path]);
  });
  const client = createApiClient({ mode: 'LIVE_HTTP', baseUrl: 'http://127.0.0.1:8740', fetchImpl });
  render(<ApiClientProvider customClient={client}><MemoryRouter initialEntries={['/studio']}>
    <AppRoutes />
  </MemoryRouter></ApiClientProvider>);
  return fetchImpl;
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: {
    'content-type': status >= 400 ? 'application/problem+json' : 'application/json',
  } });
}

it('reviews exact configuration JSON in live mode and invalidates it before submission on edit', async () => {
  const fetchImpl = renderStudio();
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Use a complete ALG-01 configuration' }));
  const field = screen.getByLabelText('Complete ALG-01 configuration JSON');
  const supplied = JSON.stringify(configuration, null, 2);
  fireEvent.change(field, { target: { value: supplied } });
  fireEvent.click(screen.getByRole('button', { name: 'Validate Configuration' }));
  const review = await screen.findByTestId('validation-review-result');
  expect(review).toHaveTextContent('ALG-01 execution on synthetic inputs');
  const [, sent] = fetchImpl.mock.calls.find(([url]) => url.endsWith('/configurations/validate'));
  expect(sent.body).toContain(supplied);
  expect(JSON.parse(sent.body)).toEqual({ dataset_id: legacy.dataset_id, selection: { configuration } });
  expect(within(review).queryByRole('checkbox', { name: /Run a simulation/ })).toBeNull();
  expect(screen.getByRole('button', { name: 'Submit Run', exact: true })).toBeEnabled();
  fireEvent.change(field, { target: { value: supplied.replace('1800', '1801') } });
  expect(screen.queryByRole('button', { name: 'Submit Run', exact: true })).toBeNull();
});

it.each(['missing', 'duplicate'])('closes the actual execution gate with %s submission availability', async (mode) => {
  const features = mode === 'missing' ? backendFeatures.slice(0, -1) : [...backendFeatures, backendFeatures.at(-1)];
  renderStudio({ features });
  await screen.findByRole('heading', { name: /Discovered Association Algorithms/ });
  expect(screen.queryByRole('checkbox', { name: 'Use a complete ALG-01 configuration' })).toBeNull();
});

it('honors a blocked exact configuration even when the method and deployment are executable', async () => {
  renderStudio({ verdict: 'BLOCKED' });
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Use a complete ALG-01 configuration' }));
  fireEvent.change(screen.getByLabelText('Complete ALG-01 configuration JSON'), { target: { value: JSON.stringify(configuration) } });
  fireEvent.click(screen.getByRole('button', { name: 'Validate Configuration' }));
  expect(await screen.findByTestId('validation-review-result')).toHaveTextContent('Blocked (BLOCKED)');
  expect(screen.queryByRole('button', { name: 'Submit Run', exact: true })).toBeNull();
});

it('blocks malformed JSON locally and leaves spoofed fields to strict server validation', async () => {
  const forged = { ...configuration, execution_origin_v1: 'ALG01_COMPUTED' };
  const validateResponse = vi.fn(() => jsonResponse({
    code: 'INVALID_PARAMETER', status: 422, message: 'Unknown configuration field.',
    request_id: 'strict-json-probe', issues: [],
  }, 422));
  renderStudio({ validateResponse });
  fireEvent.click(await screen.findByRole('checkbox', { name: 'Use a complete ALG-01 configuration' }));
  const input = screen.getByLabelText('Complete ALG-01 configuration JSON');
  const validate = screen.getByRole('button', { name: 'Validate Configuration' });
  fireEvent.change(input, { target: { value: '{broken:' } });
  expect(input).toHaveAttribute('aria-invalid', 'true');
  expect(validate).toBeDisabled();
  expect(validateResponse).not.toHaveBeenCalled();
  fireEvent.change(input, { target: { value: JSON.stringify(forged) } });
  fireEvent.click(validate);
  expect(await screen.findByText('Unknown configuration field.')).toBeVisible();
  expect(JSON.parse(validateResponse.mock.calls[0][0]).selection.configuration).toEqual(forged);
  expect(screen.queryByRole('button', { name: 'Submit Run', exact: true })).toBeNull();
});

const outputs = ['scientific-result', 'method-provenance'].map((kind) => ({
  ref: `${legacy.run.run_id}:${kind}`, sha256: 'a'.repeat(64),
}));
outputs.push({
  ref: `${legacy.run.run_id}:output-manifest`,
  sha256: createHash('sha256').update(JSON.stringify(outputs)).digest('hex'),
});
const computed = { ...legacy, configuration, run: { ...legacy.run, outputs,
  algorithm_versions: { HAVERSINE_BASELINE: 'alg-01-v1' },
  execution_parameters: { execution_origin_v1: 'ALG01_COMPUTED', publication_profile: 'verified-method' },
} };
const evidence = { run_id: legacy.run.run_id, data_origin: 'SYNTHETIC', kind: 'OUTPUT_MANIFEST', artifact: outputs[2] };
const runPath = `/api/v1/runs/${legacy.run.run_id}`;
const publicationResponses = {
  '/health': { status: 'ok' },
  '/api/v1/capabilities': fixture('synthetic_deployment_capabilities'),
  [runPath]: computed,
  [`${runPath}/associations`]: fixture('synthetic_many_to_many'),
  [`${runPath}/dispositions`]: fixture('synthetic_dispositions'),
  [`${runPath}/evidence`]: { items: [{ ...evidence, id: 'output-manifest', description: 'Published output.' }], next_cursor: null },
  [`${runPath}/exports`]: { items: [], next_cursor: null },
};

function publicationFailure() {
  return jsonResponse({ code: 'INTERNAL_ERROR', status: 500, message: 'Publication integrity check failed.',
    request_id: 'damaged-artifact', issues: [] }, 500);
}

function renderPublication(route, fetchImpl) {
  const client = createApiClient({ mode: 'LIVE_HTTP', baseUrl: 'http://127.0.0.1:8740', fetchImpl });
  render(<ApiClientProvider customClient={client}><MemoryRouter initialEntries={[route]}>
    <AppRoutes />
  </MemoryRouter></ApiClientProvider>);
  fireEvent.change(screen.getByLabelText('Processing Run ID'), { target: { value: legacy.run.run_id } });
  const load = screen.getByRole('button', { name: route === '/evidence' ? 'Load Evidence & Exports' : 'Load Run', exact: true });
  fireEvent.click(load);
  return load;
}

function OriginWithLookup({ client, runView }) {
  const publication = usePublicationEvidence(client, runView, false);
  return <RunExecutionOrigin runView={runView} evidenceItems={publication.items}
    unavailable={Boolean(publication.error)} />;
}

it.each([
  ['pending', { ...computed, run: { ...computed.run, status: 'PLANNED' } }, 'No published result'],
  ['failed', { ...computed, run: { ...computed.run, status: 'FAILED' } }, 'No published result'],
  ['missing marker', legacy, 'could not be verified'],
  ['contradictory method', { ...computed, configuration: legacy.configuration }, 'could not be verified'],
  ['unknown marker', { ...computed, run: { ...computed.run, execution_parameters: { execution_origin_v1: 'UNKNOWN' } } }, 'could not be verified'],
  ['explicit simulation', { ...legacy, run: { ...legacy.run, execution_parameters: {
    execution_origin_v1: 'FIXTURE_SIMULATION', publication_profile: 'synthetic',
  } } }, 'Simulated fixture result'],
])('interprets %s without claiming verified computation', (_case, runView, label) => {
  const client = { listEvidence: vi.fn() };
  render(<OriginWithLookup client={client} runView={runView} />);
  expect(screen.getByRole('status')).toHaveTextContent(label);
  expect(client.listEvidence).not.toHaveBeenCalled();
});

it('requires the matching output manifest and discards an obsolete evidence response', async () => {
  const oldRequest = Promise.withResolvers();
  const a = { listEvidence: vi.fn(() => oldRequest.promise) };
  const badEvidence = { ...evidence, artifact: { ...evidence.artifact, sha256: 'b'.repeat(64) } };
  const b = { listEvidence: vi.fn().mockResolvedValue({ items: [badEvidence] }) };
  const view = render(<OriginWithLookup client={a} runView={computed} />);
  expect(screen.getByRole('status')).toHaveTextContent('Checking publication evidence');
  const signal = a.listEvidence.mock.calls[0][2].signal;
  view.rerender(<OriginWithLookup client={b} runView={computed} />);
  expect(signal.aborted).toBe(true);
  await act(async () => { oldRequest.resolve({ items: [evidence] }); });
  expect(screen.getByRole('status')).toHaveTextContent('could not be verified');
  view.rerender(<RunExecutionOrigin runView={computed} evidenceItems={[evidence]} />);
  expect(screen.getByRole('status')).toHaveTextContent('Verified ALG-01 computation');
  expect(b.listEvidence).toHaveBeenCalledOnce();
});

it.each(['run', 'evidence'])('withdraws a verified label and results after a current-endpoint %s integrity error', async (resource) => {
  let damaged = false;
  const fetchImpl = vi.fn(async (url) => {
    const path = decodeURIComponent(new URL(url).pathname);
    if (damaged && path === (resource === 'run' ? runPath : `${runPath}/evidence`)) {
      return publicationFailure();
    }
    return jsonResponse(publicationResponses[path]);
  });
  renderPublication('/runs', fetchImpl);
  expect(await screen.findByText(/Verified ALG-01 computation/)).toBeVisible();
  expect(screen.getByTestId('run-summary')).toBeVisible();
  expect(screen.getByRole('heading', { name: /Candidate Associations/ })).toBeVisible();
  damaged = true;
  fireEvent.click(screen.getByRole('button', { name: 'Refresh Status' }));
  expect(await screen.findByText('Publication integrity check failed.')).toBeVisible();
  expect(screen.queryByText(/Verified ALG-01 computation/)).toBeNull();
  expect(screen.queryByTestId('run-summary')).toBeNull();
  expect(screen.queryByRole('heading', { name: /Candidate Associations/ })).toBeNull();
  expect(screen.queryByRole('heading', { name: /Observation Dispositions/ })).toBeNull();
  damaged = false;
  fireEvent.click(screen.getByRole('button', { name: 'Refresh Status' }));
  expect(await screen.findByText(/Verified ALG-01 computation/)).toBeVisible();
  expect(screen.getByTestId('run-summary')).toBeVisible();
});

it('revalidates the same Evidence selection, retires old success, and restores only from fresh reads', async () => {
  const evidencePath = `${runPath}/evidence`;
  const delayed = [Promise.withResolvers(), Promise.withResolvers()];
  const evidenceSignals = [];
  const fetchImpl = vi.fn(async (url, options) => {
    const path = decodeURIComponent(new URL(url).pathname);
    if (path === evidencePath) {
      const read = evidenceSignals.length;
      evidenceSignals.push(options.signal);
      if (read === 1 || read === 2) return delayed[read - 1].promise;
      if (read === 3) return publicationFailure();
    }
    return jsonResponse(publicationResponses[path]);
  });
  const load = renderPublication('/evidence', fetchImpl);
  expect(await screen.findByText(/Verified ALG-01 computation/)).toBeVisible();
  fireEvent.click(load);
  expect(screen.getByRole('status')).toHaveTextContent('Loading provenance');
  expect(screen.queryByText(/Verified ALG-01 computation/)).toBeNull();
  expect(screen.queryByText('Published output.')).toBeNull();
  fireEvent.click(load);
  expect(evidenceSignals[1].aborted).toBe(true);
  fireEvent.click(load);
  expect(evidenceSignals[2].aborted).toBe(true);
  expect(await screen.findByRole('alert')).toHaveTextContent('Publication integrity check failed.');
  await act(async () => {
    for (const request of delayed) request.resolve(jsonResponse(publicationResponses[evidencePath]));
  });
  expect(screen.queryByText(/Verified ALG-01 computation/)).toBeNull();
  expect(screen.getByRole('alert')).toHaveTextContent('HTTP 500');
  fireEvent.click(load);
  expect(await screen.findByText(/Verified ALG-01 computation/)).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
  for (const expectedPath of [runPath, evidencePath, `${runPath}/exports`]) {
    expect(fetchImpl.mock.calls.filter(([url]) => decodeURIComponent(new URL(url).pathname) === expectedPath)).toHaveLength(5);
  }
});

it('keeps keyboard focus and comparison state through continuation and reset, preserving the exact cursor', async () => {
  const user = userEvent.setup();
  const dispositionsPath = `${runPath}/dispositions`;
  const wholePage = publicationResponses[dispositionsPath];
  const cursor = 'long-cursor_'.repeat(150);
  const fetchImpl = vi.fn(async (url) => {
    const address = new URL(url);
    const path = decodeURIComponent(address.pathname);
    if (path === dispositionsPath) {
      return jsonResponse(address.searchParams.get('cursor') === cursor
        ? { items: wholePage.items.slice(2), next_cursor: null }
        : { items: wholePage.items.slice(0, 2), next_cursor: cursor });
    }
    return jsonResponse(publicationResponses[path]);
  });
  renderPublication('/runs', fetchImpl);
  const region = within(await screen.findByRole('region', { name: /Observation Dispositions \(2 of 6 loaded\)/ }));
  await user.type(screen.getByLabelText('Comparison run ID'), legacy.run.run_id);
  await user.click(screen.getByRole('button', { name: 'Load comparison' }));
  const comparison = await screen.findByRole('region', { name: 'Run comparison table' });
  const rawCursor = region.getByText(cursor);
  expect(rawCursor.parentElement.parentElement).toHaveStyle({ minWidth: '0', overflowWrap: 'anywhere' });
  region.getByRole('button', { name: 'Load next page' }).focus();
  await user.keyboard('{Enter}');
  expect(await region.findByRole('button', { name: 'No more pages' })).toBeDisabled();
  expect(region.getByRole('status')).toHaveFocus();
  expect(comparison).toBeVisible();
  region.getByRole('button', { name: 'Reset to page 1' }).focus();
  await user.keyboard(' ');
  expect(await region.findByRole('button', { name: 'Load next page' })).toBeEnabled();
  expect(region.getByRole('status')).toHaveFocus();
  expect(comparison).toBeVisible();
  const continuations = fetchImpl.mock.calls.map(([url]) => new URL(url).searchParams.get('cursor')).filter(Boolean);
  expect(continuations).toEqual([cursor]);
  expect(fetchImpl.mock.calls.filter(([url]) => url.endsWith('/evidence'))).toHaveLength(1);
});

it('invalidates the comparison and ignores an older page when another continuation returns an integrity error', async () => {
  const older = Promise.withResolvers();
  const olderAborted = Promise.withResolvers();
  let olderSignal;
  const fetchImpl = vi.fn(async (url, options) => {
    const address = new URL(url);
    const path = decodeURIComponent(address.pathname);
    if (path.endsWith('/associations') || path.endsWith('/dispositions')) {
      if (address.searchParams.has('cursor')) {
        if (path.endsWith('/associations')) {
          olderSignal = options.signal;
          olderSignal.addEventListener('abort', () => olderAborted.resolve(), { once: true });
          return older.promise;
        }
        return publicationFailure();
      }
      return jsonResponse({ items: publicationResponses[path].items.slice(0, 1), next_cursor: 'continue' });
    }
    return jsonResponse(publicationResponses[path]);
  });
  renderPublication('/runs', fetchImpl);
  await screen.findByText(/Verified ALG-01 computation/);
  fireEvent.change(screen.getByLabelText('Comparison run ID'), { target: { value: legacy.run.run_id } });
  fireEvent.click(screen.getByRole('button', { name: 'Load comparison' }));
  await screen.findByRole('region', { name: 'Run comparison table' });
  fireEvent.click(within(screen.getByRole('region', { name: /Candidate Associations/ }))
    .getByRole('button', { name: 'Load next page' }));
  fireEvent.click(within(screen.getByRole('region', { name: /Observation Dispositions/ }))
    .getByRole('button', { name: 'Load next page' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 500');
  await olderAborted.promise;
  expect(olderSignal.aborted).toBe(true);
  await act(async () => {
    older.resolve(jsonResponse(publicationResponses[`${runPath}/associations`]));
  });
  expect(screen.queryByText(/Verified ALG-01 computation/)).toBeNull();
  expect(screen.queryByTestId('run-summary')).toBeNull();
  expect(screen.queryByRole('region', { name: 'Run comparison table' })).toBeNull();
});
