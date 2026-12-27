import { Badge } from "@/components/ui/badge";
import type { TicketChipData } from "@/lib/types";

const REPLY_WITHIN_24H = "Our team replies within 24 hours.";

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

export function TicketChip({
  ticket,
  replyText,
}: {
  ticket?: TicketChipData | null;
  replyText: string;
}) {
  if (!ticket || !ticket.ticket_id) {
    return null;
  }

  const status = String(ticket.status || "open");
  const has24h = String(replyText || "").includes(REPLY_WITHIN_24H);
  const label = has24h
    ? `${ticket.ticket_id} · ${status}`
    : `${ticket.ticket_id} · ${status}. ${REPLY_WITHIN_24H}`;

  return (
    <div className="mt-2">
      <Badge variant={statusVariant(status)} className="wrap-anywhere max-w-full">
        {label}
      </Badge>
    </div>
  );
}
