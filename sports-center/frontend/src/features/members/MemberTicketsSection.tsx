import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { cn } from "@/lib/utils";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { fetchMemberActiveTickets, memberTicketsKey, type MemberTicketOut } from "../tickets/memberTicketsApi";
import TicketRefundDialog, { invalidateAfterRefund, type RefundTarget } from "../tickets/TicketRefundDialog";
import TicketStatusBadge, { usesText } from "../tickets/TicketStatusBadge";

const dateText = (iso: string) => iso.replaceAll("-", "/");

type Props = {
  memberNo: string;
  canRefund?: boolean; // 具 refund_ticket_for_member 才顯示「代辦退費」（沒有權限時完全不顯示，不是停用）
  onDone?: () => void; // 退費成功後：由卡片把焦點移到卡片標題
};

/**
 * 會員卡片的「有效票券」區塊（Story 5.10）：只列有效票券；Story 6.3 在各列尾加「代辦退費」。
 * 「代辦退費」是否可按由後端 `refundable` 決定；不能按時用 aria-disabled 並於同列說明原因。
 */
export default function MemberTicketsSection({ memberNo, canRefund = false, onDone }: Props) {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const [target, setTarget] = useState<RefundTarget | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);
  const { data, error, isLoading } = useQuery({
    queryKey: memberTicketsKey(memberNo),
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
              {canRefund && <RefundButton t={t} onOpen={setTarget} />}
            </li>
          ))}
        </ul>
      )}
      <TicketRefundDialog
        target={target}
        memberNo={memberNo}
        onClose={() => setTarget(null)}
        onUnauthenticated={() => void logout().catch(() => undefined)}
        onCloseAutoFocus={(e) => {
          e.preventDefault();
          onDone?.(); // 觸發的按鈕可能已消失（票券不再有效）：焦點移到卡片標題
        }}
        onRefunded={() => {
          setTarget(null);
          invalidateAfterRefund(qc, memberNo);
          setToast({ id: ++toastSeq.current, text: "已完成退費" });
        }}
      />
      <ToastProvider label="通知">
        {toast && (
          <Toast key={toast.id} open onOpenChange={(o) => !o && setToast(null)}>
            <ToastDescription>{toast.text}</ToastDescription>
          </Toast>
        )}
        <ToastViewport />
      </ToastProvider>
    </div>
  );
}

function RefundButton({ t, onOpen }: { t: MemberTicketOut; onOpen: (t: MemberTicketOut) => void }) {
  const hintId = `member-ticket-refund-hint-${t.id}`;
  return (
    <>
      <Button
        variant="outline"
        size="sm"
        aria-label={`代辦退費：${t.ticket_name} 到期 ${dateText(t.end_date)}`}
        aria-disabled={!t.refundable}
        aria-describedby={t.refundable ? undefined : hintId}
        className={cn("ml-auto", !t.refundable && "cursor-not-allowed bg-neutral-tint text-neutral-on-tint hover:bg-neutral-tint")}
        onClick={() => t.refundable && onOpen(t)}
      >
        代辦退費
      </Button>
      {!t.refundable && <span id={hintId} className="basis-full text-sm text-muted-foreground">這張票券目前無法退費</span>}
    </>
  );
}
