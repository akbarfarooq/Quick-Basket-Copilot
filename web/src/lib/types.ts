export interface Session {
  token: string;
  customer_id: string;
  name: string;
}

export interface TicketChipData {
  ticket_id: string;
  status: string;
}

export interface ChatResponse {
  chat_id: string;
  reply: string;
  sources: string[];
  ticket: TicketChipData | null;
}

export interface ChatSummary {
  chat_id: string;
  title: string;
  updated_at: string;
}

export interface ChatMessageRecord {
  id: string;
  role: "customer" | "assistant";
  content: string;
  sources: string[];
  ticket: TicketChipData | null;
  created_at?: string;
}

export interface CustomerTicket {
  ticket_id: string;
  status: string;
  summary: string;
  order_id: string | null;
  staff_reply: string | null;
}
