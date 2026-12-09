import { describe, expect, it } from 'vitest';
import syntheticApiV1 from '@contracts/examples/synthetic_api_v1.json';
import { createApiClient, TRANSPORT_MODES } from '@/services/apiClient.js';

function cleanObject(obj = {}) {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v !== undefined && v !== null && v !== '') {
      out[k] = v;
    }
  }
  return out;
}

function stableStringify(val) {
  if (val === null || typeof val !== 'object') return JSON.stringify(val);
  if (Array.isArray(val)) return `[${val.map(stableStringify).join(',')}]`;
  const keys = Object.keys(val).sort();
  return `{${keys.map((k) => `${JSON.stringify(k)}:${stableStringify(val[k])}`).join(',')}}`;
}

function createFixtureHttpFetch(caseName) {
  const ex = syntheticApiV1.cases.find((c) => c.name === caseName);
  if (!ex) throw new Error(`Unknown fixture case: ${caseName}`);

  return async (url, init) => {
    expect(init.credentials).toBe('omit');
    expect(init.redirect).toBe('error');
    expect(init.method).toBe(ex.request.method);

    const parsedUrl = new URL(url);
    expect(decodeURIComponent(parsedUrl.pathname)).toBe(ex.request.path);

    const expectedQuery = cleanObject(ex.request.query || {});
    const actualQuery = {};
    for (const [k, v] of parsedUrl.searchParams.entries()) {
      if (k === 'bbox') {
        actualQuery[k] = v.split(',').map(Number);
      } else if (k === 'limit') {
        actualQuery[k] = Number(v);
      } else if (k === 'native_confidence') {
        actualQuery[k] = JSON.parse(v);
      } else {
        actualQuery[k] = v;
      }
    }
    expect(stableStringify(actualQuery)).toBe(stableStringify(expectedQuery));

    if ('body' in ex.request) {
      expect(stableStringify(JSON.parse(init.body))).toBe(stableStringify(ex.request.body));
    }
    if (ex.request.headers) {
      for (const [hk, hv] of Object.entries(ex.request.headers)) {
        expect(init.headers[hk]).toBe(hv);
      }
    }

    const headers = new Headers({ 'content-type': 'application/json' });
    if (ex.response.headers) {
      for (const [hk, hv] of Object.entries(ex.response.headers)) {
        headers.set(hk, hv);
      }
    }

    return new Response(JSON.stringify(ex.response.body), {
      status: ex.response.status,
      headers,
    });
  };
}

