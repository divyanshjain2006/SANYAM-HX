import { ApiClientError, toProblemError } from './apiErrors.js';
import { getExpectedSuccessStatuses, matchesProblemResponse, matchesRequestBody, validateOperationResponse } from './contractValidator.js';
import { validateAndNormalizeEndpoint } from './endpointConfig.js';
import { buildPath, buildQueryString, OPERATIONS } from './operations.js';
import { createSyntheticTransport } from './syntheticTransport.js';

export const TRANSPORT_MODES = {
  SYNTHETIC_MOCK: 'SYNTHETIC_MOCK',
  LIVE_HTTP: 'LIVE_HTTP',
};

/**
 * Generate a compliant Idempotency-Key matching ^[A-Za-z0-9._~-]{16,128}$.
 */
export function generateIdempotencyKey(prefix = 'sanyam-run') {
  const rand =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
  return `${prefix}-${rand}`;
}

/**
 * Identify a validated JSON submission in the session retry registry.
 * This signature is local to the UI. The API owns scientific identity and idempotency admission.
 */
export function getRunSubmissionRetrySignature(transportScope, environment, payload) {
  return JSON.stringify([transportScope, environment, payload], (_key, value) => {
    if (value === null || typeof value !== 'object' || Array.isArray(value)) return value;
    return Object.fromEntries(Object.keys(value).sort().map((name) => [name, value[name]]));
  });
}

/**
 * Guard helper that ignores stale responses from superseded async requests.
 */
export function createLatestRequestGuard() {
  let latestSeq = 0;
  let activeController = null;

  return {
    next() {
      if (activeController) {
        activeController.abort();
      }
      activeController = new AbortController();
      latestSeq += 1;
      return {
        seq: latestSeq,
        signal: activeController.signal,
        isCurrent: (seq) => seq === latestSeq,
      };
    },
    abort() {
      if (activeController) {
        activeController.abort();
        activeController = null;
      }
      latestSeq += 1;
    },
  };
}

async function readStrictJsonBody(response, operationId) {
  let rawText;
  try {
    rawText = await response.text();
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new ApiClientError({
        message: 'Request aborted while reading response body.',
        code: 'REQUEST_ABORTED',
        isAborted: true,
        operationId,
      });
    }
    throw new ApiClientError({
      status: response.status,
      code: 'LIVE_NETWORK_ERROR',
      message: `Failed reading response body for ${operationId}: ${err?.message || 'stream error'}.`,
      isNetworkError: true,
      operationId,
    });
  }

  if (!rawText || !rawText.trim()) {
    return { parsed: null, parseError: 'Empty response body.' };
  }

  try {
    return { parsed: JSON.parse(rawText), parseError: null };
  } catch (err) {
    return { parsed: null, parseError: err?.message || 'Malformed JSON body.' };
  }
}

