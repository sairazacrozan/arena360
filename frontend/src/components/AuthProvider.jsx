import { useCallback, useEffect, useRef, useState } from 'react';
import { AuthContext } from '../hooks/authContext';
import { apiClient } from '../services/apiClient';

const CSRF_STORAGE_KEY = 'arena360_csrf_token';

function readCookie(name) {
  if (typeof document === 'undefined') return '';
  const match = document.cookie
    .split('; ')
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split('=')[1] || '') : '';
}

function readStoredCsrf() {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return '';
    return window.sessionStorage.getItem(CSRF_STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

function writeStoredCsrf(token) {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return;
    if (token) {
      window.sessionStorage.setItem(CSRF_STORAGE_KEY, token);
    } else {
      window.sessionStorage.removeItem(CSRF_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors gracefully
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [authStatus, setAuthStatus] = useState('checking');
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState('');

  const csrfRef = useRef(readCookie('arena360_csrf_token') || readStoredCsrf());
  const authEpochRef = useRef(0);
  const mountRestoredRef = useRef(false);

  const applyAuthSuccess = useCallback((authResp) => {
    authEpochRef.current += 1;
    const nextCsrf =
      authResp.csrf_token || readCookie('arena360_csrf_token') || readStoredCsrf();
    csrfRef.current = nextCsrf;
    writeStoredCsrf(nextCsrf);
    setAccessToken(authResp.access_token);
    setUser(authResp.user);
    setAuthStatus('authenticated');
    setSessionExpiredMessage('');
    return authResp;
  }, []);

  const clearAuth = useCallback((expiredMsg = '') => {
    authEpochRef.current += 1;
    csrfRef.current = '';
    writeStoredCsrf('');
    setAccessToken(null);
    setUser(null);
    setAuthStatus('guest');
    if (expiredMsg) {
      setSessionExpiredMessage(expiredMsg);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    const epoch = authEpochRef.current;
    const activeCsrf =
      readCookie('arena360_csrf_token') || csrfRef.current || readStoredCsrf();
    if (!activeCsrf) {
      if (authEpochRef.current === epoch) {
        clearAuth();
      }
      return null;
    }
    try {
      const resp = await apiClient.refreshSession(activeCsrf);
      const meUser = await apiClient.getMe(resp.access_token);
      if (authEpochRef.current !== epoch) {
        return null;
      }
      applyAuthSuccess({
        ...resp,
        user: meUser || resp.user,
      });
      return resp.access_token;
    } catch {
      if (authEpochRef.current === epoch) {
        clearAuth();
      }
      return null;
    }
  }, [applyAuthSuccess, clearAuth]);

  useEffect(() => {
    let cancelled = false;
    const timer = window.setTimeout(() => {
      if (!cancelled && !mountRestoredRef.current) {
        mountRestoredRef.current = true;
        refreshSession();
      }
    }, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [refreshSession]);

  const login = useCallback(
    async ({ email, password }) => {
      authEpochRef.current += 1;
      const resp = await apiClient.login({ email, password });
      return applyAuthSuccess(resp);
    },
    [applyAuthSuccess]
  );

  const register = useCallback(
    async ({ email, password, displayName, venueId, requiresAccessible }) => {
      authEpochRef.current += 1;
      const resp = await apiClient.register({
        email,
        password,
        display_name: displayName,
        venue_id: venueId,
        requires_accessible: Boolean(requiresAccessible),
      });
      return applyAuthSuccess(resp);
    },
    [applyAuthSuccess]
  );

  const logout = useCallback(async () => {
    authEpochRef.current += 1;
    const activeCsrf =
      readCookie('arena360_csrf_token') || csrfRef.current || readStoredCsrf();
    try {
      await apiClient.logout(activeCsrf);
    } catch {
      // Clear local session regardless of network error
    }
    clearAuth('');
  }, [clearAuth]);

  const handleUnauthorized = useCallback(() => {
    clearAuth('Your session expired or is no longer valid. Please sign in again.');
  }, [clearAuth]);

  const dismissSessionNotice = useCallback(() => {
    setSessionExpiredMessage('');
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        accessToken,
        isAuthenticated: Boolean(user && accessToken),
        authStatus,
        sessionExpiredMessage,
        dismissSessionNotice,
        login,
        register,
        logout,
        refreshSession,
        handleUnauthorized,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
