import { createContext, useContext, useSyncExternalStore } from 'react';

export const ExperimentContext = createContext(null);
export const GroupedRunContext = createContext(null);

export function useExperiments() {
  return useContext(ExperimentContext);
}

export function useGroupedRun() {
  return useContext(GroupedRunContext);
}

const subscribeToNothing = () => () => {};
const noPublicationState = () => null;

export function usePublicationIntegrityState(integrity) {
  return useSyncExternalStore(integrity?.subscribe ?? subscribeToNothing, integrity?.getState ?? noPublicationState);
}
