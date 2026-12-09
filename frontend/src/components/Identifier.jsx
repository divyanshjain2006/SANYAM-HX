import { shortId } from '@/utils/formatters.js';

export function Identifier({ value, label }) {
  if (!value) return 'null';
  const shortened = shortId(value);
  if (shortened === value) return <span className="mono">{value}</span>;
  return (
    <details>
      <summary className="mono" aria-label={`${label} ${shortened}. Show full identifier`}>
        {shortened}
      </summary>
      <span className="mono" style={{ overflowWrap: 'anywhere' }}>{value}</span>
    </details>
  );
}
