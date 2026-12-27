"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, MessageSquarePlus, Ticket } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { Button } from "@/components/ui/button";
import { makeChatId } from "@/lib/session";
import { cn } from "@/lib/utils";

export function AppHeader() {
  const pathname = usePathname();
  const router = useRouter();
  const { session, logout } = useAuth();

  const onTickets = pathname.startsWith("/tickets");
  const onChat = pathname.startsWith("/chat");

  const handleNewChat = () => {
    router.push(`/chat/${makeChatId()}`);
  };

  return (
    <header className="sticky top-0 z-20 border-b border-[var(--hairline)] bg-[var(--surface)]/95 backdrop-blur">
      <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-3">
          <Link
            href="/chat"
            className="flex items-center gap-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--primary)] rounded-md"
          >
            <span
              aria-hidden="true"
              className="inline-block h-7 w-7 shrink-0 rounded-lg bg-[var(--primary)]"
            />
            <span className="flex flex-col leading-tight">
              <span className="text-sm font-bold text-[var(--ink)]">
                QuickBasket
              </span>
              {session ? (
                <span
                  id="customer-name"
                  className="text-xs text-[var(--ink-muted)] truncate max-w-[160px]"
                >
                  {session.name}
                </span>
              ) : null}
            </span>
          </Link>
        </div>

        <nav
          aria-label="Chat actions"
          className="flex flex-wrap items-center gap-2"
        >
          <Link
            href="/chat"
            className={cn(
              "inline-flex h-8 items-center rounded-md px-3 text-xs font-semibold transition-colors",
              onChat
                ? "bg-[var(--canvas-soft)] text-[var(--ink)]"
                : "text-[var(--ink-muted)] hover:bg-[var(--canvas-soft)] hover:text-[var(--ink)]",
            )}
          >
            Chat
          </Link>

          <Link
            id="my-tickets-btn"
            href="/tickets"
            className={cn(
              "inline-flex h-8 items-center gap-1.5 rounded-md border px-3 text-xs font-semibold transition-colors",
              onTickets
                ? "border-[var(--primary)]/30 bg-[#f2f8fe] text-[var(--secondary)]"
                : "border-[var(--hairline)] bg-[var(--surface)] text-[var(--ink-secondary)] hover:bg-[var(--canvas-soft)]",
            )}
          >
            <Ticket className="h-3.5 w-3.5" aria-hidden="true" />
            <span>My tickets</span>
          </Link>

          <Button
            id="new-chat-btn"
            variant="outline"
            size="sm"
            onClick={handleNewChat}
          >
            <MessageSquarePlus className="h-3.5 w-3.5" aria-hidden="true" />
            <span>New chat</span>
          </Button>

          <Button
            id="logout-btn"
            variant="outline"
            size="sm"
            onClick={() => void logout()}
          >
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Log out</span>
          </Button>
        </nav>
      </div>
    </header>
  );
}
