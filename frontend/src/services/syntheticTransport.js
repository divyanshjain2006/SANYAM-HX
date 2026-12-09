import syntheticApiV1 from '@contracts/examples/synthetic_api_v1.json';
import {
  FRONTEND_SCENARIO_IDS,
  FRONTEND_SYNTHETIC_503_PROBLEM,
  FRONTEND_SYNTHETIC_RUN_VIEWS,
} from '@mocks/frontendSyntheticScenarios.js';
import { ApiClientError, toProblemError } from './apiErrors.js';
import { matchesRequestBody } from './contractValidator.js';
import { OPERATIONS } from './operations.js';

const IDEMPOTENCY_PATTERN = /^[A-Za-z0-9._~-]{16,128}$/;

function stableNormalize(value) {
  if (value === null || typeof value !== 'object') return value;
  if (Array.isArray(value)) return value.map(stableNormalize);
  return Object.fromEntries(Object.keys(value).sort().map((key) => [
    key, stableNormalize(value[key]),
  ]));
}

function deepEqual(a, b) {
  return JSON.stringify(stableNormalize(a)) === JSON.stringify(stableNormalize(b));
}

function normalizeHeaders(headers) {
  return Object.fromEntries(Object.entries(headers).map(([name, value]) => [
    name.toLowerCase(), value,
  ]));
}

function clone(data) {
  return JSON.parse(JSON.stringify(data));
}

function pathMatchesTemplate(path, template) {
  const regexStr = `^${template
    .replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    .replace(/\\\{[^}]+\\\}/g, '[^/]+')}$`;
  return new RegExp(regexStr).test(path);
}

function delayWithAbort(ms, signal) {
  if (signal?.aborted) {
    return Promise.reject(
      new ApiClientError({
        message: 'Request aborted.',
        code: 'REQUEST_ABORTED',
        isAborted: true,
      })
    );
  }
  if (!ms || ms <= 0) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(
        new ApiClientError({
          message: 'Request aborted.',
          code: 'REQUEST_ABORTED',
          isAborted: true,
        })
      );
    };
    signal?.addEventListener('abort', onAbort, { once: true });
  });
}

function indexAuthoritativeCases() {
  const byName = new Map();
  for (const ex of syntheticApiV1.cases) {
    byName.set(ex.name, ex);
  }
  return { cases: syntheticApiV1.cases, byName };
}

const { cases: AUTHORITATIVE_CASES, byName: CASES_BY_NAME } = indexAuthoritativeCases();

