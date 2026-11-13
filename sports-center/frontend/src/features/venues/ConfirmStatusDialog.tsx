import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { updateVenue, type VenueOut } from "./venueApi";

export type StatusChange = { venue: VenueOut; to: VenueOut["status"] };

type Props = {
  change: StatusChange | null; // null＝未開啟
  onClose: () => void; // 使用者按「返回」或 Esc
  onChanged: (saved: VenueOut) => void; // 切換成功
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

/**
 * 場地狀態切換的確認對話（AlertDialog）：開啟時焦點落在「返回」；失敗時對話保持開啟、就地 role="alert" 顯示錯誤。
 * 「受影響預約確認」（取消、退款、通知）待預約表與 Story 6.4，本張尚未包含。
 */
export default function ConfirmStatusDialog({ change, onClose, onChanged, onFailed, onCloseAutoFocus, onUnauthenticated }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; hint: string | null } | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [change?.venue.id, change?.to]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!change) return;
    setError(null);
    setSubmitting(true);
    try {
      onChanged(await updateVenue(change.venue.id, { status: change.to }));
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") return onUnauthenticated();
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
          <AlertDialogDescription>{consequence}</AlertDialogDescription>
        </AlertDialogHeader>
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