describe('All 16 public API wrappers over mocked LIVE_HTTP against all 26 synthetic_api_v1.json exchanges', () => {
  it('exercises all 16 P0 wrapper methods and all 26 exchanges through executeLiveHttp', async () => {
    const clientFor = (name) =>
      createApiClient({
        mode: TRANSPORT_MODES.LIVE_HTTP,
        baseUrl: 'https://api.sanyam.example',
        fetchImpl: createFixtureHttpFetch(name),
      });

    // 1. getHealth
    expect(await clientFor('synthetic_process_liveness').getHealth()).toEqual({ status: 'ok' });

    // 2. getCapabilities
    const caps = await clientFor('synthetic_deployment_capabilities').getCapabilities();
    expect(caps.environment).toBe('SYNTHETIC_MOCK');

    // 3. listProducts
    const products = await clientFor('synthetic_product_discovery').listProducts();
    expect(products.items).toHaveLength(2);

    // 4. listDatasets
    const datasets = await clientFor('synthetic_dataset_discovery').listDatasets();
    expect(datasets.items[0].id).toBe('dataset:synthetic-006');

    // 5. getDataset
    const dsDetail = await clientFor('synthetic_dataset_detail').getDataset('dataset:synthetic-006');
    expect(dsDetail.warnings[0].code).toBe('COVERAGE_UNKNOWN');

    // 6-9 + 26. listObservations (3 paginated pages, empty bbox, 422 unsupported filter)
    const obsQuery = {
      dataset_id: 'dataset:synthetic-006',
      limit: 2,
      acquired_from: '2000-01-01T00:00:00Z',
      acquired_to: '2000-01-01T00:01:00Z',
    };
    const p1 = await clientFor('synthetic_observations_first_page').listObservations(obsQuery);
    expect(p1.next_cursor).toBe('synthetic_page_two');

    const p2 = await clientFor('synthetic_observations_continued').listObservations({
      ...obsQuery,
      cursor: 'synthetic_page_two',
    });
    expect(p2.next_cursor).toBe('synthetic_page_three');

    const p3 = await clientFor('synthetic_observations_last_page').listObservations({
      ...obsQuery,
      cursor: 'synthetic_page_three',
    });
    expect(p3.next_cursor).toBeNull();

    const emptyPage = await clientFor('synthetic_empty_filtered_page').listObservations({
      dataset_id: 'dataset:synthetic-006',
      bbox: [179, -1, -179, 1],
    });
    expect(emptyPage.items).toEqual([]);

    await expect(
      clientFor('synthetic_unsupported_native_confidence_filter').listObservations(
        syntheticApiV1.cases.find((c) => c.name === 'synthetic_unsupported_native_confidence_filter')
          .request.query
      )
    ).rejects.toMatchObject({ status: 422, code: 'UNSUPPORTED_FILTER' });

    // 10. getObservation
    const obsDetail = await clientFor('synthetic_observation_detail').getObservation(
      'obs:b04f98891f368a1b370b7cdf2a71346d909d90b06f057f5859bf105c71ab6d21',
      'dataset:synthetic-006'
    );
    expect(obsDetail.geometry.quality).toBe('POINT_ONLY');

    // 11. listAlgorithms
    const algos = await clientFor('synthetic_algorithms').listAlgorithms();
    expect(algos.items).toHaveLength(2);

    // 12. listPresets
    const presets = await clientFor('synthetic_presets').listPresets();
    expect(presets.items).toHaveLength(2);

    // 13-15. validateConfiguration (ADMISSIBLE, INCOMPATIBLE, BLOCKED)
    for (const name of [
      'synthetic_admissible_configuration',
      'synthetic_incompatible_configuration',
      'synthetic_unavailable_footprint',
    ]) {
      const ex = syntheticApiV1.cases.find((c) => c.name === name);
      const review = await clientFor(name).validateConfiguration(ex.request.body);
      expect(review.verdict).toBe(ex.response.body.verdict);
    }

    // 16, 17, 25. submitRun (202 PLANNED, 409 CAPABILITY_UNAVAILABLE, 422 CONFIG_ID_MISMATCH)
    const runAccepted = syntheticApiV1.cases.find((c) => c.name === 'synthetic_run_accepted');
    const receipt = await clientFor('synthetic_run_accepted').submitRun(
      runAccepted.request.body,
      runAccepted.request.headers['Idempotency-Key']
    );
    expect(receipt.status).toBe('PLANNED');
    expect(receipt.location).toBe('/api/v1/runs/run:00000000-0000-4000-8000-000000000004');

    const runBlocked = syntheticApiV1.cases.find((c) => c.name === 'synthetic_run_blocked');
    await expect(
      clientFor('synthetic_run_blocked').submitRun(
        runBlocked.request.body,
        runBlocked.request.headers['Idempotency-Key']
      )
    ).rejects.toMatchObject({ status: 409, code: 'CAPABILITY_UNAVAILABLE' });

    const runMismatch = syntheticApiV1.cases.find((c) => c.name === 'synthetic_configuration_id_mismatch');
    await expect(
      clientFor('synthetic_configuration_id_mismatch').submitRun(
        runMismatch.request.body,
        runMismatch.request.headers['Idempotency-Key']
      )
    ).rejects.toMatchObject({ status: 422, code: 'CONFIG_ID_MISMATCH' });

    // 18-19. getRun (PLANNED, COMPLETED)
    const runId = 'run:00000000-0000-4000-8000-000000000004';
    expect((await clientFor('synthetic_run_planned').getRun(runId)).run.status).toBe('PLANNED');
    expect((await clientFor('synthetic_run_completed').getRun(runId)).run.status).toBe('COMPLETED');

    // 20-21. listAssociations (409 RESULTS_NOT_READY, 200 many-to-many)
    await expect(clientFor('synthetic_results_pending').listAssociations(runId)).rejects.toMatchObject({
      status: 409,
      code: 'RESULTS_NOT_READY',
    });
    expect((await clientFor('synthetic_many_to_many').listAssociations(runId)).items).toHaveLength(6);

    // 22. listDispositions
    expect((await clientFor('synthetic_dispositions').listDispositions(runId)).items).toHaveLength(6);

    // 23. listEvidence
    expect((await clientFor('synthetic_manifest_metadata').listEvidence(runId)).items).toHaveLength(1);

    // 24. listExports
    expect((await clientFor('synthetic_export_metadata').listExports(runId)).items).toHaveLength(2);
  });
});
