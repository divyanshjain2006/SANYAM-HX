import { useEffect, useRef, useState } from 'react';
import { useApiClient } from '@/hooks/useApiClient.js';
import { WorkspaceHeader } from './WorkspaceHeader.jsx';
import { DataOriginStrip } from './DataOriginStrip.jsx';
import { WorkspaceSettings } from './WorkspaceSettings.jsx';

const THEME_KEY = 'sanyam-hx-theme';
const DARK_PREFERENCE = '(prefers-color-scheme: dark)';

function selectedTheme() {
  try {
    const value = window.localStorage.getItem(THEME_KEY);
    return value === 'light' || value === 'dark' ? value : null;
  } catch {
    return null;
  }
}

export function AppShell({ children }) {
  const { isSynthetic, endpointConfigurationError, systemStatus } = useApiClient();
  const [preference, setPreference] = useState(selectedTheme);
  const [systemTheme, setSystemTheme] = useState(() =>
    window.matchMedia?.(DARK_PREFERENCE).matches ? 'dark' : 'light');
  const theme = preference ?? systemTheme;
  const mainRef = useRef(null);
  const settingsRef = useRef(null);
  const dialogRef = useRef(null);

  useEffect(() => {
    const media = window.matchMedia?.(DARK_PREFERENCE);
    const handleChange = (event) => setSystemTheme(event.matches ? 'dark' : 'light');
    media?.addEventListener('change', handleChange);
    return () => media?.removeEventListener('change', handleChange);
  }, []);

  function setTheme(value) {
    setPreference(value);
    try {
      window.localStorage.setItem(THEME_KEY, value);
    } catch {
      // Appearance still works for this session when storage is unavailable.
    }
  }

  function navigateFromHeader(event) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    mainRef.current?.focus();
  }

  function openSettings() {
    const dialog = dialogRef.current;
    dialog.showModal();
    dialog.querySelector('.settings-close').focus();
  }

  const healthStatus = isSynthetic ? 'Offline demo'
    : endpointConfigurationError ? 'Backend endpoint needs configuration'
    : systemStatus.loading ? 'Checking backend…'
    : systemStatus.error ? 'Backend unreachable'
    : systemStatus.health?.status === 'ok' ? 'Backend connected' : 'Backend status unknown';
  const environment = systemStatus.capabilities?.environment || (isSynthetic ? 'SYNTHETIC_MOCK' : 'UNKNOWN');
  const syntheticHttp = !isSynthetic && environment === 'SYNTHETIC_MOCK';

  return (
    <div className="app-shell" data-theme={theme}>
      <a className="skip-link" href="#main-content" onClick={(event) => {
        event.preventDefault();
        // Preserve router-managed run selection during keyboard navigation.
        mainRef.current?.focus();
      }}>Skip to main content</a>
      <WorkspaceHeader theme={theme} onThemeChange={setTheme} settingsRef={settingsRef}
        onSettings={openSettings} onNavigate={navigateFromHeader} />
      <DataOriginStrip isSynthetic={isSynthetic} syntheticHttp={syntheticHttp} environment={environment}
        healthStatus={healthStatus} systemStatus={systemStatus} />
      <WorkspaceSettings dialogRef={dialogRef} theme={theme} onThemeChange={setTheme}
        onClose={() => settingsRef.current?.focus()} healthStatus={healthStatus} environment={environment} />

      <div className="safety-strip" role="note" aria-label="Scientific interpretation notice">
        <div className="safety-strip__inner">
          <span>
            <strong>Interpretation notice:</strong> Absence of a hotspot detection never proves absence
            of fire or area safety. Hotspot coordinates are sensor locations, not exact flame lines or
            burned areas.
          </span>
          <span className="mono">
            Contract v{systemStatus.capabilities?.contract_version || '0.1.0'} · API v
            {systemStatus.capabilities?.api_major || 1}
          </span>
        </div>
      </div>

      <main ref={mainRef} id="main-content" className="app-main" tabIndex={-1}>
        {children}
      </main>

      <footer className="app-footer">
        <div className="app-footer__inner">
          <span>
            SANYAM-HX Supplementary Research &amp; Situational-Awareness Interface · Independent of NASA
            affiliation or endorsement.
          </span>
          <span>
            Do not use experimental outputs to replace emergency services, incident command, or official
            evacuation instructions.
          </span>
        </div>
      </footer>
    </div>
  );
}
