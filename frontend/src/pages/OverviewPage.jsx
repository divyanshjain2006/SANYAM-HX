import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useApiClient } from '@/hooks/useApiClient.js';
import { isAbortError } from '@/services/apiErrors.js';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';
import { InstrumentGlyph } from '@/components/InstrumentGlyph.jsx';
import { EXAMPLE_RUN_ID, EXAMPLE_RUN_QUERY, useExampleRun } from '@/hooks/useExampleRun.js';
import { Identifier } from '@/components/Identifier.jsx';

export function OverviewPage() {
  const { client, isSynthetic, systemStatus, refreshSystemStatus } = useApiClient();
  const exampleAvailable = useExampleRun();
  const scopeKey = client.scopeKey;

  const [state, setState] = useState({
    scopeKey,
    loading: true,
    datasets: [],
    products: [],
    runView: null,
    runError: null,
    error: null,
  });

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function loadOverview() {
      try {
        const [datasetsPage, productsPage] = await Promise.all([
          client.listDatasets({}, { signal: controller.signal }),
          client.listProducts({}, { signal: controller.signal }),
        ]);

        let runView = null;
        let runError = null;
        if (isSynthetic) {
          try {
            runView = await client.getRun(EXAMPLE_RUN_ID, {
              signal: controller.signal,
            });
          } catch (err) {
            if (!isAbortError(err)) {
              runError = err;
            }
          }
        }

        if (active && !controller.signal.aborted) {
          setState({
            scopeKey,
            loading: false,
            datasets: datasetsPage.items || [],
            products: productsPage.items || [],
            runView,
            runError,
            error: null,
          });
        }
      } catch (err) {
        if (active && !isAbortError(err) && !controller.signal.aborted) {
          setState({
            scopeKey,
            loading: false,
            datasets: [],
            products: [],
            runView: null,
            runError: null,
            error: err,
          });
        }
      }
    }

    loadOverview();
    return () => {
      active = false;
      controller.abort();
    };
  }, [client, isSynthetic, scopeKey]);

  const effectiveState =
    state.scopeKey === scopeKey
      ? state
      : {
          scopeKey,
          loading: true,
          datasets: [],
          products: [],
          runView: null,
          runError: null,
          error: null,
        };

  const capabilities = systemStatus.capabilities;

  return (
    <div className="stack-md">
      <div className="page-header">
        <h2>SANYAM-HX Overview &amp; System Readiness</h2>
        <p>
          Scientifically rigorous, reproducible, and uncertainty-aware harmonization of MODIS and VIIRS
          active-fire observations.
        </p>
      </div>

      {systemStatus.error ? (
        <ErrorBanner
          error={systemStatus.error}
          onRetry={refreshSystemStatus}
          contextLabel="System status check failed"
        />
      ) : null}

      {effectiveState.error ? (
        <ErrorBanner
          error={effectiveState.error}
          contextLabel="Failed to load overview discovery data"
        />
      ) : null}

      <div className="grid-2">
        <section className="panel stack-sm" aria-labelledby="purpose-heading">
          <div className="panel__header">
            <h3 id="purpose-heading" className="panel__title">
              Project Purpose &amp; Current Phase
            </h3>
            <StatusBadge status="EXPERIMENTAL" label="Phase 1 · Baseline Explorer" />
          </div>
          <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
            SANYAM-HX investigates how MODIS (nominal 1 km) and VIIRS (nominal 375 m / 750 m) active-fire
            detections relate across space, time, geometry quality, and native confidence schemes while
            preserving immutable source observations and explicit missing-data semantics.
          </p>
          <div className="row-wrap" style={{ paddingTop: '6px' }}>
            <Link to="/explorer" className="btn btn--primary">
              Open Baseline Explorer
            </Link>
            <Link to="/studio" className="btn">
              Open Research Studio
            </Link>
            <Link to="/runs" className="btn">
              Inspect Processing Runs
            </Link>
          </div>
        </section>

        <section className="panel stack-sm" aria-labelledby="capabilities-heading">
          <div className="panel__header">
            <h3 id="capabilities-heading" className="panel__title">
              Deployment Capabilities &amp; Maturity Boundary
            </h3>
            <StatusBadge
              status={capabilities?.environment || (isSynthetic ? 'SYNTHETIC_MOCK' : 'LIVE_HTTP')}
              label={capabilities?.environment || (isSynthetic ? 'SYNTHETIC_MOCK' : 'UNAVAILABLE')}
            />
          </div>
          {systemStatus.loading ? (
            <p className="field__hint">Loading deployment capabilities…</p>
          ) : capabilities ? (
            <div className="stack-sm">
              <div className="field__hint">
                API major: <span className="mono">{capabilities.api_major}</span> · Contract:{' '}
                <span className="mono">{capabilities.contract_version}</span> · Scientific schema:{' '}
                <span className="mono">{capabilities.scientific_schema_versions.join(', ')}</span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Capability Key</th>
                      <th>Status</th>
                      <th>Scope / Note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {capabilities.features.map((feat) => (
                      <tr key={feat.key}>
                        <td className="mono">{feat.key}</td>
                        <td>
                          <StatusBadge status={feat.status} />
                        </td>
                        <td>{feat.reason || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="notice-box notice-box--info" style={{ fontSize: '0.82rem' }}>
                <strong>Scope distinction:</strong> Simulated fixture availability does not establish
                production scientific execution or empirical accuracy. Footprint association, FRP
                harmonization, and observation-opportunity masks remain unimplemented in this phase.
              </div>
            </div>
          ) : (
            <p className="field__hint">Capabilities unavailable under current transport.</p>
          )}
        </section>
      </div>

      <div className="grid-2">
        <section className="panel stack-sm" aria-labelledby="datasets-heading">
          <div className="panel__header">
            <h3 id="datasets-heading" className="panel__title">
              Available Datasets ({effectiveState.datasets.length})
            </h3>
          </div>
          {effectiveState.loading ? (
            <p className="field__hint">Loading datasets…</p>
          ) : effectiveState.datasets.length === 0 ? (
            <p className="field__hint">No accessible datasets returned by the API.</p>
          ) : (
            <div className="stack-sm">
              {effectiveState.datasets.map((ds) => (
                <div key={ds.id} className="panel panel--elevated stack-sm">
                  <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                    <strong>{ds.label}</strong>
                    <StatusBadge status={ds.data_origin} />
                  </div>
                  <dl className="kv-list">
                    <dt>Dataset ID</dt>
                    <dd className="mono">{ds.id}</dd>
                    <dt>Manifest Ref</dt>
                    <dd className="mono">{ds.manifest.ref}</dd>
                    <dt>Manifest SHA-256</dt>
                    <dd className="mono">{ds.manifest.sha256}</dd>
                    <dt>Geometry Index</dt>
                    <dd>{ds.geometry_index_available ? 'Available' : 'Unavailable'}</dd>
                    <dt>Coverage Note</dt>
                    <dd>{ds.source_coverage_note}</dd>
                  </dl>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="panel stack-sm" aria-labelledby="run-status-heading">
          <div className="panel__header">
            <h3 id="run-status-heading" className="panel__title">
              API-Reported Processing Run Status
            </h3>
          </div>
          {exampleAvailable ? (
            <div className="notice-box notice-box--info stack-sm">
              <strong>Read-only synthetic demonstration</strong>
              <p className="field__hint">Inspect a prepared example with candidate associations, observation dispositions, evidence and export metadata.</p>
              <div className="row-wrap">
                <Link to={`/runs?${EXAMPLE_RUN_QUERY}`} className="btn btn--sm btn--primary">
                  Explore example results
                </Link>
                <Link to={`/evidence?${EXAMPLE_RUN_QUERY}`} className="btn btn--sm">Inspect example evidence</Link>
              </div>
            </div>
          ) : null}
          {!isSynthetic && !exampleAvailable ? (
            <div className="panel panel--elevated stack-sm">
              <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
                This API does not list processing runs. If you have a run ID, enter it in Processing Runs.
              </p>
              <div className="row-wrap">
                <Link to="/studio" className="btn btn--sm btn--primary">
                  Open Research Studio
                </Link>
                <Link to="/runs" className="btn btn--sm">
                  Open Processing-Run Explorer
                </Link>
              </div>
            </div>
          ) : null}
          {effectiveState.runError ? (
            <ErrorBanner error={effectiveState.runError} contextLabel="Run lookup status" />
          ) : effectiveState.runView ? (
            <div className="panel panel--elevated stack-sm">
              <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
                <Identifier value={effectiveState.runView.run.run_id} label="Run ID" />
                <StatusBadge status={effectiveState.runView.run.status} />
              </div>
              <dl className="kv-list">
                <dt>Data Origin</dt>
                <dd>{effectiveState.runView.run.data_origin}</dd>
                <dt>Algorithm</dt>
                <dd>
                  {effectiveState.runView.configuration.algorithm} (
                  {effectiveState.runView.configuration.algorithm_version})
                </dd>
                <dt>Dataset</dt>
                <dd className="mono">{effectiveState.runView.dataset_id}</dd>
                <dt>API Summary Counts</dt>
                <dd>
                  {effectiveState.runView.summary ? (
                    <>
                      {effectiveState.runView.summary.association_count} edges (
                      {effectiveState.runView.summary.eligible_association_count} eligible),{' '}
                      {effectiveState.runView.summary.disposition_count} dispositions (
                      {effectiveState.runView.summary.unmatched_observation_count} unmatched,{' '}
                      {effectiveState.runView.summary.unevaluated_observation_count} not evaluated)
                    </>
                  ) : (
                    'Not published (run not COMPLETED)'
                  )}
                </dd>
              </dl>
              <div>
                <Link to="/runs" className="btn btn--sm">
                  Open in Processing-Run Explorer
                </Link>
              </div>
            </div>
          ) : isSynthetic ? (
            <p className="field__hint">Loading processing run snapshot…</p>
          ) : null}
        </section>
      </div>

      <section className="panel stack-sm" aria-labelledby="products-heading">
        <div className="panel__header">
          <h3 id="products-heading" className="panel__title">
            Registered Product Descriptors ({effectiveState.products.length})
          </h3>
        </div>
        {effectiveState.loading ? (
          <p className="field__hint">Loading product descriptors…</p>
        ) : effectiveState.products.length === 0 ? (
          <p className="field__hint">No product descriptors returned by the API.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Instrument &amp; Platform</th>
                  <th>Product Code</th>
                  <th>Level / Mode</th>
                  <th>Verification</th>
                  <th>Confidence Encoding</th>
                  <th>Capability Notes</th>
                </tr>
              </thead>
              <tbody>
                {effectiveState.products.map((prod) => (
                  <tr key={prod.descriptor_id}>
                    <td>
                      <InstrumentGlyph instrument={prod.instrument} platform={prod.platform} />
                    </td>
                    <td className="mono">{prod.product_code}</td>
                    <td>
                      {prod.processing_level} / {prod.processing_mode}
                    </td>
                    <td>
                      <StatusBadge status={prod.verification} />
                    </td>
                    <td>{prod.confidence_encoding || 'null'}</td>
                    <td>{prod.capability_notes || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel notice-box--warn stack-sm" aria-labelledby="limitations-heading">
        <h3 id="limitations-heading" className="panel__title">
          Documented Scientific &amp; Operational Limitations
        </h3>
        <ul style={{ margin: 0, paddingLeft: '18px' }}>
          <li>
            <strong>Hotspot count is not fire count:</strong> Multiple sensor detections can observe the
            same fire or distinct sub-pixel anomalies; candidate edges do not establish physical fire
            events.
          </li>
          <li>
            <strong>Detection-only records cannot prove absence of fire:</strong> Missing detections may
            result from cloud cover, swath gaps, sensor saturation, or timing rather than lack of burning.
          </li>
          <li>
            <strong>Native confidence is not calibrated probability:</strong> MODIS numeric confidence and
            VIIRS categorical classes (<span className="mono">n</span>, <span className="mono">h</span>,{' '}
            <span className="mono">l</span>) are sensor-specific; <span className="mono">association_probability</span>{' '}
            is <span className="mono">null</span> in P0.
          </li>
          <li>
            <strong>Experimental baseline conventions:</strong> The 2,000 m / 1,800 s thresholds and
            6,371,000 m Earth radius in the synthetic preset are experimental and unvalidated for
            operational decision-making.
          </li>
        </ul>
      </section>
    </div>
  );
}
