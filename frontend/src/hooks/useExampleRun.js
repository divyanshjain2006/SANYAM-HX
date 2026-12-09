import { useApiClient } from '@/hooks/useApiClient.js';
import { FRONTEND_SCENARIO_IDS } from '@mocks/frontendSyntheticScenarios.js';

export const EXAMPLE_RUN_ID = 'run:00000000-0000-4000-8000-000000000004';
export const EXAMPLE_RUN_QUERY = 'example=1';

export function useExampleRun() {
  const { isSynthetic, scenarioId, liveBaseUrl, systemStatus } = useApiClient();
  const capabilities = systemStatus.capabilities;
  // API v1 has no run catalog. Only offer the approved demonstration ID in
  // offline fixtures or on the documented loopback fixture-service profile.
  if (isSynthetic) return scenarioId === FRONTEND_SCENARIO_IDS.COMPLETED_FIXTURE;
  return (
    (liveBaseUrl === 'http://127.0.0.1:8000' || liveBaseUrl === 'http://localhost:8000') &&
    capabilities?.environment === 'SYNTHETIC_MOCK' &&
    capabilities.features.some(({ key, status }) => key === 'synthetic-fixtures' && status === 'AVAILABLE')
  );
}