async function executeLiveHttp({ operationId, method, path, query, headers, body, jsonText, baseUrl, fetchImpl }, options = {}) {
  const queryString = buildQueryString(OPERATIONS[operationId].queryParams, query);
  const cleanBase = (baseUrl || '').replace(/\/+$/, '');
  const url = `${cleanBase}${path}${queryString}`;

  const requestHeaders = {
    Accept: 'application/json',
    ...headers,
  };
  const grouped = operationId === 'submitExperiment' || operationId === 'getExperiment';
  const init = {
    method,
    ...(grouped ? { cache: 'no-store' } : {}),
    headers: requestHeaders,
    signal: options.signal,
    credentials: 'omit',
    redirect: 'error',
  };

  if (body !== undefined || jsonText !== undefined) {
    requestHeaders['Content-Type'] = 'application/json';
    init.body = jsonText ?? JSON.stringify(body);
  }

  let response;
  try {
    response = await fetchImpl(url, init);
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new ApiClientError({
        message: 'Request aborted.',
        code: 'REQUEST_ABORTED',
        isAborted: true,
        operationId,
      });
    }
    // Never silently fall back to synthetic mock data when live HTTP fails.
    throw new ApiClientError({
      status: 0,
      code: 'LIVE_NETWORK_ERROR',
      message: `Live HTTP request failed for ${operationId}: ${err?.message || 'Network error'}. No fallback to synthetic data.`,
      isNetworkError: true,
      operationId,
    });
  }

  const contentType = response.headers?.get?.('content-type') || '';
  const mediaType = contentType.split(';')[0].trim().toLowerCase();

  if (!response.ok) {
    if (mediaType !== 'application/json' && mediaType !== 'application/problem+json') {
      throw new ApiClientError({
        status: response.status,
        code: 'INVALID_PROBLEM_MEDIA_TYPE',
        message: `Expected a JSON error response for ${operationId}.`,
        operationId,
      });
    }
    const { parsed } = await readStrictJsonBody(response, operationId);
    if (!matchesProblemResponse(operationId, response.status, parsed)) {
      throw new ApiClientError({
        status: response.status,
        code: 'INVALID_PROBLEM_RESPONSE',
        message: `The error response for ${operationId} did not match the API contract.`,
        operationId,
      });
    }
    const retryAfter = response.headers?.get?.('retry-after') ?? null;
    throw toProblemError(response.status, parsed, operationId, retryAfter);
  }

  const expectedStatuses = getExpectedSuccessStatuses(operationId);
  if (!expectedStatuses.includes(response.status)) {
    throw new ApiClientError({
      status: response.status,
      code: 'UNEXPECTED_RESPONSE_STATUS',
      message: `Unexpected HTTP status ${response.status} for ${operationId} (expected ${expectedStatuses.join(' or ')}).`,
      operationId,
    });
  }

  if (mediaType !== 'application/json') {
    throw new ApiClientError({
      status: response.status,
      code: 'INVALID_MEDIA_TYPE',
      message: `Expected JSON response media type for ${operationId}, received "${contentType || 'none'}".`,
      operationId,
    });
  }

  const { parsed: parsedBody, parseError } = await readStrictJsonBody(response, operationId);
  if (parseError || parsedBody === null || typeof parsedBody !== 'object') {
    throw new ApiClientError({
      status: response.status,
      code: 'INVALID_RESPONSE_JSON',
      message: `Invalid JSON payload for ${operationId}: ${parseError || 'null or non-object JSON root'}.`,
      operationId,
    });
  }

  const contractCheck = validateOperationResponse(operationId, response.status, parsedBody);
  if (!contractCheck.valid) {
    const detail = contractCheck.errors?.[0]?.message || 'Schema validation failed';
    throw new ApiClientError({
      status: response.status,
      code: 'CONTRACT_VIOLATION',
      message: `Live response for ${operationId} failed contract validation: ${detail}.`,
      operationId,
    });
  }

  const normalizedHeaders = {};
  const location = response.headers?.get?.('location');
  if (location) normalizedHeaders.location = location;

  if (grouped) {
    const origin = response.headers.get('x-sanyam-data-origin');
    if (response.headers.get('cache-control') !== 'no-store' ||
        (origin !== null && origin !== 'SYNTHETIC') ||
        (operationId === 'submitExperiment' && location !== buildPath(
          OPERATIONS.getExperiment.pathTemplate, { id: parsedBody.experiment_id }
        ))) {
      throw new ApiClientError({
        status: response.status, code: 'CONTRACT_VIOLATION', operationId,
        message: 'The experiment response has inconsistent cache, origin or receipt headers.',
      });
    }
  }

  if (operationId === 'submitRun') {
    if (!location || !/^\/api\/v1\/runs\/run:/.test(location)) {
      throw new ApiClientError({
        status: response.status,
        code: 'CONTRACT_VIOLATION',
        message: 'submitRun 202 response is missing a valid Location header (/api/v1/runs/run:...).',
        operationId,
      });
    }
  }

  return {
    status: response.status,
    headers: normalizedHeaders,
    data: parsedBody,
  };
}

/**
 * Create a unified SANYAM-HX API client for the versioned OpenAPI operations.
 */
