import { createContext, useContext } from 'react';

export const ApiClientContext = createContext(null);

export function useApiClient() {
  const ctx = useContext(ApiClientContext);
  if (!ctx) {
    throw new Error('useApiClient must be used inside ApiClientProvider');
  }
  return ctx;
}
