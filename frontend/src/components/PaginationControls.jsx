import { useRef } from 'react';

export function PaginationControls({
  pageNumber = 1,
  nextCursor = null,
  loading = false,
  pendingFirstPage = false,
  onNextPage,
  onReset,
}) {
  const pageStatus = useRef(null);

  function changePage(event, action) {
    if (event.currentTarget === document.activeElement) pageStatus.current?.focus();
    action();
  }

  return (
    <div className="row-wrap" style={{ justifyContent: 'space-between', paddingTop: '8px' }}>
      <div className="field__hint" style={{ minWidth: 0, maxWidth: '100%', overflowWrap: 'anywhere' }}>
        <span role="status" tabIndex={-1} ref={pageStatus}>
          Page {pageNumber} ·{' '}
          {pendingFirstPage ? 'Waiting for the first API page' :
            loading ? 'Loading results' : nextCursor ? 'More results available' : 'End of cursor stream (next_cursor: null)'}
        </span>
        {nextCursor && !pendingFirstPage ? (
          <div>Next cursor: <span className="mono">{nextCursor}</span></div>
        ) : null}
      </div>
      <div className="row-wrap">
        {pageNumber > 1 && onReset ? (
          <button type="button" className="btn btn--sm" onClick={(event) => changePage(event, onReset)} disabled={loading}>
            Reset to page 1
          </button>
        ) : null}
        <button
          type="button"
          className="btn btn--sm btn--primary"
          onClick={(event) => changePage(event, onNextPage)}
          disabled={!nextCursor || loading}
        >
          {loading ? 'Loading…' : nextCursor ? 'Load next page' : 'No more pages'}
        </button>
      </div>
    </div>
  );
}
