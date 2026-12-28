import { useEffect, useState } from 'react';
import { getComputedManifest, readPublicationEvidence } from '@/services/executionOrigin.js';
import { usePublicationIntegrityState } from '@/features/experiments/experimentContext.js';

export function usePublicationEvidence(client, runView, suspended) {
  const [lookup, setLookup] = useState(null);
  const verificationState = usePublicationIntegrityState(client.publicationIntegrity);

  useEffect(() => {
    if (suspended || !runView || (client.verifyPublication ? runView.run.status !== 'COMPLETED' : !getComputedManifest(runView))) {
      return undefined;
    }
    const controller = new AbortController();
    const scope = { client, runView };
    const read = client.verifyPublication
      ? client.verifyPublication(runView, controller.signal)
      : readPublicationEvidence(client, runView, controller.signal).then((value) => ({ value }));
    read.then(
      ({ value, revision }) => {
        if (!controller.signal.aborted) setLookup({ ...scope, items: value, revision, error: null });
      },
      (error) => {
        if (controller.signal.aborted) return;
        if (error.code === 'PUBLICATION_EVIDENCE_UNAVAILABLE') {
          setLookup({ ...scope, items: [], error: null, verificationError: error });
        } else {
          setLookup({ ...scope, items: null, error });
        }
      },
    );
    return () => controller.abort();
  }, [client, runView, suspended]);

  if (suspended || lookup?.client !== client || lookup.runView !== runView) return { items: null, error: null };
  if (verificationState && lookup.items?.length && lookup.revision !== verificationState.revision) {
    return { items: [], error: null, verificationError: verificationState.error };
  }
  return lookup;
}
