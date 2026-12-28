import { useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { verifiedMember } from './experimentContract.js';
import { useExperiments } from './experimentContext.js';

export function useExperimentSummaries(client, group, selectedOrdinal, compare, retry) {
  const [loaded, setLoaded] = useState(null);
  const usedRecovery = useRef(null);
  const { publicationIntegrity } = useExperiments();
  useSyncExternalStore(publicationIntegrity.subscribe, publicationIntegrity.getRevision);

  useEffect(() => {
    const requested = retry && usedRecovery.current !== retry;
    if (requested && (!group || retry.ordinal !== selectedOrdinal)) usedRecovery.current = retry;
    if (!group) return;
    // Explicit recovery waits for the next authorized group response from the existing poll owner.
    if (requested && retry.group === group && retry.ordinal === selectedOrdinal) return;
    const recover = requested && usedRecovery.current !== retry && retry.group.experiment_id === group.experiment_id;
    if (recover) usedRecovery.current = retry;
    const controller = new AbortController();
    const selected = group.members[selectedOrdinal - 1];
    const candidates = compare
      ? [selected, ...group.members.filter((member) => member !== selected && member.result_state === 'VERIFIED')]
      : [selected];
    let next = 0;
    async function read() {
      while (!controller.signal.aborted && next < candidates.length) {
        const member = candidates[next++];
        const integrity = publicationIntegrity.forMember(group, member);
        let result;
        try {
          const reverify = recover && member === selected;
          const snapshot = await integrity.verify(controller.signal,
            () => verifiedMember(client, group, member, controller.signal), { recover: reverify });
          result = { view: snapshot.value.view, revision: snapshot.revision };
        } catch (error) {
          result = { error };
        }
        if (!controller.signal.aborted) {
          setLoaded((previous) => ({ group, retry, items: {
            ...(previous?.group === group && previous.retry === retry ? previous.items : {}),
            [member.ordinal]: result,
          } }));
        }
      }
    }
    void read();
    void read();
    return () => controller.abort();
  }, [client, group, publicationIntegrity, selectedOrdinal, compare, retry]);

  if (!loaded || loaded.group !== group || loaded.retry !== retry) return {};
  return Object.fromEntries(Object.entries(loaded.items).map(([ordinal, item]) => {
    if (!item.view) return [ordinal, item];
    const member = group.members[Number(ordinal) - 1];
    const current = publicationIntegrity.forMember(group, member).getState();
    return [ordinal, item.revision === current.revision ? item : { error: current.error }];
  }));
}
