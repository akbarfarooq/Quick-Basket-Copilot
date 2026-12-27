"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { makeChatId } from "@/lib/session";

export default function ChatIndexPage() {
  const router = useRouter();

  React.useEffect(() => {
    router.replace(`/chat/${makeChatId()}`);
  }, [router]);

  return (
    <div className="flex flex-1 items-center justify-center py-12 text-sm text-[var(--ink-muted)]">
      Starting chat…
    </div>
  );
}
