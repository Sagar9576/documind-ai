import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { authApi } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem('documind_token'));
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('documind_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(Boolean(localStorage.getItem('documind_token')));

  const persistSession = useCallback((accessToken, userData) => {
    localStorage.setItem('documind_token', accessToken);
    localStorage.setItem('documind_user', JSON.stringify(userData));
    setToken(accessToken);
    setUser(userData);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem('documind_token');
    localStorage.removeItem('documind_user');
    setToken(null);
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    if (!localStorage.getItem('documind_token')) {
      setLoading(false);
      return;
    }
    try {
      const profile = await authApi.me();
      setUser(profile);
      localStorage.setItem('documind_user', JSON.stringify(profile));
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    refreshUser();
    const onUnauthorized = () => logout();
    window.addEventListener('documind:unauthorized', onUnauthorized);
    return () => window.removeEventListener('documind:unauthorized', onUnauthorized);
  }, [refreshUser, logout]);

  const login = async (email, password) => {
    const res = await authApi.login({ email, password });
    persistSession(res.access_token, res.user);
    return res.user;
  };

  const register = async ({ full_name, email, password, organization }) => {
    const res = await authApi.register({ full_name, email, password, organization });
    persistSession(res.access_token, res.user);
    return res.user;
  };

  const updateUserState = (updatedUser) => {
    setUser(updatedUser);
    localStorage.setItem('documind_user', JSON.stringify(updatedUser));
  };

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        isAuthenticated: Boolean(token && user),
        loading,
        login,
        register,
        logout,
        refreshUser,
        updateUserState,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
};
