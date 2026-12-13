export function PaginationControls({
  pageNumber = 1,
  nextCursor = null,
  loading = false,
  pendingFirstPage = false,
  onNextPage,
  onReset,
}) {
  return (
    <div className="row-wrap" style={{ justifyContent: 'space-between', paddingTop: '8px' }}>
      <span className="field__hint">
        Page {pageNumber} ·{' '}
        {pendingFirstPage ? 'Waiting for the first API page' : nextCursor ? (
          <>
            Next cursor: <span className="mono">{nextCursor}</span>
          </>
        ) : (
          'End of cursor stream (next_cursor: null)'
        )}
      </span>
      <div className="row-wrap">
        {pageNumber > 1 && onReset ? (
          <button type="button" className="btn btn--sm" onClick={onReset} disabled={loading}>
            Reset to page 1
          </button>
        ) : null}
        <button
          type="button"
          className="btn btn--sm btn--primary"
          onClick={onNextPage}
          disabled={!nextCursor || loading}
        >
          {loading ? 'Loading…' : nextCursor ? 'Load next page' : 'No more pages'}
        </button>
      </div>
    </div>
  );
}
