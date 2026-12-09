import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import openapiDoc from '@contracts/api/v1/openapi.json';
import scienceSchemaDoc from '@contracts/schemas/common_observation_0.1.0.schema.json';

export const OPENAPI_DOC_URI = 'https://sanyam.local/contracts/api/v1/openapi.json';
export const SCIENCE_SCHEMA_URI =
  'https://sanyam.local/contracts/schemas/common_observation_0.1.0.schema.json';

function derefInternal(node) {
  if (!node || typeof node !== 'object' || !('$ref' in node)) return node;
  const ref = node.$ref;
  if (!ref.startsWith('#/')) {
    throw new Error(`Expected internal OpenAPI $ref, got ${ref}`);
  }
  const parts = ref
    .slice(2)
    .split('/')
    .map((p) => p.replace(/~1/g, '/').replace(/~0/g, '~'));
  let cur = openapiDoc;
  for (const part of parts) {
    cur = cur[part];
  }
  return cur;
}

function resolveInlineRefs(node) {
  if (Array.isArray(node)) return node.map(resolveInlineRefs);
  if (!node || typeof node !== 'object') return node;
  const out = {};
  for (const [k, v] of Object.entries(node)) {
    if (k === '$ref' && typeof v === 'string') {
      out[k] = new URL(v, OPENAPI_DOC_URI).toString();
    } else {
      out[k] = resolveInlineRefs(v);
    }
  }
  return out;
}

function buildOperationLookup() {
  const map = new Map();
  for (const [route, methods] of Object.entries(openapiDoc.paths)) {
    for (const [method, operation] of Object.entries(methods)) {
      const successStatuses = Object.keys(operation.responses)
        .map(Number)
        .filter((code) => code >= 200 && code < 300);
      map.set(operation.operationId, {
        method: method.toUpperCase(),
        route,
        operation,
        successStatuses,
      });
    }
  }
  return map;
}

const OPERATION_LOOKUP = buildOperationLookup();

function createLocalValidatorEngine() {
  const ajv = new Ajv2020({
    allErrors: true,
    strict: false,
    validateFormats: true,
    loadSchema: () => Promise.reject(new Error('Remote schema fetching is disabled.')),
  });
  addFormats(ajv);
  ajv.addSchema({ ...scienceSchemaDoc, $id: SCIENCE_URI_SAFE() }, SCIENCE_SCHEMA_URI);
  ajv.addSchema(
    {
      $id: OPENAPI_DOC_URI,
      $schema: openapiDoc.jsonSchemaDialect,
      components: openapiDoc.components,
    },
    OPENAPI_DOC_URI
  );

  const compiledCache = new Map();

  function getValidator(cacheKey, schemaObj) {
    if (compiledCache.has(cacheKey)) {
      return compiledCache.get(cacheKey);
    }
    const resolved = resolveInlineRefs(schemaObj);
    const fn = ajv.compile(resolved);
    compiledCache.set(cacheKey, fn);
    return fn;
  }

  return { getValidator };
}

function SCIENCE_URI_SAFE() {
  return SCIENCE_SCHEMA_URI;
}

const validatorEngine = createLocalValidatorEngine();

export function getExpectedSuccessStatuses(operationId) {
  return OPERATION_LOOKUP.get(operationId)?.successStatuses || [];
}

export function validateOperationResponse(operationId, status, body) {
  const entry = OPERATION_LOOKUP.get(operationId);
  if (!entry) {
    return { valid: false, errors: [{ message: `Unknown operationId: ${operationId}` }] };
  }
  const respDef = derefInternal(entry.operation.responses[String(status)]);
  if (!respDef) {
    return {
      valid: false,
      errors: [{ message: `Status ${status} is not defined for operation ${operationId}` }],
    };
  }
  const schema = respDef.content?.['application/json']?.schema;
  if (!schema) {
    return { valid: true, errors: [] };
  }
  const validate = validatorEngine.getValidator(`${operationId}:${status}`, schema);
  const valid = validate(body);
  return { valid: Boolean(valid), errors: validate.errors || [] };
}

export function matchesProblemResponse(operationId, status, body) {
  return body?.status === status &&
    typeof body.code === 'string' &&
    openapiDoc['x-error-status'][body.code] === status &&
    validateOperationResponse(operationId, status, body).valid;
}

export function matchesRequestBody(operationId, body) {
  const schema = OPERATION_LOOKUP.get(operationId)?.operation
    .requestBody?.content?.['application/json']?.schema;
  return schema ? validatorEngine.getValidator(`${operationId}:request`, schema)(body) : body === undefined;
}
