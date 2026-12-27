"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { AppHeader } from "@/components/AppHeader";
import { useAuth } from "@/components/AuthProvider";

export default function AuthenticatedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const { session, ready } = useAuth();

  React.useEffect(() => {
    if (ready && !session) {
      router.replace("/login");
    }
  }, [ready, session, router]);

  if (!ready || !session) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--ink-muted)]">
        Checking session…
      </div>
    );
  }

  return (
    <div className="flex min-h-screen flex-col">
      <AppHeader />
      {children}
      <footer className="py-4 text-center text-xs text-[var(--ink-muted)]">
        <span>QuickBasket Support</span>
        <span className="mx-2" aria-hidden="true">
          ·
        </span>
        <span>9:00 AM – 11:00 PM daily</span>
      </footer>
    </div>
  );
}
