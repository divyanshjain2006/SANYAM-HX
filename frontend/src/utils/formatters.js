/**
 * Scientific formatting helpers preserving SANYAM-HX data semantics.
 * Never coerces missing values to zero, and never presents native confidence as probability.
 */

const MISSING_REASON_LABELS = {
  UNKNOWN: 'Unknown (evidence inconclusive)',
  NOT_PROVIDED: 'Not provided by source',
  NOT_APPLICABLE: 'Not applicable',
  INVALID: 'Invalid source token or geometry',
  NOT_EVALUATED: 'Not evaluated',
  UNSUPPORTED_PRODUCT: 'Unsupported by product capability',
  PROCESSING_FAILURE: 'Processing failure during derivation',
};

export function formatMissingReason(code) {
  if (!code) return 'Unspecified reason';
  return MISSING_REASON_LABELS[code] || code;
}

export function getMissingReason(record, pointer) {
  if (!record?.missing_reasons) return null;
  return record.missing_reasons[pointer] ?? null;
}

/**
 * Extract and format the primary FRP measurement without substituting 0 for null.
 */
export function formatFrpMeasurement(measurements = []) {
  const frp = measurements.find((m) => m.quantity === 'FRP');
  if (!frp) {
    return {
      state: 'ABSENT',
      display: 'No FRP measurement record',
      value: null,
      unit: null,
      rawValue: null,
      validity: 'MISSING',
      reason: 'NOT_PROVIDED',
    };
  }

  const reason = frp.missing_reasons?.['/value'] ?? null;

  if (frp.validity !== 'VALID' || frp.value === null || frp.value === undefined) {
    return {
      state: 'MISSING',
      display: `Missing (${frp.validity}${reason ? ` · ${reason}` : ''})`,
      value: null,
      unit: frp.unit ?? null,
      rawValue: frp.raw_value ?? '',
      validity: frp.validity,
      reason,
      measurementId: frp.measurement_id,
    };
  }

  if (frp.value === 0) {
    return {
      state: 'VALID_ZERO',
      display: `0 ${frp.unit} (valid zero)`,
      value: 0,
      unit: frp.unit,
      rawValue: frp.raw_value,
      validity: frp.validity,
      reason: null,
      measurementId: frp.measurement_id,
    };
  }

  return {
    state: 'VALID',
    display: `${frp.value} ${frp.unit}`,
    value: frp.value,
    unit: frp.unit,
    rawValue: frp.raw_value,
    validity: frp.validity,
    reason: null,
    measurementId: frp.measurement_id,
  };
}

/**
 * Format native confidence while explicitly distinguishing it from calibrated probability.
 */
export function formatNativeConfidence(confidence, missingReason = null) {
  if (!confidence) {
    return {
      state: 'MISSING',
      encoding: null,
      display: missingReason ? `Unavailable (${missingReason})` : 'Unavailable',
      scheme: null,
      rawValue: null,
      numericValue: null,
      interpretation: null,
      note: 'No native confidence supplied.',
    };
  }

  if (confidence.encoding === 'NUMERIC') {
    return {
      state: 'PRESENT',
      encoding: 'NUMERIC',
      display: `${confidence.numeric_value ?? confidence.raw_value} (numeric)`,
      scheme: confidence.scheme,
      rawValue: confidence.raw_value,
      numericValue: confidence.numeric_value ?? null,
      interpretation: confidence.interpretation ?? null,
      interpretationEvidence: confidence.interpretation_evidence ?? null,
      note: 'Product-specific native numeric scale; not a calibrated fire probability.',
    };
  }

  if (confidence.encoding === 'CATEGORICAL') {
    return {
      state: 'PRESENT',
      encoding: 'CATEGORICAL',
      display: `"${confidence.raw_value}" (categorical)`,
      scheme: confidence.scheme,
      rawValue: confidence.raw_value,
      numericValue: null,
      interpretation: confidence.interpretation ?? null,
      interpretationEvidence: confidence.interpretation_evidence ?? null,
      note: 'Categorical native class token; cannot be compared numerically across sensors.',
    };
  }

  return {
    state: 'PRESENT',
    encoding: confidence.encoding,
    display: `${confidence.raw_value} (${confidence.encoding.toLowerCase()})`,
    scheme: confidence.scheme,
    rawValue: confidence.raw_value,
    numericValue: null,
    interpretation: confidence.interpretation ?? null,
    interpretationEvidence: confidence.interpretation_evidence ?? null,
    note: 'Native bit-field token; requires scheme-specific documentation.',
  };
}

/**
 * Format acquisition UTC and precision with explicit interval semantics.
 */
export function formatAcquisitionTime(acquisition) {
  if (!acquisition) {
    return {
      utcDisplay: 'Unavailable',
      precision: 'UNKNOWN',
      precisionNote: 'No acquisition metadata provided.',
      intervalDisplay: null,
      nativeTokens: null,
      provenance: null,
    };
  }

  const utcDisplay = acquisition.utc ?? 'Unavailable (null UTC)';
  const precision = acquisition.precision || 'UNKNOWN';
  const precisionNotes = {
    DAY: 'Day-level quantization only; insufficient for sub-day baseline matching.',
    MINUTE: 'Minute-level anchor; seconds (:00Z) are a serialization anchor, not exact flame timing.',
    SECOND: 'Second-level reported timestamp.',
    MILLISECOND: 'Millisecond-level reported timestamp.',
    MICROSECOND: 'Microsecond-level reported timestamp.',
    UNKNOWN: 'Timestamp precision unknown; abstains under reported-time baseline.',
  };

  const intervalDisplay = acquisition.interval
    ? `[${acquisition.interval.start_utc}, ${acquisition.interval.end_utc}) (${acquisition.interval.basis})`
    : null;

  const nativeTokens =
    acquisition.native_date || acquisition.native_time
      ? `${acquisition.native_date ?? '—'} ${acquisition.native_time ?? '—'}`.trim()
      : null;

  return {
    utcDisplay,
    precision,
    precisionNote: precisionNotes[precision] || 'Reported granularity.',
    intervalDisplay,
    nativeTokens,
    provenance: acquisition.provenance,
  };
}

export function shortId(id, prefixLen = 14) {
  if (!id || typeof id !== 'string') return '—';
  if (id.length <= prefixLen + 6) return id;
  return `${id.slice(0, prefixLen)}…${id.slice(-4)}`;
}

const STRICT_NUMERIC_TOKEN = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;

/**
 * Strictly parse a required finite numeric field without converting blank inputs to 0
 * or silently falling back to preset defaults.
 */
export function parseRequiredFiniteNumber(raw, { min = null, exclusiveMin = null, label }) {
  if (typeof raw !== 'string' || raw.trim() === '') {
    return { valid: false, value: null, error: `${label} is required and cannot be blank.` };
  }
  const trimmed = raw.trim();
  if (!STRICT_NUMERIC_TOKEN.test(trimmed)) {
    return { valid: false, value: null, error: `${label} must be a valid finite decimal number.` };
  }
  const parsed = Number(trimmed);
  const normalized = Object.is(parsed, -0) ? 0 : parsed;
  if (!Number.isFinite(normalized)) {
    return { valid: false, value: null, error: `${label} must be finite.` };
  }
  if (min !== null && normalized < min) {
    return { valid: false, value: null, error: `${label} must be >= ${min}.` };
  }
  if (exclusiveMin !== null && normalized <= exclusiveMin) {
    return { valid: false, value: null, error: `${label} must be > ${exclusiveMin}.` };
  }
  return { valid: true, value: normalized, error: null };
}
