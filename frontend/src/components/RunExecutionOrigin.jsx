import { getComputedManifest, hasPublicationEvidence, isAlg01 } from '@/services/executionOrigin.js';

export function RunExecutionOrigin({ runView, evidenceItems = null, builtInMock = false, unavailable = false }) {
  const { run, configuration } = runView;
  const parameters = run.execution_parameters;
  const marker = parameters?.execution_origin_v1;
  const isSimulation = run.data_origin === 'SYNTHETIC' && (
    (marker === 'FIXTURE_SIMULATION' && parameters.publication_profile === 'synthetic' &&
      !isAlg01(configuration) && run.config_id === configuration.config_id &&
      run.algorithm_versions?.[configuration.algorithm] === configuration.algorithm_version &&
      Object.keys(run.algorithm_versions).length === 1) ||
    (marker === undefined && builtInMock)
  );

  let description = 'Execution origin could not be verified.';
  if (run.status !== 'COMPLETED' || !runView.summary || runView.failure) {
    description = 'No published result.';
  } else if (unavailable) {
    description = 'Publication verification is unavailable after a read error.';
  } else if (isSimulation) {
    description = 'Simulated fixture result.';
  } else if (getComputedManifest(runView) && evidenceItems === null) {
    description = 'Checking publication evidence…';
  } else if (hasPublicationEvidence(runView, evidenceItems)) {
    description = 'Verified ALG-01 computation. Experimental method.';
  }

  return <p className="field__hint" role="status"><strong>Execution origin</strong> · {description}</p>;
}