function evaluateSyntheticPresetReview(body) {
  const selection = body?.selection;
  if (!selection || !('preset_id' in selection)) return null;

  if (body.dataset_id !== 'dataset:synthetic-006') {
    return {
      status: 404,
      body: {
        code: 'NOT_FOUND',
        status: 404,
        message: `Dataset ${body.dataset_id} was not found in synthetic fixtures.`,
        request_id: 'mock-validation-404',
        issues: [],
      },
    };
  }

  if (selection.preset_id === 'footprint-proposed-1') {
    return {
      status: 200,
      body: {
        configuration: null,
        verdict: 'BLOCKED',
        issues: [
          {
            code: 'CAPABILITY_UNAVAILABLE',
            message: 'The proposed footprint method is disabled in this deployment.',
            field: '/selection/preset_id',
            requirement_id: 'RES-001',
          },
        ],
        warnings: [
          {
            code: 'EXPERIMENTAL_METHOD',
            message: 'Proposed example, no executable footprint method.',
          },
        ],
      },
    };
  }

  if (selection.preset_id !== 'baseline-experimental-1') {
    return {
      status: 200,
      body: {
        configuration: null,
        verdict: 'INCOMPATIBLE',
        issues: [
          {
            code: 'UNSUPPORTED_ALGORITHM',
            message: `Unknown preset "${selection.preset_id}".`,
            field: '/selection/preset_id',
            requirement_id: 'RES-001',
          },
        ],
        warnings: [],
      },
    };
  }

  const overrides = selection.overrides || {};
  const allowedPointers = new Set([
    '/max_acquisition_delta_s',
    '/parameters',
    '/product_descriptor_ids',
    '/native_confidence_filters',
    '/uncertainty_policy',
  ]);
  const issues = [];

  for (const ptr of Object.keys(overrides)) {
    if (!allowedPointers.has(ptr)) {
      issues.push({
        code: 'INVALID_PARAMETER',
        message: `Override pointer "${ptr}" is not allowlisted.`,
        field: `/selection/overrides/${ptr.replace(/~/g, '~0').replace(/\//g, '~1')}`,
        requirement_id: 'RES-001',
      });
    }
  }

  if ('/uncertainty_policy' in overrides) {
    issues.push({
      code: 'INVALID_PARAMETER',
      message: 'Haversine baseline does not support uncertainty_policy.',
      field: '/selection/overrides/~1uncertainty_policy',
      requirement_id: 'RES-001',
    });
  }

  if ('/max_acquisition_delta_s' in overrides) {
    const val = overrides['/max_acquisition_delta_s'];
    if (typeof val !== 'number' || !Number.isFinite(val) || val < 0) {
      issues.push({
        code: 'INVALID_PARAMETER',
        message: 'max_acquisition_delta_s must be a finite number >= 0 seconds.',
        field: '/selection/overrides/~1max_acquisition_delta_s',
        requirement_id: 'RES-001',
      });
    }
  }

  if ('/parameters' in overrides) {
    const params = overrides['/parameters'];
    if (!params || typeof params !== 'object' || Array.isArray(params)) {
      issues.push({
        code: 'INVALID_PARAMETER',
        message: 'parameters override must be a complete HaversineParameters object.',
        field: '/selection/overrides/~1parameters',
        requirement_id: 'RES-001',
      });
    } else {
      const allowedKeys = new Set(['max_centroid_distance_m', 'earth_radius_m']);
      for (const k of Object.keys(params)) {
        if (!allowedKeys.has(k)) {
          issues.push({
            code: 'INVALID_PARAMETER',
            message: `Haversine baseline cannot accept parameter "${k}".`,
            field: `/selection/overrides/~1parameters/${k}`,
            requirement_id: 'RES-001',
          });
        }
      }
      if (
        typeof params.max_centroid_distance_m !== 'number' ||
        !Number.isFinite(params.max_centroid_distance_m) ||
        params.max_centroid_distance_m < 0
      ) {
        issues.push({
          code: 'INVALID_PARAMETER',
          message: 'max_centroid_distance_m must be a finite number >= 0 metres.',
          field: '/selection/overrides/~1parameters/max_centroid_distance_m',
          requirement_id: 'RES-001',
        });
      }
      if (
        typeof params.earth_radius_m !== 'number' ||
        !Number.isFinite(params.earth_radius_m) ||
        params.earth_radius_m <= 0
      ) {
        issues.push({
          code: 'INVALID_PARAMETER',
          message: 'earth_radius_m must be a finite number > 0 metres.',
          field: '/selection/overrides/~1parameters/earth_radius_m',
          requirement_id: 'RES-001',
        });
      }
    }
  }

  if (issues.length > 0) {
    return {
      status: 200,
      body: {
        configuration: null,
        verdict: 'INCOMPATIBLE',
        issues,
        warnings: [],
      },
    };
  }

  return {
    status: 200,
    body: {
      configuration: null,
      verdict: 'BLOCKED',
      issues: [
        {
          code: 'CAPABILITY_UNAVAILABLE',
          message:
            'Custom parameter edits require the live backend scientific validator to resolve and hash a canonical config_id. Synthetic fixture mode only materializes the unmodified baseline-experimental-1 preset.',
          requirement_id: 'RES-001',
        },
      ],
      warnings: [
        {
          code: 'EXPERIMENTAL_METHOD',
          message: 'The simulated baseline uses experimental thresholds and reported times.',
        },
      ],
    },
  };
}

