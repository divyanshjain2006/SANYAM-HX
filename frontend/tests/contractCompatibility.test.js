import { describe, expect, it } from 'vitest';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';
import openapiDoc from '@contracts/api/v1/openapi.json';
import scienceSchemaDoc from '@contracts/schemas/common_observation_0.1.0.schema.json';
import syntheticApiV1 from '@contracts/examples/synthetic_api_v1.json';
import api02Examples from '@contracts/examples/synthetic_api_v1_api02.json';
import {
  FRONTEND_SCENARIO_IDS,
  FRONTEND_SYNTHETIC_503_PROBLEM,
  FRONTEND_SYNTHETIC_RUN_VIEWS,
} from '@mocks/frontendSyntheticScenarios.js';
import { buildPath, buildQueryString, OPERATIONS } from '@/services/operations.js';
import { createApiClient, TRANSPORT_MODES } from '@/services/apiClient.js';
import {
  matchesProblemResponse, matchesRequestBody, validateOperationResponse,
} from '@/services/contractValidator.js';
import { createSyntheticTransport } from '@/services/syntheticTransport.js';

const OPENAPI_URI = 'https://sanyam.local/contracts/api/v1/openapi.json';
const SCIENCE_URI = 'https://sanyam.local/contracts/schemas/common_observation_0.1.0.schema.json';

function createContractAjv() {
  const ajv = new Ajv2020({
    allErrors: true,
    strict: false,
    validateFormats: true,
  });
  addFormats(ajv);

  // Register scientific schema with its canonical relative URI base
  ajv.addSchema({ ...scienceSchemaDoc, $id: SCIENCE_URI }, SCIENCE_URI);
  // Register OpenAPI components schemas under the OpenAPI document URI so relative $refs resolve
  ajv.addSchema(
    {
      $id: OPENAPI_URI,
      $schema: openapiDoc.jsonSchemaDialect,
      components: openapiDoc.components,
    },
    OPENAPI_URI
  );
  return ajv;
}

function derefOpenApi(node) {
  if (!node || typeof node !== 'object' || !('$ref' in node)) return node;
  const ref = node.$ref;
  if (!ref.startsWith('#/')) {
    throw new Error(`Expected internal OpenAPI $ref, got: ${ref}`);
  }
  const parts = ref.slice(2).split('/').map((p) => p.replace(/~1/g, '/').replace(/~0/g, '~'));
  let current = openapiDoc;
  for (const part of parts) {
    current = current[part];
  }
  return current;
}

function collectOpenApiOperations() {
  const found = {};
  for (const [route, methods] of Object.entries(openapiDoc.paths)) {
    for (const [method, operation] of Object.entries(methods)) {
      found[operation.operationId] = {
        method: method.toUpperCase(),
        route,
        operation,
      };
    }
  }
  return found;
}

