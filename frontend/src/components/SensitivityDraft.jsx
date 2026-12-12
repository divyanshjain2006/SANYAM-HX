import { useState } from 'react';
import { parseRequiredFiniteNumber } from '@/utils/formatters.js';

function parseValues(text, label) {
  if (!text.trim()) return { count: 0, error: null };
  const parsed = text.split(',').map((value) => parseRequiredFiniteNumber(value, { min: 0, label }));
  const invalid = parsed.find((value) => !value.valid);
  return { count: new Set(parsed.map(({ value }) => value)).size, error: invalid?.error ?? null };
}

export function SensitivityDraft() {
  const [distances, setDistances] = useState('');
  const [times, setTimes] = useState('');
  const distance = parseValues(distances, 'Distance');
  const time = parseValues(times, 'Time difference');
  const error = distance.error || time.error;
  const count = distance.count * time.count;

  return (
    <details className="panel technical-details">
      <summary>Sensitivity grid draft</summary>
      <p className="field__hint">Plan threshold combinations locally. API v1 does not accept or execute sensitivity grids.</p>
      <div className="form-grid">
        <div className="field"><label htmlFor="sensitivity-distances">Centroid thresholds (m)</label>
          <input id="sensitivity-distances" type="text" maxLength={160} placeholder="1000, 2000, 3000"
            value={distances} onChange={(event) => setDistances(event.target.value)}
            aria-invalid={Boolean(distance.error)} aria-describedby="sensitivity-feedback" />
        </div>
        <div className="field"><label htmlFor="sensitivity-times">Acquisition thresholds (s)</label>
          <input id="sensitivity-times" type="text" maxLength={160} placeholder="900, 1800"
            value={times} onChange={(event) => setTimes(event.target.value)}
            aria-invalid={Boolean(time.error)} aria-describedby="sensitivity-feedback" />
        </div>
      </div>
      <p id="sensitivity-feedback" className="field__hint" role="status">
        {error || (count > 0 ? `${count} unique threshold combinations in this draft.` : 'Enter comma-separated values for both thresholds.')}
      </p>
    </details>
  );
}
