/**
 * Frontend-only synthetic test scenarios separated from authoritative contracts/examples/synthetic_api_v1.json.
 *
 * Used strictly to exercise UI lifecycle states (RUNNING, FAILED, ABORTED, 503, paginated run outputs)
 * that are defined in OpenAPI 3.1.2 / Common Observation Schema 0.1.0. Every payload conforms to the
 * approved OpenAPI schemas and preserves data_origin: "SYNTHETIC" without inventing validated scientific results.
 */

export const FRONTEND_SCENARIO_IDS = {
  COMPLETED_FIXTURE: 'completed_fixture',
  PLANNED_POLLING: 'planned_then_completed',
  RUN_FAILED: 'frontend_synthetic_failed',
  RUN_ABORTED: 'frontend_synthetic_aborted',
  TRANSIENT_503: 'frontend_synthetic_503',
};

export const FRONTEND_SCENARIO_LABELS = {
  [FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE]:
    'Authoritative completed run fixture (run:0000…0004)',
  [FRONTEND_SCENARIO_IDS.PLANNED_POLLING]:
    'Simulated lifecycle polling: PLANNED → RUNNING → COMPLETED',
  [FRONTEND_SCENARIO_IDS.RUN_FAILED]:
    'Frontend synthetic FAILED run (run:0000…0091)',
  [FRONTEND_SCENARIO_IDS.RUN_ABORTED]:
    'Frontend synthetic ABORTED run (run:0000…0092)',
  [FRONTEND_SCENARIO_IDS.TRANSIENT_503]:
    'Simulated 503 TEMPORARY_LIMITATION error state',
};

const BASELINE_CONFIG = {
  schema_version: '0.1.0',
  identity_version: '1',
  algorithm: 'HAVERSINE_BASELINE',
  algorithm_version: 'draft-1',
  maturity: 'EXPERIMENTAL',
  max_acquisition_delta_s: 1800,
  time_policy: 'REPORTED_UTC_MINUTE_OR_FINER',
  parameters: {
    max_centroid_distance_m: 2000,
    earth_radius_m: 6371000,
  },
  config_id: 'config:917313a9f44f78ec17254a50893900bc9165465195566da3b8113ede8a8fa4ca',
};

const BASE_MANIFEST = {
  ref: 'fixture:association-manifest',
  sha256: 'e137f919ea10b5beea3937dab5bc3551f94c6b738ade2943d97bd1cc86d79545',
};

const BASE_INPUTS = [
  {
    ref: 'fixture:modis.csv',
    sha256: 'b5d956e77f9384ebde7c6a4fb2aa8641a99a675a6b688f849c1ee1b98c407e2c',
  },
  {
    ref: 'fixture:viirs.csv',
    sha256: '849bc1ebfe96578db9a3535cd63b8a3e5d14fc84cf4d76ca7e7faad3cab5109f',
  },
  {
    ref: 'fixture:result-observations',
    sha256: '7331b00390fcba39b3ed63926087faa61e09a4ee11afd0ef78c4f0884462ab2f',
  },
];

const BASE_WARNINGS = [
  {
    code: 'EXPERIMENTAL_METHOD',
    message: 'The simulated baseline uses experimental thresholds and reported times.',
  },
  {
    code: 'COVERAGE_UNKNOWN',
    message: 'The example observations cannot establish actual observation coverage.',
  },
];

