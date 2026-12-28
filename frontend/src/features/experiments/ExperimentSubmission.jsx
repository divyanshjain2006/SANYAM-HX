import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useApiClient } from '@/hooks/useApiClient.js';
import { usePagedCatalog } from '@/hooks/usePagedCatalog.js';
import { CatalogControls } from '@/components/CatalogControls.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';
import { hasApi02Capability, matchesResolution, RESEARCH_PRESET, resolveDatasetConfiguration } from '@/services/api02.js';
import { ApiClientError } from '@/services/apiErrors.js';
import { generateIdempotencyKey } from '@/services/apiClient.js';
import { GRID, isFixedConfiguration } from './experimentContract.js';
import { useExperiments } from './experimentContext.js';

export function ExperimentSubmission({ onAccepted }) {
  const { client, systemStatus, verifiedDatasetRevisions } = useApiClient();
  const { available, generation, admissions, saveAdmission, retire, lostAdmission, setLostAdmission } = useExperiments();
  const scope = client.scopeKey;
  const attempt = admissions.get(scope);
  const resolverAvailable = hasApi02Capability(client, systemStatus, 'configuration-resolution');
  const datasets = usePagedCatalog(client, 'listDatasets');
  const [dataset, setDataset] = useState('');
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [confirmedGeneration, setConfirmedGeneration] = useState(null);
  const [delayElapsed, setDelayElapsed] = useState(null);
  const pending = useRef(null);
  const uncertain = attempt && !attempt.receipt;

  useEffect(() => {
    const delay = (attempt?.retryAt ?? 0) - Date.now();
    if (!attempt?.retryAt) return;
    const timer = setTimeout(() => setDelayElapsed(attempt.retryAt), Math.max(0, delay));
    return () => clearTimeout(timer);
  }, [attempt]);

  useLayoutEffect(() => () => {
    pending.current?.abort();
    pending.current = null;
  }, [generation, available, resolverAvailable]);

  const activePreview = preview?.generation === generation && preview.dataset === dataset ? preview.value : null;
  const needsConfirmation = uncertain && attempt.generation !== generation &&
    confirmedGeneration !== generation;
  const canRetry = !attempt?.retryAt || delayElapsed === attempt.retryAt;

  function start(action) {
    if (pending.current || !available) return null;
    const controller = new AbortController();
    pending.current = controller;
    setBusy({ action, generation, available, resolverAvailable });
    setError(null);
    return controller;
  }

  function finish(controller) {
    if (pending.current !== controller) return;
    pending.current = null;
    setBusy(null);
  }

  function stopWaiting() {
    const controller = pending.current;
    if (controller) {
      controller.abort();
      finish(controller);
    }
  }

  async function resolvePreview() {
    if (!dataset || !resolverAvailable || uncertain) return;
    const controller = start('Reviewing configuration…');
    if (!controller) return;
    setPreview(null);
    try {
      const value = await resolveDatasetConfiguration(client, { dataset_id: dataset, preset: RESEARCH_PRESET },
        verifiedDatasetRevisions, controller.signal);
      if (controller.signal.aborted) return;
      if (value.review.verdict === 'ADMISSIBLE' && !isFixedConfiguration(value.review.configuration, 2000, 1800)) {
        throw new ApiClientError({ code: 'RESOLUTION_CHANGED', message: 'The resolved preset differs from the approved baseline.' });
      }
      setPreview({ generation, dataset, value });
    } catch (failure) {
      if (!controller.signal.aborted) setError(failure);
    } finally {
      finish(controller);
    }
  }

  async function post(record, controller, recovery) {
    saveAdmission(scope, record);
    const timer = setTimeout(() => controller.abort('admission-timeout'), 12000);
    try {
      const receipt = await client.submitExperiment(record.jsonText, record.key, { signal: controller.signal });
      if (controller.signal.aborted) return;
      const accepted = { ...record, receipt };
      saveAdmission(scope, accepted);
      onAccepted(accepted);
    } catch (failure) {
      if (controller.signal.aborted && controller.signal.reason !== 'admission-timeout') return;
      setError(failure);
      if (failure.code === 'CAPABILITY_UNAVAILABLE') retire(null, true);
      const definitive = (!recovery && ['INVALID_REQUEST', 'REQUEST_TOO_LARGE', 'UNSUPPORTED_MEDIA_TYPE',
        'INVALID_PARAMETER', 'INCOMPATIBLE_PRODUCT_PAIR', 'NOT_FOUND'].includes(failure.code) && failure.status >= 400) ||
        (failure.status === 422 && failure.code === 'INVALID_PARAMETER' && /revision is stale/i.test(failure.message));
      if (definitive) {
        saveAdmission(scope, null);
        setPreview(null);
      } else if (failure.retryAfter || failure.code === 'IDEMPOTENCY_CONFLICT') {
        saveAdmission(scope, { ...record, retryAt: failure.retryAfter ? Date.now() + failure.retryAfter * 1000 : 0,
          conflict: failure.code === 'IDEMPOTENCY_CONFLICT' });
      }
    } finally {
      clearTimeout(timer);
    }
  }

  async function submitFresh() {
    if (uncertain || lostAdmission || !resolverAvailable || activePreview?.review.verdict !== 'ADMISSIBLE') return;
    const controller = start('Confirming configuration and submitting…');
    if (!controller) return;
    try {
      const request = { dataset_id: dataset, preset: RESEARCH_PRESET };
      const fresh = await resolveDatasetConfiguration(client, request, verifiedDatasetRevisions, controller.signal);
      if (controller.signal.aborted) return;
      if (!matchesResolution(activePreview, fresh)) {
        setPreview(null);
        throw new ApiClientError({ code: 'RESOLUTION_CHANGED', message: 'The configuration changed. Review it again.' });
      }
      const body = { ...request, dataset_revision: fresh.dataset_revision, grid: GRID };
      await post({ body, jsonText: JSON.stringify(body), key: generateIdempotencyKey('sanyam-experiment'), generation },
        controller, false);
    } catch (failure) {
      if (!controller.signal.aborted) {
        setPreview(null);
        setError(failure);
      }
    } finally {
      finish(controller);
    }
  }

  async function recover() {
    if (!uncertain || needsConfirmation || attempt.conflict || !canRetry) return;
    const controller = start('Recovering submission…');
    if (!controller) return;
    try {
      await post(attempt, controller, true);
    } finally {
      finish(controller);
    }
  }

  const busyForScope = busy?.generation === generation && busy.available === available &&
    busy.resolverAvailable === resolverAvailable ? busy.action : '';
  return (
    <section className="panel stack-sm" aria-labelledby="experiment-submit">
      <h3 id="experiment-submit">Submit a sensitivity experiment</h3>
      <p>ALG-01 research baseline v1 · Sensitivity grid v1 · 16 configurations</p>
      {error && <ErrorBanner error={error} contextLabel="Experiment submission" />}
      {busyForScope && <p role="status">{busyForScope}</p>}
      {busyForScope && <button className="btn" type="button" onClick={stopWaiting}>Stop waiting</button>}
      {uncertain ? <>
        <p role="status">{attempt.conflict ? 'The submission key is bound to a different request.' : 'Admission unconfirmed.'}</p>
        {!canRetry && <p role="status">Waiting for the API retry interval.</p>}
        {needsConfirmation && available && !attempt.conflict && <button className="btn" type="button"
          onClick={() => setConfirmedGeneration(generation)}>Confirm original connection</button>}
        <button className="btn btn--primary" type="button" disabled={!available || !!busyForScope ||
          needsConfirmation || attempt.conflict || !canRetry} onClick={recover}>Recover submission</button>
      </> : <>
        {lostAdmission && <div className="notice-box notice-box--warn stack-sm">
          <p role="status">A previous submission may have been accepted. Its recovery request is unavailable in this session.</p>
          <button className="btn" type="button" onClick={() => { setPreview(null); setLostAdmission(false); }}>Review a separate experiment</button>
        </div>}
        {[...admissions.entries()].some(([key, record]) => key !== scope && !record.receipt) &&
          <p role="status">An unconfirmed submission belongs to another connection. Return to that connection to recover it.</p>}
        {!resolverAvailable && <p role="status">Configuration resolution is unavailable on this connection.</p>}
        <div className={activePreview ? 'experiment-panes' : undefined}>
          <div className="stack-sm">
            <div className="field">
              <label htmlFor="grouped-dataset">Synthetic dataset</label>
              <select id="grouped-dataset" value={dataset} disabled={!available || !!busyForScope}
                onChange={(event) => { setDataset(event.target.value); setPreview(null); setError(null); }}>
                <option value="">Select a dataset</option>
                {datasets.items.filter((item) => item.data_origin === 'SYNTHETIC').map((item) =>
                  <option value={item.id} key={item.id}>{item.label} ({item.id})</option>)}
              </select>
              <CatalogControls catalog={datasets} label="datasets" onRestart={datasets.restart} />
            </div>
            <button className="btn" type="button" disabled={!dataset || !resolverAvailable || !available || !!busyForScope}
              onClick={resolvePreview}>Review configuration</button>
          </div>
          {activePreview && <div className="stack-sm">
            <p role="status">Configuration verdict · {activePreview.review.verdict}</p>
            <details open>
              <summary>Canonical configuration and dataset revision</summary>
              <pre className="experiment-json">{JSON.stringify(activePreview, null, 2)}</pre>
            </details>
            <ScientificNoticeList notices={activePreview.review.warnings} title="Scientific warnings" />
            <ScientificNoticeList notices={activePreview.review.issues} title="Configuration issues" />
            <button className="btn btn--primary" type="button" onClick={submitFresh}
              disabled={lostAdmission || activePreview.review.verdict !== 'ADMISSIBLE' || !available || !resolverAvailable || !!busyForScope}>
              Submit 16 configurations
            </button>
          </div>}
        </div>
      </>}
    </section>
  );
}
