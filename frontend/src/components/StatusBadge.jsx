const STATUS_TONE = {
  // Positive / Ready
  AVAILABLE: 'ok',
  EXECUTABLE: 'ok',
  COMPLETED: 'ok',
  ADMISSIBLE: 'ok',
  ELIGIBLE: 'ok',
  HAS_ELIGIBLE_EDGE: 'ok',
  VALID: 'ok',
  VALIDATED_WITHIN_SCOPE: 'ok',
  VERIFIED_WITHIN_SCOPE: 'ok',
  SCIENTIFICALLY_VALIDATED: 'ok',
  ok: 'ok',

  // Warning / Experimental / Pending
  EXPERIMENTAL: 'warn',
  SYNTHETIC: 'warn',
  SYNTHETIC_MOCK: 'warn',
  PLANNED: 'warn',
  RUNNING: 'info',
  POSSIBLE: 'warn',
  AMBIGUOUS: 'warn',
  UNMATCHED: 'warn',
  INSUFFICIENT_EVIDENCE: 'warn',
  INCOMPATIBLE: 'warn',
  SOFTWARE_TESTED: 'info',

  // Blocked / Rejected / Failed / Unavailable
  NOT_IMPLEMENTED: 'muted',
  NOT_GENERATED: 'muted',
  DISABLED: 'muted',
  PROPOSED: 'muted',
  NOT_TESTED: 'muted',
  NOT_EVALUATED: 'muted',
  BLOCKED: 'error',
  REJECTED: 'error',
  FAILED: 'error',
  ABORTED: 'error',
  MISSING: 'error',
  INVALID: 'error',
};

const STATUS_SYMBOL = {
  AVAILABLE: '●',
  EXECUTABLE: '●',
  COMPLETED: '✓',
  ADMISSIBLE: '✓',
  ELIGIBLE: '✓',
  HAS_ELIGIBLE_EDGE: '●',
  PLANNED: '◷',
  RUNNING: '↻',
  FAILED: '✕',
  ABORTED: '■',
  REJECTED: '✕',
  BLOCKED: '⊘',
  INCOMPATIBLE: '⚠',
  UNMATCHED: '○',
  NOT_EVALUATED: '?',
  INSUFFICIENT_EVIDENCE: '△',
  EXPERIMENTAL: '⚗',
  SYNTHETIC: '◈',
  NOT_IMPLEMENTED: '—',
  NOT_GENERATED: '—',
  DISABLED: '⊘',
};

export function StatusBadge({ status, label }) {
  const tone = STATUS_TONE[status] || 'muted';
  const symbol = STATUS_SYMBOL[status] || '•';
  return (
    <span className={`badge badge--${tone}`} data-status={status}>
      <span aria-hidden="true">{symbol}</span>
      <span>{label || status}</span>
    </span>
  );
}
