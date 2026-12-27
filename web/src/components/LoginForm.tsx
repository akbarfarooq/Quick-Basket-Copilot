"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/AuthProvider";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, loginRequest } from "@/lib/api";

const LOCK_MS = 10 * 60 * 1000;

export function LoginForm() {
  const router = useRouter();
  const { login, session, ready } = useAuth();

  const [customerId, setCustomerId] = React.useState("");
  const [last4, setLast4] = React.useState("");
  const [message, setMessage] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [locked, setLocked] = React.useState(false);
  const lockTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);

  React.useEffect(() => {
    if (ready && session) {
      router.replace("/chat");
    }
  }, [ready, session, router]);

  React.useEffect(() => {
    return () => {
      if (lockTimerRef.current) clearTimeout(lockTimerRef.current);
    };
  }, []);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || locked) return;

    const cleanId = customerId.trim().toUpperCase();
    const cleanLast4 = last4.trim();
    setMessage(null);

    if (!cleanId || !cleanLast4) {
      setMessage("Wrong customer ID or digits.");
      return;
    }

    setBusy(true);
    try {
      const nextSession = await loginRequest(cleanId, cleanLast4);
      setLast4("");
      login(nextSession);
      router.replace("/chat");
    } catch (err) {
      setLast4("");
      if (err instanceof ApiError && err.status === 429) {
        setMessage(
          err.message ||
            "Too many wrong tries. Please wait 10 minutes and try again.",
        );
        setLocked(true);
        if (lockTimerRef.current) clearTimeout(lockTimerRef.current);
        lockTimerRef.current = setTimeout(() => {
          setLocked(false);
        }, LOCK_MS);
        return;
      }
      if (err instanceof ApiError) {
        setMessage(err.message || "Wrong customer ID or digits.");
      } else {
        setMessage("Cannot reach QuickBasket right now. Please try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <main
      id="login-view"
      className="flex min-h-screen items-center justify-center px-4 py-10"
      aria-label="Customer login"
    >
      <Card className="w-full max-w-md overflow-hidden">
        <div className="border-b border-[var(--hairline)] bg-[var(--canvas)] px-6 pt-8 pb-6">
          <div className="mb-4 flex items-center gap-1.5" aria-hidden="true">
            <span className="sticker-dot bg-[var(--accent-sky)]" />
            <span className="sticker-dot bg-[var(--accent-purple)]" />
            <span className="sticker-dot bg-[var(--accent-pink)]" />
            <span className="sticker-dot bg-[var(--accent-orange)]" />
            <span className="sticker-dot bg-[var(--accent-teal)]" />
            <span className="sticker-dot bg-[var(--accent-green)]" />
          </div>
          <span className="inline-flex rounded-full bg-[var(--canvas-soft)] px-2.5 py-1 text-xs font-semibold text-[var(--ink-secondary)]">
            QuickBasket Karachi
          </span>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-[var(--ink)]">
            Customer support
          </h1>
          <p className="mt-2 text-sm text-[var(--ink-muted)]">
            Log in with your customer ID and the last 4 digits of your phone
            number.
          </p>
        </div>

        <CardContent className="p-6">
          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="customer-id">Customer ID</Label>
              <Input
                id="customer-id"
                name="customer_id"
                type="text"
                placeholder="C-101"
                autoComplete="off"
                autoCapitalize="characters"
                spellCheck={false}
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                required
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="last4">Last 4 digits of your phone</Label>
              <Input
                id="last4"
                name="last4"
                type="text"
                inputMode="numeric"
                maxLength={4}
                placeholder="4567"
                autoComplete="off"
                spellCheck={false}
                value={last4}
                onChange={(e) => setLast4(e.target.value)}
                required
              />
            </div>

            {message ? (
              <Alert id="login-message" variant="destructive">
                <span className="wrap-anywhere">{message}</span>
              </Alert>
            ) : null}

            <Button
              id="login-btn"
              type="submit"
              className="w-full"
              size="lg"
              disabled={busy || locked}
            >
              {busy ? "Logging in…" : "Log in"}
            </Button>
          </form>

          <p className="mt-5 text-center text-xs text-[var(--ink-muted)]">
            We never ask for passwords, PINs, or card numbers in the chat.
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
