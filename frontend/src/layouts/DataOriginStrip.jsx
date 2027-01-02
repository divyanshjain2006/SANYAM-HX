import { StatusBadge } from '@/components/StatusBadge.jsx';

export function DataOriginStrip({ isSynthetic, syntheticHttp, environment, healthStatus, systemStatus }) {
  return (
    <section aria-label="Data origin and transport mode"
      className="mode-banner" data-testid="transport-mode-banner">
      <div className="mode-banner__inner">
        <div className="mode-banner__origin">
          <strong>{isSynthetic ? 'SYNTHETIC FIXTURE MODE' : 'LIVE HTTP MODE'}</strong>
          {isSynthetic ? <span>Simulated contract fixtures only.</span> : syntheticHttp
            ? <span>SYNTHETIC DEPLOYMENT OVER HTTP · Synthetic demonstration data.</span>
            : <span>Consult the dataset and run provenance for data origin.</span>}
        </div>
        <div className="row-wrap mode-banner__status" aria-label="Service status" aria-live="polite">
          <StatusBadge status={systemStatus.health?.status === 'ok' ? 'ok' : 'MISSING'} label={healthStatus} />
          <StatusBadge status={environment} label={`Env: ${environment}`} />
        </div>
      </div>
    </section>
  );
}
