"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { api, onUnauthorized, tokenStore } from "@/lib/api";
import type { Role, TokenResponse, User } from "@/types/api";

interface AuthState {
  user: User | null;
  status: "loading" | "authenticated" | "anonymous";
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => void;
  can: (...roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthState["status"]>("loading");

  useEffect(() => {
    // The token lives in localStorage, so the session can only be resolved in the browser.
    const session = tokenStore.get() ? api.get<User>("/auth/me") : Promise.reject(new Error("no token"));
    session
      .then((r) => {
        setUser(r.data);
        setStatus("authenticated");
      })
      .catch(() => {
        tokenStore.clear();
        setStatus("anonymous");
      });
  }, []);

  useEffect(
    () =>
      onUnauthorized(() => {
        setUser(null);
        setStatus("anonymous");
      }),
    [],
  );

  const accept = useCallback((data: TokenResponse) => {
    tokenStore.set(data.access_token);
    setUser(data.user);
    setStatus("authenticated");
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const r = await api.post<TokenResponse>("/auth/login", { email, password });
      accept(r.data);
    },
    [accept],
  );

  const register = useCallback(
    async (email: string, fullName: string, password: string) => {
      const r = await api.post<TokenResponse>("/auth/register", { email, full_name: fullName, password });
      accept(r.data);
    },
    [accept],
  );

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
    setStatus("anonymous");
    router.replace("/login");
  }, [router]);

  const can = useCallback((...roles: Role[]) => !!user && roles.includes(user.role), [user]);

  const value = useMemo(() => ({ user, status, login, register, logout, can }), [user, status, login, register, logout, can]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
