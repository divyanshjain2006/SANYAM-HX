import { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ApiClientContext, useApiClient } from '@/hooks/useApiClient.js';
import { ApiClientError } from '@/services/apiErrors.js';
import { getComputedManifest, readGroupedPublicationEvidence, readPublicationEvidence } from '@/services/executionOrigin.js';
import { verifyOutputManifest } from '@/services/evidenceInspection.js';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { checkExperiment, checkMemberRun, EXPERIMENT_ID, groupDetailRequest, verifiedMember } from './experimentContract.js';
import { GroupedRunContext, useExperiments, usePublicationIntegrityState } from './experimentContext.js';
import { groupGrant, groupRunTarget, isGroupedRoute } from './groupRunLocation.js';

export function GroupedRunBoundary({ children }) {
  const location = useLocation();
  const [restoration, setRestoration] = useState(0);
  const grouped = isGroupedRoute(location);

  useEffect(() => {
    if (!grouped) return;
    const revalidate = (event) => {
      if (event.persisted) setRestoration((n) => n + 1);
    };
    window.addEventListener('pageshow', revalidate);
    return () => window.removeEventListener('pageshow', revalidate);
  }, [grouped]);

  if (!grouped) return children;
  return <GroupedActivation key={`${location.key}:${restoration}`} location={location}>{children}</GroupedActivation>;
}

