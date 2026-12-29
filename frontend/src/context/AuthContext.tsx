import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { UserMe } from '../types';

interface AuthContextValue {
  user: UserMe | null;
  loading: boolean;
  demoMode: boolean;
  environment: string;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  hasRole: (code: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<UserMe | null>(null);
  const [loading, setLoading] = useState(true);
  const [demoMode, setDemoMode] = useState(false);
  const [environment, setEnvironment] = useState('development');

  const refresh = useCallback(async () => {
    try {
      const csrf = await apiRequest<{ csrfToken: string; demoMode: boolean; environment: string }>(
        '/auth/csrf/'
      );
      setDemoMode(Boolean(csrf.demoMode));
      setEnvironment(csrf.environment || 'development');
    } catch {
      // ignore
    }
    try {
      const me = await apiRequest<UserMe>('/auth/me/');
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (username: string, password: string) => {
    const me = await apiRequest<UserMe>('/auth/login/', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    setUser(me);
  };

  const logout = async () => {
    try {
      await apiRequest('/auth/logout/', { method: 'POST' });
    } finally {
      setUser(null);
    }
  };

  const hasRole = useCallback(
    (code: string) => {
      if (!user) return false;
      if (user.is_superadmin) return true;
      return user.role_codes.includes(code);
    },
    [user]
  );

  return (
    <AuthContext.Provider
      value={{ user, loading, demoMode, environment, login, logout, refresh, hasRole }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
};
