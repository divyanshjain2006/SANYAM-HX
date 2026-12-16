import { useEffect, useState } from 'react';
import { getComputedManifest } from '@/services/executionOrigin.js';

export function usePublicationEvidence(client, runView, suspended) {
  const [lookup, setLookup] = useState(null);

  useEffect(() => {
    if (suspended || !getComputedManifest(runView)) return undefined;
    const controller = new AbortController();
    const scope = { client, runView };
    client.listEvidence(runView.run.run_id, {}, { signal: controller.signal }).then(
      (page) => {
        if (!controller.signal.aborted) setLookup({ ...scope, items: page.items, error: null });
      },
      (error) => {
        if (!controller.signal.aborted) setLookup({ ...scope, items: null, error });
      },
    );
    return () => controller.abort();
  }, [client, runView, suspended]);

  return !suspended && lookup?.client === client && lookup.runView === runView
    ? lookup
    : { items: null, error: null };
}
