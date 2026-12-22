import { ApiClientError } from '@/services/apiErrors.js';
import { getRunSubmissionRetrySignature } from '@/services/apiClient.js';
import { isAlg01 } from '@/services/executionOrigin.js';

export const RESEARCH_PRESET = Object.freeze({ id: 'alg01-research-baseline', version: '1' });

export function hasApi02Capability(client, status, key) {
  const capabilities = status.capabilities;
  const features = capabilities?.features.filter(feature => feature.key === key) ?? [];
  return client?.mode === 'LIVE_HTTP' && !status.loading && !status.error &&
    capabilities?.environment === 'SYNTHETIC_MOCK' &&
    features.length === 1 && features[0].status === 'AVAILABLE';
}

const sameJson = (left, right) =>
  getRunSubmissionRetrySignature(null, null, left) === getRunSubmissionRetrySignature(null, null, right);

export async function resolveDatasetConfiguration(client, request, knownRevisions, signal) {
  const response = await client.resolveConfiguration(request, { signal });
  if (signal.aborted) return null;
  const { dataset_id, dataset_revision, preset, review } = response;
  const configuration = review.configuration;
  const revisionKey = JSON.stringify([client.scopeKey, dataset_id]);
  const previous = knownRevisions.get(revisionKey);
  const overrides = request.overrides ?? {};
  const boundOverrides = configuration === null ? review.verdict === 'INCOMPATIBLE' :
    isAlg01(configuration) &&
    (overrides.max_acquisition_delta_s === undefined ||
      overrides.max_acquisition_delta_s === configuration.max_acquisition_delta_s) &&
    (overrides.max_centroid_distance_m === undefined ||
      overrides.max_centroid_distance_m === configuration.parameters.max_centroid_distance_m);
  if (dataset_id !== request.dataset_id || !sameJson(preset, request.preset) || !boundOverrides ||
      (previous && !sameJson(previous, dataset_revision))) {
    throw new ApiClientError({
      code: 'RESOLUTION_INTEGRITY_FAILURE',
      message: 'The server resolution conflicts with the requested configuration or known dataset revision.',
    });
  }
  return response;
}

export function matchesResolution(preview, fresh) {
  return fresh?.review.verdict === 'ADMISSIBLE' &&
    sameJson(preview.dataset_revision, fresh.dataset_revision) &&
    sameJson(preview.review.configuration, fresh.review.configuration);
}
