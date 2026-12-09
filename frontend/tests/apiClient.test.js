import { describe, expect, it, vi } from 'vitest';
import {
  createApiClient,
  createLatestRequestGuard,
  TRANSPORT_MODES,
} from '@/services/apiClient.js';
import { ApiClientError, isAbortError } from '@/services/apiErrors.js';
import { buildQueryString, OPERATIONS } from '@/services/operations.js';
import { createSyntheticTransport } from '@/services/syntheticTransport.js';
import { FRONTEND_SCENARIO_IDS } from '@mocks/frontendSyntheticScenarios.js';

describe('Unified API client and synthetic transport', () => {
  it('encodes bbox and native_confidence query parameters per OpenAPI specification', () => {
    const qs = buildQueryString(OPERATIONS.listObservations.queryParams, {
      dataset_id: 'dataset:synthetic-006',
      bbox: [179, -1, -179, 1],
      native_confidence: {
        descriptor_id: 'descriptor:3257d997e40cefb08f26cabc7c0d18ac8910389fd8079c0eb1db1f8c1b8def10',
        scheme: 'fixture-modis',
        operator: 'AT_LEAST',
        value: 20,
      },
    });
    expect(qs).toContain('dataset_id=dataset%3Asynthetic-006');
    expect(qs).toContain('bbox=179,-1,-179,1');
    expect(qs).toContain('native_confidence=%7B%22descriptor_id%22');
  });

  it('supports cursor continuation across all 3 synthetic observation pages', async () => {
    const client = createApiClient({ mode: TRANSPORT_MODES.SYNTHETIC_MOCK });
    const baseQuery = {
      dataset_id: 'dataset:synthetic-006',
      limit: 2,
      acquired_from: '2000-01-01T00:00:00Z',
      acquired_to: '2000-01-01T00:01:00Z',
    };

    const page1 = await client.listObservations(baseQuery);
    expect(page1.items).toHaveLength(2);
    expect(page1.next_cursor).toBe('synthetic_page_two');

    const page2 = await client.listObservations({ ...baseQuery, cursor: page1.next_cursor });
    expect(page2.items).toHaveLength(2);
    expect(page2.next_cursor).toBe('synthetic_page_three');

    const page3 = await client.listObservations({ ...baseQuery, cursor: page2.next_cursor });
    expect(page3.items).toHaveLength(1);
    expect(page3.next_cursor).toBeNull();
  });

  it('fails explicitly on unmatched mock requests without fabricating responses', async () => {
    const client = createApiClient({ mode: TRANSPORT_MODES.SYNTHETIC_MOCK });

    await expect(
      client.listObservations({
        dataset_id: 'dataset:synthetic-006',
        instrument: 'MODIS',
      })
    ).rejects.toMatchObject({
      name: 'ApiClientError',
      status: 404,
      code: 'UNMATCHED_MOCK_REQUEST',
      isUnmatchedMock: true,
    });
  });

  it('never silently falls back from LIVE_HTTP mode to synthetic mock data on network or HTTP failure', async () => {
    const failingFetch = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'));
    const client = createApiClient({
      mode: TRANSPORT_MODES.LIVE_HTTP,
      baseUrl: 'http://127.0.0.1:9999',
      fetchImpl: failingFetch,
    });

    expect(client.isSynthetic).toBe(false);
    await expect(client.getHealth()).rejects.toMatchObject({
      code: 'LIVE_NETWORK_ERROR',
      isNetworkError: true,
    });
    expect(failingFetch).toHaveBeenCalledTimes(1);

    const problemFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          code: 'TEMPORARY_LIMITATION',
          status: 503,
          message: 'Backend busy',
          request_id: 'req-live-1',
          issues: [],
        }),
        {
          status: 503,
          headers: { 'content-type': 'application/json', 'retry-after': '12' },
        }
      )
    );
    const liveClient = createApiClient({
      mode: TRANSPORT_MODES.LIVE_HTTP,
      baseUrl: 'http://127.0.0.1:8000',
      fetchImpl: problemFetch,
    });

    await expect(liveClient.getCapabilities()).rejects.toMatchObject({
      status: 503,
      code: 'TEMPORARY_LIMITATION',
      retryAfter: 12,
    });
  });

  it('supports request cancellation via AbortController and stale-response guarding', async () => {
    const transport = createSyntheticTransport({ simulatedDelayMs: 40 });
    const client = createApiClient({
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      syntheticTransport: transport,
    });
    const controller = new AbortController();

    const promise = client.getHealth({ signal: controller.signal });
    controller.abort();

    try {
      await promise;
      expect.unreachable('Expected aborted request to reject');
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
      expect(isAbortError(err)).toBe(true);
    }

    const guard = createLatestRequestGuard();
    const first = guard.next();
    const second = guard.next();
    expect(first.signal.aborted).toBe(true);
    expect(first.isCurrent(first.seq)).toBe(false);
    expect(second.isCurrent(second.seq)).toBe(true);
    guard.abort();
    expect(second.isCurrent(second.seq)).toBe(false);
  });

  it('enforces idempotency replay and conflict, and transitions PLANNED -> RUNNING -> COMPLETED in polling scenario', async () => {
    const transport = createSyntheticTransport({
      initialScenario: FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE,
    });
    const client = createApiClient({
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      syntheticTransport: transport,
    });

    const presets = await client.listPresets();
    const baselineConfig = presets.items.find((p) => p.id === 'baseline-experimental-1').configuration;

    const receipt1 = await client.submitRun(
      { dataset_id: 'dataset:synthetic-006', configuration: baselineConfig },
      'synthetic-run-key-01'
    );
    expect(receipt1.status).toBe('PLANNED');
    expect(receipt1.location).toBe('/api/v1/runs/run:00000000-0000-4000-8000-000000000004');

    // Same key + same body replays receipt
    const receiptReplay = await client.submitRun(
      { dataset_id: 'dataset:synthetic-006', configuration: baselineConfig },
      'synthetic-run-key-01'
    );
    expect(receiptReplay.run_id).toBe(receipt1.run_id);

    // Same key + different body raises 409 IDEMPOTENCY_CONFLICT
    await expect(
      client.submitRun(
        {
          dataset_id: 'dataset:synthetic-006',
          configuration: { ...baselineConfig, max_acquisition_delta_s: 900 },
        },
        'synthetic-run-key-01'
      )
    ).rejects.toMatchObject({ status: 409, code: 'IDEMPOTENCY_CONFLICT' });

    // Polling progression: PLANNED -> RUNNING -> COMPLETED
    const poll1 = await client.getRun(receipt1.run_id);
    expect(poll1.run.status).toBe('PLANNED');
    expect(poll1.summary).toBeNull();
    await expect(client.listAssociations(receipt1.run_id)).rejects.toMatchObject({
      status: 409,
      code: 'RESULTS_NOT_READY',
    });

    const poll2 = await client.getRun(receipt1.run_id);
    expect(poll2.run.status).toBe('RUNNING');
    expect(poll2.summary).toBeNull();

    const poll3 = await client.getRun(receipt1.run_id);
    expect(poll3.run.status).toBe('COMPLETED');
    expect(poll3.summary).toEqual({
      association_count: 6,
      eligible_association_count: 4,
      disposition_count: 6,
      unmatched_observation_count: 1,
      unevaluated_observation_count: 1,
    });

    const edges = await client.listAssociations(receipt1.run_id);
    expect(edges.items).toHaveLength(6);
    const dispositions = await client.listDispositions(receipt1.run_id);
    expect(dispositions.items).toHaveLength(6);
    const evidence = await client.listEvidence(receipt1.run_id);
    expect(evidence.items).toHaveLength(1);
    const exportsMeta = await client.listExports(receipt1.run_id);
    expect(exportsMeta.items).toHaveLength(2);
  });
});
