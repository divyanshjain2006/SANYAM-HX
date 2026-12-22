import { useLayoutEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { ApiClientProvider } from '@/hooks/ApiClientProvider.jsx';
import { useApiClient } from '@/hooks/useApiClient.js';
import { AppShell } from '@/layouts/AppShell.jsx';
import { OverviewPage } from '@/pages/OverviewPage.jsx';
import { ExplorerPage } from '@/pages/ExplorerPage.jsx';
import { ResearchStudioPage } from '@/pages/ResearchStudioPage.jsx';
import { RunsPage } from '@/pages/RunsPage.jsx';
import { EvidencePage } from '@/pages/EvidencePage.jsx';
import { HistoricalActivityPage } from '@/pages/HistoricalActivityPage.jsx';

export function AppRoutes() {
  const { client, transportScopeKey, setDiscovery } = useApiClient();
  const { pathname } = useLocation();
  useLayoutEffect(() => {
    if (!['/runs', '/evidence', '/explorer'].includes(pathname)) setDiscovery(null);
  }, [pathname, setDiscovery]);

  return (
    <AppShell>
      {/* Remount routes when changing the transport or applied endpoint. */}
      {client ? <div key={transportScopeKey}>
        <Routes>
          <Route path="/" element={<OverviewPage />} />
          <Route path="/explorer" element={<ExplorerPage />} />
          <Route path="/studio" element={<ResearchStudioPage />} />
          <Route path="/runs" element={<RunsPage />} />
          <Route path="/historical" element={<HistoricalActivityPage />} />
          <Route path="/evidence" element={<EvidencePage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div> : null}
    </AppShell>
  );
}

export function App({ providerProps = {} }) {
  return (
    <ApiClientProvider {...providerProps}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </ApiClientProvider>
  );
}

export default App;
