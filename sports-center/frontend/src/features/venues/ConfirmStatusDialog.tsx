import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, hhmm, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { affectedFromError, updateVenue, type AffectedList, type VenueOut } from "./venueApi";

export type StatusChange = { venue: VenueOut; to: VenueOut["status"] };

type Props = {
  change: StatusChange | null; // null＝未開啟
  onClose: () => void; // 使用者按「返回」或 Esc
  onChanged: (saved: VenueOut, cancelled: AffectedList | null) => void; // 切換成功；cancelled＝本次一併取消的預約（無則 null）
  onFailed: () => void; // 切換失敗（對話仍開著）；頁面藉此重新抓清單
  onUnauthenticated: () => void; // 登入已過期：由頁面登出並導回登入頁
  onCloseAutoFocus: (e: Event) => void; // 關閉後的焦點由頁面決定
};

// 執行鈕依目標狀態命名（EXPERIENCE.md）：「確認改為維修中」「確認停用」；改回開放為「確認改為開放」
const CONFIRM_LABEL: Record<VenueOut["status"], string> = {
  open: "確認改為開放",
  maintenance: "確認改為維修中",
  disabled: "確認停用",
};

const nt = (n: number) => `NT$ ${n.toLocaleString("en-US")}`;
const mmdd = (d: string) => d.slice(5).replace("-", "/");

/**
 * 場地狀態切換的確認對話（AlertDialog）：開啟時焦點落在「返回」；失敗時對話保持開啟、就地 role="alert" 顯示錯誤。
 * 改為維修中／停用時若後端回 409 `VENUE_HAS_FUTURE_RESERVATIONS`，對話改為「受影響清單」（Story 6.4）：
 * 列出受影響預約與退款總額；按確認時帶 `confirm=true` 與看到的每筆預約 id＋狀態，後端若重讀結果不同會再回 409，
 * 此時就地換成新清單並提示「受影響的預約有變動，請重新確認」，不取消任何預約。
 */
export default function ConfirmStatusDialog({ change, onClose, onChanged, onFailed, onCloseAutoFocus, onUnauthenticated }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; hint: string | null } | null>(null);
  const [affected, setAffected] = useState<AffectedList | null>(null);
  const [stale, setStale] = useState(false);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const staleRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
    setAffected(null);
    setStale(false);
  }, [change?.venue.id, change?.to]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  useEffect(() => {
    if (stale) staleRef.current?.focus();
  }, [stale, affected]);

  async function confirm() {
    if (!change) return;
    setError(null);
    setStale(false);
    setSubmitting(true);
    const seen = affected;
    try {
      const body = seen
        ? { status: change.to, confirm: true, seen_reservations: seen.reservations.map((r) => ({ id: r.id, status: r.status })) }
        : { status: change.to };
      onChanged(await updateVenue(change.venue.id, body), seen);
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") return onUnauthenticated();
      const list = affectedFromError(e);
      if (list) {
        setAffected(list);
        setStale(seen !== null); // 已看過清單又被退回：清單有變動，須重新確認
        return;
      }
      setError({ message: messageForError(e), hint: suggestionForError(e.code) });
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const to = change?.to ?? "open";
  const consequence =
    to === "open"
      ? "改回開放後，會員可再看到並選用此場地。"
      : "改為此狀態後，此場地不再出現在會員可選的清單；資料會保留，之後可改回開放。";

  return (
    <AlertDialog open={change !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>
            將{change?.venue.name}改為{statusLabel("venue_status", to)}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {affected
              ? `此場地有 ${affected.reservations.length} 筆未來預約會被取消。已確認者全額退款、待繳費者不退款、將通知每位會員。退款總額 ${nt(affected.refund_total)}。`
              : consequence}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {stale && (
          <p ref={staleRef} role="alert" tabIndex={-1} className="m-0 text-destructive outline-none">
            <strong>受影響的預約有變動，請重新確認</strong>
          </p>
        )}
        {affected && (
          <ul aria-label="受影響的預約" className="m-0 max-h-64 list-none space-y-1 overflow-y-auto p-0 text-sm">
            {affected.reservations.map((r) => (
              <li key={r.id} className="rounded-md border border-border px-3 py-2">
                <span className="font-medium">{r.member.name}（{r.member.member_no}）</span>
                {" "}
                {mmdd(r.use_date)} {hhmm(r.start_at)}–{hhmm(r.end_at)}
                {" ｜ "}
                {statusLabel("reservation", r.status)}
                {" ｜ "}
                {r.refundable_amount > 0 ? `可退 ${nt(r.refundable_amount)}` : "不退款"}
              </li>
            ))}
          </ul>
        )}
        {error && (
          <p ref={errorRef} role="alert" tabIndex={-1} className="m-0 text-destructive outline-none">
            <strong>{error.message}</strong>
            {error.hint && <span className="block text-[13px] font-normal text-muted-foreground">{error.hint}</span>}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={submitting}>返回</AlertDialogCancel>
          <AlertDialogAction
            variant={to === "open" ? "default" : "destructive"}
            disabled={submitting}
            onClick={(e) => {
              e.preventDefault(); // 不自動關閉：成功才由頁面關，失敗留在對話內
              void confirm();
            }}
          >
            {submitting ? "處理中…" : CONFIRM_LABEL[to]}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
