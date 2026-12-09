/**
 * Structured error model matching OpenAPI Problem schema and client transport states.
 */
export class ApiClientError extends Error {
  constructor({
    message,
    status = 0,
    code = 'CLIENT_ERROR',
    requestId = null,
    issues = [],
    retryAfter = null,
    isNetworkError = false,
    isUnmatchedMock = false,
    isAborted = false,
    operationId = null,
  }) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.issues = Array.isArray(issues) ? issues : [];
    this.retryAfter = retryAfter;
    this.isNetworkError = isNetworkError;
    this.isUnmatchedMock = isUnmatchedMock;
    this.isAborted = isAborted;
    this.operationId = operationId;
  }
}

export function isAbortError(err) {
  return Boolean(
    err &&
      (err.name === 'AbortError' ||
        err.isAborted === true ||
        err.code === 'REQUEST_ABORTED')
  );
}

export function toProblemError(status, body, operationId = null, retryAfterHeader = null) {
  const seconds = /^\d+$/.test(String(retryAfterHeader ?? '').trim()) ? Number(retryAfterHeader) : 0;
  // Browser timers use signed 32-bit milliseconds. Larger values must not schedule an immediate retry.
  const retryAfter = (status === 429 || status === 503) && seconds >= 1 && seconds <= 2_147_483
    ? seconds : null;

  if (body && typeof body === 'object' && typeof body.code === 'string' && typeof body.message === 'string') {
    return new ApiClientError({
      status,
      code: body.code,
      message: body.message,
      requestId: body.request_id ?? null,
      issues: body.issues ?? [],
      retryAfter,
      operationId,
    });
  }

  return new ApiClientError({
    status,
    code: 'HTTP_ERROR',
    message: `Unexpected HTTP ${status} response for ${operationId || 'request'}.`,
    retryAfter,
    operationId,
  });
}
