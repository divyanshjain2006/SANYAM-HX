import { useRef } from 'react';
import { ErrorBanner } from '@/components/ErrorBanner.jsx';

export function CatalogControls({ catalog, label, onRestart = catalog.restart }) {
  const status = useRef(null);
  const { items, nextCursor, loading, error } = catalog;
  const restartRequired = nextCursor !== null && (error?.status === 400 || error?.status === 410);

  function activate(event, action) {
    if (event.currentTarget === document.activeElement) status.current?.focus();
    action();
  }

  const count = `${label[0].toUpperCase()}${label.slice(1)} loaded · ${items.length}`;
  let message;
  if (loading) message = items.length ? `Loading more ${label}…` : `Loading ${label}…`;
  else if (error) message = `${label} catalog unavailable${items.length ? ` · ${items.length} previously loaded` : ''}.`;
  else if (nextCursor !== null) message = `${count} · More pages available.`;
  else message = items.length ? `${count}.` : `The API returned no ${label}.`;

  return (
    <div className="stack-sm">
      <div className="row-wrap">
        <span className="field__hint" role="status" ref={status} tabIndex={-1}>{message}</span>
        {nextCursor !== null && !error ? (
          <button type="button" className="btn btn--sm" disabled={loading}
            onClick={(event) => activate(event, catalog.nextPage)}>Load more {label}</button>
        ) : null}
        {error && !restartRequired ? (
          <button type="button" className="btn btn--sm"
            onClick={(event) => activate(event, catalog.retry)}>Retry {label}</button>
        ) : null}
        {restartRequired ? (
          <button type="button" className="btn btn--sm"
            onClick={(event) => activate(event, onRestart)}>Restart {label} catalog</button>
        ) : null}
      </div>
      <ErrorBanner error={error} contextLabel={`Could not load ${label}`} />
    </div>
  );
}
