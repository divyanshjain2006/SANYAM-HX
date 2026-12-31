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

export async function readPublicationEvidence(client, runView, signal, {
  complete = false, inspection = false,
} = {}) {
  const manifest = getComputedManifest(runView);
  const unavailable = (message) => new ApiClientError({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE', message });
  const invalidIdentity = (message) => new ApiClientError({
    code: inspection ? 'EVIDENCE_IDENTITY_CONFLICT' : 'PUBLICATION_EVIDENCE_UNAVAILABLE',
    message,
  });

  function incompleteEvidence(message) {
    const error = invalidIdentity(message);
    if (inspection) error.incompleteEvidence = true;
    return error;
  }

  if (!manifest && !inspection) throw unavailable('The run lacks a verifiable output manifest reference.');

  const { run_id, data_origin, inputs, outputs } = runView.run;
  const seenCursors = new Set();
  const evidenceById = new Map();
  const artifactDigests = new Map();
  const inputRefs = new Set([runView.run.manifest, ...inputs].map(({ ref }) => ref));
  let outputError = null;
  let foundManifest = false;
  let cursor = null;

  function conflictsWithArtifact({ ref, sha256 }) {
    return artifactDigests.has(ref) && artifactDigests.get(ref) !== sha256;
  }

  function reconcileArtifact(artifact) {
    if (conflictsWithArtifact(artifact)) {
      throw invalidIdentity('Publication evidence contains conflicting artifact digests.');
    }
    artifactDigests.set(artifact.ref, artifact.sha256);
  }

  function hasOutputIdentityConflict(item) {
    const previous = evidenceById.get(item.id);
    if (!previous) {
      evidenceById.set(item.id, item);
      return;
    }

    let conflict;
    if (previous.kind !== item.kind || previous.description !== item.description ||
        previous.artifact.ref !== item.artifact.ref) {
      conflict = 'Publication evidence contains conflicting records for the same ID.';
    } else if (previous.artifact.sha256 !== item.artifact.sha256) {
      conflict = 'An artifact digest conflicts with the previous record for the same ID.';
    }
    if (!conflict) return;

    if (inspection && previous.kind === 'OUTPUT_MANIFEST' && item.kind === 'OUTPUT_MANIFEST') {
      // Keep the ID for subsequent cross-role checks. Only the publication proof has failed.
      outputError = unavailable(conflict);
      return true;
    }
    throw invalidIdentity(conflict);
  }

  [runView.run.manifest, ...inputs].forEach(reconcileArtifact);
  if (manifest) {
    for (const artifact of outputs) {
      if (inspection && inputRefs.has(artifact.ref)) {
        outputError ??= unavailable('An output declaration reuses an input reference.');
      } else if (inspection && conflictsWithArtifact(artifact)) {
        outputError ??= unavailable('Publication evidence contains conflicting artifact digests.');
      } else {
        reconcileArtifact(artifact);
      }
    }
  }

  for (let index = 0; index < MAX_EVIDENCE_PAGES; index += 1) {
    signal.throwIfAborted();
    const page = await client.listEvidence(run_id, cursor ? { cursor } : {}, { signal });
    signal.throwIfAborted();
    if (!validateOperationResponse('listEvidence', 200, page).valid) {
      throw invalidIdentity('A publication evidence page did not match the API contract.');
    }
    const next = page.next_cursor;
    if (next !== null && seenCursors.has(next)) {
      throw incompleteEvidence('Publication evidence contains a repeated continuation cursor.');
    }

    for (const item of page.items) {
      if (item.run_id !== run_id || item.data_origin !== data_origin) {
        throw invalidIdentity('An evidence record belongs to another run or origin.');
      }
      // Record identity includes every role, even an output claim that publication verification will discard.
      if (hasOutputIdentityConflict(item)) continue;

      if (item.kind === 'OUTPUT_MANIFEST' && manifest) {
        if (inspection && inputRefs.has(item.artifact.ref)) {
          outputError ??= unavailable('An output declaration reuses an input reference.');
          continue;
        }
        if (item.artifact.ref !== manifest.ref || item.artifact.sha256 !== manifest.sha256) {
          const error = unavailable('Publication evidence conflicts with the run output manifest.');
          if (!inspection) throw error;
          outputError = error;
          continue;
        }
        foundManifest = true;
      }

      if (!inspection || (manifest && (item.kind === 'INPUT_MANIFEST' || item.kind === 'OUTPUT_MANIFEST'))) {
        reconcileArtifact(item.artifact);
      } else if (manifest && !inputRefs.has(item.artifact.ref) && conflictsWithArtifact(item.artifact)) {
        outputError ??= unavailable('Publication evidence contains conflicting artifact digests.');
      }
    }
    if (next === null) {
      const records = [...evidenceById.values()];
      if (!outputError && (foundManifest || !manifest)) return records;
      const error = outputError
        ?? unavailable('A matching output manifest was unavailable within the publication evidence pages.');
      if (inspection) error.inputEvidence = records.filter(({ kind }) => kind === 'INPUT_MANIFEST');
      throw error;
    }
    if (foundManifest && !complete && !inspection) return [...evidenceById.values()];
    seenCursors.add(next);
    cursor = next;
  }
  if (inspection || foundManifest) {
    throw incompleteEvidence('The evidence snapshot is incomplete at the 16-page verification limit.');
  }
  throw unavailable('A matching output manifest was unavailable within the publication evidence pages.');
}

export function readGroupedPublicationEvidence(client, view, signal) {
  return readPublicationEvidence(client, view, signal, { complete: true });
}
