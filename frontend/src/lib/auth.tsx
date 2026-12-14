import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, setMemoryToken } from './api';

export interface AuthUser {
  id: number;
  full_name: string;
  phone: string;
  email: string | null;
  role: 'farmer' | 'buyer' | 'admin';
  buyer_type: 'consumer' | 'business' | null;
  avatar_url: string | null;
  preferred_language: string;
  is_active: boolean;
  is_suspended: boolean;
  created_at: string;
}

interface AuthState {
  user: AuthUser | null;
  onboardingCompleted: boolean;
  verificationStatus: string | null;
  loading: boolean;
  refreshUser: () => Promise<void>;
  login: (identifier: string, password: string) => Promise<AuthUser>;
  register: (payload: any) => Promise<AuthUser>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [onboardingCompleted, setOnboardingCompleted] = useState(false);
  const [verificationStatus, setVerificationStatus] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    try {
      const res = await api.get<{
        user: AuthUser;
        onboarding_completed: boolean;
        verification_status: string | null;
      }>('/auth/me');
      setUser(res.user);
      setOnboardingCompleted(res.onboarding_completed);
      setVerificationStatus(res.verification_status);
    } catch {
      setUser(null);
      setOnboardingCompleted(false);
      setVerificationStatus(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (identifier: string, password: string) => {
    const res = await api.post<{
      user: AuthUser;
      access_token: string;
      onboarding_completed: boolean;
      verification_status: string | null;
    }>('/auth/login', { identifier, password });
    setMemoryToken(res.access_token);
    setUser(res.user);
    setOnboardingCompleted(res.onboarding_completed);
    setVerificationStatus(res.verification_status);
    return res.user;
  };

  const register = async (payload: any) => {
    const res = await api.post<{
      user: AuthUser;
      access_token: string;
      onboarding_completed: boolean;
      verification_status: string | null;
    }>('/auth/register', payload);
    setMemoryToken(res.access_token);
    setUser(res.user);
    setOnboardingCompleted(res.onboarding_completed);
    setVerificationStatus(res.verification_status);
    return res.user;
  };

  const logout = async () => {
    await api.post('/auth/logout').catch(() => undefined);
    setMemoryToken(null);
    setUser(null);
    setOnboardingCompleted(false);
    setVerificationStatus(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        onboardingCompleted,
        verificationStatus,
        loading,
        refreshUser,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
