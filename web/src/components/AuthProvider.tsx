"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { logoutRequest } from "@/lib/api";
import { clearSession, loadSession, saveSession } from "@/lib/session";
import type { Session } from "@/lib/types";

interface AuthContextValue {
  session: Session | null;
  ready: boolean;
  login: (session: Session) => void;
  logout: () => Promise<void>;
  handleUnauthorized: () => void;
}

const AuthContext = React.createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [session, setSession] = React.useState<Session | null>(null);
  const [ready, setReady] = React.useState(false);

  React.useEffect(() => {
    setSession(loadSession());
    setReady(true);

    // Guard against browser bfcache restoring a logged-out page via Back button.
    const onPageShow = () => {
      const current = loadSession();
      setSession(current);
    };
    window.addEventListener("pageshow", onPageShow);
    return () => window.removeEventListener("pageshow", onPageShow);
  }, []);

  const login = React.useCallback((next: Session) => {
    saveSession(next);
    setSession(next);
  }, []);

  const handleUnauthorized = React.useCallback(() => {
    clearSession();
    setSession(null);
    router.replace("/login");
  }, [router]);

  const logout = React.useCallback(async () => {
    const token = session?.token;
    clearSession();
    setSession(null);
    if (token) {
      await logoutRequest(token);
    }
    router.replace("/login");
  }, [router, session?.token]);

  return (
    <AuthContext.Provider
      value={{ session, ready, login, logout, handleUnauthorized }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = React.useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
