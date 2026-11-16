import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import {
  getTicketRefundPreview, MY_TICKETS_KEY, memberTicketsKey, refundTicket, type RefundOut, type RefundPreviewOut,
} from "./memberTicketsApi";

/** 退費對話需要的票券欄位；會員端與櫃台的票券列都符合。 */
export type RefundTarget = { id: number; ticket_name: string };

type Props = {
  target: RefundTarget | null; // null＝未開啟
  memberNo?: string; // 櫃台代辦時帶，用來讓卡片內的有效票券清單失效
  onClose: () => void;
  onRefunded: (result: RefundOut, target: RefundTarget) => void; // 成功：由頁面關閉對話、顯示 Toast、調整焦點
  onCloseAutoFocus?: (e: Event) => void;
  onUnauthenticated?: () => void;
};

const STALE_CODES = ["TICKET_NOT_REFUNDABLE", "TICKET_USED_NOT_REFUNDABLE"];

/** 退費成功後要讓這些快取失效：本人票券清單、付款紀錄，櫃台另含該會員卡片內的有效票券清單。 */
export function invalidateAfterRefund(qc: ReturnType<typeof useQueryClient>, memberNo?: string): void {
  void qc.invalidateQueries({ queryKey: MY_TICKETS_KEY });
  void qc.invalidateQueries({ queryKey: ["payments"] });
  if (memberNo) void qc.invalidateQueries({ queryKey: memberTicketsKey(memberNo) });
}

/** 手續費比例（0～1 的字串）轉百分比文字，避開浮點誤差：「0.10」→「10」、「0.125」→「12.5」。 */
export function feePercent(rate: string | number): string {
  return String(Math.round(Number(rate) * 10000) / 100);
}

/** 計算方式行（金額一律後端值；這裡只組句子）。 */
export function calcLine(p: RefundPreviewOut): string {
  if (p.basis === "punch_card" && p.remaining_uses != null && p.total_uses != null && p.fee_rate != null) {
    return `計算方式：付款 NT$ ${p.paid_amount} × 剩餘 ${p.remaining_uses} ÷ 總次數 ${p.total_uses} ×（1 − 手續費 ${feePercent(p.fee_rate)}%）= NT$ ${p.refundable_amount}`;
  }
  return "計算方式：未使用過，全額退款";
}

/**
 * 票券退費的確認對話（Story 6.3，AlertDialog）：開啟時先呼叫唯讀的 refund-preview，顯示「退費後可退回 NT$ ‹金額›」與計算方式；
 * 後端拒絕時對話保持開啟、就地以 role="alert" 顯示錯誤並重新查詢清單；成功才由頁面關閉。
 */
export default function TicketRefundDialog({ target, memberNo, onClose, onRefunded, onCloseAutoFocus, onUnauthenticated }: Props) {
  const qc = useQueryClient();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const preview = useQuery({
    queryKey: ["refund-preview", "member_ticket", target?.id],
    queryFn: () => getTicketRefundPreview(target!.id),
    enabled: target !== null,
    retry: false,
    gcTime: 0,
    refetchOnMount: "always",
  });

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [target?.id]);
  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  const refreshLists = () => {
    void qc.invalidateQueries({ queryKey: MY_TICKETS_KEY });
    if (memberNo) void qc.invalidateQueries({ queryKey: memberTicketsKey(memberNo) });
  };
  const previewError = preview.error ? messageForError(preview.error instanceof ApiError ? preview.error : parseApiError(0, null)) : null;
  // 試算時就發現已無法退費：清單狀態已過時，重新查詢（對話保持開啟顯示原因）
  useEffect(() => {
    const e = preview.error;
    if (!(e instanceof ApiError)) return;
    if (STALE_CODES.includes(e.code)) refreshLists();
    if (e.code === "UNAUTHENTICATED") onUnauthenticated?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [preview.error]);

  async function confirm() {
    if (!target) return;
    setError(null);
    setSubmitting(true);
    try {
      onRefunded(await refundTicket(target.id), target);
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") onUnauthenticated?.();
      else {
        setError(messageForError(apiErr));
        if (STALE_CODES.includes(apiErr.code)) refreshLists(); // 重送或狀態已變：重新查詢清單，以後端為準
      }
    } finally {
      setSubmitting(false);
    }
  }

  const p = preview.data;
  const loading = target !== null && preview.isLoading;
  return (
    <AlertDialog open={target !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>退費</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2 text-left">
              {target && (
                <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
                  <dt className="text-muted-foreground">票券</dt>
                  <dd className="m-0">{target.ticket_name}</dd>
                  {p && (
                    <>
                      <dt className="text-muted-foreground">實付金額</dt>
                      <dd className="m-0">NT$ {p.paid_amount}</dd>
                    </>
                  )}
                </dl>
              )}
              {loading && <p className="m-0">試算中…</p>}
              {previewError && <p className="m-0 font-bold text-destructive">{previewError}</p>}
              {p && (
                <>
                  <p className="m-0 font-bold">
                    {p.refundable_amount > 0 ? `退費後可退回 NT$ ${p.refundable_amount}` : "可退金額 NT$ 0，退費後票券作廢"}
                  </p>
                  <p className="m-0">{calcLine(p)}</p>
                </>
              )}
            </div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        {error && (
          <p ref={errorRef} role="alert" tabIndex={-1} className="m-0 font-bold text-destructive outline-none">
            {error}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={submitting}>返回</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={submitting || loading || !p}
            onClick={(e) => {
              e.preventDefault(); // 成功才由頁面關閉；失敗留在對話內
              void confirm();
            }}
          >
            {submitting ? "處理中…" : "確認退費"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
