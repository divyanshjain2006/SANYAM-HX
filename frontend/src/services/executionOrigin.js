import { ApiClientError } from './apiErrors.js';
import { validateOperationResponse } from './contractValidator.js';

const MAX_EVIDENCE_PAGES = 16;

export const ALG01_ALGORITHM = 'HAVERSINE_BASELINE';
export const ALG01_VERSION = 'alg-01-v1';

export function isAlg01(configuration) {
  return configuration?.algorithm === ALG01_ALGORITHM && configuration.algorithm_version === ALG01_VERSION;
}

export function getComputedManifest(runView) {
  if (!runView) return null;
  const { run, configuration, summary, failure } = runView;
  const parameters = run.execution_parameters;
  if (parameters?.execution_origin_v1 !== 'ALG01_COMPUTED' ||
      parameters.publication_profile !== 'verified-method' ||
      run.data_origin !== 'SYNTHETIC' || run.status !== 'COMPLETED' || !summary || failure ||
      !isAlg01(configuration) || run.config_id !== configuration.config_id ||
      run.algorithm_versions?.[ALG01_ALGORITHM] !== ALG01_VERSION ||
      Object.keys(run.algorithm_versions).length !== 1) return null;

  const outputs = run.outputs ?? [];
  const refs = ['scientific-result', 'method-provenance', 'output-manifest']
    .map((kind) => outputs.filter(({ ref }) => ref === `${run.run_id}:${kind}`));
  return refs.every((matches) => matches.length === 1) ? refs[2][0] : null;
}

export function hasPublicationEvidence(runView, evidenceItems) {
  const manifest = getComputedManifest(runView);
  const outputs = evidenceItems?.filter((item) => item.kind === 'OUTPUT_MANIFEST');
  return Boolean(manifest && outputs?.length && outputs.every((item) =>
    item.run_id === runView.run.run_id &&
    item.data_origin === runView.run.data_origin &&
    item.artifact.ref === manifest.ref && item.artifact.sha256 === manifest.sha256));
}

export async function readPublicationEvidence(client, runView, signal, { complete = false } = {}) {
  const manifest = getComputedManifest(runView);

  function unavailable(message) {
    return new ApiClientError({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE', message });
  }

  if (!manifest) throw unavailable('The run lacks a verifiable output manifest reference.');

  const { run_id, data_origin, inputs, outputs } = runView.run;
  const seenCursors = new Set();
  const evidenceById = new Map();
  const artifactDigests = new Map();
  let foundManifest = false;
  let cursor = null;

  function reconcileArtifact({ ref, sha256 }) {
    if (artifactDigests.has(ref) && artifactDigests.get(ref) !== sha256) {
      throw unavailable('Publication evidence contains conflicting artifact digests.');
    }
    artifactDigests.set(ref, sha256);
  }

  [runView.run.manifest, ...inputs, ...outputs].forEach(reconcileArtifact);

  for (let index = 0; index < MAX_EVIDENCE_PAGES; index += 1) {
    signal.throwIfAborted();
    const page = await client.listEvidence(run_id, cursor ? { cursor } : {}, { signal });
    signal.throwIfAborted();
    if (!validateOperationResponse('listEvidence', 200, page).valid) {
      throw unavailable('A publication evidence page did not match the API contract.');
    }
    const next = page.next_cursor;
    if (next !== null && seenCursors.has(next)) {
      throw unavailable('Publication evidence contains a repeated continuation cursor.');
    }

    for (const item of page.items) {
      if (item.run_id !== run_id || item.data_origin !== data_origin) {
        throw unavailable('A publication evidence page conflicts with the selected run.');
      }
      if (item.kind === 'OUTPUT_MANIFEST') {
        if (item.artifact.ref !== manifest.ref || item.artifact.sha256 !== manifest.sha256) {
          throw unavailable('Publication evidence conflicts with the run output manifest.');
        }
        foundManifest = true;
      }
      reconcileArtifact(item.artifact);
      const previous = evidenceById.get(item.id);
      if (previous) {
        if (previous.kind !== item.kind || previous.description !== item.description ||
            previous.artifact.ref !== item.artifact.ref) {
          throw unavailable('Publication evidence contains conflicting records for the same ID.');
        }
      } else {
        evidenceById.set(item.id, item);
      }
    }
    if (foundManifest && (!complete || next === null)) return [...evidenceById.values()];
    if (next === null) break;
    seenCursors.add(next);
    cursor = next;
  }
  if (foundManifest) throw unavailable('The evidence snapshot is incomplete at the 16-page verification limit.');
  throw unavailable('A matching output manifest was unavailable within the publication evidence pages.');
}

export function readGroupedPublicationEvidence(client, view, signal) {
  return readPublicationEvidence(client, view, signal, { complete: true });
}
