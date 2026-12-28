/**
 * Client-side bindings for the supported operations defined in contracts/api/v1/openapi.json.
 * Query serialization and path construction follow OpenAPI 3.1.2 parameter definitions.
 */

export const OPERATIONS = {
  getHealth: {
    operationId: 'getHealth',
    method: 'GET',
    pathTemplate: '/health',
    pathParams: [],
    queryParams: [],
  },
  getCapabilities: {
    operationId: 'getCapabilities',
    method: 'GET',
    pathTemplate: '/api/v1/capabilities',
    pathParams: [],
    queryParams: [],
  },
  listProducts: {
    operationId: 'listProducts',
    method: 'GET',
    pathTemplate: '/api/v1/products',
    pathParams: [],
    queryParams: ['limit', 'cursor'],
  },
  listDatasets: {
    operationId: 'listDatasets',
    method: 'GET',
    pathTemplate: '/api/v1/datasets',
    pathParams: [],
    queryParams: ['limit', 'cursor'],
  },
  getDataset: {
    operationId: 'getDataset',
    method: 'GET',
    pathTemplate: '/api/v1/datasets/{id}',
    pathParams: ['id'],
    queryParams: [],
  },
  listObservations: {
    operationId: 'listObservations',
    method: 'GET',
    pathTemplate: '/api/v1/observations',
    pathParams: [],
    queryParams: [
      'dataset_id',
      'instrument',
      'platform',
      'product',
      'descriptor_id',
      'collection',
      'processing_mode',
      'acquired_from',
      'acquired_to',
      'bbox',
      'native_confidence',
      'geometry',
      'limit',
      'cursor',
    ],
  },
  getObservation: {
    operationId: 'getObservation',
    method: 'GET',
    pathTemplate: '/api/v1/observations/{id}',
    pathParams: ['id'],
    queryParams: ['dataset_id'],
  },
  listAlgorithms: {
    operationId: 'listAlgorithms',
    method: 'GET',
    pathTemplate: '/api/v1/algorithms',
    pathParams: [],
    queryParams: ['limit', 'cursor'],
  },
  listPresets: {
    operationId: 'listPresets',
    method: 'GET',
    pathTemplate: '/api/v1/presets',
    pathParams: [],
    queryParams: ['limit', 'cursor'],
  },
  resolveConfiguration: {
    operationId: 'resolveConfiguration',
    method: 'POST',
    pathTemplate: '/api/v1/configurations/resolve',
    pathParams: [],
    queryParams: [],
  },
  listRuns: {
    operationId: 'listRuns',
    method: 'GET',
    pathTemplate: '/api/v1/runs',
    pathParams: [],
    queryParams: ['dataset_id', 'status', 'limit', 'cursor'],
  },
  validateConfiguration: {
    operationId: 'validateConfiguration',
    method: 'POST',
    pathTemplate: '/api/v1/configurations/validate',
    pathParams: [],
    queryParams: [],
  },
  submitExperiment: {
    operationId: 'submitExperiment',
    method: 'POST',
    pathTemplate: '/api/v1/experiments',
    pathParams: [],
    queryParams: [],
    requiredHeaders: ['Idempotency-Key'],
  },
  getExperiment: {
    operationId: 'getExperiment',
    method: 'GET',
    pathTemplate: '/api/v1/experiments/{id}',
    pathParams: ['id'],
    queryParams: [],
  },
  submitRun: {
    operationId: 'submitRun',
    method: 'POST',
    pathTemplate: '/api/v1/runs',
    pathParams: [],
    queryParams: [],
    requiredHeaders: ['Idempotency-Key'],
  },
  getRun: {
    operationId: 'getRun',
    method: 'GET',
    pathTemplate: '/api/v1/runs/{id}',
    pathParams: ['id'],
    queryParams: [],
  },
  listAssociations: {
    operationId: 'listAssociations',
    method: 'GET',
    pathTemplate: '/api/v1/runs/{id}/associations',
    pathParams: ['id'],
    queryParams: ['limit', 'cursor'],
  },
  listDispositions: {
    operationId: 'listDispositions',
    method: 'GET',
    pathTemplate: '/api/v1/runs/{id}/dispositions',
    pathParams: ['id'],
    queryParams: ['limit', 'cursor'],
  },
  listEvidence: {
    operationId: 'listEvidence',
    method: 'GET',
    pathTemplate: '/api/v1/runs/{id}/evidence',
    pathParams: ['id'],
    queryParams: ['limit', 'cursor'],
  },
  listExports: {
    operationId: 'listExports',
    method: 'GET',
    pathTemplate: '/api/v1/runs/{id}/exports',
    pathParams: ['id'],
    queryParams: ['limit', 'cursor'],
  },
};

export function buildPath(pathTemplate, pathParams = {}) {
  return pathTemplate.replace(/\{([^}]+)\}/g, (_, key) => {
    const val = pathParams[key];
    if (val === undefined || val === null || val === '') {
      throw new Error(`Missing required path parameter "${key}" for ${pathTemplate}`);
    }
    // Preserve ':' in canonical SANYAM IDs (dataset:, obs:, run:) per RFC 3986 pchar
    return encodeURIComponent(String(val)).replace(/%3A/g, ':');
  });
}

/**
 * Serialize query parameters per OpenAPI 3.1.2 contract:
 * - bbox: style=form, explode=false -> comma-delimited west,south,east,north
 * - native_confidence: content=application/json -> percent-encoded JSON string
 * - Rejects unknown query parameter names to prevent silent parameter drift.
 */
export function buildQueryString(allowedKeys, query = {}) {
  if (!query || typeof query !== 'object') return '';
  const allowed = new Set(allowedKeys);
  const parts = [];

  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === '') continue;
    if (!allowed.has(key)) {
      throw new Error(`Unknown query parameter "${key}"`);
    }
    if (key === 'bbox') {
      if (!Array.isArray(value) || value.length !== 4) {
        throw new Error('bbox query parameter must be a 4-element array [west, south, east, north]');
      }
      parts.push(`${encodeURIComponent(key)}=${value.map((v) => encodeURIComponent(String(v))).join(',')}`);
    } else if (key === 'native_confidence') {
      const jsonText = typeof value === 'string' ? value : JSON.stringify(value);
      parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(jsonText)}`);
    } else {
      parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`);
    }
  }

  return parts.length > 0 ? `?${parts.join('&')}` : '';
}
