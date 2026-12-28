import { useEffect, useRef, useState } from 'react';
import { useApiClient } from '@/hooks/useApiClient.js';
import { ApiClientError } from '@/services/apiErrors.js';
import { useExperiments } from './experimentContext.js';
import { checkExperiment, groupDetailRequest } from './experimentContract.js';

const ACTIVE = ['PLANNED', 'RUNNING'];
const POLL_MS = 5000;

export function useExperimentDetail(id, admission, paused) {
  const { client } = useApiClient();
  const { available, retire, generation } = useExperiments();
  const owner = useRef(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    if (!available) return;

    let active = null;
    let timer;
    let latest = null;
    let retryAt = 0;
    let nextPoll = 0;
    let failures = 0;
    let isPaused = false;
    let retired = false;

    function schedule(at) {
      clearTimeout(timer);
      if (retired || active || at === null || document.visibilityState === 'hidden') return;
      timer = setTimeout(read, Math.max(0, at - Date.now()));
    }

    function schedulePoll() {
      schedule(isPaused ? null : nextPoll);
    }

    async function read() {
      if (retired || active || document.visibilityState === 'hidden') return;
      const request = new AbortController();
      active = request;
      try {
        const response = await groupDetailRequest(client, id, request);
        if (retired) return;
        if (request.signal.aborted) {
          throw new ApiClientError({ status: 503, message: 'Experiment inspection timed out.' });
        }
        const group = checkExperiment(response, id, latest, admission);
        latest = group;
        retryAt = 0;
        failures = 0;
        nextPoll = ACTIVE.includes(group.status) ? Date.now() + POLL_MS : null;
        setResult({ generation, group, error: null });
      } catch (failure) {
        if (retired) return;
        const error = request.signal.reason === 'experiment-timeout'
          ? new ApiClientError({ status: 503, message: 'Experiment inspection timed out.' }) : failure;
        if (error.code === 'CAPABILITY_UNAVAILABLE' || error.code === 'EXPERIMENT_INTEGRITY' ||
            error.code === 'CONTRACT_VIOLATION' || [404, 500].includes(error.status)) {
          retire(id, error.code === 'CAPABILITY_UNAVAILABLE');
        }
        const retryable = error.isNetworkError || [429, 503].includes(error.status);
        const delay = Math.max(POLL_MS * 2 ** Math.min(failures, 2), (error.retryAfter ?? 0) * 1000);
        retryAt = error.retryAfter ? Date.now() + error.retryAfter * 1000 : 0;
        failures += 1;
        nextPoll = retryable && failures < 4 && (!admission || latest) ? Date.now() + delay : null;
        setResult({ generation, group: null, error, retryAt, stale: latest?.status });
      } finally {
        active = null;
        if (!retired) schedulePoll();
      }
    }

    owner.current = {
      refresh() {
        // The active read already satisfies a refresh for this selection.
        if (!active) schedule(retryAt);
      },
      setPaused(value) {
        if (isPaused === value) return;
        isPaused = value;
        if (!isPaused && nextPoll !== null && failures === 0) nextPoll = 0;
        schedulePoll();
      },
    };
    document.addEventListener('visibilitychange', schedulePoll);
    schedulePoll();
    return () => {
      retired = true;
      owner.current = null;
      active?.abort();
      clearTimeout(timer);
      document.removeEventListener('visibilitychange', schedulePoll);
    };
  }, [available, client, id, admission, generation, retire]);

  useEffect(() => {
    owner.current?.setPaused(paused);
  }, [paused, available, client, id, admission, generation, retire]);

  return {
    result: available && result?.generation === generation ? result : null,
    refresh: () => owner.current?.refresh(),
  };
}