describe('OpenAPI 3.1.2 & Draft 2020-12 contract compatibility', () => {
  const ajv = createContractAjv();
  const openApiOps = collectOpenApiOperations();

  function validateAgainstSchemaObj(schemaObj, data) {
    const wrapped = {
      $id: `${OPENAPI_URI}#/__inline_${Math.random().toString(36).slice(2)}`,
      ...schemaObj,
    };
    const validator = ajv.compile(
      '$ref' in schemaObj
        ? { $ref: new URL(schemaObj.$ref, OPENAPI_URI).toString() }
        : {
            $schema: openapiDoc.jsonSchemaDialect,
            ...wrapped,
            // Rewrite internal #/ refs inside inline schemas to OPENAPI_URI#/...
          }
    );
    const valid = validator(data);
    return { valid, errors: validator.errors };
  }

  function resolveInlineRefs(node) {
    if (Array.isArray(node)) return node.map(resolveInlineRefs);
    if (!node || typeof node !== 'object') return node;
    const out = {};
    for (const [k, v] of Object.entries(node)) {
      if (k === '$ref' && typeof v === 'string') {
        out[k] = new URL(v, OPENAPI_URI).toString();
      } else {
        out[k] = resolveInlineRefs(v);
      }
    }
    return out;
  }

  function validateWithOpenApiRef(schemaObj, data) {
    const normalized = resolveInlineRefs(schemaObj);
    const validator = ajv.compile(normalized);
    const valid = validator(data);
    return { valid, errors: validator.errors };
  }

  it('accounts for all 18 client bindings and the two API-03 server operations', () => {
    const serverOnlyOperations = ['getExperiment', 'submitExperiment'];
    expect([...Object.keys(OPERATIONS), ...serverOnlyOperations].sort()).toEqual(
      Object.keys(openApiOps).sort()
    );
    expect(Object.keys(OPERATIONS)).toHaveLength(18);

    for (const [opId, clientOp] of Object.entries(OPERATIONS)) {
      const specOp = openApiOps[opId];
      expect(clientOp.method).toBe(specOp.method);
      expect(clientOp.pathTemplate).toBe(specOp.route);

      const specParams = (specOp.operation.parameters || []).map(derefOpenApi);
      const specPathParams = specParams.filter((p) => p.in === 'path').map((p) => p.name);
      const specQueryParams = specParams.filter((p) => p.in === 'query').map((p) => p.name);
      const specReqHeaders = specParams
        .filter((p) => p.in === 'header' && p.required)
        .map((p) => p.name);

      expect(clientOp.pathParams).toEqual(specPathParams);
      expect(clientOp.queryParams).toEqual(specQueryParams);
      expect(clientOp.requiredHeaders || []).toEqual(specReqHeaders);
    }
  });

  it.each([[400, 'INVALID_REQUEST'], [413, 'REQUEST_TOO_LARGE']])(
    'accepts declared health Problem status %i',
    async (status, code) => {
      const problem = { status, code, message: 'Invalid liveness request.', request_id: 'test-id', issues: [] };
      expect(matchesProblemResponse('getHealth', status, problem)).toBe(true);
      expect(matchesProblemResponse('getHealth', status, { ...problem, status: 503 })).toBe(false);
      const client = createApiClient({
        mode: TRANSPORT_MODES.LIVE_HTTP,
        fetchImpl: async () => new Response(JSON.stringify(problem), {
          status,
          headers: { 'Content-Type': 'application/json' },
        }),
      });
      await expect(client.getHealth()).rejects.toMatchObject({ status, code });
    }
  );

  it.each(['validateConfiguration', 'submitRun'])(
    'validates exact body identifiers for %s',
    (operationId) => {
      const submission = syntheticApiV1.cases.find(({ name }) => name === 'synthetic_run_accepted');
      const { dataset_id: datasetId, configuration } = submission.request.body;
      const discovery = syntheticApiV1.cases.find(({ operation_id: id }) => id === 'getDataset');
      const [descriptorId] = discovery.response.body.item.product_descriptor_ids;
      const body = (dataset_id, config) => operationId === 'validateConfiguration'
        ? { dataset_id, selection: { configuration: config } }
        : { dataset_id, configuration: config };

      expect(matchesRequestBody(operationId, body(datasetId, configuration))).toBe(true);
      expect(matchesRequestBody(operationId, body('dataset:unknown', configuration))).toBe(true);
      const invalidIdentifiers = (value) => [
        value + '\n', value + '\r', value + '\r\n', value + '\u2028', value + '\u2029',
        value.slice(0, 8) + '\n' + value.slice(8), 'bad-' + value, value + '!',
      ];
      for (const value of invalidIdentifiers(datasetId)) {
        expect(matchesRequestBody(operationId, body(value, configuration))).toBe(false);
      }
      for (const value of invalidIdentifiers(configuration.config_id)) {
        expect(matchesRequestBody(operationId, body(datasetId, { ...configuration, config_id: value }))).toBe(false);
      }
      expect(matchesRequestBody(operationId, body(datasetId, { ...configuration, product_descriptor_ids: [descriptorId] }))).toBe(true);
      for (const value of invalidIdentifiers(descriptorId)) {
        expect(matchesRequestBody(operationId, body(datasetId, { ...configuration, product_descriptor_ids: [value] }))).toBe(false);
      }
    }
  );

  it('validates all 26 synthetic_api_v1.json requests and responses via Ajv Draft 2020-12 and client transport', async () => {
    expect(syntheticApiV1.cases).toHaveLength(26);

    for (const ex of syntheticApiV1.cases) {
      const specOp = openApiOps[ex.operation_id];
      expect(specOp).toBeDefined();
      expect(ex.request.method).toBe(specOp.method);

      const specParams = (specOp.operation.parameters || []).map(derefOpenApi);

      // Validate query parameters
      const query = ex.request.query || {};
      for (const p of specParams.filter((param) => param.in === 'query')) {
        if (p.required) {
          expect(query).toHaveProperty(p.name);
        }
        if (p.name in query) {
          const pSchema = p.schema || p.content['application/json'].schema;
          const res = validateWithOpenApiRef(pSchema, query[p.name]);
          expect(res.valid, `Query param ${p.name} in ${ex.name}: ${JSON.stringify(res.errors)}`).toBe(
            true
          );
        }
      }

      // Validate request body if defined
      if (specOp.operation.requestBody) {
        const bodySchema = specOp.operation.requestBody.content['application/json'].schema;
        const res = validateWithOpenApiRef(bodySchema, ex.request.body);
        expect(res.valid, `Request body in ${ex.name}: ${JSON.stringify(res.errors)}`).toBe(true);
      }

      // Validate response headers & body
      const respSpec = derefOpenApi(specOp.operation.responses[String(ex.response.status)]);
      expect(respSpec).toBeDefined();
      if (respSpec.headers) {
        for (const [hName, hSpec] of Object.entries(respSpec.headers)) {
          if (hSpec.required) {
            expect(ex.response.headers).toHaveProperty(hName);
          }
          if (ex.response.headers?.[hName] !== undefined) {
            const hRes = validateWithOpenApiRef(hSpec.schema, ex.response.headers[hName]);
            expect(hRes.valid, `Header ${hName} in ${ex.name}`).toBe(true);
          }
        }
      }
      const respSchema = respSpec.content['application/json'].schema;
      const bodyRes = validateWithOpenApiRef(respSchema, ex.response.body);
      expect(bodyRes.valid, `Response body in ${ex.name}: ${JSON.stringify(bodyRes.errors)}`).toBe(
        true
      );
    }
  });

  it('validates the 16 API-02 contract exchanges with the existing Ajv validator', () => {
    expect(api02Examples.cases).toHaveLength(16);
    expect(new Set(api02Examples.cases.map(({ operation_id }) => operation_id))).toEqual(
      new Set(['listRuns', 'resolveConfiguration'])
    );
    for (const { name, operation_id, request, response } of api02Examples.cases) {
      const spec = openApiOps[operation_id];
      expect(request.method, name).toBe(spec.method);
      expect(request.path, name).toBe(spec.route);
      expect(matchesRequestBody(operation_id, request.body), name).toBe(true);
      const querySchemas = new Map(
        spec.operation.parameters.map(derefOpenApi).map((parameter) => [parameter.name, parameter.schema])
      );
      for (const [key, value] of Object.entries(request.query ?? {})) {
        expect(querySchemas.has(key), name).toBe(true);
        expect(validateWithOpenApiRef(querySchemas.get(key), value).valid, name).toBe(true);
      }
      if (response.status < 400) {
        expect(validateOperationResponse(operation_id, response.status, response.body).valid, name).toBe(true);
      } else {
        expect(matchesProblemResponse(operation_id, response.status, response.body), name).toBe(true);
      }
    }
  });

  it.each(api02Examples.cases)('binds API-02 HTTP fixture $name', async ({ operation_id, request, response }) => {
    const baseUrl = 'http://127.0.0.1:8000';
    const client = createApiClient({
      mode: TRANSPORT_MODES.LIVE_HTTP, baseUrl,
      fetchImpl: async (url, options) => {
        const address = new URL(url);
        expect(address.pathname).toBe(request.path);
        expect(options.method).toBe(request.method);
        expect(Object.fromEntries(address.searchParams)).toEqual(Object.fromEntries(
          Object.entries(request.query ?? {}).map(([name,value]) => [name,String(value)])
        ));
        if (request.body) expect(JSON.parse(options.body)).toEqual(request.body);
        else expect(options.body).toBeUndefined();
        return new Response(JSON.stringify(response.body), {status:response.status,
          headers:{'content-type':'application/json',...response.headers}});
      },
    });
    const operation = client[operation_id](request.body ?? request.query);
    if (response.status === 200) await expect(operation).resolves.toEqual(response.body);
    else await expect(operation).rejects.toMatchObject({status:response.status,code:response.body.code});
  });

  it('validates frontend-only synthetic lifecycle scenarios (RUNNING, FAILED, ABORTED, 503) against OpenAPI schemas', () => {
    const runViewSchema = { $ref: `${OPENAPI_URI}#/components/schemas/RunView` };
    const problemSchema = { $ref: `${OPENAPI_URI}#/components/schemas/Problem` };

    for (const status of ['RUNNING', 'FAILED', 'ABORTED']) {
      const view = FRONTEND_SYNTHETIC_RUN_VIEWS[status];
      expect(view.run.data_origin).toBe('SYNTHETIC');
      expect(view.run.status).toBe(status);
      const res = validateWithOpenApiRef(runViewSchema, view);
      expect(res.valid, `RunView ${status}: ${JSON.stringify(res.errors)}`).toBe(true);
    }

    const probRes = validateWithOpenApiRef(problemSchema, FRONTEND_SYNTHETIC_503_PROBLEM);
    expect(probRes.valid, `Problem 503: ${JSON.stringify(probRes.errors)}`).toBe(true);
  });

  it('validates client responses against OpenAPI schemas for interactive synthetic scenarios', async () => {
    const client = createApiClient({
      mode: TRANSPORT_MODES.SYNTHETIC_MOCK,
      syntheticTransport: createSyntheticTransport({
        initialScenario: FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE,
      }),
    });

    const health = await client.getHealth();
    expect(validateWithOpenApiRef({ $ref: `${OPENAPI_URI}#/components/schemas/Health` }, health).valid).toBe(true);

    const caps = await client.getCapabilities();
    expect(validateWithOpenApiRef({ $ref: `${OPENAPI_URI}#/components/schemas/Capabilities` }, caps).valid).toBe(true);

    const products = await client.listProducts();
    expect(validateWithOpenApiRef({ $ref: `${OPENAPI_URI}#/components/schemas/ProductPage` }, products).valid).toBe(true);

    const datasets = await client.listDatasets();
    expect(validateWithOpenApiRef({ $ref: `${OPENAPI_URI}#/components/schemas/DatasetPage` }, datasets).valid).toBe(true);

    const obsPage = await client.listObservations({
      dataset_id: 'dataset:synthetic-006',
      limit: 2,
      acquired_from: '2000-01-01T00:00:00Z',
      acquired_to: '2000-01-01T00:01:00Z',
    });
    expect(validateWithOpenApiRef({ $ref: `${OPENAPI_URI}#/components/schemas/ObservationPage` }, obsPage).valid).toBe(true);
  });

  it('rejects malformed payloads and negative schema compatibility cases', () => {
    const obsSchema = { $ref: `${OPENAPI_URI}#/components/schemas/Observation` };
    const reviewSchema = { $ref: `${OPENAPI_URI}#/components/schemas/ConfigurationReview` };
    const validObs = syntheticApiV1.cases.find((c) => c.name === 'synthetic_observation_detail').response
      .body.observation;

    // Negative 1: invalid UTC format / non-Z offset
    const badTimeObs = {
      ...validObs,
      acquisition: { ...validObs.acquisition, utc: '2000-01-01T00:00:00+05:30' },
    };
    expect(validateWithOpenApiRef(obsSchema, badTimeObs).valid).toBe(false);

    // Negative 2: invalid FRP negative value
    const badFrpObs = {
      ...validObs,
      native_measurements: [{ ...validObs.native_measurements[0], value: -1 }],
    };
    expect(validateWithOpenApiRef(obsSchema, badFrpObs).valid).toBe(false);

    // Negative 3: ADMISSIBLE ConfigurationReview with non-empty issues or null configuration
    const badAdmissibleReview = {
      configuration: null,
      verdict: 'ADMISSIBLE',
      issues: [],
      warnings: [],
    };
    expect(validateWithOpenApiRef(reviewSchema, badAdmissibleReview).valid).toBe(false);

    // Negative 4: Unknown query key fails in buildQueryString
    expect(() => buildQueryString(OPERATIONS.listObservations.queryParams, { unknown_key: 1 })).toThrow(
      /Unknown query parameter/
    );

    // Negative 5: Missing path parameter fails in buildPath
    expect(() => buildPath(OPERATIONS.getDataset.pathTemplate, {})).toThrow(/Missing required path parameter/);

    // Negative 6: direct inline helper check works cleanly
    const healthOk = validateAgainstSchemaObj({ $ref: '#/components/schemas/Health' }, { status: 'ok' });
    expect(healthOk.valid).toBe(true);
  });
});
