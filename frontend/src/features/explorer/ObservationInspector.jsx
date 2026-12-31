import {
  formatAcquisitionTime,
  formatFrpMeasurement,
  formatNativeConfidence,
  getMissingReason,
} from '@/utils/formatters.js';
import { InstrumentGlyph } from '@/components/InstrumentGlyph.jsx';
import { StatusBadge } from '@/components/StatusBadge.jsx';
import { MissingReasonsList } from '@/components/MissingReasonsList.jsx';
import { ScientificNoticeList } from '@/components/ScientificNoticeList.jsx';

export function ObservationInspector({
  observation,
  product,
  detail,
  detailLoading,
  detailError,
}) {
  if (!observation) {
    return (
      <div className="panel panel--elevated">
        <p style={{ margin: 0, color: 'var(--text-secondary)' }}>
          Select an observation from the map or accessible table to inspect its immutable metadata,
          measurements, confidence encoding, geometry provenance, and missing-value reasons.
        </p>
      </div>
    );
  }

  const sourceMatches = detail && detail.observation.data_origin === observation.data_origin &&
    detail.observation.descriptor_id === observation.descriptor_id &&
    detail.source_record.record_id === observation.source_record_id;
  const acq = formatAcquisitionTime(observation.acquisition);
  const frp = formatFrpMeasurement(observation.native_measurements);
  const conf = formatNativeConfidence(
    observation.native_confidence,
    getMissingReason(observation, '/native_confidence')
  );

  return (
    <div className="stack-md" data-testid="observation-inspector">
      <div className="panel panel--elevated stack-sm">
        <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
          <InstrumentGlyph instrument={product?.instrument} platform={product?.platform} />
          <div className="row-wrap">
            <StatusBadge status={observation.data_origin} />
            {product?.verification ? <StatusBadge status={product.verification} />
              : <span className="field__hint">Product verification unavailable</span>}
          </div>
        </div>

        <dl className="kv-list">
          <dt>Observation ID</dt>
          <dd className="mono">{observation.observation_id}</dd>

          <dt>Source Record ID</dt>
          <dd className="mono">{observation.source_record_id}</dd>

          <dt>Product &amp; Descriptor</dt>
          <dd>
            <span className="mono">{product?.product_code || 'Unknown'}</span> ·{' '}
            <span>{product?.processing_level || '—'}</span> ·{' '}
            <span>Mode: {product?.processing_mode || 'UNKNOWN'}</span>
            <div className="field__hint mono">{observation.descriptor_id}</div>
            {product?.source_namespace ? <div className="field__hint">Source {product.source_namespace}</div> : null}
          </dd>

          <dt>Collection / Version</dt>
          <dd>
            {product?.collection ?? (
              <span>
                Unavailable (<span className="mono">{product?.missing_reasons?.['/collection'] || 'NOT_APPLICABLE'}</span>)
              </span>
            )}{' '}
            / build:{' '}
            {product?.processing_version ?? (
              <span>
                Unavailable (<span className="mono">{product?.missing_reasons?.['/processing_version'] || 'NOT_APPLICABLE'}</span>)
              </span>
            )}
          </dd>
        </dl>
      </div>

      <div className="panel panel--elevated stack-sm">
        <h4 style={{ margin: 0 }}>Acquisition Timing &amp; Precision</h4>
        <dl className="kv-list">
          <dt>Reported UTC</dt>
          <dd className="mono">{acq.utcDisplay}</dd>

          <dt>Timestamp Precision</dt>
          <dd>
            <StatusBadge status="SOFTWARE_TESTED" label={acq.precision} />
            <div className="field__hint">{acq.precisionNote}</div>
          </dd>

          <dt>Native Tokens</dt>
          <dd className="mono">{acq.nativeTokens || '—'}</dd>

          <dt>Temporal Support Interval</dt>
          <dd className="mono">{acq.intervalDisplay || 'Not specified'}</dd>

          <dt>Ingestion time</dt>
          <dd>{observation.ingested_at ? <time dateTime={observation.ingested_at}>{observation.ingested_at}</time> : 'Unavailable'}</dd>

          <dt>Source availability time</dt>
          <dd>{observation.available_at ? <time dateTime={observation.available_at}>{observation.available_at}</time> : 'Unavailable'}</dd>

          <dt>Time Provenance</dt>
          <dd>{acq.provenance || '—'}</dd>
        </dl>
      </div>

      <div className="panel panel--elevated stack-sm">
        <h4 style={{ margin: 0 }}>Measurements &amp; Native Confidence</h4>
        <dl className="kv-list">
          <dt>Native FRP</dt>
          <dd data-testid="inspector-frp">
            {frp.state === 'VALID_ZERO' ? (
              <StatusBadge status="VALID" label={frp.display} />
            ) : frp.state === 'VALID' ? (
              <strong>{frp.display}</strong>
            ) : (
              <StatusBadge status="MISSING" label={frp.display} />
            )}
            <div className="field__hint">
              Raw token: <span className="mono">{JSON.stringify(frp.rawValue)}</span> · Validity:{' '}
              <span className="mono">{frp.validity}</span>
              {frp.unit ? ` · Unit: ${frp.unit}` : ''}
            </div>
          </dd>

          <dt>Native Confidence</dt>
          <dd data-testid="inspector-confidence">
            <div>
              <strong>{conf.display}</strong>
            </div>
            <div className="field__hint">
              Scheme: <span className="mono">{conf.scheme || '—'}</span> · Raw token:{' '}
              <span className="mono">{conf.rawValue ?? '—'}</span>
            </div>
            <div className="field__hint">{conf.note}</div>
          </dd>

          <dt>Native QA Flags</dt>
          <dd>
            {observation.native_qa ? (
              <pre className="mono" style={{ margin: 0 }}>
                {JSON.stringify(observation.native_qa, null, 2)}
              </pre>
            ) : (
              <span>
                Unavailable (
                <span className="mono">
                  {getMissingReason(observation, '/native_qa') || 'NOT_PROVIDED'}
                </span>
                )
              </span>
            )}
          </dd>
        </dl>
      </div>

      <div className="panel panel--elevated stack-sm">
        <h4 style={{ margin: 0 }}>Position, Geometry &amp; Source Provenance</h4>
        <dl className="kv-list">
          <dt>Standardized CRS84 Position</dt>
          <dd data-testid="inspector-position">
            {Array.isArray(observation.position) ? (
              <span className="mono">
                [{observation.position[0]}, {observation.position[1]}] (lon, lat)
              </span>
            ) : (
              <StatusBadge
                status="MISSING"
                label={`Unavailable (${getMissingReason(observation, '/position') || 'NOT_PROVIDED'})`}
              />
            )}
            <div className="field__hint">
              Sensor point location only — neither exact flame location nor burned area.
            </div>
          </dd>

          <dt>Native Position Tokens</dt>
          <dd className="mono">
            lat={observation.native_position?.latitude_raw ?? 'null'}, lon=
            {observation.native_position?.longitude_raw ?? 'null'} ({observation.native_position?.crs || 'unknown CRS'})
          </dd>

          <dt>Position Transform</dt>
          <dd>{observation.standard_position_provenance || 'Unavailable (no standardized point)'}</dd>

          <dt>Missing Reasons</dt>
          <dd>
            <MissingReasonsList missingReasons={observation.missing_reasons} />
          </dd>
        </dl>
      </div>

      <div className="panel panel--elevated stack-sm">
        <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
          <h4 style={{ margin: 0 }}>Detail Endpoint: Source Record &amp; Selected Geometry</h4>
          {detailLoading ? <span className="field__hint">Loading detail…</span> : null}
        </div>

        {detailError ? (
          <div className="notice-box notice-box--info" role="note" data-testid="detail-gap-note">
            <strong>Detail endpoint notice ({detailError.code}):</strong> {detailError.message}
            <div className="field__hint" style={{ marginTop: '4px' }}>
              In strict synthetic fixture mode, <span className="mono">getObservation</span> has an
              authoritative exchange for{' '}
              <span className="mono">obs:b04f…6d21</span>; core observation fields above remain
              available from <span className="mono">listObservations</span>.
            </div>
          </div>
        ) : null}

        {sourceMatches ? (
          <div className="stack-sm">
            <dl className="kv-list">
              <dt>Source Asset ID</dt>
              <dd className="mono">{detail.source_record.asset_id}</dd>
              <dt>Source Locator</dt>
              <dd className="mono">{detail.source_record.locator ? JSON.stringify(detail.source_record.locator) : 'Unavailable'}</dd>
              <dt>Provider record ID</dt>
              <dd className="mono">{detail.source_record.provider_record_id ?? 'Unavailable'}</dd>
              <dt>Verbatim Native Fields</dt>
              <dd className="mono">{JSON.stringify(detail.source_record.native_fields || {})}</dd>
              <dt>Selected Geometry</dt>
              <dd>
                {detail.geometry ? (
                  <div className="stack-sm">
                    <div>
                      <StatusBadge status="SOFTWARE_TESTED" label={detail.geometry.quality} />{' '}
                      <span className="mono">{detail.geometry.crs}</span> · method:{' '}
                      <span className="mono">{detail.geometry.method}</span>
                    </div>
                    <div className="field__hint">
                      Pixel footprint or point support is distinct from physical burned area.
                    </div>
                  </div>
                ) : (
                  'No selected geometry record (null)'
                )}
              </dd>
            </dl>
            <ScientificNoticeList notices={detail.warnings} title="Observation detail warnings" />
          </div>
        ) : null}
        {detail && !sourceMatches ? (
          <p role="status" className="field__hint">Source detail unavailable because its provenance conflicts with this observation.</p>
        ) : null}
      </div>
    </div>
  );
}
