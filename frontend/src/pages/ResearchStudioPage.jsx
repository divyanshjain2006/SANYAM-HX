import { WorkspacePageHeader } from '@/components/WorkspacePageHeader.jsx';
import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { generateIdempotencyKey, getRunSubmissionRetrySignature } from '@/services/apiClient.js';
import { hasApi02Capability, matchesResolution, RESEARCH_PRESET, resolveDatasetConfiguration } from '@/services/api02.js';
import { ApiClientError, isAbortError } from '@/services/apiErrors.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';
import { parseRequiredFiniteNumber } from '@/utils/formatters.js';
import { EXAMPLE_RUN_QUERY, useExampleRun } from '@/hooks/useExampleRun.js';
import { runSelectionTarget } from '@/hooks/useRunSelection.js';
import { SensitivityDraft } from '@/components/SensitivityDraft.jsx';
import { Identifier } from '@/components/Identifier.jsx';
import { CatalogControls } from '@/components/CatalogControls.jsx';
import { DatasetProvenance } from '@/features/studio/DatasetProvenance.jsx';
import { usePagedCatalog } from '@/hooks/usePagedCatalog.js';
import { isAlg01, ALG01_ALGORITHM, ALG01_VERSION } from '@/services/executionOrigin.js';

const FUTURE_PHASES_UNAVAILABLE = [
  {
    name: 'Deterministic Footprint Screening (Phase 3)',
    reason: 'Geometry-first overlap/separation screening requires verified pixel footprints and is NOT_IMPLEMENTED.',
  },
  {
    name: 'FRP Harmonization & Forward Operators (Phase 4)',
    reason: 'Sensor-space FRP operators and observation opportunity masks are not qualified or available.',
  },
  {
    name: 'Sensitivity Sweeps & Ablation Studies (Phase 5)',
    reason: 'Multi-run matrix sweeps and algorithm comparison laboratories are unavailable in Phase 1.',
  },
  {
    name: 'Probabilistic & Hybrid Matching (Phase 6)',
    reason: 'Uncalibrated scores cannot be reported as probabilities; calibrated models require separate approval.',
  },
];

function focusStudioField(event, id) {
  event.preventDefault();
  document.getElementById(id)?.focus();
}

function getCapabilityKeyForAlgorithm(algorithmId) {
  if (algorithmId === 'HAVERSINE_BASELINE') return 'association:haversine';
  if (algorithmId === 'DETERMINISTIC_FOOTPRINT') return 'association:footprint';
  return null;
}

export function ResearchStudioPage() {
  const { isSynthetic, scenarioId } = useApiClient();
  return <ResearchStudio key={isSynthetic ? scenarioId : null} />;
}

