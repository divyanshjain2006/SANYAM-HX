import { ApiClientError } from './apiErrors.js';
import { getComputedManifest, isAlg01, readPublicationEvidence } from './executionOrigin.js';

function integrityError(message) {
  return new ApiClientError({ code: 'EVIDENCE_IDENTITY_CONFLICT', message });
}

function declarations(entries) {
  const result = new Map();
  for (const { ref, sha256 } of entries) {
    if (result.has(ref) && result.get(ref) !== sha256) {
      throw integrityError('The selected run has conflicting artifact declarations.');
    }
    result.set(ref, sha256);
  }
  return result;
}

// These references have a defined purpose in the accepted execution publication.
function publicationReference(runId, ref) {
  return ['associations', 'dispositions', 'scientific-result', 'method-provenance', 'output-manifest']
    .some((kind) => ref === `${runId}:${kind}`);
}

function requiresPublication(view) {
  const { run, configuration } = view;
  return isAlg01(configuration) || run.execution_parameters?.execution_origin_v1 === 'ALG01_COMPUTED' ||
    run.execution_parameters?.publication_profile === 'verified-method' ||
    run.outputs.some(({ ref }) => publicationReference(run.run_id, ref));
}

function publicationUnavailable(message) {
  return new ApiClientError({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE', message });
}

export async function verifyOutputManifest(run, manifest) {
  const inputs = new Set([run.manifest, ...run.inputs].map(({ ref }) => ref));
  const refs = new Set();
  const entries = [];
  for (const { ref, sha256 } of run.outputs) {
    if (refs.has(ref) || inputs.has(ref) || !ref.isWellFormed()) {
      throw publicationUnavailable('The output publication contains an incompatible artifact declaration.');
    }
    refs.add(ref);
    if (ref !== manifest.ref) entries.push({ ref, sha256 });
  }
  if (!globalThis.crypto?.subtle) {
    throw publicationUnavailable('Output manifest verification requires browser digest support.');
  }
  // The accepted publisher hashes the RFC 8785 array in publication order.
  // These two string-valued keys are already in canonical object order.
  const bytes = new TextEncoder().encode(JSON.stringify(entries));
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  const hex = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
  if (hex !== manifest.sha256) {
    throw publicationUnavailable('The complete output set does not match the run output manifest.');
  }
}

function inspectRows(run, evidence, exports, { manifest, verifiedPublication, previousOutputs }) {
  const declaredInputs = declarations([run.manifest, ...run.inputs]);
  const isPublishedReference = (ref) => publicationReference(run.run_id, ref) || previousOutputs?.has(ref);
  const visibleManifest = isPublishedReference(run.manifest.ref) ? null : run.manifest;
  const visibleInputs = run.inputs.filter(({ ref }) => !isPublishedReference(ref));
  const outputClaims = new Set(evidence.items.filter((row) => row.kind === 'OUTPUT_MANIFEST')
    .map((row) => row.artifact.ref));
  const visibleOutputs = verifiedPublication ? run.outputs.filter(({ ref }) =>
    !declaredInputs.has(ref) && (!outputClaims.has(ref) || manifest?.ref === ref)) : [];
  const outputDigests = declarations(visibleOutputs);
  const observedExports = new Map(outputDigests);

  function requireRun(row) {
    if (row.run_id !== run.run_id || row.data_origin !== run.data_origin) {
      throw integrityError('An evidence or export record belongs to another run or origin.');
    }
  }

  function inspectEvidenceRow(row) {
    requireRun(row);
    // A declared digest alone cannot establish the purpose of a report.
    const authority = row.kind === 'INPUT_MANIFEST' ? visibleManifest
      : row.kind === 'OUTPUT_MANIFEST' ? manifest : null;
    if (!authority) return { ...row, artifact: null };
    if (row.artifact.ref !== authority.ref) {
      throw integrityError('A manifest reference does not match its selected-run declaration.');
    }
    if (row.artifact.sha256 !== authority.sha256) {
      throw integrityError('An artifact digest conflicts with the current inspection.');
    }
    return row;
  }

  const evidenceItems = evidence.items.map(inspectEvidenceRow);
  const exportItems = exports.items.map((row) => {
    requireRun(row);
    if (row.config_id !== run.config_id) {
      throw integrityError('An export record belongs to another configuration.');
    }
    const { artifact } = row;
    if (!verifiedPublication || !artifact || declaredInputs.has(artifact.ref)) {
      return { ...row, artifact: null };
    }
    const { ref, sha256 } = artifact;
    if (observedExports.has(ref) && observedExports.get(ref) !== sha256) {
      throw integrityError('An artifact digest conflicts with the current inspection.');
    }
    observedExports.set(ref, sha256);
    return { ...row, artifact: outputDigests.get(ref) === sha256 ? artifact : null };
  });
  return { evidenceItems, exportItems, visibleInputs, visibleManifest, visibleOutputs };
}

function immutableDeclarationsMatch(established, current) {
  return [...established].every(([ref, digest]) => current.get(ref) === digest);
}

function rememberDeclarations(ledger, key, view, rows, publicationRequired, verifiedPublication) {
  const { run } = view;
  const scope = JSON.stringify([view.dataset_id, run.data_origin, run.config_id, run.manifest.ref]);
  const inputs = declarations([...(rows.visibleManifest ? [rows.visibleManifest] : []), ...rows.visibleInputs]);
  const established = ledger.get(key);
  if (established && (established.scope !== scope || !immutableDeclarationsMatch(established.inputs, inputs))) {
    throw integrityError('The run conflicts with its previously verified immutable declarations.');
  }
  const outputs = verifiedPublication ? declarations(rows.visibleOutputs) : established?.outputs ?? new Map();
  if (!publicationRequired && established && !immutableDeclarationsMatch(established.outputs, outputs)) {
    throw integrityError('The run conflicts with its previously verified immutable declarations.');
  }
  ledger.set(key, { scope, inputs, outputs, publicationRequired });
}

export async function inspectEvidence({
  client, runId, datasetId, grouped, ledger, ledgerKey, signal, isCurrent,
}) {
  const options = { signal };
  const groupedSnapshot = grouped?.publication ?? grouped?.inputInspection;
  const [view, firstEvidence, exports] = await Promise.all([
    groupedSnapshot?.view ?? client.getRun(runId, options),
    groupedSnapshot ? { items: groupedSnapshot.evidenceItems, next_cursor: null }
      : client.listEvidence(runId, {}, options),
    grouped ? { items: [], next_cursor: null } : client.listExports(runId, {}, options),
  ]);
  if (!isCurrent()) return null;
  const { run } = view;
  if (run.run_id !== runId || run.config_id !== view.configuration.config_id ||
      (datasetId && view.dataset_id !== datasetId)) {
    throw integrityError('The run does not match the selected run, dataset or configuration.');
  }
  const publicationRequired = !!grouped || requiresPublication(view) ||
    ledger.get(ledgerKey)?.publicationRequired === true;
  const computed = getComputedManifest(view);
  const previousOutputs = grouped ? null : ledger.get(ledgerKey)?.outputs;
  let evidence = groupedSnapshot ? firstEvidence : null;
  let manifest = null;
  let publicationError = grouped?.inputInspection?.error ?? null;

  try {
    if (!groupedSnapshot) {
      const scopedEvidence = {
        listEvidence(id, query, readOptions) {
          return query.cursor ? client.listEvidence(id, query, readOptions) : firstEvidence;
        },
      };
      const items = await readPublicationEvidence(scopedEvidence, view, signal, { inspection: true });
      evidence = { items, next_cursor: null };
    }
    if (computed && (!grouped || grouped.publication)) {
      await verifyOutputManifest(run, computed);
      if (previousOutputs?.size && (previousOutputs.size !== run.outputs.length ||
          !immutableDeclarationsMatch(previousOutputs, declarations(run.outputs)))) {
        throw publicationUnavailable('The completed output set conflicts with the previously verified publication.');
      }
      manifest = computed;
    }
  } catch (error) {
    if (!isCurrent()) return null;
    if (error.code !== 'PUBLICATION_EVIDENCE_UNAVAILABLE') throw error;
    if (!evidence && !error.inputEvidence) throw error;
    if (error.inputEvidence) evidence = { items: error.inputEvidence, next_cursor: null };
    publicationError = error;
  }
  if (!isCurrent()) return null;
  const verifiedPublication = !publicationError && (!publicationRequired || !!manifest);
  const rows = inspectRows(run, evidence, exports, {
    manifest, verifiedPublication, previousOutputs,
  });
  if (!grouped) rememberDeclarations(ledger, ledgerKey, view, rows, publicationRequired, verifiedPublication);

  return {
    view,
    ...rows,
    publicationError,
    evidenceCursor: evidence.next_cursor,
    exportCursor: exports.next_cursor,
    canCopy: !grouped || !!groupedSnapshot,
    canShowOutputs: verifiedPublication,
  };
}
