export function ErrorBanner({ error, onRetry, contextLabel = 'Request error' }) {
  if (!error) return null;

  return (
    <div role="alert" className="notice-box notice-box--error stack-sm">
      <div className="row-wrap" style={{ justifyContent: 'space-between' }}>
        <strong>
          {contextLabel}: <span className="mono">{error.code || 'ERROR'}</span>
          {error.status ? ` (HTTP ${error.status})` : ''}
        </strong>
        {onRetry ? (
          <button type="button" className="btn btn--sm" onClick={onRetry}>
            Retry
          </button>
        ) : null}
      </div>
      <div>{error.message}</div>
      {error.retryAfter ? (
        <div className="field__hint">Suggested retry delay: {error.retryAfter} s</div>
      ) : null}
      {error.requestId ? (
        <div className="field__hint mono">Request ID: {error.requestId}</div>
      ) : null}
      {error.issues?.length > 0 ? (
        <ul style={{ margin: 0, paddingLeft: '18px' }}>
          {error.issues.map((issue, idx) => (
            <li key={`${issue.code}-${idx}`}>
              <span className="mono">{issue.code}</span>: {issue.message}
              {issue.field ? <span className="mono"> ({issue.field})</span> : null}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
