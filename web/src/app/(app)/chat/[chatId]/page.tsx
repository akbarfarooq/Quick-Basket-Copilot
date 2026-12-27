"use client";

import { useParams } from "next/navigation";
import { ChatWindow } from "@/components/ChatWindow";

export default function ChatThreadPage() {
  const params = useParams<{ chatId: string }>();
  const chatId = Array.isArray(params.chatId)
    ? params.chatId[0]
    : params.chatId || "chat-default";

  return <ChatWindow chatId={decodeURIComponent(chatId)} />;
}
