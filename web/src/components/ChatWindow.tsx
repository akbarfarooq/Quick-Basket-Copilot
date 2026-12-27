"use client";

import * as React from "react";
import Link from "next/link";
import { Send, UserRound } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { SourcePills } from "@/components/SourcePills";
import { TicketChip } from "@/components/TicketChip";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiError,
  chatRequest,
  fetchChatMessages,
  fetchChats,
} from "@/lib/api";
import type { ChatMessageRecord, ChatSummary } from "@/lib/types";
import { cn } from "@/lib/utils";

const HANDOVER_TEXT = "I want to talk to a person.";

export function ChatWindow({ chatId }: { chatId: string }) {
  const { session, handleUnauthorized } = useAuth();

  const [messages, setMessages] = React.useState<ChatMessageRecord[]>([]);
  const [recentChats, setRecentChats] = React.useState<ChatSummary[]>([]);
  const [loadingHistory, setLoadingHistory] = React.useState(true);
  const [draft, setDraft] = React.useState("");
  const [busy, setBusy] = React.useState(false);
  const [errorText, setErrorText] = React.useState<string | null>(null);
  const [lastFailedMessage, setLastFailedMessage] = React.useState<
    string | null
  >(null);

  const epochRef = React.useRef(0);
  const endRef = React.useRef<HTMLDivElement | null>(null);
  const textareaRef = React.useRef<HTMLTextAreaElement | null>(null);

  // Load saved conversation from backend (Neon Postgres) when chatId changes.
  React.useEffect(() => {
    if (!session?.token) return;
    const token = session.token;
    const epoch = ++epochRef.current;
    let cancelled = false;

    setLoadingHistory(true);
    setErrorText(null);
    setLastFailedMessage(null);
    setBusy(false);

    Promise.all([fetchChatMessages(token, chatId), fetchChats(token)])
      .then(([savedMessages, chats]) => {
        if (cancelled || epoch !== epochRef.current) return;
        setMessages(savedMessages);
        setRecentChats(chats);
      })
      .catch((err) => {
        if (cancelled || epoch !== epochRef.current) return;
        if (err instanceof ApiError && err.status === 401) {
          handleUnauthorized();
          return;
        }
        setMessages([]);
      })
      .finally(() => {
        if (!cancelled && epoch === epochRef.current) {
          setLoadingHistory(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [chatId, session?.token, handleUnauthorized]);

  React.useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  async function sendMessage(text: string) {
    if (busy || !session?.token) return;
    const trimmed = text.trim();
    if (!trimmed) return;

    const epoch = epochRef.current;
    const tempId = `local-${Date.now()}-${Math.random().toString(36).slice(2)}`;

    setErrorText(null);
    setLastFailedMessage(null);
    setBusy(true);
    setMessages((prev) => [
      ...prev,
      {
        id: tempId,
        role: "customer",
        content: trimmed,
        sources: [],
        ticket: null,
      },
    ]);
    setDraft("");

    try {
      const answer = await chatRequest(session.token, chatId, trimmed);
      if (epoch !== epochRef.current) return;

      setMessages((prev) => [
        ...prev,
        {
          id: `reply-${Date.now()}`,
          role: "assistant",
          content: answer.reply || "",
          sources: answer.sources || [],
          ticket: answer.ticket || null,
        },
      ]);

      // Refresh recent thread list quietly after first turn.
      fetchChats(session.token)
        .then((chats) => {
          if (epoch === epochRef.current) setRecentChats(chats);
        })
        .catch(() => undefined);
    } catch (err) {
      if (epoch !== epochRef.current) return;
      if (err instanceof ApiError && err.status === 401) {
        handleUnauthorized();
        return;
      }
      if (err instanceof ApiError) {
        setErrorText(err.message || "Something went wrong. Please try again.");
      } else {
        setErrorText("Cannot reach QuickBasket right now. Please try again.");
        setLastFailedMessage(trimmed);
      }
    } finally {
      if (epoch === epochRef.current) {
        setBusy(false);
        textareaRef.current?.focus();
      }
    }
  }

  async function handleTalkToPerson() {
    if (busy) return;
    await sendMessage(HANDOVER_TEXT);
  }

  function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void sendMessage(draft);
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage(draft);
    }
  }

  return (
    <main
      id="chat-view"
      className="mx-auto grid w-full max-w-4xl flex-1 gap-4 px-4 py-4 md:grid-cols-[220px_1fr]"
      aria-label="Customer chat"
    >
      {/* Recent chats sidebar (desktop) / compact row (mobile) */}
      <aside
        aria-label="Recent chats"
        className="hidden md:flex md:flex-col md:gap-2"
      >
        <p className="px-2 text-xs font-semibold uppercase tracking-wide text-[var(--ink-faint)]">
          Recent chats
        </p>
        {recentChats.length === 0 ? (
          <p className="px-2 text-xs text-[var(--ink-muted)]">
            Your saved conversations will appear here.
          </p>
        ) : (
          <ul className="space-y-1">
            {recentChats.map((item) => {
              const active = item.chat_id === chatId;
              return (
                <li key={item.chat_id}>
                  <Link
                    href={`/chat/${encodeURIComponent(item.chat_id)}`}
                    className={cn(
                      "block truncate rounded-lg px-2.5 py-2 text-xs font-medium transition-colors",
                      active
                        ? "bg-[var(--surface)] text-[var(--ink)] shadow-[var(--shadow-soft)] border border-[var(--hairline)]"
                        : "text-[var(--ink-muted)] hover:bg-[var(--surface)]/70 hover:text-[var(--ink)]",
                    )}
                    title={item.title}
                  >
                    {item.title}
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </aside>

      {/* Active chat card */}
      <Card className="flex min-h-[70vh] max-h-[82vh] flex-col overflow-hidden">
        <div
          id="conversation"
          role="log"
          aria-live="polite"
          className="flex-1 space-y-4 overflow-y-auto px-4 py-5 sm:px-6"
        >
          {loadingHistory ? (
            <div className="space-y-3">
              <Skeleton className="h-10 w-2/3" />
              <Skeleton className="ml-auto h-10 w-1/2" />
              <Skeleton className="h-14 w-3/4" />
            </div>
          ) : messages.length === 0 ? (
            <div className="flex h-full min-h-[260px] flex-col items-center justify-center px-4 text-center">
              <div className="mb-3 flex items-center gap-1.5" aria-hidden="true">
                <span className="sticker-dot bg-[var(--accent-sky)]" />
                <span className="sticker-dot bg-[var(--accent-teal)]" />
                <span className="sticker-dot bg-[var(--accent-green)]" />
              </div>
              <p className="text-lg font-bold text-[var(--ink)]">
                How can we help today?
              </p>
              <p className="mt-1.5 max-w-sm text-sm text-[var(--ink-muted)]">
                Ask about delivery fees, orders, refunds, or press &ldquo;Talk
                to a person&rdquo;.
              </p>
            </div>
          ) : (
            messages.map((msg) => {
              const isCustomer = msg.role === "customer";
              return (
                <div
                  key={msg.id}
                  className={cn(
                    "flex flex-col",
                    isCustomer ? "items-end" : "items-start",
                  )}
                >
                  <div
                    className={cn(
                      "wrap-anywhere max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap",
                      isCustomer
                        ? "bg-[var(--primary)] text-[var(--on-primary)]"
                        : "border border-[var(--hairline)] bg-[var(--canvas-soft)] text-[var(--ink)]",
                    )}
                  >
                    {msg.content}
                  </div>
                  {!isCustomer ? (
                    <div className="max-w-[90%]">
                      <SourcePills sources={msg.sources} />
                      <TicketChip ticket={msg.ticket} replyText={msg.content} />
                    </div>
                  ) : null}
                </div>
              );
            })
          )}

          {busy ? (
            <div
              id="typing-note"
              aria-live="polite"
              className="flex items-center gap-2 text-xs text-[var(--ink-muted)]"
            >
              <span className="inline-flex gap-1" aria-hidden="true">
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[var(--ink-faint)] [animation-delay:-0.2s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[var(--ink-faint)] [animation-delay:-0.1s]" />
                <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[var(--ink-faint)]" />
              </span>
              <span>typing…</span>
            </div>
          ) : null}

          <div ref={endRef} />
        </div>

        {errorText ? (
          <div id="chat-error" className="px-4 pb-2 sm:px-6">
            <Alert variant="destructive">
              <span id="chat-error-text" className="wrap-anywhere">
                {errorText}
              </span>
              {lastFailedMessage ? (
                <Button
                  id="retry-btn"
                  variant="outline"
                  size="sm"
                  onClick={() => void sendMessage(lastFailedMessage)}
                >
                  Retry
                </Button>
              ) : null}
            </Alert>
          </div>
        ) : null}

        <form
          id="chat-form"
          onSubmit={handleSubmit}
          noValidate
          className="border-t border-[var(--hairline)] bg-[var(--surface)] p-3 sm:p-4"
        >
          <label htmlFor="message-input" className="sr-only">
            Message
          </label>
          <Textarea
            ref={textareaRef}
            id="message-input"
            name="message"
            rows={1}
            maxLength={1000}
            placeholder="Ask about an order, delivery, or refund…"
            autoComplete="off"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={busy}
          />
          <div className="mt-2.5 flex flex-wrap items-center justify-end gap-2">
            <Button
              id="talk-btn"
              variant="outline"
              size="sm"
              disabled={busy}
              onClick={() => void handleTalkToPerson()}
            >
              <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Talk to a person</span>
            </Button>
            <Button
              id="send-btn"
              type="submit"
              size="sm"
              disabled={busy || !draft.trim()}
            >
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Send</span>
            </Button>
          </div>
        </form>
      </Card>
    </main>
  );
}
