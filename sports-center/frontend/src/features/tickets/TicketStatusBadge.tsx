import { Badge } from "@/components/ui/badge";
import { statusLabel } from "../../shared/statusLabels";
import type { MemberTicketOut } from "./memberTicketsApi";

/** 票券狀態徽章：有效（success）｜失效（neutral，副標與徽章同一行）｜已退費（neutral，無副標）。只做字典對應，不判斷日期或次數。 */
export default function TicketStatusBadge({ status }: { status: MemberTicketOut["effective_status"] }) {
  const sub = statusLabel("member_ticket_sub", status);
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <Badge variant={status === "active" ? "success" : "neutral"}>{statusLabel("member_ticket", status)}</Badge>
      {sub !== status && <span className="text-sm text-muted-foreground">{sub}</span>}
    </span>
  );
}

/** 剩餘次數：月票為 null，顯示「不限」。 */
export const usesText = (t: Pick<MemberTicketOut, "remaining_uses">) => (t.remaining_uses === null ? "不限" : String(t.remaining_uses));
