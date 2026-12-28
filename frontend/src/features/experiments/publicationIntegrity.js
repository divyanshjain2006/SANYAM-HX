import { ApiClientError } from '@/services/apiErrors.js';
import { getRunSubmissionRetrySignature } from '@/services/apiClient.js';

const initial = { revision: 0, error: null };

function publicationIdentity({ view }) {
  const { run, summary } = view;
  const orderArtifacts = (artifacts) => [...artifacts].sort((a, b) => a.ref.localeCompare(b.ref));
  return getRunSubmissionRetrySignature(null, null, {
    run_id: run.run_id, data_origin: run.data_origin, config_id: run.config_id, dataset_id: view.dataset_id,
    execution_origin: run.execution_parameters.execution_origin_v1,
    publication_profile: run.execution_parameters.publication_profile,
    inputs: orderArtifacts(run.inputs), outputs: orderArtifacts(run.outputs), summary,
  });
}

// The generation owns display validity. The endpoint retains immutable identities in memory.
export function createPublicationIntegrity(publications = new Map(), endpoint = '') {
  const failures = new Map();
  const listeners = new Set();
  let revision = 0;
  let active = true;
  const subscribe = (listener) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  };

  return {
    subscribe,
    getRevision: () => revision,
    activate() {
      active = true;
      return () => { active = false; };
    },
    forMember(group, member) {
      const key = JSON.stringify([endpoint, group.experiment_id, member.ordinal, member.run_id]);
      const getState = () => failures.get(key) ?? initial;

      function changeState(error) {
        const state = { revision: ++revision, error };
        failures.set(key, state);
        listeners.forEach((listener) => listener());
        return state.revision;
      }

      async function read(signal, load, started = getState().revision) {
        signal.throwIfAborted();
        requireCurrent(started);
        let value;
        try {
          value = await load();
        } catch (error) {
          signal.throwIfAborted();
          if (active && started === getState().revision) {
            changeState(publications.get(key)?.conflict || error);
          }
          throw error;
        }
        signal.throwIfAborted();
        requireCurrent(started);
        return { value, revision: started };
      }

      async function verify(signal, load, { started = getState().revision, recover = false } = {}) {
        const { value } = await read(signal, load, started);
        signal.throwIfAborted();
        requireCurrent(started);
        if (!value.evidenceItems) return { value, revision: started };

        const identity = publicationIdentity(value);
        const previous = publications.get(key);
        if (!previous) {
          publications.set(key, { identity, conflict: null });
        } else if (identity !== previous.identity) {
          const conflict = new ApiClientError({ code: 'PUBLICATION_IDENTITY_CONFLICT',
            message: 'This run returned conflicting immutable publication data. Reverify it from Research Studio.' });
          publications.set(key, { ...previous, conflict });
          changeState(conflict);
          throw conflict;
        } else if (previous.conflict) {
          if (!recover) throw previous.conflict;
          publications.set(key, { ...previous, conflict: null });
          return { value, revision: changeState(null) };
        }
        return { value, revision: started };
      }

      function requireCurrent(started) {
        if (!active || started !== getState().revision) {
          throw new ApiClientError({ code: 'PUBLICATION_EVIDENCE_UNAVAILABLE',
            message: 'Publication verification changed. Request fresh evidence.' });
        }
      }

      return { subscribe, getState, read, verify };
    },
  };
}
