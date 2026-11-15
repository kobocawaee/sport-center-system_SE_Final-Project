import { useQuery } from "@tanstack/react-query";
import { ApiError, messageForError } from "../../shared/errors";
import { fetchMemberActiveTickets } from "../tickets/memberTicketsApi";
import TicketStatusBadge, { usesText } from "../tickets/TicketStatusBadge";

const dateText = (iso: string) => iso.replaceAll("-", "/");

/** 會員卡片的「有效票券」區塊（Story 5.10）：只列有效票券；代辦退費鈕由 Epic 6.3 加在各列尾。 */
export default function MemberTicketsSection({ memberNo }: { memberNo: string }) {
  const { data, error, isLoading } = useQuery({
    queryKey: ["member-tickets", memberNo],
    queryFn: () => fetchMemberActiveTickets(memberNo),
    retry: false,
    refetchOnMount: "always",
  });
  return (
    <div className="border-t border-border p-4">
      <h4 className="m-0 mb-2 text-sm font-bold">有效票券</h4>
      {isLoading && <p className="m-0 text-muted-foreground">載入中…</p>}
      {error && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(error instanceof ApiError ? error : new ApiError("INTERNAL_ERROR", 0))}
        </p>
      )}
      {data && data.length === 0 && <p className="m-0 text-muted-foreground">沒有有效票券</p>}
      {data && data.length > 0 && (
        <ul aria-label="有效票券列表" className="m-0 flex list-none flex-col gap-2 p-0">
          {data.map((t) => (
            <li key={t.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border border-border p-3">
              <b>{t.ticket_name}</b>
              <span>
                剩餘次數 <b className="tabular-nums">{usesText(t)}</b>
                {t.remaining_uses === null ? "" : " 次"}
              </span>
              <span>到期日 <span className="tabular-nums">{dateText(t.end_date)}</span></span>
              <TicketStatusBadge status={t.effective_status} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
