"use client";

import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { apiRequest, clearTokens, getAccessToken, setTokens } from "./api";

export interface AuthUser {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  job_title?: string;
  phone?: string;
  is_email_verified: boolean;
  is_super_admin: boolean;
  mfa_enabled: boolean;
  role: string;
}

export interface AuthOrg {
  id: string;
  name: string;
  slug: string;
  status: string;
  ai_enabled: boolean;
  data_retention_days?: number;
  onboarding_completed: boolean;
}

interface AuthContextValue {
  user: AuthUser | null;
  organization: AuthOrg | null;
  loading: boolean;
  refreshMe: () => Promise<void>;
  loginWithTokens: (access: string, refresh: string, user: AuthUser, org: AuthOrg | null) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  organization: null,
  loading: true,
  refreshMe: async () => {},
  loginWithTokens: () => {},
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [organization, setOrganization] = useState<AuthOrg | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshMe = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setOrganization(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiRequest<{ user: AuthUser; organization: AuthOrg | null }>("/auth/me");
      setUser(data.user);
      setOrganization(data.organization);
    } catch {
      clearTokens();
      setUser(null);
      setOrganization(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  const loginWithTokens = (access: string, refresh: string, u: AuthUser, org: AuthOrg | null) => {
    setTokens(access, refresh);
    setUser(u);
    setOrganization(org);
    setLoading(false);
  };

  const logout = async () => {
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    clearTokens();
    setUser(null);
    setOrganization(null);
  };

  return (
    <AuthContext.Provider value={{ user, organization, loading, refreshMe, loginWithTokens, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
