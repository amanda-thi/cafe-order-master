const BASE_URL = '/api/v1';

/** Read the staff access token from local storage. */
function getAccessToken() {
  return localStorage.getItem('smart_cafe_access_token');
}

/** Active cafe context (validated server-side against membership on every use). */
function getActiveCafeId() {
  try {
    const active = JSON.parse(localStorage.getItem('smart_cafe_active_cafe'));
    return active?.cafe_id ?? null;
  } catch {
    return null;
  }
}

export function clearTokens() {
  localStorage.removeItem('smart_cafe_access_token');
  localStorage.removeItem('smart_cafe_refresh_token');
}

/** Wrapper that attaches the access token, retries once via refresh on 401. */
export async function apiRequest(path, { headers, auth = true, ...options } = {}) {
  const requestHeaders = { 'Content-Type': 'application/json', ...headers };
  if (auth && getAccessToken()) {
    requestHeaders.Authorization = `Bearer ${getAccessToken()}`;
    const cafeId = getActiveCafeId();
    if (cafeId) {
      requestHeaders['X-Cafe-Id'] = cafeId;
    }
  }

  let response = await fetch(`${BASE_URL}${path}`, { ...options, headers: requestHeaders });
  let body = await response.json().catch(() => null);

  // Access token expired: try one silent refresh, then retry the original request.
  if (auth && response.status === 401 && !path.startsWith('/auth/')) {
    const refreshed = await tryRefresh();
    if (refreshed) {
      requestHeaders.Authorization = `Bearer ${getAccessToken()}`;
      response = await fetch(`${BASE_URL}${path}`, { ...options, headers: requestHeaders });
      body = await response.json().catch(() => null);
    }
  }

  if (!response.ok || !body?.success) {
    const error = new Error(body?.error?.message ?? 'Permintaan gagal.');
    error.code = body?.error?.code;
    error.status = response.status;
    throw error;
  }
  return body.data;
}

/** Silent refresh. Returns true when a new access token was stored. */
async function tryRefresh() {
  const refreshToken = localStorage.getItem('smart_cafe_refresh_token');
  if (!refreshToken) return false;
  try {
    const response = await fetch(`${BASE_URL}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    const body = await response.json().catch(() => null);
    if (!response.ok || !body?.success) return false;
    localStorage.setItem('smart_cafe_access_token', body.data.access_token);
    localStorage.setItem('smart_cafe_refresh_token', body.data.refresh_token);
    return true;
  } catch {
    return false;
  }
}
