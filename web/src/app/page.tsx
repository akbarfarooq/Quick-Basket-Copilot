"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";

export default function HomePage() {
  const router = useRouter();
  const { session, ready } = useAuth();

  React.useEffect(() => {
    if (!ready) return;
    router.replace(session ? "/chat" : "/login");
  }, [ready, session, router]);

  return (
    <div className="flex min-h-screen items-center justify-center text-sm text-[var(--ink-muted)]">
      Loading QuickBasket…
    </div>
  );
}
