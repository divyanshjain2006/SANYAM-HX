import { useRef, useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { TRANSPORT_MODES } from '@/services/apiClient.js';
import { FRONTEND_SCENARIO_LABELS } from '@mocks/frontendSyntheticScenarios.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', end: true },
  { to: '/explorer', label: 'Fire Explorer' },
  { to: '/studio', label: 'Research Studio' },
  { to: '/runs', label: 'Processing Runs' },
  { to: '/historical', label: 'Historical Activity' },
  { to: '/evidence', label: 'Evidence & Exports' },
];

export function AppShell({ children }) {
  const {
    mode,
    isSynthetic,
    liveBaseUrl,
    endpointConfigurationError,
    applyLiveBaseUrl,
    switchMode,
    scenarioId,
    selectScenario,
    systemStatus,
  } = useApiClient();

  const [lightTheme, setLightTheme] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const mainRef = useRef(null);
  const [endpointDraft, setEndpointDraft] = useState(liveBaseUrl);
  const [endpointError, setEndpointError] = useState(null);

  const healthStatus = isSynthetic ? 'Offline demo'
    : endpointConfigurationError ? 'Backend endpoint needs configuration'
    : systemStatus.loading ? 'Checking backend…'
    : systemStatus.error ? 'Backend unreachable'
    : systemStatus.health?.status === 'ok' ? 'Backend connected' : 'Backend status unknown';

  const deploymentEnvironment = systemStatus.capabilities?.environment;
  const syntheticHttp = !isSynthetic && deploymentEnvironment === 'SYNTHETIC_MOCK';
  const envLabel = deploymentEnvironment || (isSynthetic ? 'SYNTHETIC_MOCK' : 'UNKNOWN');
  const visibleEndpointError = endpointError || (!isSynthetic && endpointConfigurationError);

  function handleModeChange(nextMode) {
    setEndpointError(null);
    switchMode(nextMode);
  }

  function handleApplyEndpoint(e) {
    e.preventDefault();
    const check = applyLiveBaseUrl(endpointDraft);
    if (!check.valid) {
      setEndpointError(check.error);
      return;
    }
    setEndpointError(null);
    setEndpointDraft(check.normalized);
  }

  function handleNavigation(event) {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    if (navOpen) mainRef.current?.focus();
    setNavOpen(false);
  }

  return (
    <div className="app-shell" data-theme={lightTheme ? 'light' : 'dark'}>
      <a className="skip-link" href="#main-content" onClick={(event) => {
        event.preventDefault();
        // Fragment navigation would replace the router-managed run selection state.
        mainRef.current?.focus();
      }}>
        Skip to main content
      </a>

      <header className="app-header">
        <div className="app-header__inner">
          <div className="brand">
            <div className="brand__mark" aria-hidden="true">HX</div>
            <div>
              <h1 className="brand__title">SANYAM-HX</h1>
              <div className="brand__subtitle">
                Fire observation research
              </div>
            </div>
          </div>

          <button
            type="button"
            className="btn btn--sm nav-toggle"
            aria-expanded={navOpen}
            aria-controls="primary-navigation"
            onClick={() => setNavOpen((v) => !v)}
          >
            {navOpen ? 'Close menu' : 'Menu'}
          </button>

          <nav
            id="primary-navigation"
            aria-label="Primary navigation"
            className={`primary-nav ${navOpen ? 'primary-nav--open' : ''}`}
          >
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={handleNavigation}
                className={({ isActive }) =>
                  `nav-link ${isActive ? 'nav-link--active' : ''}`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="app-header__settings">
            <button type="button" className="btn btn--sm theme-toggle" aria-pressed={lightTheme}
              onClick={() => setLightTheme((value) => !value)}>
              Light theme
            </button>
          </div>
        </div>
      </header>


      <section
        aria-label="Data origin and transport mode"
        className={`mode-banner ${isSynthetic || syntheticHttp ? 'mode-banner--synthetic' : 'mode-banner--live'}`}
        data-testid="transport-mode-banner"
      >
        <div className="mode-banner__origin">
          {isSynthetic ? (
            <>
              <strong>SYNTHETIC FIXTURE MODE</strong> — Displaying simulated contract fixtures only (
              <span className="mono">data_origin: SYNTHETIC</span>). Not real satellite observations or
              operational fire intelligence.
            </>
          ) : (
            <>
              <strong>LIVE HTTP MODE</strong>{' '}
              {endpointConfigurationError ? (
                <span>Apply a valid endpoint, or apply a blank value to select same-origin.</span>
              ) : (
                <span>— Querying <span className="mono">{liveBaseUrl || 'same-origin /'}</span>.</span>
              )}
              {syntheticHttp ? (
                <div><strong>SYNTHETIC DEPLOYMENT OVER HTTP</strong> · Synthetic demonstration data.</div>
              ) : null}
            </>
          )}
        </div>

        <div className="row-wrap mode-banner__status" aria-label="Service status" aria-live="polite">
            <StatusBadge
              status={systemStatus.health?.status === 'ok' ? 'ok' : 'MISSING'}
              label={healthStatus}
            />
            <StatusBadge status={envLabel} label={`Env: ${envLabel}`} />
        </div>
        <div className="mode-banner__controls">
          <label htmlFor="transport-mode-select" style={{ fontWeight: 600 }}>
            Transport:
          </label>
          <select
            id="transport-mode-select"
            value={mode}
            onChange={(e) => handleModeChange(e.target.value)}
            aria-label="API transport mode"
          >
            <option value={TRANSPORT_MODES.SYNTHETIC_MOCK}>SYNTHETIC_MOCK (Offline fixtures)</option>
            <option value={TRANSPORT_MODES.LIVE_HTTP}>LIVE_HTTP (Backend API)</option>
          </select>

          {isSynthetic ? (
            <>
              <label htmlFor="synthetic-scenario-select" style={{ fontWeight: 600 }}>
                Scenario:
              </label>
              <select
                id="synthetic-scenario-select"
                value={scenarioId}
                onChange={(e) => selectScenario(e.target.value)}
                aria-label="Synthetic test scenario"
              >
                {Object.entries(FRONTEND_SCENARIO_LABELS).map(([id, label]) => (
                  <option key={id} value={id}>
                    {label}
                  </option>
                ))}
              </select>
            </>
          ) : (
            <form onSubmit={handleApplyEndpoint} className="row-wrap" style={{ gap: '6px' }}>
              <label htmlFor="live-base-url" style={{ fontWeight: 600 }}>
                API Base URL:
              </label>
              <input
                id="live-base-url"
                type="text"
                value={endpointDraft}
                onChange={(e) => {
                  setEndpointDraft(e.target.value);
                  setEndpointError(null);
                }}
                placeholder="http://127.0.0.1:8000 (or blank for same-origin)"
                aria-invalid={Boolean(visibleEndpointError)}
                style={{ width: '240px' }}
              />
              <button type="submit" className="btn btn--sm">
                Apply Endpoint
              </button>
            </form>
          )}
        </div>

        {visibleEndpointError ? (
          <div
            role="alert"
            data-testid="endpoint-error"
            className="connection-error"
          >
            Invalid API endpoint: {visibleEndpointError}
          </div>
        ) : null}
      </section>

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