export const FRONTEND_SYNTHETIC_RUN_VIEWS = {
  RUNNING: {
    run: {
      run_id: 'run:00000000-0000-4000-8000-000000000004',
      schema_version: '0.1.0',
      data_origin: 'SYNTHETIC',
      purpose: 'ASSOCIATION',
      config_id: BASELINE_CONFIG.config_id,
      manifest: BASE_MANIFEST,
      inputs: BASE_INPUTS,
      algorithm_versions: {
        HAVERSINE_BASELINE: 'draft-1',
      },
      source_commit: null,
      dependency_versions: {},
      status: 'RUNNING',
      created_at: '2000-01-01T01:00:00Z',
      started_at: '2000-01-01T01:00:00Z',
      finished_at: null,
      warnings: [],
      failures: [],
      outputs: [],
      missing_reasons: {
        '/source_commit': 'NOT_APPLICABLE',
        '/finished_at': 'NOT_EVALUATED',
      },
      limitations: [
        'Frontend-only synthetic RUNNING intermediate state; results are not published until COMPLETED.',
      ],
      recipe_id: 'recipe:c25c5ddb7230d4636d45c39be6aba6a27006593bab3b364a3e0e706e56cbd183',
    },
    dataset_id: 'dataset:synthetic-006',
    configuration: BASELINE_CONFIG,
    summary: null,
    warnings: BASE_WARNINGS,
    failure: null,
  },
  FAILED: {
    run: {
      run_id: 'run:00000000-0000-4000-8000-000000000091',
      schema_version: '0.1.0',
      data_origin: 'SYNTHETIC',
      purpose: 'ASSOCIATION',
      config_id: BASELINE_CONFIG.config_id,
      manifest: BASE_MANIFEST,
      inputs: BASE_INPUTS,
      algorithm_versions: {
        HAVERSINE_BASELINE: 'draft-1',
      },
      source_commit: null,
      dependency_versions: {},
      status: 'FAILED',
      created_at: '2000-01-01T01:00:00Z',
      started_at: '2000-01-01T01:00:01Z',
      finished_at: '2000-01-01T01:00:02Z',
      warnings: [],
      failures: ['SYNTHETIC_FAILURE_TEST'],
      outputs: [],
      missing_reasons: {
        '/source_commit': 'NOT_APPLICABLE',
      },
      limitations: [
        'Frontend-only synthetic FAILED lifecycle scenario; no partial results were published.',
      ],
      recipe_id: 'recipe:c25c5ddb7230d4636d45c39be6aba6a27006593bab3b364a3e0e706e56cbd183',
    },
    dataset_id: 'dataset:synthetic-006',
    configuration: BASELINE_CONFIG,
    summary: null,
    warnings: BASE_WARNINGS,
    failure: {
      code: 'PROCESSING_FAILED',
      message:
        'Frontend-only synthetic failure scenario: simulated processing aborted without publishing results.',
      requirement_id: 'NFR-002',
    },
  },
  ABORTED: {
    run: {
      run_id: 'run:00000000-0000-4000-8000-000000000092',
      schema_version: '0.1.0',
      data_origin: 'SYNTHETIC',
      purpose: 'ASSOCIATION',
      config_id: BASELINE_CONFIG.config_id,
      manifest: BASE_MANIFEST,
      inputs: BASE_INPUTS,
      algorithm_versions: {
        HAVERSINE_BASELINE: 'draft-1',
      },
      source_commit: null,
      dependency_versions: {},
      status: 'ABORTED',
      created_at: '2000-01-01T01:00:00Z',
      started_at: null,
      finished_at: '2000-01-01T01:00:03Z',
      warnings: [],
      failures: [],
      outputs: [],
      missing_reasons: {
        '/source_commit': 'NOT_APPLICABLE',
        '/started_at': 'NOT_EVALUATED',
      },
      limitations: [
        'Frontend-only synthetic ABORTED lifecycle scenario; deliberately stopped before execution.',
      ],
      recipe_id: 'recipe:c25c5ddb7230d4636d45c39be6aba6a27006593bab3b364a3e0e706e56cbd183',
    },
    dataset_id: 'dataset:synthetic-006',
    configuration: BASELINE_CONFIG,
    summary: null,
    warnings: BASE_WARNINGS,
    failure: null,
  },
};

export const FRONTEND_SYNTHETIC_503_PROBLEM = {
  code: 'TEMPORARY_LIMITATION',
  status: 503,
  message: 'Frontend-only synthetic 503 scenario: service temporarily unavailable.',
  request_id: 'frontend-synthetic-503',
  issues: [],
};
