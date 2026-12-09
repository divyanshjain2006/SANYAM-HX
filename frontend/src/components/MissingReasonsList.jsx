import { formatMissingReason } from '@/utils/formatters.js';

export function MissingReasonsList({ missingReasons }) {
  const entries = Object.entries(missingReasons || {});
  if (entries.length === 0) {
    return <span className="field__hint">None recorded</span>;
  }

  return (
    <ul style={{ margin: 0, paddingLeft: '16px', fontSize: '0.82rem' }}>
      {entries.map(([pointer, reason]) => (
        <li key={pointer}>
          <span className="mono">{pointer}</span>: <strong>{reason}</strong> —{' '}
          <span style={{ color: 'var(--text-secondary)' }}>{formatMissingReason(reason)}</span>
        </li>
      ))}
    </ul>
  );
}
