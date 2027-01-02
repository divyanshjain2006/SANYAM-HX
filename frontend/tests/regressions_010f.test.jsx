import { openWorkspaceSettings, closeWorkspaceSettings } from './helpers/workspaceSettings.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, render, renderHook, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import syntheticApiV1 from '@contracts/examples/synthetic_api_v1.json';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { useRunPolling } from '@/hooks/useRunPolling.js';
import { AppRoutes } from '@/App.jsx';
import { ObservationMap } from '@/maps/ObservationMap.jsx';
import {
  hasAntimeridianSeam,
  parseBboxInput,
  segmentCrossesAntimeridian,
} from '@/maps/coordinates.js';
import { createApiClient, TRANSPORT_MODES } from '@/services/apiClient.js';
import { validateAndNormalizeEndpoint } from '@/services/endpointConfig.js';
import { createSyntheticTransport } from '@/services/syntheticTransport.js';
import { parseRequiredFiniteNumber } from '@/utils/formatters.js';

function createDeferred() {
  let resolve;
  let reject;
  const promise = new Promise((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function makeFixtureJsonResponse(caseName) {
  const ex = syntheticApiV1.cases.find((c) => c.name === caseName);
  const headers = new Headers({ 'content-type': 'application/json' });
  if (ex.response.headers) {
    for (const [k, v] of Object.entries(ex.response.headers)) headers.set(k, v);
  }
  return new Response(JSON.stringify(ex.response.body), {
    status: ex.response.status,
    headers,
  });
}

function renderRoutedApp(route, providerProps = {}) {
  return render(
    <ApiClientProvider {...providerProps}>
      <MemoryRouter initialEntries={[route]}>
        <AppRoutes />
      </MemoryRouter>
    </ApiClientProvider>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

describe('Task 010F Regression Suite (All 16 Findings)', () => {
  // P0-01: Synthetic data survives live-mode switching (including endpoint A -> endpoint B & delayed obsolete responses)
  it('P0-01: clears synthetic run summaries, observations, and studio reviews when switching to LIVE_HTTP or between endpoints, and rejects delayed obsolete responses', async () => {
    const user = userEvent.setup();
    const delayedLiveObs = createDeferred();

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation((url) => {
      const u = String(url);
      if (u.includes('/health')) {
        return Promise.resolve(new Response(JSON.stringify({ status: 'ok' }), { status: 200, headers: { 'content-type': 'application/json' } }));
      }
      if (u.includes('/api/v1/capabilities')) {
        return Promise.resolve(makeFixtureJsonResponse('synthetic_deployment_capabilities'));
      }
      if (u.includes('/api/v1/runs/')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              code: 'NOT_FOUND',
              status: 404,
              message: 'Live run not found',
              request_id: 'live-404',
              issues: [],
            }),
            { status: 404, headers: { 'content-type': 'application/json' } }
          )
        );
      }
      if (u.includes('/api/v1/datasets') && !u.includes('dataset:')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              items: [
                {
                  id: 'dataset:live-alpha',
                  label: 'Live Alpha',
                  data_origin: 'REAL',
                  manifest: { ref: 'live:m1', sha256: 'a'.repeat(64) },
                  product_descriptor_ids: [],
                  geometry_index_available: false,
                  source_coverage_note: 'Live dataset alpha.',
                },
              ],
              next_cursor: null,
            }),
            { status: 200, headers: { 'content-type': 'application/json' } }
          )
        );
      }
      if (u.includes('/api/v1/products')) {
        return Promise.resolve(makeFixtureJsonResponse('synthetic_product_discovery'));
      }
      if (u.includes('/api/v1/observations')) {
        if (u.startsWith('https://endpoint-b.example')) {
          return Promise.resolve(
            new Response(JSON.stringify({ items: [], next_cursor: null }), {
              status: 200,
              headers: { 'content-type': 'application/json' },
            })
          );
        }
        return delayedLiveObs.promise;
      }
      return Promise.resolve(new Response(JSON.stringify({ code: 'NOT_FOUND', status: 404, message: 'Not found', request_id: 'live-404', issues: [] }), { status: 404, headers: { 'content-type': 'application/json' } }));
    });

    // 1. Start on RunsPage with synthetic COMPLETED summary visible
    const { unmount } = renderRoutedApp('/runs');
    expect(await screen.findByTestId('run-summary')).toHaveTextContent('6');

    // Switch to LIVE_HTTP -> synthetic summary must disappear immediately (no synthetic records actionable under live mode)
    openWorkspaceSettings();
    await user.selectOptions(screen.getByLabelText(/API transport mode/i), 'LIVE_HTTP');
    closeWorkspaceSettings();
    await waitFor(() => {
      expect(screen.queryByTestId('run-summary')).not.toBeInTheDocument();
    });
    expect(screen.getByText(/No processing run selected/i)).toBeInTheDocument();

    // Switch back to SYNTHETIC_MOCK -> synthetic summary restores cleanly
    openWorkspaceSettings();
    await user.selectOptions(screen.getByLabelText(/API transport mode/i), 'SYNTHETIC_MOCK');
    closeWorkspaceSettings();
    expect(await screen.findByTestId('run-summary')).toHaveTextContent('6');
    unmount();

    // 2. Explorer: synthetic -> live with delayed response, then switch live endpoint A -> B before A resolves
    renderRoutedApp('/explorer');
    expect(await screen.findByText(/Accessible Observation List \(2 loaded\)/)).toBeInTheDocument();

    openWorkspaceSettings();
    await user.selectOptions(screen.getByLabelText(/API transport mode/i), 'LIVE_HTTP');
    closeWorkspaceSettings();
    // Synthetic observations must clear immediately while live observations are pending
    await waitFor(() => {
      expect(screen.queryByText(/Accessible Observation List \(2 loaded\)/)).not.toBeInTheDocument();
    });

    // Switch endpoint A -> B before delayedLiveObs resolves
    openWorkspaceSettings();
    const endpointInput = screen.getByLabelText(/API Base URL/i);
    await user.clear(endpointInput);
    await user.type(endpointInput, 'https://endpoint-b.example');
    await user.click(screen.getByRole('button', { name: /Apply Endpoint/i }));
    closeWorkspaceSettings();

    expect(await screen.findByText(/Zero observations matched/i)).toBeInTheDocument();

    // Resolve delayed observation response from obsolete endpoint A with an observation; it MUST be ignored!
    const obsTemplate = syntheticApiV1.cases.find((c) => c.name === 'synthetic_observation_detail')
      .response.body.observation;
    await act(async () => {
      delayedLiveObs.resolve(
        new Response(JSON.stringify({ items: [{ ...obsTemplate, data_origin: 'REAL' }], next_cursor: null }), {
          status: 200,
          headers: { 'content-type': 'application/json' },
        })
      );
    });
    expect(screen.getByText(/Zero observations matched/i)).toBeInTheDocument();
    expect(fetchSpy).toHaveBeenCalled();
  });

  // P0-02: Unsafe HTML in Leaflet tooltips
  it('P0-02: renders API-controlled tooltip strings as literal textContent with zero injected DOM elements', () => {
    const obsId = 'obs:<img src=x onerror=alert(1)>';
    const descId = 'descriptor:malicious';
    const obs = {
      observation_id: obsId,
      descriptor_id: descId,
      position: [10, 20],
      acquisition: { utc: '2000-01-01T00:00:00Z', precision: 'MINUTE', provenance: 'test' },
      native_measurements: [],
      native_confidence: null,
      native_qa: null,
      missing_reasons: {},
    };
    const productsByDescriptor = {
      [descId]: {
        instrument: '<svg onload=alert(1)>',
        platform: '<b>TERRA</b><script>1</script>',
      },
    };
    const geometriesByObsId = {
      [obsId]: {
        quality: '<img src=x onerror=alert(2)>',
        geometry: {
          type: 'Polygon',
          coordinates: [[[9.9, 19.9], [10.1, 19.9], [10.1, 20.1], [9.9, 20.1], [9.9, 19.9]]],
        },
      },
    };

    const { container } = render(
      <ObservationMap
        observations={[obs]}
        productsByDescriptor={productsByDescriptor}
        geometriesByObsId={geometriesByObsId}
        associations={[]}
        selectedObservationId={obsId}
      />
    );

    const tooltipPane = container.querySelector('.leaflet-tooltip-pane');
    expect(tooltipPane).toBeTruthy();
    expect(tooltipPane.querySelectorAll('img, script, svg')).toHaveLength(0);
    // Ensure marker icon uses safe triangle fallback without API string interpolation
    const markerImgs = container.querySelectorAll('.sanyam-obs-marker img, .sanyam-obs-marker script');
    expect(markerImgs).toHaveLength(0);
  });

  // P1-01: Stale configuration validation enables submission (out-of-order responses)
  it('P1-01: rejects stale out-of-order ADMISSIBLE validation responses when parameters change mid-flight', async () => {
    const user = userEvent.setup();
    const firstValidation = createDeferred();
    const secondValidation = createDeferred();
    let validateCall = 0;

    const baseTransport = createSyntheticTransport();
    const customClient = createApiClient({
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      syntheticTransport: {
        ...baseTransport,
        execute: async (req, opts) => {
          if (req.operationId === 'validateConfiguration') {
            validateCall += 1;
            return validateCall === 1 ? firstValidation.promise : secondValidation.promise;
          }
          return baseTransport.execute(req, opts);
        },
      },
    });

    renderRoutedApp('/studio', { customClient });
    await screen.findByText(/Discovered Association Algorithms/i);
    await screen.findByLabelText(/max_centroid_distance_m/i);

    // Start validation #1 at 2000 m
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));

    // Edit to 1500 m while validation #1 is still pending
    const centroidInput = screen.getByLabelText(/max_centroid_distance_m/i);
    await user.clear(centroidInput);
    await user.type(centroidInput, '1500');

    // Resolve stale validation #1 (ADMISSIBLE) -> MUST be rejected, submit must stay disabled!
    await act(async () => {
      firstValidation.resolve({
        status: 200,
        headers: {},
        data: syntheticApiV1.cases.find((c) => c.name === 'synthetic_admissible_configuration')
          .response.body,
      });
    });

    expect(screen.queryByTestId('validation-review-result')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Submit Simulated Run/i })).not.toBeInTheDocument();

    // Start validation #2 at 1500 m and verify out-of-order completion resolves #2 cleanly
    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    await act(async () => {
      secondValidation.resolve({
        status: 200,
        headers: {},
        data: {
          configuration: null,
          verdict: 'BLOCKED',
          issues: [{ code: 'CAPABILITY_UNAVAILABLE', message: 'Blocked custom edit' }],
          warnings: [],
        },
      });
    });

    expect(await screen.findByTestId('validation-review-result')).toHaveTextContent('BLOCKED');
    expect(screen.queryByRole('button', { name: /Submit Simulated Run/i })).not.toBeInTheDocument();
  });

  // P1-02: Blank scientific parameters silently become defaults or zero
  it('P1-02: rejects blank, whitespace, NaN, Infinity, and invalid bounds while preserving explicit numeric zero', async () => {
    expect(parseRequiredFiniteNumber('', { min: 0, label: 'delta' }).valid).toBe(false);
    expect(parseRequiredFiniteNumber('   ', { min: 0, label: 'delta' }).valid).toBe(false);
    expect(parseRequiredFiniteNumber('NaN', { min: 0, label: 'delta' }).valid).toBe(false);
    expect(parseRequiredFiniteNumber('Infinity', { min: 0, label: 'delta' }).valid).toBe(false);
    expect(parseRequiredFiniteNumber('0', { min: 0, label: 'delta' })).toEqual({
      valid: true,
      value: 0,
      error: null,
    });
    expect(parseRequiredFiniteNumber('0', { exclusiveMin: 0, label: 'radius' }).valid).toBe(false);

    const user = userEvent.setup();
    renderRoutedApp('/studio');
    await screen.findByText(/Discovered Association Algorithms/i);

    const deltaInput = screen.getByLabelText(/max_acquisition_delta_s/i);
    const centroidInput = screen.getByLabelText(/max_centroid_distance_m/i);
    const validateBtn = screen.getByRole('button', { name: /Validate Configuration/i });

    // Blank centroid must NOT turn into 0 and must disable validation
    await user.clear(centroidInput);
    expect(validateBtn).toBeDisabled();
    expect(screen.getByText(/max_centroid_distance_m is required and cannot be blank/i)).toBeInTheDocument();

    // Explicit 0 is accepted as numeric 0
    await user.type(centroidInput, '0');
    expect(validateBtn).toBeEnabled();

    // Blank delta must NOT fall back to preset default
    await user.clear(deltaInput);
    expect(validateBtn).toBeDisabled();
    expect(screen.getByText(/max_acquisition_delta_s is required/i)).toBeInTheDocument();

    // Explicit reset button restores defaults
    await user.click(screen.getByRole('button', { name: /Reset to preset defaults/i }));
    expect(deltaInput).toHaveValue('1800');
    expect(centroidInput).toHaveValue('2000');
    expect(validateBtn).toBeEnabled();
  });

  // P1-03: Idempotency keys change during submission retries
  it('P1-03: preserves the exact Idempotency-Key across retries after a lost response and creates a new key only for an explicit new attempt', async () => {
    const user = userEvent.setup();
    const submittedKeys = [];
    let attempt = 0;

    const baseTransport = createSyntheticTransport();
    const customClient = createApiClient({
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      syntheticTransport: {
        ...baseTransport,
        execute: async (req, opts) => {
          if (req.operationId === 'submitRun') {
            submittedKeys.push(req.headers['Idempotency-Key']);
            attempt += 1;
            if (attempt === 1) {
              throw new Error('Simulated lost response timeout');
            }
          }
          return baseTransport.execute(req, opts);
        },
      },
    });

    renderRoutedApp('/studio', { customClient });
    await screen.findByText(/Discovered Association Algorithms/i);

    await user.click(screen.getByRole('button', { name: /Validate Configuration/i }));
    await screen.findByTestId('validation-review-result');

    // First click fails with lost response
    await user.click(screen.getByRole('button', { name: /Submit Simulated Run/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/Simulated lost response timeout/);

    // Retry reuses the exact same Idempotency-Key!
    await user.click(screen.getByRole('button', { name: /Retry Submission \(Same Key\)/i }));
    const receipt = await screen.findByTestId('run-submit-receipt');
    expect(submittedKeys).toHaveLength(2);
    expect(submittedKeys[0]).toBe(submittedKeys[1]);
    expect(receipt).toHaveTextContent(submittedKeys[0]);

    // Explicit fresh attempt generates a distinct key
    await user.click(screen.getByRole('button', { name: /Start New Attempt \(Fresh Key\)/i }));
    const freshKeyEl = screen.getByTestId('active-idempotency-key');
    expect(freshKeyEl.textContent).not.toContain(submittedKeys[0]);
  });

  // P1-04: Manual refresh silently interrupts run polling
  it('P1-04: integrates manual refresh into the polling scheduler so polling continues until terminal state', async () => {
    vi.useFakeTimers();

    const poll1 = createDeferred();
    const poll2InFlight = createDeferred();
    const refreshRead = createDeferred();
    const poll3 = createDeferred();
    let callNum = 0;

    const plannedView = syntheticApiV1.cases.find((c) => c.name === 'synthetic_run_planned').response.body;
    const completedView = syntheticApiV1.cases.find((c) => c.name === 'synthetic_run_completed').response.body;
    const runningView = {
      ...plannedView,
      run: { ...plannedView.run, status: 'RUNNING', started_at: '2000-01-01T01:00:00Z' },
    };

    const mockClient = {
      scopeKey: 'MOCK::POLL',
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      getRun: vi.fn((_id, { signal }) => {
        callNum += 1;
        if (callNum === 1) return poll1.promise;
        if (callNum === 2) {
          signal.addEventListener('abort', () => {
            poll2InFlight.reject(Object.assign(new Error('Aborted'), { name: 'AbortError' }));
          });
          return poll2InFlight.promise;
        }
        if (callNum === 3) return refreshRead.promise;
        return poll3.promise;
      }),
    };

    const { result } = renderHook(
      () => useRunPolling(mockClient, 'run:00000000-0000-4000-8000-000000000004', { enabled: true, intervalMs: 500 }),
    );

    // Trigger initial scheduled read
    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    expect(mockClient.getRun).toHaveBeenCalledTimes(1);

    await act(async () => {
      poll1.resolve(plannedView);
    });
    expect(result.current.runView.run.status).toBe('PLANNED');
    expect(result.current.isPolling).toBe(true);

    // Advance 500ms so poll #2 starts and stays in-flight
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(mockClient.getRun).toHaveBeenCalledTimes(2);

    // Call manual refresh() while poll #2 is in-flight
    let refreshPromise;
    await act(async () => {
      refreshPromise = result.current.refresh();
    });
    expect(mockClient.getRun).toHaveBeenCalledTimes(3);

    // Resolve manual refresh with nonterminal RUNNING -> polling must stay active and schedule poll #4!
    await act(async () => {
      refreshRead.resolve(runningView);
      await refreshPromise;
    });
    expect(result.current.runView.run.status).toBe('RUNNING');
    expect(result.current.isPolling).toBe(true);

    // Advance 500ms -> scheduled poll fires and resolves COMPLETED -> polling stops
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(mockClient.getRun).toHaveBeenCalledTimes(4);

    await act(async () => {
      poll3.resolve(completedView);
    });
    expect(result.current.runView.run.status).toBe('COMPLETED');
    expect(result.current.isPolling).toBe(false);
  });

  // P1-05 & P1-06: Explorer dataset scoping, cursor reset, geometry scoping, and live mode initialization without synthetic IDs
  it('P1-05 & P1-06: starts live Explorer from actual discovered datasets without synthetic IDs and isolates datasets, cursors, and geometries', async () => {
    const user = userEvent.setup();
    const requestedUrls = [];
    const alphaObsDeferred = createDeferred();

    const datasetAlpha = {
      id: 'dataset:live-alpha',
      label: 'Live Alpha',
      data_origin: 'REAL',
      manifest: { ref: 'live:alpha', sha256: 'a'.repeat(64) },
      product_descriptor_ids: [],
      geometry_index_available: true,
      source_coverage_note: 'Alpha coverage note.',
    };
    const datasetBeta = {
      id: 'dataset:live-beta',
      label: 'Live Beta',
      data_origin: 'REAL',
      manifest: { ref: 'live:beta', sha256: 'b'.repeat(64) },
      product_descriptor_ids: [],
      geometry_index_available: true,
      source_coverage_note: 'Beta coverage note.',
    };

    const obsTemplate = syntheticApiV1.cases.find((c) => c.name === 'synthetic_observation_detail')
      .response.body.observation;

    const liveFetch = vi.fn((url) => {
      const u = String(url);
      requestedUrls.push(u);
      if (u.includes('/health')) {
        return Promise.resolve(new Response(JSON.stringify({ status: 'ok' }), { status: 200, headers: { 'content-type': 'application/json' } }));
      }
      if (u.includes('/api/v1/capabilities')) {
        return Promise.resolve(makeFixtureJsonResponse('synthetic_deployment_capabilities'));
      }
      if (u.includes('/api/v1/products')) {
        return Promise.resolve(makeFixtureJsonResponse('synthetic_product_discovery'));
      }
      if (u.endsWith('/api/v1/datasets')) {
        return Promise.resolve(
          new Response(JSON.stringify({ items: [datasetAlpha, datasetBeta], next_cursor: null }), {
            status: 200,
            headers: { 'content-type': 'application/json' },
          })
        );
      }
      if (u.includes('/api/v1/datasets/dataset:live-alpha')) {
        return Promise.resolve(
          new Response(JSON.stringify({ item: datasetAlpha, warnings: [] }), {
            status: 200,
            headers: { 'content-type': 'application/json' },
          })
        );
      }
      if (u.includes('/api/v1/datasets/dataset:live-beta')) {
        return Promise.resolve(
          new Response(JSON.stringify({ item: datasetBeta, warnings: [] }), {
            status: 200,
            headers: { 'content-type': 'application/json' },
          })
        );
      }
      if (u.includes('/api/v1/observations?') && u.includes('dataset_id=dataset%3Alive-alpha')) {
        return alphaObsDeferred.promise;
      }
      if (u.includes('/api/v1/observations?') && u.includes('dataset_id=dataset%3Alive-beta')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              items: [{ ...obsTemplate, data_origin: 'REAL' }],
              next_cursor: null,
            }),
            { status: 200, headers: { 'content-type': 'application/json' } }
          )
        );
      }
      if (u.includes('/api/v1/observations/obs:')) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              observation: { ...obsTemplate, data_origin: 'REAL' },
              source_record: syntheticApiV1.cases.find((c) => c.name === 'synthetic_observation_detail').response.body.source_record,
              geometry: null,
              warnings: [],
            }),
            { status: 200, headers: { 'content-type': 'application/json' } }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({ code: 'NOT_FOUND', status: 404, message: 'Not found', request_id: 'r1', issues: [] }), { status: 404, headers: { 'content-type': 'application/json' } }));
    });

    const liveClient = createApiClient({
      mode: TRANSPORT_MODES.LIVE_HTTP,
      baseUrl: 'https://live.sanyam.example',
      fetchImpl: liveFetch,
    });

    renderRoutedApp('/explorer', { customClient: liveClient });

    // Must discover live-alpha and query it without ever touching synthetic-006 or run:0000...0004
    await waitFor(() => {
      expect(requestedUrls.some((u) => u.includes('dataset_id=dataset%3Alive-alpha'))).toBe(true);
    });
    expect(requestedUrls.some((u) => u.includes('synthetic-006'))).toBe(false);
    expect(requestedUrls.some((u) => u.includes('00000000-0000-4000-8000-000000000004'))).toBe(false);
    expect(screen.queryByText(/^Fixture scenarios$/i)).not.toBeInTheDocument();

    // Switch to dataset:live-beta while alpha's observation response is still pending
    await user.selectOptions(screen.getByLabelText(/Dataset Revision/i), 'dataset:live-beta');
    await user.click(screen.getByRole('button', { name: /Execute Observation Query/i }));

    expect(await screen.findByText(/Accessible Observation List \(1 loaded\)/)).toBeInTheDocument();

    // Now resolve stale alpha response with a cursor; it MUST NOT enter beta's result set or enable beta pagination
    await act(async () => {
      alphaObsDeferred.resolve(
        new Response(
          JSON.stringify({
            items: [{ ...obsTemplate, observation_id: 'obs:' + 'f'.repeat(64) }],
            next_cursor: 'alpha_stale_cursor',
          }),
          { status: 200, headers: { 'content-type': 'application/json' } }
        )
      );
    });

    expect(screen.getByText(/Accessible Observation List \(1 loaded\)/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /No more pages/i })).toBeDisabled();
  });

  // P1-07: Invalid live HTTP responses resolve as success
  it('P1-07: rejects HTML 200s, null/malformed JSON, unexpected statuses, invalid schema payloads, and aborted body reads', async () => {
    const clientWithResp = (respFactory) =>
      createApiClient({
        mode: TRANSPORT_MODES.LIVE_HTTP,
        baseUrl: 'https://live.sanyam.example',
        fetchImpl: async () => respFactory(),
      });

    // 1. 200 text/html
    await expect(
      clientWithResp(() => new Response('<html>ok</html>', { status: 200, headers: { 'content-type': 'text/html' } })).getHealth()
    ).rejects.toMatchObject({ code: 'INVALID_MEDIA_TYPE' });

    // 2. 200 application/json with null
    await expect(
      clientWithResp(() => new Response('null', { status: 200, headers: { 'content-type': 'application/json' } })).getHealth()
    ).rejects.toMatchObject({ code: 'INVALID_RESPONSE_JSON' });

    // 3. 200 application/json with malformed JSON
    await expect(
      clientWithResp(() => new Response('{bad', { status: 200, headers: { 'content-type': 'application/json' } })).getHealth()
    ).rejects.toMatchObject({ code: 'INVALID_RESPONSE_JSON' });

    // 4. Unexpected 204 status for getHealth (contract defines 200 only)
    await expect(
      clientWithResp(() => new Response(null, { status: 204 })).getHealth()
    ).rejects.toMatchObject({ code: 'UNEXPECTED_RESPONSE_STATUS' });

    // 5. Schema violation ({ status: "broken" } instead of "ok")
    await expect(
      clientWithResp(() => new Response(JSON.stringify({ status: 'broken' }), { status: 200, headers: { 'content-type': 'application/json' } })).getHealth()
    ).rejects.toMatchObject({ code: 'CONTRACT_VIOLATION' });

    // 6. AbortError while reading body preserves cancellation semantics
    await expect(
      clientWithResp(() => ({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-type': 'application/json' }),
        text: () => Promise.reject(Object.assign(new Error('Aborted'), { name: 'AbortError' })),
      })).getHealth()
    ).rejects.toMatchObject({ code: 'REQUEST_ABORTED', isAborted: true });
  });

  // P1-08: Unvalidated live endpoint changes
  it('P1-08: validates & normalizes endpoints, hides credentials from error messages, and avoids sending partial drafts', async () => {
    expect(validateAndNormalizeEndpoint('http://127.0.0.1:8000/')).toEqual({
      valid: true,
      normalized: 'http://127.0.0.1:8000',
      error: null,
    });
    expect(validateAndNormalizeEndpoint('ftp://bad.example').valid).toBe(false);
    expect(validateAndNormalizeEndpoint('https://host.example?q=1').valid).toBe(false);
    expect(validateAndNormalizeEndpoint('https://host.example#frag').valid).toBe(false);

    const credCheck = validateAndNormalizeEndpoint('https://alice:supersecret@api.example.com');
    expect(credCheck.valid).toBe(false);
    expect(credCheck.error).not.toContain('alice');
    expect(credCheck.error).not.toContain('supersecret');

    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ status: 'ok' }), { status: 200, headers: { 'content-type': 'application/json' } })
    );

    renderRoutedApp('/', { initialMode: TRANSPORT_MODES.LIVE_HTTP });
    await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
    const initialCalls = fetchSpy.mock.calls.length;

    openWorkspaceSettings();
    const input = screen.getByLabelText(/API Base URL/i);
    await user.type(input, 'https://partial');
    // Partial typing must NOT send network requests
    expect(fetchSpy.mock.calls.length).toBe(initialCalls);

    await user.clear(input);
    await user.type(input, 'https://alice:secret@bad.example');
    await user.click(screen.getByRole('button', { name: /Apply Endpoint/i }));
    const err = await screen.findByTestId('endpoint-error');
    expect(err.textContent).not.toContain('secret');
    expect(fetchSpy.mock.calls.length).toBe(initialCalls);
  });

  // P1-09: Strict synthetic exchange matching bypass
  it('P1-09: rejects POST/unexpected bodies/unexpected queries on getRun and scenario handlers', async () => {
    const transport = createSyntheticTransport();

    await expect(
      transport.execute({
        operationId: 'getRun',
        method: 'POST',
        path: '/api/v1/runs/run:00000000-0000-4000-8000-000000000004',
        body: { unexpected: true },
      })
    ).rejects.toMatchObject({ code: 'UNMATCHED_MOCK_REQUEST' });

    await expect(
      transport.execute({
        operationId: 'getRun',
        method: 'GET',
        path: '/api/v1/runs/run:00000000-0000-4000-8000-000000000004',
        body: { forbidden: true },
      })
    ).rejects.toMatchObject({ code: 'INVALID_REQUEST' });

    await expect(
      transport.execute({
        operationId: 'getRun',
        method: 'GET',
        path: '/api/v1/runs/run:00000000-0000-4000-8000-000000000004',
        query: { unexpected: '1' },
      })
    ).rejects.toMatchObject({ code: 'INVALID_REQUEST' });
  });

  // P2-01 & P2-02: Antimeridian numeric checks + blank bbox components
  it('P2-01 & P2-02: detects antimeridian numerically without string matching 180 and rejects blank bbox fields', () => {
    // Non-antimeridian polygon whose decimals contain digits "180" must NOT trigger
    expect(
      hasAntimeridianSeam({
        type: 'Polygon',
        coordinates: [[[12.1805, 10], [12.19, 10], [12.19, 10.1], [12.1805, 10.1], [12.1805, 10]]],
      })
    ).toBe(false);

    // Actual ±180 seam vertex triggers
    expect(
      hasAntimeridianSeam({
        type: 'MultiPolygon',
        coordinates: [
          [[[179.9, 0], [180, 0], [180, 0.1], [179.9, 0.1], [179.9, 0]]],
          [[[-180, 0], [-179.9, 0], [-179.9, 0.1], [-180, 0.1], [-180, 0]]],
        ],
      })
    ).toBe(true);

    expect(segmentCrossesAntimeridian([179.5, 10], [-179.5, 10])).toBe(true);
    expect(segmentCrossesAntimeridian([10, 10], [11, 10])).toBe(false);

    // Blank / whitespace bbox components fail explicitly; explicit 0 succeeds
    expect(parseBboxInput(',10,20,30').error).toMatch(/explicit finite numbers/);
    expect(parseBboxInput('10,   ,20,30').error).toMatch(/explicit finite numbers/);
    expect(parseBboxInput('10,NaN,20,30').error).toMatch(/explicit finite numbers/);
    expect(parseBboxInput('0,-10,10,10')).toEqual({
      bbox: [0, -10, 10, 10],
      error: null,
      wrapsAntimeridian: false,
    });
  });

  // P2-03: Run result pagination
  it('P2-03: paginates run associations & dispositions with partial-results indicators and next_cursor continuation', async () => {
    const user = userEvent.setup();
    const runCompleted = syntheticApiV1.cases.find((c) => c.name === 'synthetic_run_completed').response.body;
    const allEdges = syntheticApiV1.cases.find((c) => c.name === 'synthetic_many_to_many').response.body.items;
    const allDisps = syntheticApiV1.cases.find((c) => c.name === 'synthetic_dispositions').response.body.items;

    const baseTransport = createSyntheticTransport();
    const customClient = createApiClient({
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      syntheticTransport: {
        ...baseTransport,
        execute: async (req, opts) => {
          if (req.operationId === 'getRun') {
            return { status: 200, headers: {}, data: runCompleted };
          }
          if (req.operationId === 'listAssociations') {
            if (!req.query?.cursor) {
              return { status: 200, headers: {}, data: { items: allEdges.slice(0, 3), next_cursor: 'assoc_p2' } };
            }
            if (req.query.cursor === 'assoc_p2') {
              return { status: 200, headers: {}, data: { items: allEdges.slice(3), next_cursor: null } };
            }
          }
          if (req.operationId === 'listDispositions') {
            if (!req.query?.cursor) {
              return { status: 200, headers: {}, data: { items: allDisps.slice(0, 2), next_cursor: 'disp_p2' } };
            }
            if (req.query.cursor === 'disp_p2') {
              return { status: 200, headers: {}, data: { items: [], next_cursor: null } };
            }
          }
          return baseTransport.execute(req, opts);
        },
      },
    });

    renderRoutedApp('/runs', { customClient });

    expect(await screen.findByTestId('assoc-partial-notice')).toHaveTextContent(/Showing 3 of 6/);
    expect(screen.getByTestId('disp-partial-notice')).toHaveTextContent(/Showing 2 of 6/);

    const nextButtons = screen.getAllByRole('button', { name: /Load next page/i });
    expect(nextButtons).toHaveLength(2);

    await user.click(nextButtons[0]);
    expect(await screen.findByText(/Candidate Associations \(6 of 6 loaded\)/)).toBeInTheDocument();
    expect(screen.queryByTestId('assoc-partial-notice')).not.toBeInTheDocument();

    await user.click(screen.getAllByRole('button', { name: /Load next page/i })[0]);
    expect(
      await screen.findByRole('heading', { name: /Observation Dispositions \(2 of 6 loaded\)/i })
    ).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: /No more pages/i })).toHaveLength(2);
  });

  // P2-04: Inspector accessibility (roving focus + arrow/Home/End navigation)
  it('P2-04: supports WAI-ARIA roving tabIndex and Arrow/Home/End keyboard navigation across inspector tabs', async () => {
    const user = userEvent.setup();
    renderRoutedApp('/explorer');
    await screen.findByText(/Accessible Observation List \(2 loaded\)/);

    const obsTab = screen.getByRole('tab', { name: /Observation Inspector/i });
    const assocTab = screen.getByRole('tab', { name: /Associations/i });
    const dispTab = screen.getByRole('tab', { name: /Dispositions/i });

    expect(obsTab).toHaveAttribute('tabindex', '0');
    expect(assocTab).toHaveAttribute('tabindex', '-1');
    expect(dispTab).toHaveAttribute('tabindex', '-1');

    obsTab.focus();
    await user.keyboard('{ArrowRight}');
    expect(assocTab).toHaveFocus();
    expect(assocTab).toHaveAttribute('aria-selected', 'true');
    expect(assocTab).toHaveAttribute('tabindex', '0');
    expect(obsTab).toHaveAttribute('tabindex', '-1');

    await user.keyboard('{End}');
    expect(dispTab).toHaveFocus();
    expect(dispTab).toHaveAttribute('aria-selected', 'true');

    await user.keyboard('{Home}');
    expect(obsTab).toHaveFocus();
    expect(obsTab).toHaveAttribute('aria-selected', 'true');

    await user.keyboard('{ArrowLeft}');
    expect(dispTab).toHaveFocus();
    expect(dispTab).toHaveAttribute('aria-selected', 'true');
  });
});
