/**
 * Validate and normalize live HTTP API base URLs without leaking credential-bearing URLs.
 */

const SAFE_ERROR_MESSAGE =
  'Endpoint URL must be empty (same-origin) or an http/https URL without embedded credentials, query strings, or fragments.';

export function validateAndNormalizeEndpoint(raw) {
  if (raw === undefined || raw === null) {
    return { valid: true, normalized: '', error: null };
  }
  const trimmed = String(raw).trim();
  if (trimmed === '') {
    return { valid: true, normalized: '', error: null };
  }

  let parsed;
  try {
    parsed = new URL(trimmed);
  } catch {
    return {
      valid: false,
      normalized: '',
      error: 'Invalid URL syntax. Provide a full http(s)://host[:port][/path] URL or leave blank for same-origin.',
    };
  }

  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return {
      valid: false,
      normalized: '',
      error: 'Only http: and https: endpoints are permitted.',
    };
  }

  if (parsed.username || parsed.password) {
    // Never echo the rejected credential-bearing URL back to the UI or logs.
    return {
      valid: false,
      normalized: '',
      error: 'Embedded URL credentials (username/password) are forbidden.',
    };
  }

  if (parsed.href.includes('?') || parsed.href.includes('#')) {
    return {
      valid: false,
      normalized: '',
      error: SAFE_ERROR_MESSAGE,
    };
  }

  const normalizedPath = parsed.pathname.replace(/\/+$/, '');
  const normalized = `${parsed.origin}${normalizedPath}`;
  return { valid: true, normalized, error: null };
}
