import { createContext, useContext, useState, useEffect } from 'react';
import { apiRequest, clearTokens } from '../services/apiClient.js';

/**
 * Staff session context.
 *
 * Token storage strategy: access and refresh tokens are kept in localStorage.
 * Security limitations (accepted for this MVP phase):
 * - Any XSS can read the tokens; localStorage is not HttpOnly.
 * - Access token lifetime is short (15 min default); refresh rotation
 *   and reuse detection are enforced server-side (see backend auth service).
 * - Tokens are cleared on logout and on failed refresh.
 */

const STORAGE_KEYS = {
  access: 'smart_cafe_access_token',
  refresh: 'smart_cafe_refresh_token',
  user: 'smart_cafe_user',
  memberships: 'smart_cafe_memberships',
  activeCafe: 'smart_cafe_active_cafe',
};

function readJSON(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

const SessionContext = createContext(null);

function restore() {
  const accessToken = localStorage.getItem(STORAGE_KEYS.access);
  if (!accessToken) return null;
  const user = readJSON(STORAGE_KEYS.user);
  const memberships = readJSON(STORAGE_KEYS.memberships) || [];
  const activeCafe = readJSON(STORAGE_KEYS.activeCafe) || memberships[0] || null;
  if (!user) return null;
  return {
    user,
    memberships,
    activeCafe,
    role: activeCafe?.role || null,
  };
}

export function SessionProvider({ children }) {
  const [session, setSession] = useState(restore);
  const [loading, setLoading] = useState(false);

  const persist = (data) => {
    const { access_token, refresh_token, user, memberships } = data;
    localStorage.setItem(STORAGE_KEYS.access, access_token);
    localStorage.setItem(STORAGE_KEYS.refresh, refresh_token);
    localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(user));
    localStorage.setItem(STORAGE_KEYS.memberships, JSON.stringify(memberships));
    const activeCafe = memberships?.[0] || null;
    if (activeCafe) localStorage.setItem(STORAGE_KEYS.activeCafe, JSON.stringify(activeCafe));
    const next = { user, memberships, activeCafe, role: activeCafe?.role || null };
    setSession(next);
    return next;
  };

  const login = async (email, password) => {
    setLoading(true);
    try {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        auth: false,
        body: JSON.stringify({ email, password }),
      });
      return persist(data);
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    try {
      const refreshToken = localStorage.getItem(STORAGE_KEYS.refresh);
      if (refreshToken) {
        await apiRequest('/auth/logout', {
          method: 'POST',
          auth: false,
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
      }
    } catch {
      // Logout is best-effort; always clear local state.
    } finally {
      Object.values(STORAGE_KEYS).forEach((key) => localStorage.removeItem(key));
      setSession(null);
    }
  };

  const setActiveCafe = (cafeId) => {
    setSession((prev) => {
      if (!prev) return prev;
      const found = prev.memberships.find((m) => m.cafe_id === cafeId);
      if (!found) return prev;
      localStorage.setItem(STORAGE_KEYS.activeCafe, JSON.stringify(found));
      return { ...prev, activeCafe: found, role: found.role };
    });
  };

  // Revalidate the session on mount: fetches /auth/me with the stored access
  // token (the api client silently refreshes if it expired) or clears state.
  useEffect(() => {
    let cancelled = false;
    const token = localStorage.getItem(STORAGE_KEYS.access);
    if (!token || !session) return;

    apiRequest('/auth/me', {
      headers: session.activeCafe ? { 'X-Cafe-Id': session.activeCafe.cafe_id } : {},
    })
      .then((data) => {
        if (cancelled) return;
        let active = data.active_membership || data.memberships?.[0] || null;
        setSession({
          user: data.user,
          memberships: data.memberships,
          activeCafe: active,
          role: active?.role || null,
        });
        if (active) localStorage.setItem(STORAGE_KEYS.activeCafe, JSON.stringify(active));
        localStorage.setItem(STORAGE_KEYS.user, JSON.stringify(data.user));
        localStorage.setItem(STORAGE_KEYS.memberships, JSON.stringify(data.memberships));
      })
      .catch(() => {
        if (cancelled) return;
        clearTokens();
        Object.values(STORAGE_KEYS).forEach((key) => localStorage.removeItem(key));
        setSession(null);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <SessionContext.Provider value={{ session, loading, login, logout, setActiveCafe }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  return useContext(SessionContext);
}
