import { useState } from 'react';
import { useApiClient } from '@/hooks/useApiClient.js';
import { TRANSPORT_MODES } from '@/services/apiClient.js';
import { FRONTEND_SCENARIO_LABELS } from '@mocks/frontendSyntheticScenarios.js';

export function WorkspaceSettings({ dialogRef, theme, onThemeChange, onClose, healthStatus, environment }) {
  const { mode, isSynthetic, liveBaseUrl, endpointConfigurationError, applyLiveBaseUrl,
    switchMode, scenarioId, selectScenario, systemStatus } = useApiClient();
  const [endpointDraft, setEndpointDraft] = useState(null);
  const [endpointError, setEndpointError] = useState(null);
  const visibleEndpointError = endpointError || (!isSynthetic && endpointConfigurationError);

  function applyEndpoint(event) {
    event.preventDefault();
    const check = applyLiveBaseUrl(endpointDraft ?? liveBaseUrl);
    setEndpointError(check.valid ? null : check.error);
    if (check.valid) setEndpointDraft(null);
  }

  function changeMode(event) {
    setEndpointError(null);
    switchMode(event.target.value);
  }

  return (
    <dialog className="settings-dialog" ref={dialogRef} onClose={onClose} aria-labelledby="settings-title">
      <div className="settings-dialog__heading">
        <h2 id="settings-title">Workspace settings</h2>
        <button type="button" className="btn settings-close" aria-label="Close settings"
          onClick={() => dialogRef.current.close()}>×</button>
      </div>

      <section className="settings-section stack-sm" aria-labelledby="appearance-heading">
        <h3 id="appearance-heading">Appearance</h3>
        <div className="row-wrap" role="group" aria-label="Color theme">
          {['light', 'dark'].map((choice) => (
            <button key={choice} type="button" className="btn" aria-pressed={theme === choice}
              onClick={() => onThemeChange(choice)}>{choice === 'light' ? 'Light' : 'Dark'}</button>
          ))}
        </div>
      </section>

      <section className="settings-section stack-sm" aria-labelledby="connection-heading">
        <h3 id="connection-heading">Data connection</h3>
        <div className="field">
          <label htmlFor="transport-mode-select">API transport mode</label>
          <select id="transport-mode-select" value={mode} onChange={changeMode}>
            <option value={TRANSPORT_MODES.SYNTHETIC_MOCK}>Synthetic fixtures · Offline</option>
            <option value={TRANSPORT_MODES.LIVE_HTTP}>Backend API · HTTP</option>
          </select>
        </div>

        {isSynthetic ? (
          <div className="field">
            <label htmlFor="synthetic-scenario-select">Synthetic test scenario</label>
            <select id="synthetic-scenario-select" value={scenarioId}
              onChange={(event) => selectScenario(event.target.value)}>
              {Object.entries(FRONTEND_SCENARIO_LABELS).map(([id, label]) => (
                <option key={id} value={id}>{label}</option>
              ))}
            </select>
          </div>
        ) : (
          <form className="stack-sm" onSubmit={applyEndpoint}>
            <div className="field">
              <label htmlFor="live-base-url">API Base URL:</label>
              <input id="live-base-url" type="text" value={endpointDraft ?? liveBaseUrl}
                onChange={(event) => {
                  setEndpointDraft(event.target.value);
                  setEndpointError(null);
                }}
                placeholder="http://127.0.0.1:8000"
                aria-invalid={Boolean(visibleEndpointError)}
                aria-describedby={visibleEndpointError ? 'endpoint-hint endpoint-error' : 'endpoint-hint'} />
              <span className="field__hint" id="endpoint-hint">Apply a blank value to use the same origin.</span>
            </div>
            <button type="submit" className="btn btn--primary">Apply Endpoint</button>
          </form>
        )}

        {visibleEndpointError ? (
          <div role="alert" id="endpoint-error" data-testid="endpoint-error" className="connection-error">
            Invalid API endpoint: {visibleEndpointError}
          </div>
        ) : null}
        <p className="field__hint settings-connection-status" role="status">
          {healthStatus} · {environment}
          {!isSynthetic && liveBaseUrl ? <> · <span className="mono">{liveBaseUrl}</span></> : null}
        </p>
        {systemStatus.capabilities ? (
          <details className="technical-details">
            <summary>Deployment capabilities</summary>
            <ul className="settings-capabilities">
              {systemStatus.capabilities.features.map(({ key, status, reason }) => (
                <li key={key}><strong>{key}</strong> · {status}{reason ? ` · ${reason}` : ''}</li>
              ))}
            </ul>
          </details>
        ) : null}
      </section>
    </dialog>
  );
}