export function createApiClient({
  mode = TRANSPORT_MODES.SYNTHETIC_MOCK,
  baseUrl = '',
  fetchImpl = typeof fetch === 'function' ? fetch.bind(globalThis) : null,
  syntheticTransport = null,
} = {}) {
  if (mode !== TRANSPORT_MODES.SYNTHETIC_MOCK && mode !== TRANSPORT_MODES.LIVE_HTTP) {
    throw new Error(`Unsupported API transport mode: ${mode}`);
  }

  let normalizedBaseUrl = '';
  if (mode === TRANSPORT_MODES.LIVE_HTTP) {
    if (typeof fetchImpl !== 'function') {
      throw new Error('LIVE_HTTP mode requires a fetch implementation.');
    }
    const endpointCheck = validateAndNormalizeEndpoint(baseUrl);
    if (!endpointCheck.valid) {
      throw new ApiClientError({
        status: 0,
        code: 'INVALID_ENDPOINT',
        message: endpointCheck.error,
      });
    }
    normalizedBaseUrl = endpointCheck.normalized;
  }

  const resolvedSyntheticTransport =
    mode === TRANSPORT_MODES.SYNTHETIC_MOCK
      ? syntheticTransport || createSyntheticTransport()
      : null;

  async function execute(operationId, { pathParams = {}, query = {}, headers = {}, body, jsonText } = {}, options = {}) {
    const op = OPERATIONS[operationId];
    if (!op) {
      throw new Error(`Unknown OpenAPI operationId: ${operationId}`);
    }
    const path = buildPath(op.pathTemplate, pathParams);
    buildQueryString(op.queryParams, query);

    if (mode === TRANSPORT_MODES.SYNTHETIC_MOCK) {
      return resolvedSyntheticTransport.execute(
        { operationId, method: op.method, path, query, headers, body },
        options
      );
    }

    return executeLiveHttp(
      {
        operationId,
        method: op.method,
        path,
        query,
        headers,
        body,
        jsonText,
        baseUrl: normalizedBaseUrl,
        fetchImpl,
      },
      options
    );
  }

  return {
    mode,
    baseUrl: normalizedBaseUrl,
    scopeKey: `${mode}::${normalizedBaseUrl}`,
    isSynthetic: mode === TRANSPORT_MODES.SYNTHETIC_MOCK,
    syntheticTransport: resolvedSyntheticTransport,
    execute,

    async getHealth(options) {
      const res = await execute('getHealth', {}, options);
      return res.data;
    },
    async getCapabilities(options) {
      const res = await execute('getCapabilities', {}, options);
      return res.data;
    },
    async listProducts(query = {}, options) {
      const res = await execute('listProducts', { query }, options);
      return res.data;
    },
    async listDatasets(query = {}, options) {
      const res = await execute('listDatasets', { query }, options);
      return res.data;
    },
    async getDataset(id, options) {
      const res = await execute('getDataset', { pathParams: { id } }, options);
      return res.data;
    },
    async listObservations(query = {}, options) {
      if (!query.dataset_id) {
        throw new ApiClientError({
          status: 400,
          code: 'INVALID_REQUEST',
          message: 'dataset_id is required when querying observations.',
          operationId: 'listObservations',
        });
      }
      const res = await execute('listObservations', { query }, options);
      return res.data;
    },
    async getObservation(id, datasetId, options) {
      if (!datasetId) {
        throw new ApiClientError({
          status: 400,
          code: 'INVALID_REQUEST',
          message: 'dataset_id is required when reading observation detail.',
          operationId: 'getObservation',
        });
      }
      const res = await execute(
        'getObservation',
        { pathParams: { id }, query: { dataset_id: datasetId } },
        options
      );
      return res.data;
    },
    async listAlgorithms(query = {}, options) {
      const res = await execute('listAlgorithms', { query }, options);
      return res.data;
    },
    async listPresets(query = {}, options) {
      const res = await execute('listPresets', { query }, options);
      return res.data;
    },
    async resolveConfiguration(body, options) {
      const res = await execute('resolveConfiguration', { body }, options);
      return res.data;
    },
    async listRuns(query = {}, options) {
      const res = await execute('listRuns', { query }, options);
      return res.data;
    },
    async validateConfiguration(body, options) {
      const res = await execute('validateConfiguration', { body }, options);
      return res.data;
    },
    async validateExactConfiguration(jsonText, options) {
      if (mode !== TRANSPORT_MODES.LIVE_HTTP) {
        throw new Error('A complete ALG-01 configuration requires a live HTTP endpoint.');
      }
      // Preserve the supplied JSON so the server can reject duplicate keys and check its identity.
      const res = await execute('validateConfiguration', { jsonText }, options);
      return res.data;
    },
    async submitExperiment(jsonText, idempotencyKey, options) {
      if (mode !== TRANSPORT_MODES.LIVE_HTTP ||
          typeof idempotencyKey !== 'string' || !/^[A-Za-z0-9._~-]{16,128}$/.test(idempotencyKey) ||
          typeof jsonText !== 'string' || !matchesRequestBody('submitExperiment', JSON.parse(jsonText))) {
        throw new ApiClientError({ code: 'INVALID_REQUEST', message: 'Invalid grouped submission.' });
      }
      const res = await execute('submitExperiment', {
        jsonText, headers: { 'Idempotency-Key': idempotencyKey },
      }, options);
      return { ...res.data, location: res.headers.location };
    },
    async getExperiment(id, options) {
      const res = await execute('getExperiment', { pathParams: { id } }, options);
      return res.data;
    },
    async submitRun(body, idempotencyKey = generateIdempotencyKey(), options) {
      const res = await execute(
        'submitRun',
        { body, headers: { 'Idempotency-Key': idempotencyKey } },
        options
      );
      return {
        ...res.data,
        location: res.headers.location || `/api/v1/runs/${res.data.run_id}`,
        idempotency_key: idempotencyKey,
      };
    },
    async getRun(id, options) {
      const res = await execute('getRun', { pathParams: { id } }, options);
      return res.data;
    },
    async listAssociations(id, query = {}, options) {
      const res = await execute('listAssociations', { pathParams: { id }, query }, options);
      return res.data;
    },
    async listDispositions(id, query = {}, options) {
      const res = await execute('listDispositions', { pathParams: { id }, query }, options);
      return res.data;
    },
    async listEvidence(id, query = {}, options) {
      const res = await execute('listEvidence', { pathParams: { id }, query }, options);
      return res.data;
    },
    async listExports(id, query = {}, options) {
      const res = await execute('listExports', { pathParams: { id }, query }, options);
      return res.data;
    },
  };
}
