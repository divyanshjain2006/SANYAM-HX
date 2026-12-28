import { useCallback, useEffect, useLayoutEffect, useMemo, useState } from 'react';
import { useApiClient } from '@/hooks/useApiClient.js';
import { hasApi02Capability } from '@/services/api02.js';
import { generateIdempotencyKey } from '@/services/apiClient.js';
import { ExperimentContext } from './experimentContext.js';
import { createPublicationIntegrity } from './publicationIntegrity.js';

const ADMISSION_PENDING = 'sanyam-group-admission-pending';

function readAdmissionMarker() {
  try {
    return sessionStorage.getItem(ADMISSION_PENDING) === '1';
  } catch {
    return false;
  }
}

function persistAdmissionMarker(pending) {
  try {
    if (pending) sessionStorage.setItem(ADMISSION_PENDING, '1');
    else sessionStorage.removeItem(ADMISSION_PENDING);
  } catch {
    // Session storage is optional. Exact recovery remains in the provider session.
  }
}

export function ExperimentProvider({ children }) {
  const { client, transportScopeKey, groupAuthorizationEpoch, refreshEpoch, systemStatus } = useApiClient();
  const [publications] = useState(() => new Map());
  const generation = useMemo(() => ({ client, transportScopeKey, groupAuthorizationEpoch,
    publicationIntegrity: createPublicationIntegrity(publications, client?.scopeKey ?? transportScopeKey) }),
    [client, transportScopeKey, groupAuthorizationEpoch, publications]);
  const { publicationIntegrity } = generation;
  useLayoutEffect(() => publicationIntegrity.activate(), [publicationIntegrity]);
  const [grants, setGrants] = useState([]);
  const [blockedGeneration, setBlockedGeneration] = useState(null);
  const [admissions, setAdmissions] = useState(() => new Map());
  const [lostAdmission, setLostAdmission] = useState(readAdmissionMarker);

  useEffect(() => {
    persistAdmissionMarker(lostAdmission || [...admissions.values()].some((record) => !record.receipt));
  }, [admissions, lostAdmission]);
  const available = !(blockedGeneration?.generation === generation && blockedGeneration.refreshEpoch === refreshEpoch) &&
    hasApi02Capability(client, systemStatus, 'grouped-sensitivity');

  const retire = useCallback((experimentId, capabilityLost = false) => {
    if (capabilityLost) setBlockedGeneration({ generation, refreshEpoch });
    setGrants((previous) => previous.filter((grant) => grant.generation === generation &&
      !capabilityLost && grant.group.experiment_id !== experimentId));
  }, [generation, refreshEpoch]);

  const authorize = (group, member) => {
    const selection = {
      id: generateIdempotencyKey('group-member'),
      experimentId: group.experiment_id,
      ordinal: member.ordinal,
      runId: member.run_id,
    };
    setGrants((previous) => [...previous.filter((grant) => grant.generation === generation),
      { selection, generation, group }]);
    return selection;
  };

  const saveAdmission = useCallback((scope, record) => {
    if (record && !record.receipt) persistAdmissionMarker(true);
    setAdmissions((previous) => {
      const next = new Map(previous);
      if (record) next.set(scope, record);
      else next.delete(scope);
      return next;
    });
  }, []);

  return <ExperimentContext.Provider value={{
    available, generation, publicationIntegrity, grants, authorize, retire, admissions, saveAdmission, lostAdmission, setLostAdmission,
  }}>{children}</ExperimentContext.Provider>;
}
