const BASE_URL = '/api/v1';

/** Thin wrapper for the envelope described in docs/API_CONTRACT.md. Not used in Phase 1. */
export async function apiRequest(path, { headers, ...options } = {}) {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...headers },
  });
  const body = await response.json().catch(() => null);

  if (!response.ok || !body?.success) {
    const error = new Error(body?.error?.message ?? 'Permintaan gagal.');
    error.code = body?.error?.code;
    error.status = response.status;
    throw error;
  }
  return body.data;
}
