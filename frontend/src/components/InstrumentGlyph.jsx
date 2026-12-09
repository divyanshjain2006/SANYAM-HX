/**
 * Accessible, non-color-only symbol distinguishing MODIS (square) and VIIRS (circle).
 */
export function InstrumentGlyph({ instrument, platform }) {
  const isModis = instrument === 'MODIS';
  const isViirs = instrument === 'VIIRS';

  return (
    <span className="row-wrap" style={{ gap: '6px' }}>
      <svg
        width="14"
        height="14"
        viewBox="0 0 14 14"
        aria-hidden="true"
        style={{ flexShrink: 0 }}
      >
        {isModis ? (
          <rect
            x="2"
            y="2"
            width="10"
            height="10"
            fill="#f0a24b"
            stroke="#fff3df"
            strokeWidth="1.5"
          />
        ) : isViirs ? (
          <circle
            cx="7"
            cy="7"
            r="5"
            fill="#4cc9f0"
            stroke="#e0f7ff"
            strokeWidth="1.5"
          />
        ) : (
          <polygon points="7,1 13,12 1,12" fill="#8b949e" stroke="#edf2f7" strokeWidth="1" />
        )}
      </svg>
      <span>
        <strong>{instrument || 'UNKNOWN'}</strong>
        {platform ? ` · ${platform}` : ''}
      </span>
    </span>
  );
}
