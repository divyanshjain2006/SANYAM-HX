import { useEffect, useMemo, useState } from 'react';
import { isAbortError } from '@/services/apiErrors.js';

const EMPTY_PAGE = { items: [], firstItems: [], nextCursor: null };

export function usePagedCatalog(client, operation, scenario) {
  const scope = useMemo(() => ({ client, operation, scenario }), [client, operation, scenario]);
  const [selection, setSelection] = useState(null);
  const [result, setResult] = useState(null);
  const request = selection?.scope === scope ? selection : null;
  const current = result?.scope === scope ? result : null;
  const loading = !current || current.request !== request;
  const page = loading ? request?.previous ?? EMPTY_PAGE : current.page;
  const error = loading ? null : current.error;

  useEffect(() => {
    const controller = new AbortController();
    const cursor = request?.cursor;
    const query = cursor == null ? {} : { cursor };
    const previous = request?.previous;
    scope.client[scope.operation](query, { signal: controller.signal }).then(
      ({ items, next_cursor: nextCursor }) => {
        if (controller.signal.aborted) return;
        setResult({
          scope, request, error: null,
          page: {
            items: previous ? [...previous.items, ...items] : items,
            firstItems: previous?.firstItems ?? items,
            nextCursor,
          },
        });
      },
      (error) => {
        if (controller.signal.aborted || isAbortError(error)) return;
        setResult({ scope, request, page: previous ?? EMPTY_PAGE, error });
      }
    );
    return () => controller.abort();
  }, [scope, request]);

  return {
    ...page, loading, error,
    nextPage() {
      if (!loading && !error && page.nextCursor !== null) {
        setSelection({ scope, cursor: page.nextCursor, previous: page });
      }
    },
    retry() {
      if (error) setSelection({ ...request, scope });
    },
    restart() {
      setSelection({ scope });
    },
  };
}
