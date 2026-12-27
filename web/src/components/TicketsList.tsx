"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, fetchTickets } from "@/lib/api";
import type { CustomerTicket } from "@/lib/types";

function statusVariant(
  status: string,
): "info" | "success" | "warning" | "default" {
  switch (status) {
    case "resolved":
    case "closed":
      return "success";
    case "waiting_on_customer":
      return "warning";
    case "open":
    case "in_progress":
      return "info";
    default:
      return "default";
  }
}

export function TicketsList() {
  const { session, handleUnauthorized } = useAuth();
  const [tickets, setTickets] = React.useState<CustomerTicket[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!session?.token) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    fetchTickets(session.token)
      .then((list) => {
        if (!cancelled) setTickets(list);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized();
          return;
        }
        setError(
          err instanceof ApiError
            ? err.message
            : "Cannot reach QuickBasket right now. Please try again.",
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [session?.token, handleUnauthorized]);

  return (
    <main
      id="tickets-view"
      className="mx-auto w-full max-w-4xl flex-1 px-4 py-6"
      aria-label="My tickets"
    >
      <Card>
        <CardHeader className="flex-row flex-wrap items-start justify-between gap-3 border-b border-[var(--hairline)]">
          <div>
            <CardTitle>My tickets</CardTitle>
            <p className="mt-1 text-sm text-[var(--ink-muted)]">
              Your support tickets and replies from the QuickBasket team.
            </p>
          </div>
          <Link
            id="back-to-chat-btn"
            href="/chat"
            className="inline-flex h-9 items-center gap-1.5 rounded-md border border-[var(--hairline)] bg-[var(--surface)] px-3 text-xs font-semibold text-[var(--ink-secondary)] hover:bg-[var(--canvas-soft)]"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to chat</span>
          </Link>
        </CardHeader>

        <CardContent className="p-6">
          {error ? (
            <Alert id="tickets-error" variant="destructive">
              <span className="wrap-anywhere">{error}</span>
            </Alert>
          ) : loading ? (
            <div className="space-y-3">
              <Skeleton className="h-20 w-full" />
              <Skeleton className="h-20 w-full" />
            </div>
          ) : tickets.length === 0 ? (
            <div id="tickets-empty" className="py-12 text-center">
              <p className="text-base font-semibold text-[var(--ink)]">
                You have no tickets yet.
              </p>
              <p className="mt-1 text-sm text-[var(--ink-muted)]">
                Press &ldquo;Talk to a person&rdquo; in the chat to create one.
              </p>
            </div>
          ) : (
            <div id="tickets-list" className="space-y-3">
              {tickets.map((ticket) => (
                <div
                  key={ticket.ticket_id}
                  className="rounded-xl border border-[var(--hairline)] bg-[var(--canvas)] p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-sm font-bold text-[var(--ink)]">
                      {ticket.ticket_id}
                      {ticket.order_id ? (
                        <span className="ml-2 font-sans text-xs font-medium text-[var(--ink-muted)]">
                          · {ticket.order_id}
                        </span>
                      ) : null}
                    </span>
                    <Badge variant={statusVariant(ticket.status)}>
                      {ticket.status}
                    </Badge>
                  </div>
                  <p className="wrap-anywhere mt-2 text-sm text-[var(--ink-secondary)]">
                    {ticket.summary}
                  </p>
                  {ticket.staff_reply ? (
                    <div className="mt-3 rounded-lg border border-[var(--hairline)] bg-[var(--canvas-soft)] px-3.5 py-2.5 text-sm text-[var(--ink)]">
                      <p className="text-xs font-semibold text-[var(--ink-muted)]">
                        Team reply
                      </p>
                      <p className="wrap-anywhere mt-1">{ticket.staff_reply}</p>
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
