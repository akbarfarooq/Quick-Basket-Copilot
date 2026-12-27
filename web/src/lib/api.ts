import type {
  ChatMessageRecord,
  ChatResponse,
  ChatSummary,
  CustomerTicket,
  Session,
} from "./types";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseJson<T>(res: Response): Promise<T & { detail?: string }> {
  return (await res.json().catch(() => ({}))) as T & { detail?: string };
}

export async function loginRequest(
  customerId: string,
  last4: string,
): Promise<Session> {
  const res = await fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ customer_id: customerId, last4 }),
  });
  const data = await parseJson<Session>(res);
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || "Wrong customer ID or digits.");
  }
  return data;
}

export async function chatRequest(
  token: string,
  chatId: string,
  message: string,
): Promise<ChatResponse> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ chat_id: chatId, message }),
  });
  const data = await parseJson<ChatResponse>(res);
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || "Something went wrong.");
  }
  return data;
}

export async function fetchChats(token: string): Promise<ChatSummary[]> {
  const res = await fetch("/api/chats", {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseJson<{ chats: ChatSummary[] }>(res);
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || "Could not load chats.");
  }
  return data.chats ?? [];
}

export async function fetchChatMessages(
  token: string,
  chatId: string,
): Promise<ChatMessageRecord[]> {
  const res = await fetch(`/api/chats/${encodeURIComponent(chatId)}/messages`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (res.status === 404) {
    return [];
  }
  const data = await parseJson<{ messages: ChatMessageRecord[] }>(res);
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || "Could not load messages.");
  }
  return data.messages ?? [];
}

export async function fetchTickets(token: string): Promise<CustomerTicket[]> {
  const res = await fetch("/api/tickets", {
    headers: { Authorization: `Bearer ${token}` },
  });
  const data = await parseJson<{ tickets: CustomerTicket[] }>(res);
  if (!res.ok) {
    throw new ApiError(res.status, data.detail || "Could not load tickets.");
  }
  return data.tickets ?? [];
}

export async function logoutRequest(token: string): Promise<void> {
  await fetch("/api/logout", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  }).catch(() => undefined);
}