function ResearchStudio() {
  const { client, isSynthetic, scenarioId, systemStatus, submissionAttempts, saveSubmissionAttempt, verifiedDatasetRevisions, refreshEpoch, transportScopeKey } = useApiClient();
  const exampleAvailable = useExampleRun();
  const navigate = useNavigate();
  const transportScope = client.scopeKey;

  const datasetCatalog = usePagedCatalog(client, 'listDatasets');
  const algorithmCatalog = usePagedCatalog(client, 'listAlgorithms');
  const presetCatalog = usePagedCatalog(client, 'listPresets');
  const [datasetChoice, setDatasetChoice] = useState(null);
  const [presetChoice, setPresetChoice] = useState(null);
  const [useResolver, setUseResolver] = useState(false);
  const [resolverDistance, setResolverDistance] = useState('');
  const [resolverTime, setResolverTime] = useState('');
  const [useExactConfiguration, setUseExactConfiguration] = useState(false);
  const [configurationJson, setConfigurationJson] = useState('');

  const selectedDataset = datasetChoice === null
    ? datasetCatalog.items[0] : datasetCatalog.items.find(({ id }) => id === datasetChoice);
  const defaultPreset = presetCatalog.firstItems.find(({ id }) => id === 'baseline-experimental-1')
    ?? presetCatalog.items[0];
  const selectedPreset = presetChoice === null
    ? defaultPreset : presetCatalog.items.find(({ id }) => id === presetChoice);
  const datasetId = selectedDataset?.id ?? '';
  const selectedPresetId = selectedPreset?.id ?? '';

  const [parameterEdits, setParameterEdits] = useState({});
  const maxDeltaS = parameterEdits.delta ?? String(selectedPreset?.configuration.max_acquisition_delta_s ?? '');
  const maxCentroidM = parameterEdits.centroid ?? String(selectedPreset?.configuration.parameters?.max_centroid_distance_m ?? '');
  const earthRadiusM = parameterEdits.radius ?? String(selectedPreset?.configuration.parameters?.earth_radius_m ?? '');
  const [injectIncompatibleParam, setInjectIncompatibleParam] = useState(false);

  // Request-bound validation state (P1-01)
  const validationSeqRef = useRef(0);
  const validationControllerRef = useRef(null);
  const [validationState, setValidationState] = useState({
    scopeKey: transportScope,
    validatedSignature: null,
    validatedDatasetId: null,
    review: null,
    validating: false,
    error: null,
  });

  // Form state. Submission attempts live at the provider.
  const [experimentLabel, setExperimentLabel] = useState('');
  const [allowHttpSimulation, setAllowHttpSimulation] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const submittingRef = useRef(false);

  useLayoutEffect(() => () => {
    validationControllerRef.current?.abort();
  }, [client]);

  const capabilities = systemStatus.capabilities;
  const environment = capabilities?.environment;
  const resolverAvailable = hasApi02Capability(client, systemStatus, 'configuration-resolution');
  const distance = resolverDistance.trim() ? parseRequiredFiniteNumber(resolverDistance, { min: 0, label: 'Distance' }) : null;
  const time = resolverTime.trim() ? parseRequiredFiniteNumber(resolverTime, { min: 0, label: 'Time' }) : null;
  const overrides = {
    ...(distance?.valid ? { max_centroid_distance_m: distance.value } : {}),
    ...(time?.valid ? { max_acquisition_delta_s: time.value } : {}),
  };
  const resolverRequest = useResolver && resolverAvailable && selectedDataset?.data_origin === 'SYNTHETIC' &&
    distance?.valid !== false && time?.valid !== false
    ? { dataset_id: datasetId, preset: RESEARCH_PRESET, ...(Object.keys(overrides).length ? { overrides } : {}) }
    : null;
  const submissionFeatures = capabilities?.features?.filter(({ key }) => key === 'run-submission') ?? [];
  const submissionAvailable = submissionFeatures.length === 1 && submissionFeatures[0].status === 'AVAILABLE';
  const haversineFeatures = capabilities?.features?.filter(({ key }) => key === 'association:haversine') ?? [];
  const alg01Methods = algorithmCatalog.items.filter(({ id, version }) =>
    id === ALG01_ALGORITHM && version === ALG01_VERSION);
  const supportsExactConfiguration = !isSynthetic && environment === 'SYNTHETIC_MOCK' &&
    selectedDataset?.data_origin === 'SYNTHETIC' && submissionAvailable &&
    haversineFeatures.length === 1 && haversineFeatures[0].status === 'AVAILABLE' &&
    alg01Methods.length === 1 && alg01Methods[0].availability === 'EXECUTABLE';

  const exactConfiguration = useMemo(() => {
    try {
      const configuration = JSON.parse(configurationJson);
      return isAlg01(configuration) && typeof configuration.config_id === 'string' ? configuration : null;
    } catch {
      return null;
    }
  }, [configurationJson]);
  const exactRequestText = useExactConfiguration && supportsExactConfiguration && exactConfiguration
    ? `{"dataset_id":${JSON.stringify(datasetId)},"selection":{"configuration":${configurationJson.trim()}}}`
    : null;

  const selectedMethods = algorithmCatalog.items.filter((a) => (useResolver || useExactConfiguration)
    ? a.id === ALG01_ALGORITHM && a.version === ALG01_VERSION
    : a.id === selectedPreset?.configuration.algorithm && a.version === selectedPreset?.configuration.algorithm_version);
  const selectedAlgorithm = selectedMethods.length === 1 ? selectedMethods[0] : null;

  const isHaversine = selectedPreset?.configuration.algorithm === 'HAVERSINE_BASELINE';

  // Strict form validation for Haversine parameters (P1-02)
  const fieldChecks = useMemo(() => {
    if (!isHaversine) {
      return {
        valid: Boolean(selectedPreset && datasetId),
        delta: { valid: true, value: null, error: null },
        centroid: { valid: true, value: null, error: null },
        radius: { valid: true, value: null, error: null },
      };
    }
    const delta = parseRequiredFiniteNumber(maxDeltaS, {
      min: 0,
      label: 'max_acquisition_delta_s',
    });
    const centroid = parseRequiredFiniteNumber(maxCentroidM, {
      min: 0,
      label: 'max_centroid_distance_m',
    });
    const radius = parseRequiredFiniteNumber(earthRadiusM, {
      exclusiveMin: 0,
      label: 'earth_radius_m',
    });
    return {
      valid: Boolean(datasetId) && delta.valid && centroid.valid && radius.valid,
      delta,
      centroid,
      radius,
    };
  }, [isHaversine, selectedPreset, datasetId, maxDeltaS, maxCentroidM, earthRadiusM]);

  // Canonical immutable snapshot signature binding validation results to exact inputs (P1-01)
  const resolverSignature = !useResolver ? null : JSON.stringify({
    request: resolverRequest, refreshEpoch, transportScopeKey, resolverDistance, resolverTime,
    executable: supportsExactConfiguration,
  });
  const currentSnapshotSignature = useMemo(
    () =>
      JSON.stringify({
        scopeKey: transportScope,
        resolverSignature,
        datasetId,
        selectedPresetId,
        useExactConfiguration,
        configurationJson,
        maxDeltaS: maxDeltaS.trim(),
        maxCentroidM: maxCentroidM.trim(),
        earthRadiusM: earthRadiusM.trim(),
        injectIncompatibleParam,
      }),
    [
      transportScope,
      resolverSignature,
      datasetId,
      selectedPresetId,
      useExactConfiguration,
      configurationJson,
      maxDeltaS,
      maxCentroidM,
      earthRadiusM,
      injectIncompatibleParam,
    ]
  );

  const latestSignatureRef = useRef(currentSnapshotSignature);
  useLayoutEffect(() => {
    latestSignatureRef.current = currentSnapshotSignature;
    return () => { if (useResolver) validationControllerRef.current?.abort(); };
  }, [currentSnapshotSignature, useResolver]);

  function invalidateReview() {
    if (validationControllerRef.current) {
      validationControllerRef.current.abort();
      validationControllerRef.current = null;
    }
    validationSeqRef.current += 1;
    setValidationState({
      scopeKey: transportScope,
      validatedSignature: null,
      validatedDatasetId: null,
      review: null,
      validating: false,
      error: null,
    });

  }

  function handlePresetChange(nextId) {
    setPresetChoice(nextId);
    handleResetToPresetDefaults();
  }

  function handleResetToPresetDefaults() {
    setInjectIncompatibleParam(false);
    setParameterEdits({});
    invalidateReview();
  }

  function restartCatalog(catalog) {
    invalidateReview();
    catalog.restart();
  }

  function buildValidateRequest() {
    if (!selectedPreset || !datasetId) return null;

    if (selectedPreset.configuration.algorithm === 'DETERMINISTIC_FOOTPRINT') {
      return {
        dataset_id: datasetId,
        selection: {
          configuration: selectedPreset.configuration,
        },
      };
    }

    if (!fieldChecks.valid) return null;

    const baseCfg = selectedPreset.configuration;
    const overrides = {};
    const numDelta = fieldChecks.delta.value;
    const numCentroid = fieldChecks.centroid.value;
    const numRadius = fieldChecks.radius.value;

    if (numDelta !== baseCfg.max_acquisition_delta_s) {
      overrides['/max_acquisition_delta_s'] = numDelta;
    }

    const paramsModified =
      (isSynthetic && injectIncompatibleParam) ||
      numCentroid !== baseCfg.parameters?.max_centroid_distance_m ||
      numRadius !== baseCfg.parameters?.earth_radius_m;

    if (paramsModified) {
      const paramObj = {
        max_centroid_distance_m: numCentroid,
      };
      if (isSynthetic && injectIncompatibleParam) {
        paramObj.spatial_relation = 'POSITIVE_AREA_INTERSECTION';
      } else {
        paramObj.earth_radius_m = numRadius;
      }
      overrides['/parameters'] = paramObj;
    }

    return {
      dataset_id: datasetId,
      selection: {
        preset_id: selectedPreset.id,
        overrides,
      },
    };
  }

  async function handleValidate(e) {
    e.preventDefault();
    const reqBody = useResolver ? resolverRequest : useExactConfiguration ? exactRequestText : buildValidateRequest();
    if (!reqBody || (useResolver && submittingRef.current)) return;

    if (validationControllerRef.current) {
      validationControllerRef.current.abort();
    }
    const controller = new AbortController();
    validationControllerRef.current = controller;
    validationSeqRef.current += 1;
    const mySeq = validationSeqRef.current;
    const snapshotSig = currentSnapshotSignature;
    const snapshotDatasetId = datasetId;

    setValidationState({
      scopeKey: transportScope,
      validatedSignature: null,
      validatedDatasetId: null,
      review: null,
      validating: true,
      requestSignature: snapshotSig,
      error: null,
    });

    try {
      const options = { signal: controller.signal };
      const resolution = useResolver
        ? await resolveDatasetConfiguration(client, reqBody, verifiedDatasetRevisions, controller.signal)
        : null;
      const result = useResolver ? resolution?.review : useExactConfiguration
        ? await client.validateExactConfiguration(reqBody, options)
        : await client.validateConfiguration(reqBody, options);
      if (
        controller.signal.aborted ||
        mySeq !== validationSeqRef.current ||
        latestSignatureRef.current !== snapshotSig
      ) {
        return;
      }
      if (resolution) {
        verifiedDatasetRevisions.set(JSON.stringify([transportScope, snapshotDatasetId]), resolution.dataset_revision);
      }
      setValidationState({
        scopeKey: transportScope,
        requestSignature: snapshotSig,
        resolution,
        validatedSignature: snapshotSig,
        validatedDatasetId: snapshotDatasetId,
        review: result,
        validating: false,
        error: null,
      });
    } catch (err) {
      if (
        !isAbortError(err) &&
        !controller.signal.aborted &&
        mySeq === validationSeqRef.current &&
        latestSignatureRef.current === snapshotSig
      ) {
        setValidationState({
          scopeKey: transportScope,
          validatedSignature: null,
          validatedDatasetId: null,
          review: null,
          validating: false,
          requestSignature: snapshotSig,
          error: err,
        });
      }
    }
  }

  const currentValidation = validationState.scopeKey === transportScope &&
    (!useResolver || validationState.requestSignature === currentSnapshotSignature);
  const effectiveValidation =
    currentValidation &&
    validationState.validatedSignature === currentSnapshotSignature
      ? validationState
      : {
          scopeKey: transportScope,
          validatedSignature: null,
          validatedDatasetId: null,
          review: null,
          validating:
            currentValidation ? validationState.validating : false,
          error: currentValidation ? validationState.error : null,
        };

  const { review, resolution } = effectiveValidation;
  const datasetOrigin = datasetCatalog.items.find((dataset) =>
    dataset.id === effectiveValidation.validatedDatasetId
  )?.data_origin;
  const isComputedExecution = supportsExactConfiguration && datasetOrigin === 'SYNTHETIC' &&
    (useResolver ? Boolean(resolution && resolverAvailable) :
      useExactConfiguration && exactConfiguration &&
      review?.configuration?.config_id === exactConfiguration.config_id);
  const isSimulation = !useResolver && !useExactConfiguration && !isAlg01(selectedPreset?.configuration) &&
    environment === 'SYNTHETIC_MOCK' && datasetOrigin === 'SYNTHETIC';
  const isRealExecution = !useResolver && !isSynthetic && !useExactConfiguration && !isAlg01(selectedPreset?.configuration) &&
    (environment === 'LOCAL' || environment === 'HOSTED') && datasetOrigin === 'REAL';
  const featureKey = selectedAlgorithm ? getCapabilityKeyForAlgorithm(selectedAlgorithm.id) : null;
  const matchingFeatures = capabilities?.features?.filter((feature) => feature.key === featureKey) ?? [];
  const deploymentCapability = matchingFeatures.length === 1 ? matchingFeatures[0] : null;
  const submissionBlocked = submissionFeatures.length > 0 && !submissionAvailable;
  const canExecuteInDeployment = (isSimulation || isRealExecution || isComputedExecution) &&
    !submissionBlocked &&
    selectedAlgorithm?.availability === 'EXECUTABLE' &&
    deploymentCapability?.status === 'AVAILABLE' &&
    review?.configuration?.algorithm === selectedAlgorithm.id &&
    review?.configuration?.algorithm_version === selectedAlgorithm.version;

  const hasValidatedPayload = review?.verdict === 'ADMISSIBLE' &&
    review.configuration !== null && canExecuteInDeployment;

  const submissionPayload = useMemo(() => {
    if (!hasValidatedPayload || !effectiveValidation.validatedDatasetId) return null;
    const payload = {
      dataset_id: effectiveValidation.validatedDatasetId,
      configuration: review.configuration,
    };
    if (experimentLabel.trim()) payload.experiment_label = experimentLabel.trim();
    return payload;
  }, [hasValidatedPayload, review, effectiveValidation.validatedDatasetId, experimentLabel]);

  // The provider retains attempts for this app session, including across route unmounts.
  const submissionPayloadSignature = submissionPayload
    ? getRunSubmissionRetrySignature(transportScope, environment, submissionPayload)
    : null;
  const activeAttempt = submissionAttempts.get(submissionPayloadSignature) ?? {};
  const submissionPending = submitting || activeAttempt.pending;
  const canSubmitRun = Boolean(submissionPayload) &&
    (!isSimulation || isSynthetic || allowHttpSimulation) && !submissionPending;

  async function handleSubmitRun() {
    if (submittingRef.current || !canSubmitRun ||
      latestSignatureRef.current !== effectiveValidation.validatedSignature) return;

    submittingRef.current = true;
    setSubmitting(true);
    if (useResolver && !(activeAttempt.ambiguous && activeAttempt.payload)) {
      const controller = new AbortController();
      validationControllerRef.current?.abort();
      validationControllerRef.current = controller;
      const current = () => !controller.signal.aborted &&
        latestSignatureRef.current === effectiveValidation.validatedSignature;
      let admittedPreview = false;
      try {
        const fresh = await resolveDatasetConfiguration(
          client, resolverRequest, verifiedDatasetRevisions, controller.signal
        );
        if (!current()) return;
        if (!matchesResolution(resolution, fresh)) {
          throw new ApiClientError({
            code: 'RESOLUTION_CHANGED',
            message: 'The server returned a different or non-admissible configuration. Resolve and review it again.',
          });
        }
        admittedPreview = true;
      } catch (error) {
        if (current()) {
          setValidationState({
            scopeKey: transportScope,
            requestSignature: currentSnapshotSignature,
            validatedSignature: null,
            review: null,
            validating: false,
            error,
          });
        }
      } finally {
        if (!admittedPreview) {
          submittingRef.current = false;
          setSubmitting(false);
        }
      }
      if (!admittedPreview) return;
    }
    const idempotencyKey = activeAttempt.idempotencyKey || generateIdempotencyKey();
    const payload = activeAttempt.payload ?? submissionPayload;
    const attempt = { ...activeAttempt, idempotencyKey, payload, pending: true, error: null };
    saveSubmissionAttempt(submissionPayloadSignature, attempt);

    try {
      const receipt = await client.submitRun(payload, idempotencyKey);
      saveSubmissionAttempt(submissionPayloadSignature, {
        ...attempt, pending: false, receipt, ambiguous: false,
      });
    } catch (error) {
      const definitiveRejection = error?.status >= 400 && error.status < 500 &&
        error.status !== 408 && Boolean(error.requestId);
      saveSubmissionAttempt(submissionPayloadSignature, {
        ...attempt, pending: false, receipt: null, error,
        ambiguous: attempt.ambiguous || !definitiveRejection,
      });
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  }

  function handleStartFreshAttempt() {
    if (!canSubmitRun || submittingRef.current) return;
    const previousAmbiguousKeys = activeAttempt.previousAmbiguousKeys ?? [];
    saveSubmissionAttempt(submissionPayloadSignature, {
      idempotencyKey: generateIdempotencyKey(),
      previousAmbiguousKeys: activeAttempt.ambiguous
        ? [...previousAmbiguousKeys, activeAttempt.idempotencyKey]
        : previousAmbiguousKeys,
    });
  }

  const presetPreview = useResolver ? resolverRequest : useExactConfiguration ? null : buildValidateRequest();
  const requestPreview = exactRequestText ?? (presetPreview ? JSON.stringify(presetPreview, null, 2) : null);
  const blockedReason = review?.verdict !== 'ADMISSIBLE' ? review?.verdict
    : !isSimulation && !isRealExecution && !useExactConfiguration && !useResolver ? 'Unknown or inconsistent deployment or dataset origin'
      : deploymentCapability?.status === 'AVAILABLE' ? 'Method or configuration unavailable' : deploymentCapability?.status || 'UNAVAILABLE';

  return (
    <div className="stack-md">
      <WorkspacePageHeader title="Research Studio"
        actions={<Link to="/studio/experiments" className="btn">Grouped sensitivity experiments</Link>}>
        Configure an association experiment and review the effective settings before submitting.
      </WorkspacePageHeader>

      <ol className="studio-stages" aria-label="Experiment configuration stages">
        <li aria-current={!selectedDataset ? 'step' : undefined}>
          <a href="#studio-dataset" onClick={(event) => focusStudioField(event, 'studio-dataset')}>Choose dataset</a>
        </li>
        <li aria-current={selectedDataset && !review ? 'step' : undefined}>
          <a href="#config-editor-heading" onClick={(event) => focusStudioField(event, 'config-editor-heading')}>Set parameters</a>
        </li>
        <li aria-current={review ? 'step' : undefined}>
          <a href="#review-result-heading" onClick={(event) => focusStudioField(event, 'review-result-heading')}>Validate and run</a>
        </li>
      </ol>

      <div className="grid-2 studio-workspace">
        <section className="panel stack-sm" aria-labelledby="config-editor-heading">
          <div className="panel__header">
            <h3 id="config-editor-heading" tabIndex={-1} className="panel__title">
              Association configuration
            </h3>
            {selectedAlgorithm ? <StatusBadge status={selectedAlgorithm.availability} /> : null}
          </div>

          <form onSubmit={handleValidate} className="stack-md">
            <div className="form-grid">
              <div className="field">
                <label htmlFor="studio-dataset">Dataset Revision</label>
                <select id="studio-dataset" value={datasetId} disabled={!datasetCatalog.items.length}
                  onChange={(event) => {
                    setDatasetChoice(event.target.value);
                    invalidateReview();
                  }}>
                  {!selectedDataset ? <option value="" disabled>Select a dataset revision</option> : null}
                  {datasetCatalog.items.map((dataset) => (
                    <option key={dataset.id} value={dataset.id}>{dataset.label} ({dataset.id})</option>
                  ))}
                </select>
                <CatalogControls catalog={datasetCatalog} label="datasets" onRestart={() => restartCatalog(datasetCatalog)} />
              </div>

              <div className="field">
                <label htmlFor="studio-preset">Scientific Preset</label>
                <select id="studio-preset" value={selectedPresetId}
                  disabled={useResolver || useExactConfiguration || !presetCatalog.items.length}
                  onChange={(event) => handlePresetChange(event.target.value)}>
                  {!selectedPreset ? <option value="" disabled>Select a scientific preset</option> : null}
                  {presetCatalog.items.map((preset) => (
                    <option key={preset.id} value={preset.id}>
                      {preset.label} ({preset.configuration.algorithm_version})
                    </option>
                  ))}
                </select>
                <CatalogControls catalog={presetCatalog} label="presets" onRestart={() => restartCatalog(presetCatalog)} />
              </div>
            </div>

            {selectedDataset ? (
              <DatasetProvenance key={selectedDataset.id} client={client} dataset={selectedDataset} scenario={scenarioId} />
            ) : null}

            {!useResolver && !useExactConfiguration && selectedPreset ? (
              <div className="stack-sm catalog-metadata">
                <div className="field__hint">
                  Preset <Identifier value={selectedPreset.id} label="Preset ID" /> · Configuration{' '}
                  <Identifier value={selectedPreset.configuration.config_id} label="Preset configuration ID" />
                </div>
                <ScientificNoticeList notices={selectedPreset.warnings} title="Selected preset warnings" />
              </div>
            ) : null}

            {selectedAlgorithm ? (
              <details className="technical-details">
                <summary>Selected method applicability</summary>
                <dl className="kv-list catalog-metadata">
                  <dt>Method version</dt><dd>{selectedAlgorithm.id} · {selectedAlgorithm.version}</dd>
                  <dt>Catalog execution availability</dt><dd>{selectedAlgorithm.availability}</dd>
                  <dt>Scientific maturity and verification</dt>
                  <dd>{selectedAlgorithm.scientific_maturity} · {selectedAlgorithm.verification}</dd>
                  <dt>Validation scope</dt><dd>{selectedAlgorithm.validation_scope ?? 'Unavailable'}</dd>
                  <dt>Required geometry</dt><dd>{selectedAlgorithm.required_geometry}</dd>
                  <dt>Supported product descriptors</dt>
                  <dd>{selectedAlgorithm.supported_product_descriptor_ids.length
                    ? selectedAlgorithm.supported_product_descriptor_ids.map((id) => (
                      <div key={id}><Identifier value={id} label="Supported product descriptor ID" /></div>
                    )) : 'The method lists no supported product descriptors.'}</dd>
                  <dt>Restrictions</dt>
                  <dd>{selectedAlgorithm.incompatibilities.length
                    ? <ul>{selectedAlgorithm.incompatibilities.map((item, index) => <li key={index}>{item}</li>)}</ul>
                    : 'The method lists no restrictions.'}</dd>
                </dl>
                <p className="field__hint">Configuration eligibility comes from the server review for the selected dataset and inputs.</p>
                <ScientificNoticeList notices={selectedAlgorithm.warnings} title="Selected method warnings" />
              </details>
            ) : selectedPreset && !useExactConfiguration && !useResolver ? (
              <p className="field__hint">Method metadata for this preset is unavailable in the loaded algorithm catalog.</p>
            ) : null}

            {resolverAvailable || useResolver ? (
              <label className="row-wrap">
                <input type="checkbox" checked={useResolver} onChange={event => {
                  setUseResolver(event.target.checked);
                  setUseExactConfiguration(false);
                  invalidateReview();
                }} />
                Resolve ALG-01 research preset v1
              </label>
            ) : null}
            {useResolver ? (
              <fieldset className="stack-sm" disabled={!resolverAvailable}>
                <legend>Optional server preset overrides</legend>
                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="resolver-distance">Maximum centroid distance (m)</label>
                    <input id="resolver-distance" inputMode="decimal" value={resolverDistance}
                      aria-invalid={distance?.valid === false} onChange={event => {
                        setResolverDistance(event.target.value);
                        invalidateReview();
                      }} />
                  </div>
                  <div className="field">
                    <label htmlFor="resolver-time">Maximum acquisition time difference (s)</label>
                    <input id="resolver-time" inputMode="decimal" value={resolverTime}
                      aria-invalid={time?.valid === false} onChange={event => {
                        setResolverTime(event.target.value);
                        invalidateReview();
                      }} />
                  </div>
                </div>
                {distance?.error || time?.error ? <p role="alert">{[distance?.error, time?.error].filter(Boolean).join(' ')}</p> : null}
                <p className="field__hint">Blank values use the server preset defaults.</p>
              </fieldset>
            ) : null}
            {useResolver && !resolverAvailable ? <p role="status">Configuration resolution is unavailable on this endpoint.</p> : null}
            {useResolver && resolverAvailable && selectedDataset?.data_origin !== 'SYNTHETIC' ?
              <p role="status">Select a synthetic dataset revision for this preset.</p> : null}

            {!useResolver && (supportsExactConfiguration || useExactConfiguration) ? (
              <div className="stack-sm">
                <label className="row-wrap">
                  <input type="checkbox" checked={useExactConfiguration} onChange={(e) => {
                    setUseExactConfiguration(e.target.checked);
                    invalidateReview();
                  }} />
                  Use a complete ALG-01 configuration
                </label>
                {useExactConfiguration ? (
                  <div className="field">
                    <label htmlFor="exact-configuration">Complete ALG-01 configuration JSON</label>
                    <textarea id="exact-configuration" className="mono" rows={6} value={configurationJson}
                      aria-invalid={Boolean(configurationJson && !exactConfiguration)}
                      aria-describedby="exact-configuration-hint" onChange={(e) => {
                        setConfigurationJson(e.target.value);
                        invalidateReview();
                      }} />
                    <p id="exact-configuration-hint" className="field__hint">
                      {supportsExactConfiguration
                        ? 'Paste the complete server-provided alg-01-v1 configuration, including its config_id.'
                        : 'ALG-01 execution eligibility is unavailable for this selection.'}
                    </p>
                  </div>
                ) : null}
              </div>
            ) : null}

            {!useResolver && !useExactConfiguration && isHaversine ? (
              <div className="panel panel--elevated stack-sm">
                <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                  <strong>Haversine Baseline Parameters (Inclusive Gates)</strong>
                  <div className="row-wrap">
                    <StatusBadge status="EXPERIMENTAL" label="Experimental thresholds" />
                    <button
                      type="button"
                      className="btn btn--sm"
                      onClick={handleResetToPresetDefaults}
                    >
                      Reset to preset defaults
                    </button>
                  </div>
                </div>

                <div className="form-grid">
                  <div className="field">
                    <label htmlFor="param-max-delta">max_acquisition_delta_s (s)</label>
                    <input
                      id="param-max-delta"
                      type="text"
                      inputMode="decimal"
                      value={maxDeltaS}
                      aria-invalid={!fieldChecks.delta.valid}
                      onChange={(e) => {
                        setParameterEdits({ ...parameterEdits, delta: e.target.value });
                        invalidateReview();
                      }}
                    />
                    {fieldChecks.delta.error ? (
                      <span role="alert" className="field__hint field__error">
                        {fieldChecks.delta.error}
                      </span>
                    ) : (
                      <span className="field__hint">
                        API preset default: {selectedPreset.configuration.max_acquisition_delta_s} s
                      </span>
                    )}
                  </div>

                  <div className="field">
                    <label htmlFor="param-max-centroid">max_centroid_distance_m (m)</label>
                    <input
                      id="param-max-centroid"
                      type="text"
                      inputMode="decimal"
                      value={maxCentroidM}
                      aria-invalid={!fieldChecks.centroid.valid}
                      onChange={(e) => {
                        setParameterEdits({ ...parameterEdits, centroid: e.target.value });
                        invalidateReview();
                      }}
                    />
                    {fieldChecks.centroid.error ? (
                      <span role="alert" className="field__hint field__error">
                        {fieldChecks.centroid.error}
                      </span>
                    ) : (
                      <span className="field__hint">
                        API preset default:{' '}
                        {selectedPreset.configuration.parameters?.max_centroid_distance_m} m
                      </span>
                    )}
                  </div>

                  <div className="field">
                    <label htmlFor="param-earth-radius">earth_radius_m (m · experimental)</label>
                    <input
                      id="param-earth-radius"
                      type="text"
                      inputMode="decimal"
                      value={earthRadiusM}
                      aria-invalid={!fieldChecks.radius.valid}
                      onChange={(e) => {
                        setParameterEdits({ ...parameterEdits, radius: e.target.value });
                        invalidateReview();
                      }}
                    />
                    {fieldChecks.radius.error ? (
                      <span role="alert" className="field__hint field__error">
                        {fieldChecks.radius.error}
                      </span>
                    ) : (
                      <span className="field__hint">
                        Experimental spherical radius from API preset (
                        {selectedPreset.configuration.parameters?.earth_radius_m} m); pending Task 012
                        verification.
                      </span>
                    )}
                  </div>
                </div>

                {isSynthetic && <label className="row-wrap" style={{ gap: '8px', fontSize: '0.84rem' }}>
                  <input
                    type="checkbox"
                    checked={injectIncompatibleParam}
                    onChange={(e) => {
                      setInjectIncompatibleParam(e.target.checked);
                      invalidateReview();
                    }}
                  />
                  Include incompatible <span className="mono">spatial_relation</span> parameter (tests
                  API validation rejection)
                </label>}
              </div>
            ) : null}

            {selectedAlgorithm?.parameters?.length > 0 ? (
              <details>
                <summary style={{ cursor: 'pointer', fontSize: '0.86rem', fontWeight: 600 }}>
                  API Parameter Schema Hints ({selectedAlgorithm.parameters.length} fields)
                </summary>
                <div className="table-wrap" style={{ marginTop: '8px' }}>
                  <table>
                    <thead>
                      <tr>
                        <th>Pointer</th>
                        <th>Unit</th>
                        <th>Required</th>
                        <th>Condition</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selectedAlgorithm.parameters.map((hint) => (
                        <tr key={hint.field}>
                          <td className="mono">{hint.field}</td>
                          <td>{hint.unit || '—'}</td>
                          <td>{hint.required ? 'Yes' : 'No'}</td>
                          <td>{hint.condition || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            ) : null}

            <details className="technical-details">
              <summary>Review request preview</summary>
              {requestPreview ? <pre className="request-preview" tabIndex={0}>{requestPreview}</pre>
                : <p className="field__hint">Choose a dataset and complete the configuration.</p>}
            </details>

            <div className="row-wrap">
              <button
                type="submit"
                className="btn btn--primary"
                disabled={effectiveValidation.validating || (useResolver && submitting) || !requestPreview}
              >
                {effectiveValidation.validating ? 'Validating…' : useResolver ? 'Resolve Configuration' : 'Validate Configuration'}
              </button>
              {effectiveValidation.validating ? <span role="status" className="field__hint">Waiting for server review…</span> : null}
              {!useResolver && !useExactConfiguration && !fieldChecks.valid && selectedPreset ? (
                <span className="field__hint field__error">
                  Fix invalid parameter inputs before validating.
                </span>
              ) : !review ? (
                <span className="field__hint">
                  Review the configuration using the API. Validation does not start numerical processing.
                </span>
              ) : null}
            </div>
          </form>

          {effectiveValidation.error ? (
            <ErrorBanner
              error={effectiveValidation.error}
              contextLabel="Configuration validation request error"
            />
          ) : null}
        </section>

        {/* Validation Review & Run Submission */}
        <section className="panel stack-sm" aria-labelledby="review-result-heading">
          <div className="panel__header">
            <h3 id="review-result-heading" tabIndex={-1} className="panel__title">
              Validation and run gate
            </h3>
            {review ? (
              <StatusBadge status={review.verdict} />
            ) : (
              <StatusBadge status="NOT_EVALUATED" label="Not validated" />
            )}
          </div>

          {submissionBlocked ? (
            <div className="notice-box notice-box--info stack-sm">
              <strong>Numerical processing is not available in this version.</strong>
              <div>Configuration review checks the requested inputs and can resolve a configuration without running calculations.</div>
              {exampleAvailable ? <div><Link to={`/runs?${EXAMPLE_RUN_QUERY}`} className="btn btn--sm">Explore example results</Link></div> : null}
            </div>
          ) : null}

          {!review ? (
            <div className="panel panel--elevated">
              <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
                No active validation result for the current configuration inputs. Click{' '}
                <strong>{useResolver ? 'Resolve Configuration' : 'Validate Configuration'}</strong> to request a server review.
              </p>
            </div>
          ) : (
            <div className="stack-sm" data-testid="validation-review-result">
              <p className="field__hint" role="status">Server configuration verdict · {review.verdict}</p>
              <dl className="kv-list">
                <dt>API Verdict</dt>
                <dd>
                  <StatusBadge status={review.verdict} />
                </dd>
                <dt>Resolved Config ID</dt>
                <dd>
                  {review.configuration ? <Identifier value={review.configuration.config_id} label="Resolved configuration ID" />
                    : 'Not materialized'}
                </dd>
                <dt>Deployment</dt>
                <dd>{environment || 'Unknown'}</dd>
                <dt>Dataset Origin</dt>
                <dd>{datasetOrigin || 'Unknown'}</dd>
                <dt>Scientific Maturity</dt>
                <dd>{selectedAlgorithm?.scientific_maturity || 'Unknown'}</dd>
                <dt>Deployment Execution Gate</dt>
                <dd>
                  <StatusBadge
                    status={hasValidatedPayload ? 'AVAILABLE' : 'DISABLED'}
                    label={hasValidatedPayload
                      ? (isComputedExecution ? 'AVAILABLE (ALG-01 execution on synthetic inputs)'
                        : isSimulation ? 'AVAILABLE (Simulated fixture only)' : 'AVAILABLE (Real-data research execution)')
                      : `Blocked (${blockedReason})`}
                  />
                </dd>
              </dl>

              {resolution ? (
                <>
                  <dl className="kv-list catalog-metadata">
                    <dt>Resolved dataset</dt><dd>{resolution.dataset_id}</dd>
                    <dt>Verified revision reference</dt><dd>{resolution.dataset_revision.ref}</dd>
                    <dt>Verified revision SHA-256</dt><dd>{resolution.dataset_revision.sha256}</dd>
                    <dt>Preset version</dt><dd>{resolution.preset.id} / {resolution.preset.version}</dd>
                    {review.configuration ? <>
                      <dt>Method</dt><dd>{review.configuration.algorithm} / {review.configuration.algorithm_version}</dd>
                      <dt>Effective centroid distance</dt>
                      <dd>{review.configuration.parameters.max_centroid_distance_m} {resolution.units.max_centroid_distance_m}</dd>
                      <dt>Effective acquisition time difference</dt>
                      <dd>{review.configuration.max_acquisition_delta_s} {resolution.units.max_acquisition_delta_s}</dd>
                      <dt>Earth radius</dt>
                      <dd>{review.configuration.parameters.earth_radius_m == null ? 'Unavailable' :
                        `${review.configuration.parameters.earth_radius_m} m`}</dd>
                      <dt>Time policy</dt>
                      <dd>{review.configuration.time_policy ?? 'Unavailable'}</dd>
                    </> : null}
                  </dl>
                  {review.configuration ? (
                    <details className="technical-details">
                      <summary>Effective configuration JSON</summary>
                      <pre className="request-preview" tabIndex={0}>{JSON.stringify(review.configuration, null, 2)}</pre>
                    </details>
                  ) : null}
                </>
              ) : null}

              {review.issues?.length > 0 ? (
                <div className="notice-box notice-box--error stack-sm" role="alert">
                  <strong>Validation Issues ({review.issues.length})</strong>
                  <ul style={{ margin: 0, paddingLeft: '18px' }}>
                    {review.issues.map((iss, idx) => (
                      <li key={`${iss.code}-${idx}`}>
                        <span className="mono">{iss.code}</span>: {iss.message}
                        {iss.field ? <span className="mono"> ({iss.field})</span> : null}
                        {iss.requirement_id ? (
                          <span className="mono"> [{iss.requirement_id}]</span>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              <ScientificNoticeList notices={review.warnings} title="Configuration warnings" />

              {hasValidatedPayload ? <div className="panel panel--elevated stack-sm">
                {isSimulation && !isSynthetic && canExecuteInDeployment ? (
                  <label className="row-wrap">
                    <input type="checkbox" checked={allowHttpSimulation}
                      onChange={(e) => setAllowHttpSimulation(e.target.checked)} />
                    Run a simulation on this HTTP deployment
                  </label>
                ) : null}
                <div className="field">
                  <label htmlFor="run-experiment-label">Optional Experiment Label</label>
                  <input
                    id="run-experiment-label"
                    type="text"
                    maxLength={120}
                    value={experimentLabel}
                    onChange={(e) => setExperimentLabel(e.target.value)}
                    placeholder="e.g. baseline-smoke-check"
                    disabled={!canSubmitRun}
                  />
                </div>
                {activeAttempt.idempotencyKey ? (
                  <div className="field__hint mono" data-testid="active-idempotency-key">
                    Bound Idempotency-Key: {activeAttempt.idempotencyKey}
                  </div>
                ) : null}
                {activeAttempt.ambiguous && !submissionPending ? (
                  <p className="field__hint">Acceptance is unknown. Retry this attempt with its original key.</p>
                ) : null}
                {activeAttempt.previousAmbiguousKeys?.length > 0 ? (
                  <p className="field__hint">
                    Earlier attempts with unknown acceptance: {activeAttempt.previousAmbiguousKeys.join(', ')}
                  </p>
                ) : null}
                <div className="row-wrap">
                  <button
                    type="button"
                    className="btn btn--primary"
                    disabled={!canSubmitRun}
                    onClick={handleSubmitRun}
                  >
                    {submissionPending
                      ? 'Submitting…'
                      : activeAttempt.error
                        ? 'Retry Submission (Same Key)'
                        : isSimulation
                          ? 'Submit Simulated Run'
                          : 'Submit Run'}
                  </button>
                  {activeAttempt.idempotencyKey ? (
                    <button
                      type="button"
                      className="btn btn--sm"
                      disabled={!canSubmitRun}
                      onClick={handleStartFreshAttempt}
                    >
                      Start New Attempt (Fresh Key)
                    </button>
                  ) : null}
                </div>
              </div> : null}

              {activeAttempt.error ? (
                <ErrorBanner
                  error={activeAttempt.error}
                  contextLabel="Run submission failed"
                />
              ) : null}

              {activeAttempt.receipt ? (
                <div className="notice-box notice-box--info stack-sm" data-testid="run-submit-receipt">
                  <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                    <strong>{isSimulation ? 'Synthetic simulation accepted (HTTP 202)' : 'Run accepted (HTTP 202)'}</strong>
                    <StatusBadge status={activeAttempt.receipt.status} />
                  </div>
                  <dl className="kv-list">
                    <dt>Run ID</dt>
                    <dd className="mono">{activeAttempt.receipt.run_id}</dd>
                    <dt>Data Origin</dt>
                    <dd>{activeAttempt.receipt.data_origin}</dd>
                    <dt>Location Header</dt>
                    <dd className="mono">{activeAttempt.receipt.location}</dd>
                    <dt>Idempotency-Key</dt>
                    <dd className="mono">{activeAttempt.receipt.idempotency_key}</dd>
                  </dl>
                  <div>
                    <button
                      type="button"
                      className="btn btn--sm btn--primary"
                      onClick={() => {
                        const { to, state } = runSelectionTarget('/runs', transportScope,
                          activeAttempt.receipt.run_id, true);
                        navigate(to, { state });
                      }}
                    >
                      Monitor Run in Processing-Run Explorer
                    </button>
                  </div>
                </div>
              ) : null}
            </div>
          )}
        </section>
      </div>

      {isHaversine && <SensitivityDraft />}

      {/* Algorithm Discovery Table */}
      <section className="panel stack-sm" aria-labelledby="algo-discovery-heading">
        <div className="panel__header">
          <h3 id="algo-discovery-heading" className="panel__title">
            Discovered Association Algorithms ({algorithmCatalog.items.length})
          </h3>
        </div>
        <CatalogControls catalog={algorithmCatalog} label="algorithms" onRestart={() => restartCatalog(algorithmCatalog)} />
        <p className="field__hint">The catalog reports method availability and scientific maturity. The server reviews eligibility for each configuration.</p>
        {algorithmCatalog.items.length > 0 ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Algorithm</th>
                  <th>Version</th>
                  <th>Availability</th>
                  <th>Scientific Maturity</th>
                  <th>Verification &amp; Scope</th>
                  <th>Required Geometry</th>
                  <th>Incompatibilities</th>
                </tr>
              </thead>
              <tbody>
                {algorithmCatalog.items.map((algo) => (
                  <tr key={`${algo.id}-${algo.version}`}>
                    <td>
                      <strong>{algo.name}</strong>
                      <div className="field__hint mono">{algo.id}</div>
                      <div className="field__hint">{algo.description}</div>
                    </td>
                    <td className="mono">{algo.version}</td>
                    <td>
                      <StatusBadge status={algo.availability} />
                    </td>
                    <td>
                      <StatusBadge status={algo.scientific_maturity} />
                    </td>
                    <td>
                      <StatusBadge status={algo.verification} />
                      <div className="field__hint">
                        Scope: {algo.validation_scope || 'Unvalidated (null)'}
                      </div>
                    </td>
                    <td className="mono">{algo.required_geometry}</td>
                    <td>
                      {algo.incompatibilities?.length ? (
                        <ul style={{ margin: 0, paddingLeft: '16px' }}>
                          {algo.incompatibilities.map((inc, idx) => (
                            <li key={idx}>{inc}</li>
                          ))}
                        </ul>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      {/* Clearly Unavailable Future Research Capabilities */}
      <section className="panel stack-sm" aria-labelledby="unavailable-future-heading">
        <div className="panel__header">
          <h3 id="unavailable-future-heading" className="panel__title">
            Unavailable Future Research Capabilities
          </h3>
          <StatusBadge status="NOT_IMPLEMENTED" label="Phase 3–6 Gated" />
        </div>
        <div className="grid-2">
          {FUTURE_PHASES_UNAVAILABLE.map((item) => (
            <div key={item.name} className="panel panel--elevated stack-sm">
              <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                <strong>{item.name}</strong>
                <StatusBadge status="NOT_IMPLEMENTED" />
              </div>
              <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.86rem' }}>
                {item.reason}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