function formatSuccess(resp) {
  const normalizedHeaders = {};
  if (resp.headers) {
    for (const [k, v] of Object.entries(resp.headers)) {
      normalizedHeaders[k.toLowerCase()] = v;
    }
  }
  return {
    status: resp.status,
    headers: normalizedHeaders,
    data: clone(resp.body),
  };
}

/**
 * Create a stateful synthetic transport instance backed by synthetic_api_v1.json.
 * Enforces HTTP method, path, query, body, and header preconditions before any scenario handler runs.
 */
export function createSyntheticTransport({
  initialScenario = FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE,
  simulatedDelayMs = 0,
  strictExchangeOnly = false,
} = {}) {
  let scenario = initialScenario;
  let pollCounter = 0;
  const idempotencyStore = new Map();

  function setScenario(nextScenario) {
    scenario = nextScenario;
    pollCounter = 0;
  }

  function getScenario() {
    return scenario;
  }

  function getPollCount() {
    return pollCounter;
  }

  async function execute({ operationId, method, path, query = {}, headers = {}, body }, options = {}) {
    const delay = options.simulatedDelayMs ?? simulatedDelayMs;
    await delayWithAbort(delay, options.signal);

    const decodedPath = decodeURIComponent(path || '');
    const op = Object.hasOwn(OPERATIONS, operationId) ? OPERATIONS[operationId] : null;
    function unmatched() {
      return new ApiClientError({
        status: 404,
        code: 'UNMATCHED_MOCK_REQUEST',
        message: `Unmatched synthetic request: ${operationId} ${method} ${decodedPath}`,
        isUnmatchedMock: true,
        operationId,
      });
    }

    if (!op || method !== op.method || !pathMatchesTemplate(decodedPath, op.pathTemplate)) {
      throw unmatched();
    }
    const normalizedHeaders = normalizeHeaders(headers);
    const allowedHeaders = (op.requiredHeaders ?? []).map((name) => name.toLowerCase());
    if (Object.keys(normalizedHeaders).length !== Object.keys(headers).length ||
        Object.keys(normalizedHeaders).some((name) => !allowedHeaders.includes(name))) {
      throw unmatched();
    }
    if (Object.keys(query).some((name) => !op.queryParams.includes(name))) {
      throw new ApiClientError({
        status: 400, code: 'INVALID_REQUEST', message: 'Unknown query parameter.', operationId,
      });
    }
    if (!matchesRequestBody(operationId, body)) {
      throw new ApiClientError({
        status: method === 'GET' ? 400 : 422,
        code: method === 'GET' ? 'INVALID_REQUEST' : 'INVALID_PARAMETER',
        message: `Request body for ${operationId} did not match the API contract.`,
        operationId,
      });
    }

    const isSubmit = operationId === 'submitRun';
    const key = normalizedHeaders['idempotency-key'];
    if (isSubmit && (typeof key !== 'string' || !IDEMPOTENCY_PATTERN.test(key))) {
      throw new ApiClientError({
        status: 400, code: 'INVALID_REQUEST', message: 'Missing or invalid Idempotency-Key header.',
        operationId,
      });
    }

    // Only interactive mode allows labels to vary on a named submission fixture.
    let fixtureBody = body;
    if (isSubmit && !strictExchangeOnly) {
      const { experiment_label: label, ...unlabeledBody } = body;
      if (label !== undefined) fixtureBody = unlabeledBody;
    }
    const candidates = AUTHORITATIVE_CASES.filter((exchange) =>
      exchange.operation_id === operationId &&
      exchange.request.method === method &&
      exchange.request.path === decodedPath &&
      deepEqual(exchange.request.query ?? {}, query) &&
      deepEqual(exchange.request.body, fixtureBody) &&
      (!strictExchangeOnly || deepEqual(normalizeHeaders(exchange.request.headers ?? {}), normalizedHeaders))
    );

    function respond(response) {
      if (response.status >= 400) {
        throw toProblemError(response.status, clone(response.body), operationId);
      }
      return formatSuccess(response);
    }

    if (strictExchangeOnly) {
      if (!candidates.length) throw unmatched();
      const approvedExchange = scenario === FRONTEND_SCENARIO_IDS.PLANNED_POLLING
        ? candidates[0]
        : candidates.at(-1);
      return respond(approvedExchange.response);
    }

    // Replay only an exact, structurally valid prior submission.
    const previous = isSubmit ? idempotencyStore.get(key) : null;
    if (previous) {
      if (deepEqual(previous.body, body)) return clone(previous.result);
      throw toProblemError(409, {
        code: 'IDEMPOTENCY_CONFLICT',
        status: 409,
        message: 'Idempotency-Key was already used for a different submission.',
        request_id: 'mock-idempotency-conflict',
        issues: [],
      }, operationId);
    }

    if (candidates.length && scenario === FRONTEND_SCENARIO_IDS.TRANSIENT_503) {
      throw toProblemError(503, clone(FRONTEND_SYNTHETIC_503_PROBLEM), operationId, '5');
    }

    const completed = CASES_BY_NAME.get('synthetic_run_completed');
    const planned = CASES_BY_NAME.get('synthetic_run_planned');
    const completedRunPath = completed.request.path;
    if (operationId === 'getRun' && candidates.includes(completed) &&
        scenario === FRONTEND_SCENARIO_IDS.PLANNED_POLLING) {
      pollCounter += 1;
      if (pollCounter === 1) return respond(planned.response);
      if (pollCounter === 2) return respond({ status: 200, body: FRONTEND_SYNTHETIC_RUN_VIEWS.RUNNING });
    }

    // Frontend-only lifecycle views each have a single allowed run and request envelope.
    const scenarioView = scenario === FRONTEND_SCENARIO_IDS.RUN_FAILED
      ? FRONTEND_SYNTHETIC_RUN_VIEWS.FAILED
      : scenario === FRONTEND_SCENARIO_IDS.RUN_ABORTED ? FRONTEND_SYNTHETIC_RUN_VIEWS.ABORTED : null;
    const scenarioPath = scenarioView ? `/api/v1/runs/${scenarioView.run.run_id}` : null;
    const hasEmptyQuery = Object.keys(query).length === 0;
    if (hasEmptyQuery && operationId === 'getRun' && decodedPath === scenarioPath) {
      return respond({ status: 200, body: scenarioView });
    }
    if (hasEmptyQuery && (operationId === 'listAssociations' || operationId === 'listDispositions')) {
      const pendingRunPath = scenario === FRONTEND_SCENARIO_IDS.PLANNED_POLLING && pollCounter < 3
        ? completedRunPath : scenarioPath;
      const suffix = operationId === 'listAssociations' ? 'associations' : 'dispositions';
      if (pendingRunPath && decodedPath === `${pendingRunPath}/${suffix}`) {
        return respond(CASES_BY_NAME.get('synthetic_results_pending').response);
      }
    }

    if (candidates.length) {
      const result = respond(candidates.at(-1).response);
      if (isSubmit && result.status === 202) {
        idempotencyStore.set(key, { body: clone(body), result: clone(result) });
        setScenario(FRONTEND_SCENARIO_IDS.PLANNED_POLLING);
      }
      return result;
    }

    if (operationId === 'validateConfiguration') {
      // This named preset demo reports limitations and never materializes a custom config.
      const review = evaluateSyntheticPresetReview(body);
      if (review) return respond(review);
    }
    throw unmatched();
  }

  return {
    execute,
    setScenario,
    getScenario,
    getPollCount,
    resetIdempotency: () => idempotencyStore.clear(),
  };
}
