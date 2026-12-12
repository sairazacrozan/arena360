import { useCallback, useEffect, useState } from 'react';
import { AuthContext } from '../hooks/authContext';
import { apiClient } from '../services/apiClient';

function readCookie(name) {
  if (typeof document === 'undefined') return '';
  const match = document.cookie
    .split('; ')
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split('=')[1] || '') : '';
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [accessToken, setAccessToken] = useState(null);
  const [csrfToken, setCsrfToken] = useState(() => readCookie('arena360_csrf_token'));
  const [authStatus, setAuthStatus] = useState('checking');
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState('');

  const applyAuthSuccess = useCallback((authResp) => {
    setAccessToken(authResp.access_token);
    setCsrfToken(authResp.csrf_token || readCookie('arena360_csrf_token'));
    setUser(authResp.user);
    setAuthStatus('authenticated');
    setSessionExpiredMessage('');
    return authResp;
  }, []);

  const clearAuth = useCallback((expiredMsg = '') => {
    setAccessToken(null);
    setUser(null);
    setAuthStatus('guest');
    if (expiredMsg) {
      setSessionExpiredMessage(expiredMsg);
    }
  }, []);

  const refreshSession = useCallback(async () => {
    const activeCsrf = csrfToken || readCookie('arena360_csrf_token');
    if (!activeCsrf) {
      clearAuth();
      return null;
    }
    try {
      const resp = await apiClient.refreshSession(activeCsrf);
      applyAuthSuccess(resp);
      return resp.access_token;
    } catch {
      clearAuth();
      return null;
    }
  }, [csrfToken, applyAuthSuccess, clearAuth]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      refreshSession();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [refreshSession]);

  const login = useCallback(
    async ({ email, password }) => {
      const resp = await apiClient.login({ email, password });
      return applyAuthSuccess(resp);
    },
    [applyAuthSuccess]
  );

  const register = useCallback(
    async ({ email, password, displayName, venueId, requiresAccessible }) => {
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
    const activeCsrf = csrfToken || readCookie('arena360_csrf_token');
    try {
      await apiClient.logout(activeCsrf);
    } catch {
      // Clear local session regardless of network error
    }
    clearAuth('');
  }, [csrfToken, clearAuth]);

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
