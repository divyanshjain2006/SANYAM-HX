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
  return Boolean(manifest && evidenceItems?.some((item) =>
    item.kind === 'OUTPUT_MANIFEST' && item.run_id === runView.run.run_id &&
    item.data_origin === runView.run.data_origin &&
    item.artifact.ref === manifest.ref && item.artifact.sha256 === manifest.sha256));
}
