import { useCallback, useEffect, useMemo, useState } from 'react';
import { createApiClient, generateIdempotencyKey, TRANSPORT_MODES } from '@/services/apiClient.js';
import { hasApi02Capability } from '@/services/api02.js';
import { validateAndNormalizeEndpoint } from '@/services/endpointConfig.js';
import { createSyntheticTransport } from '@/services/syntheticTransport.js';
import { FRONTEND_SCENARIO_IDS } from '@mocks/frontendSyntheticScenarios.js';
import { ApiClientContext } from './useApiClient.js';

export function ApiClientProvider({
  children,
  initialMode = TRANSPORT_MODES.SYNTHETIC_MOCK,
  initialLiveBaseUrl = import.meta.env.VITE_API_BASE_URL || '',
  initialScenario = FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE,
  customClient = null,
}) {
  const [mode, setMode] = useState(customClient ? customClient.mode : initialMode);
  const [endpoint, setEndpoint] = useState(() =>
    validateAndNormalizeEndpoint(customClient?.baseUrl ?? initialLiveBaseUrl)
  );
  const [discovery, setDiscovery] = useState(null);
  const [discoveryRevocation, setDiscoveryRevocation] = useState(null);
  const [verifiedDatasetRevisions] = useState(() => new Map());
  const [evidenceDeclarations] = useState(() => new Map());
  const [appSession] = useState(() => generateIdempotencyKey('discovery'));
  const [submissionAttempts, setSubmissionAttempts] = useState(() => new Map());
  const [scenarioId, setScenarioId] = useState(initialScenario);
  const [refreshEpoch, setRefreshEpoch] = useState(0);
  const [groupAuthorizationEpoch, setGroupAuthorizationEpoch] = useState(0);

  const [syntheticTransport] = useState(() =>
    createSyntheticTransport({ initialScenario })
  );

  const client = useMemo(() => {
    if (customClient) return customClient;
    if (mode === TRANSPORT_MODES.LIVE_HTTP && !endpoint.valid) return null;
    return createApiClient({
      mode,
      baseUrl: endpoint.normalized,
      syntheticTransport,
    });
  }, [customClient, mode, endpoint, syntheticTransport]);

  const transportScopeKey = customClient
    ? `${customClient.scopeKey || customClient.mode}::custom`
    : `${mode}::${mode === TRANSPORT_MODES.LIVE_HTTP ? (endpoint.valid ? `${endpoint.normalized}::${endpoint.revision ?? 0}` : 'UNCONFIGURED') : 'SYNTHETIC'}`;

  const systemStatusScopeKey = `${transportScopeKey}::${mode === TRANSPORT_MODES.SYNTHETIC_MOCK ? scenarioId : ''}`;

  const [systemStatusState, setSystemStatusState] = useState({
    scopeKey: systemStatusScopeKey,
    loading: true,
    health: null,
    capabilities: null,
    error: null,
  });

  useEffect(() => {
    if (client?.syntheticTransport) {
      client.syntheticTransport.setScenario(scenarioId);
    }
  }, [client, scenarioId]);

  useEffect(() => {
    if (!client) return undefined;
    let active = true;
    const controller = new AbortController();

    Promise.all([
      client.getHealth({ signal: controller.signal }),
      client.getCapabilities({ signal: controller.signal }),
    ])
      .then(([health, capabilities]) => {
        if (active && !controller.signal.aborted) {
          setSystemStatusState({
            scopeKey: systemStatusScopeKey,
            refreshEpoch,
            loading: false,
            health,
            capabilities,
            error: null,
          });
          if (!hasApi02Capability(client, { capabilities }, 'grouped-sensitivity')) {
            setGroupAuthorizationEpoch((epoch) => epoch + 1);
          }
          // A cached or superseded capability cannot release a discovery revocation.
          if (hasApi02Capability(client, { capabilities }, 'run-discovery')) {
            setDiscoveryRevocation((revoked) =>
              revoked?.scopeKey === systemStatusScopeKey && revoked.refreshEpoch < refreshEpoch
                ? null : revoked
            );
          }
        }
      })
      .catch((err) => {
        if (active && !controller.signal.aborted) {
          setGroupAuthorizationEpoch((epoch) => epoch + 1);
          setSystemStatusState({
            scopeKey: systemStatusScopeKey,
            refreshEpoch,
            loading: false,
            health: null,
            capabilities: null,
            error: err,
          });
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [client, systemStatusScopeKey, refreshEpoch]);

  const systemStatus = useMemo(() => {
    if (!client) {
      return {
        scopeKey: systemStatusScopeKey,
        loading: false,
        health: null,
        capabilities: null,
        error: null,
      };
    }
    if (systemStatusState.scopeKey !== systemStatusScopeKey || systemStatusState.refreshEpoch !== refreshEpoch) {
      return {
        scopeKey: systemStatusScopeKey,
        loading: true,
        health: null,
        capabilities: null,
        error: null,
      };
    }
    return systemStatusState;
  }, [client, systemStatusState, systemStatusScopeKey, refreshEpoch]);

  const revokeDiscovery = useCallback((error) => {
    setDiscovery(null);
    setDiscoveryRevocation({ scopeKey: systemStatusScopeKey, refreshEpoch, error });
  }, [systemStatusScopeKey, refreshEpoch]);
  const discoveryRevocationError = discoveryRevocation?.scopeKey === systemStatusScopeKey
    ? discoveryRevocation.error : null;

  const refreshSystemStatus = useCallback(() => {
    setSystemStatusState({
      scopeKey: systemStatusScopeKey,
      loading: true,
      health: null,
      capabilities: null,
      error: null,
    });
    setDiscovery(null);
    setRefreshEpoch((n) => n + 1);
  }, [systemStatusScopeKey]);

  const switchMode = useCallback((nextMode) => {
    if (nextMode !== mode) setDiscovery(null);
    setMode(nextMode);
  }, [mode]);

  const applyLiveBaseUrl = useCallback((rawDraft) => {
    const check = validateAndNormalizeEndpoint(rawDraft);
    if (!check.valid) {
      return check;
    }
    // Reapplying the same endpoint also restarts reads after a backend outage.
    setDiscovery(null);
    setEndpoint((previous) => ({ ...check, revision: (previous.revision ?? 0) + 1 }));
    return check;
  }, []);

  const saveSubmissionAttempt = useCallback((signature, attempt) => {
    setSubmissionAttempts((previous) => new Map(previous).set(signature, attempt));
  }, []);

  const selectScenario = useCallback(
    (nextScenario) => {
      if (client?.syntheticTransport) {
        client.syntheticTransport.setScenario(nextScenario);
      }
      setScenarioId(nextScenario);
    },
    [client]
  );

  const value = useMemo(
    () => ({
      client,
      mode,
      isSynthetic: mode === TRANSPORT_MODES.SYNTHETIC_MOCK,
      liveBaseUrl: endpoint.normalized,
      endpointConfigurationError: endpoint.error,
      applyLiveBaseUrl,
      submissionAttempts,
      saveSubmissionAttempt,
      transportScopeKey,
      appSession,
      discovery,
      setDiscovery,
      revokeDiscovery,
      discoveryRevocationError,
      verifiedDatasetRevisions,
      evidenceDeclarations,
      refreshEpoch,
      groupAuthorizationEpoch,
      switchMode,
      scenarioId,
      selectScenario,
      systemStatus,
      refreshSystemStatus,
    }),
    [
      client,
      mode,
      endpoint,
      applyLiveBaseUrl,
      submissionAttempts,
      saveSubmissionAttempt,
      transportScopeKey,
      appSession,
      discovery,
      revokeDiscovery,
      discoveryRevocationError,
      verifiedDatasetRevisions,
      evidenceDeclarations,
      refreshEpoch,
      groupAuthorizationEpoch,
      switchMode,
      scenarioId,
      selectScenario,
      systemStatus,
      refreshSystemStatus,
    ]
  );

  return <ApiClientContext.Provider value={value}>{children}</ApiClientContext.Provider>;
}