function GroupedActivation({ location, children }) {
  const api = useApiClient();
  const { client } = api;
  const { available, generation, grants, publicationIntegrity, retire } = useExperiments();
  const grant = available ? groupGrant(location, grants, generation) : null;
  const integrity = useMemo(() => grant && publicationIntegrity.forMember(grant.group,
    grant.group.members[grant.selection.ordinal - 1]), [grant, publicationIntegrity]);
  const verificationState = usePublicationIntegrityState(integrity);
  const [attempt, setAttempt] = useState(0);
  const [outcome, setOutcome] = useState(null);
  const [manual, setManual] = useState(false);
  const explanation = useRef(null);

  useEffect(() => {
    if (!grant) return;
    const controller = new AbortController();
    const { experimentId, ordinal } = grant.selection;
    groupDetailRequest(client, experimentId, controller)
      .then(async (result) => {
        if (controller.signal.aborted) return;
        const group = checkExperiment(result, experimentId, grant.group);
        const member = group.members[ordinal - 1];
        // Runs verifies the exact run response used for its summary.
        let publication = null;
        let inputInspection = null;
        if (member.result_state === 'VERIFIED' && location.pathname !== '/runs') {
          const { signal } = controller;
          let view;
          try {
            publication = await integrity.verify(signal, async () => {
              if (location.pathname !== '/evidence') return verifiedMember(client, group, member, signal);
              view = checkMemberRun(await client.getRun(member.run_id, { signal }), group, member);
              const manifest = getComputedManifest(view);
              if (!manifest) {
                throw new ApiClientError({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE',
                  message: 'The run lacks a verifiable output manifest reference.' });
              }
              const evidenceItems = await readPublicationEvidence(client, view, signal, { inspection: true });
              try {
                await verifyOutputManifest(view.run, manifest);
              } catch (error) {
                if (error.code === 'PUBLICATION_EVIDENCE_UNAVAILABLE') {
                  error.inputEvidence = evidenceItems.filter(({ kind }) => kind === 'INPUT_MANIFEST');
                }
                throw error;
              }
              return { view, evidenceItems };
            });
          } catch (error) {
            if (!error.inputEvidence || integrity.getState().error !== error) throw error;
            inputInspection = { view, evidenceItems: error.inputEvidence, error, revision: integrity.getState().revision };
          }
        }
        if (!controller.signal.aborted) setOutcome({ grant, attempt, group, member, publication, inputInspection });
      })
      .catch((error) => {
        if (controller.signal.aborted && controller.signal.reason !== 'experiment-timeout') return;
        if (error.code === 'CAPABILITY_UNAVAILABLE' || error.code === 'EXPERIMENT_INTEGRITY' ||
            error.code === 'CONTRACT_VIOLATION' || error.status === 404 || error.status === 500) {
          retire(experimentId, error.code === 'CAPABILITY_UNAVAILABLE');
        }
        setOutcome({ grant, attempt, error });
      });
    return () => controller.abort();
  }, [grant, attempt, client, integrity, retire, location.pathname]);

  useEffect(() => {
    if (!grant) explanation.current?.focus();
  }, [grant]);

  const current = grant && outcome?.grant === grant && outcome.attempt === attempt ? outcome : null;
  const member = current?.member;
  const proof = current?.publication ?? current?.inputInspection;
  const invalidated = proof && proof.revision !== verificationState.revision;
  const group = invalidated ? null : current?.group;
  const publication = invalidated ? null : current?.publication?.value;
  const inputInspection = invalidated ? null : current?.inputInspection;
  const accessError = invalidated ? verificationState.error : outcome?.error;
  const scopedClient = useMemo(() => {
    if (!group) return client;
    const result = { ...client };
    const runRevisions = new WeakMap();
    function requireMember(id) {
      if (id !== member.run_id) {
        throw new ApiClientError({ code: 'EXPERIMENT_INTEGRITY', message: 'The read targets another run.' });
      }
    }
    result.getRun = async (id, options) => {
      requireMember(id);
      options?.signal?.throwIfAborted();
      if (publication) return publication.view;
      const snapshot = await integrity.read(options.signal,
        async () => checkMemberRun(await client.getRun(id, options), group, member));
      runRevisions.set(snapshot.value, snapshot.revision);
      return snapshot.value;
    };
    result.publicationIntegrity = integrity;
    result.verifyPublication = async (view, signal) => {
      const revision = runRevisions.get(view);
      if (revision === undefined) {
        throw new ApiClientError({ code: 'EXPERIMENT_INTEGRITY',
          message: 'Publication verification requires the current authorized run record.' });
      }
      const proof = await integrity.verify(signal, async () => ({
        view, evidenceItems: await readGroupedPublicationEvidence(result, view, signal),
      }), { started: revision });
      return { value: proof.value.evidenceItems, revision: proof.revision };
    };
    for (const method of ['listAssociations', 'listDispositions', 'listEvidence']) {
      result[method] = async (id, ...args) => {
        requireMember(id);
        if (method !== 'listEvidence' && member.result_state !== 'VERIFIED') {
          throw new ApiClientError({
            code: 'RESULTS_NOT_READY', message: 'This experiment member has no verified results in the current view.',
          });
        }
        const page = await client[method](id, ...args);
        if (page.items.some((item) => item.run_id !== id ||
            (method === 'listEvidence' && item.data_origin !== 'SYNTHETIC') ||
            (method === 'listAssociations' && item.config_id !== group.manifest.cells[member.ordinal - 1].config_id))) {
          throw new ApiClientError({ code: 'EXPERIMENT_INTEGRITY', message: 'The result page belongs to another run or configuration.' });
        }
        return page;
      };
    }
    result.listExports = async () => ({ items: [], next_cursor: null });
    return result;
  }, [client, group, integrity, member, publication]);

  if (group) {
    return (
      <GroupedRunContext.Provider value={{ selection: grant.selection, datasetId: group.manifest.dataset_id,
        publication, inputInspection }}>
        <ApiClientContext.Provider value={{ ...api, client: scopedClient }}>
          <nav className="panel row-wrap" aria-label="Experiment member">
            <span>Experiment member {member.ordinal}</span>
            <Link {...groupRunTarget('/runs', grant.selection)}>Runs</Link>
            <Link {...groupRunTarget('/evidence', grant.selection)}>Evidence</Link>
            <Link {...groupRunTarget('/explorer', grant.selection)}>Explorer</Link>
            <Link to={`/studio/experiments?experiment=${encodeURIComponent(group.experiment_id)}`}>Open experiment</Link>
          </nav>
          {children}
        </ApiClientContext.Provider>
      </GroupedRunContext.Provider>
    );
  }

  const experimentId = location.state?.groupSelection?.experimentId;
  const runId = new URLSearchParams(location.search).get('runId');
  return (
    <section className="panel stack-sm" aria-label="Experiment member access">
      <p role="status" tabIndex={-1} ref={explanation}>
        {grant && !current?.error && !invalidated ? 'Checking group access…' : 'Experiment member access is unavailable.'}
      </p>
      {accessError && <ErrorBanner error={accessError} contextLabel="Group access check failed"
        onRetry={grant ? () => setAttempt((n) => n + 1) : undefined} />}
      {(!grant || current?.error || invalidated) && <div className="row-wrap">
        <Link className="btn" to={EXPERIMENT_ID.test(experimentId)
          ? `/studio/experiments?experiment=${encodeURIComponent(experimentId)}` : '/studio/experiments'}>Open experiment</Link>
        {runId && !manual && <button className="btn" type="button" onClick={() => setManual(true)}>Inspect run independently</button>}
        {manual && <Link className="btn" to={{ pathname: location.pathname,
          search: `?${new URLSearchParams({ runId })}` }} state={{ runSelection: { scope: client.scopeKey, runId } }}>
          Confirm ordinary run
        </Link>}
      </div>}
    </section>
  );
}
