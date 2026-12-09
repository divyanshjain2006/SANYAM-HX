import { useCallback, useEffect, useRef, useState } from 'react';
import { isAbortError } from '@/services/apiErrors.js';

const TERMINAL_RUN_STATUSES = new Set(['COMPLETED', 'FAILED', 'ABORTED']);

/**
 * Coherent run-polling scheduler unifying initial load, scheduled polls, and manual refresh.
 * Enforces transport/run scoping, at most one active request + timer, and Retry-After handling.
 */
export function useRunPolling(
  client,
  runId,
  { enabled = false, intervalMs = 1500, extraScopeKey = '' } = {}
) {
  const scopeKey = `${client?.scopeKey || client?.mode || 'default'}::${runId || ''}::${extraScopeKey}`;

  const [state, setState] = useState({
    scopeKey,
    runView: null,
    loading: false,
    error: null,
    isPolling: false,
  });

  const enabledRef = useRef(enabled);
  const intervalRef = useRef(intervalMs);
  const schedulerRef = useRef({
    timerId: null,
    controller: null,
    seq: 0,
    mounted: true,
    activeScopeKey: scopeKey,
  });

  useEffect(() => {
    enabledRef.current = enabled;
  }, [enabled]);

  useEffect(() => {
    intervalRef.current = intervalMs;
  }, [intervalMs]);

  const clearTimerAndAbort = useCallback(() => {
    const sched = schedulerRef.current;
    if (sched.timerId !== null) {
      clearTimeout(sched.timerId);
      sched.timerId = null;
    }
    if (sched.controller) {
      sched.controller.abort();
      sched.controller = null;
    }
  }, []);

  const executePollCycle = useCallback(
    async (targetScopeKey) => {
      if (!client || !runId) return null;

      clearTimerAndAbort();
      const sched = schedulerRef.current;
      sched.seq += 1;
      const mySeq = sched.seq;

      const controller = new AbortController();
      sched.controller = controller;

      setState((prev) => ({
        scopeKey: targetScopeKey,
        runView: prev.scopeKey === targetScopeKey ? prev.runView : null,
        loading: true,
        error: null,
        isPolling: enabledRef.current,
      }));

      try {
        const view = await client.getRun(runId, { signal: controller.signal });
        if (
          !sched.mounted ||
          controller.signal.aborted ||
          mySeq !== sched.seq ||
          sched.activeScopeKey !== targetScopeKey
        ) {
          return null;
        }

        const status = view?.run?.status;
        const shouldContinue =
          Boolean(enabledRef.current) && Boolean(status) && !TERMINAL_RUN_STATUSES.has(status);

        setState({
          scopeKey: targetScopeKey,
          runView: view,
          loading: false,
          error: null,
          isPolling: shouldContinue,
        });

        if (shouldContinue) {
          sched.timerId = setTimeout(() => {
            if (sched.mounted && sched.activeScopeKey === targetScopeKey && enabledRef.current) {
              executePollCycle(targetScopeKey);
            }
          }, intervalRef.current);
        }

        return view;
      } catch (err) {
        if (
          !sched.mounted ||
          isAbortError(err) ||
          controller.signal.aborted ||
          mySeq !== sched.seq ||
          sched.activeScopeKey !== targetScopeKey
        ) {
          return null;
        }

        const retryable =
          Boolean(enabledRef.current) &&
          (err?.status === 429 || err?.status === 503) &&
          typeof err?.retryAfter === 'number' &&
          err.retryAfter > 0;

        setState((prev) => ({
          scopeKey: targetScopeKey,
          runView: prev.scopeKey === targetScopeKey ? prev.runView : null,
          loading: false,
          error: err,
          isPolling: retryable,
        }));

        if (retryable) {
          const delayMs = Math.max(intervalRef.current, err.retryAfter * 1000);
          sched.timerId = setTimeout(() => {
            if (sched.mounted && sched.activeScopeKey === targetScopeKey && enabledRef.current) {
              executePollCycle(targetScopeKey);
            }
          }, delayMs);
        }

        return null;
      }
    },
    [client, runId, clearTimerAndAbort]
  );

  const stopPolling = useCallback(() => {
    clearTimerAndAbort();
    schedulerRef.current.seq += 1;
    setState((prev) => ({
      ...prev,
      loading: false,
      isPolling: false,
    }));
  }, [clearTimerAndAbort]);

  const refresh = useCallback(() => {
    if (!runId) return Promise.resolve(null);
    return executePollCycle(scopeKey);
  }, [runId, scopeKey, executePollCycle]);

  useEffect(() => {
    const sched = schedulerRef.current;
    sched.mounted = true;
    sched.activeScopeKey = scopeKey;
    clearTimerAndAbort();

    if (!runId) {
      return () => {
        sched.mounted = false;
        clearTimerAndAbort();
      };
    }

    const startTimer = setTimeout(() => {
      if (sched.mounted && sched.activeScopeKey === scopeKey) {
        executePollCycle(scopeKey);
      }
    }, 0);

    return () => {
      clearTimeout(startTimer);
      clearTimerAndAbort();
      sched.seq += 1;
    };
  }, [client, runId, scopeKey, enabled, executePollCycle, clearTimerAndAbort]);

  useEffect(() => {
    const sched = schedulerRef.current;
    return () => {
      sched.mounted = false;
      clearTimerAndAbort();
    };
  }, [clearTimerAndAbort]);

  const isCurrentScope = state.scopeKey === scopeKey;

  return {
    runView: runId && isCurrentScope ? state.runView : null,
    loading: runId ? (isCurrentScope ? state.loading : true) : false,
    error: runId && isCurrentScope ? state.error : null,
    isPolling: runId && isCurrentScope ? state.isPolling : false,
    refresh,
    stopPolling,
  };
}
