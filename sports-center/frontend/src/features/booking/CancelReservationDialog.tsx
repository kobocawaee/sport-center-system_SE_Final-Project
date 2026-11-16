import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { cancelReservation, getRefundPreview, MY_RESERVATIONS_KEY, memberReservationsKey, type CancelReservationOut } from "./bookingApi";
import { formatDeadline, mmddWeekday } from "./bookingRules";

/** 取消對話需要的預約欄位；會員端（MyReservationOut）與櫃台清單（CounterReservationOut）都符合。 */
export type CancelTarget = {
  id: number;
  status: string;
  venue: { name: string };
  use_date: string;
  start_at: string;
  end_at: string;
  amount_payable: number;
};

type Props = {
  target: CancelTarget | null; // null＝未開啟
  memberNo?: string; // 櫃台代取消時帶，用來讓卡片內的預約清單失效
  onClose: () => void;
  onCancelled: (result: CancelReservationOut, target: CancelTarget) => void; // 成功：由頁面關閉對話、顯示 Toast、調整焦點
  onCloseAutoFocus?: (e: Event) => void;
  onUnauthenticated?: () => void;
};

const STALE_CODES = ["RESERVATION_NOT_CANCELLABLE", "CANCEL_AFTER_START"];

/** 取消成功後要讓這些快取失效：預約清單（含首頁待繳費區）、付款紀錄、空檔查詢，櫃台另含該會員卡片內的預約清單。 */
export function invalidateAfterCancel(qc: ReturnType<typeof useQueryClient>, memberNo?: string): void {
  void qc.invalidateQueries({ queryKey: MY_RESERVATIONS_KEY });
  void qc.invalidateQueries({ queryKey: ["payments"] });
  void qc.invalidateQueries({ queryKey: ["booking", "slots"] });
  if (memberNo) void qc.invalidateQueries({ queryKey: memberReservationsKey(memberNo) });
}

/**
 * 取消預約的確認對話（Story 6.2，AlertDialog）：開啟時先呼叫唯讀的 refund-preview，依後果行句式顯示可退金額；
 * 後端拒絕時對話保持開啟、就地以 role="alert" 顯示錯誤並重新查詢清單；成功才由頁面關閉。
 */
export default function CancelReservationDialog({ target, memberNo, onClose, onCancelled, onCloseAutoFocus, onUnauthenticated }: Props) {
  const qc = useQueryClient();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const preview = useQuery({
    queryKey: ["refund-preview", "reservation", target?.id],
    queryFn: () => getRefundPreview(target!.id),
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
    void qc.invalidateQueries({ queryKey: MY_RESERVATIONS_KEY });
    if (memberNo) void qc.invalidateQueries({ queryKey: memberReservationsKey(memberNo) });
  };
  const previewError = preview.error ? messageForError(preview.error instanceof ApiError ? preview.error : parseApiError(0, null)) : null;
  // 試算時就發現已無法取消：清單狀態已過時，重新查詢（對話保持開啟顯示原因）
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
      onCancelled(await cancelReservation(target.id), target);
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
          <AlertDialogTitle>取消預約</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2 text-left">
              {target && (
                <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
                  <dt className="text-muted-foreground">日期</dt>
                  <dd className="m-0">{mmddWeekday(target.use_date)}</dd>
                  <dt className="text-muted-foreground">場地</dt>
                  <dd className="m-0">{target.venue.name}</dd>
                  <dt className="text-muted-foreground">時段</dt>
                  <dd className="m-0">{target.start_at.slice(11, 16)}–{target.end_at.slice(11, 16)}</dd>
                  <dt className="text-muted-foreground">{target.status === "pending_payment" ? "應付金額" : "實付金額"}</dt>
                  <dd className="m-0">NT$ {target.amount_payable}</dd>
                </dl>
              )}
              {loading && <p className="m-0">試算中…</p>}
              {previewError && <p className="m-0 font-bold text-destructive">{previewError}</p>}
              {p?.basis === "full" && (
                <>
                  <p className="m-0 font-bold">取消後可退回 NT$ {p.refundable_amount}</p>
                  {p.refund_deadline && <p className="m-0">在 {formatDeadline(p.refund_deadline)} 前取消，全額退款</p>}
                </>
              )}
              {p?.basis === "after_deadline" && (
                <>
                  <p className="m-0 font-bold">取消後不退款</p>
                  <p className="m-0 rounded-md bg-warning-tint px-2 py-1 text-warning-on-tint">
                    <span aria-hidden="true">⚠ </span>超過可退期限
                  </p>
                </>
              )}
              {p?.basis === "unpaid" && <p className="m-0 font-bold">尚未付款，無需退款</p>}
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
            {submitting ? "處理中…" : "確認取消預約"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
