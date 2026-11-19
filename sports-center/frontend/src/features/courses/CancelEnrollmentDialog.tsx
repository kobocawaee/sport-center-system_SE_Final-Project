import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { cancelEnrollment, type CancelEnrollmentOut, type MyEnrollmentOut } from "./courseApi";
import { enrollSlotText } from "./enrollmentRows";

type Props = {
  target: MyEnrollmentOut | null; // null＝未開啟
  onClose: () => void;
  onCancelled: (result: CancelEnrollmentOut) => void; // 成功：由頁面關閉對話、顯示 Toast
  onStale: () => void; // 狀態已變：重新取得清單
  onUnauthenticated?: () => void;
  onCloseAutoFocus?: (e: Event) => void;
};

const STALE_CODES = ["ENROLLMENT_NOT_CANCELLABLE", "SESSION_STARTED"];

/** 取消報名的確認對話（Story 8.9）。可退金額一律用清單的 `refundable_amount`（後端值），前端不重算。 */
export default function CancelEnrollmentDialog({ target, onClose, onCancelled, onStale, onUnauthenticated, onCloseAutoFocus }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [target?.id]);
  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!target) return;
    setError(null);
    setSubmitting(true);
    try {
      onCancelled(await cancelEnrollment(target.id));
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") onUnauthenticated?.();
      else {
        // SESSION_STARTED 在取消情境另寫文案（通用文案是「無法報名」）
        setError(e.code === "SESSION_STARTED" ? "場次已開始，無法取消報名" : messageForError(e));
        if (STALE_CODES.includes(e.code)) onStale();
      }
    } finally {
      setSubmitting(false);
    }
  }

  const refundable = target?.refundable_amount ?? null;
  return (
    <AlertDialog open={target !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>取消報名</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2 text-left">
              {target && <p className="m-0">{enrollSlotText(target)}</p>}
              {target?.status === "enrolled" && refundable != null && refundable > 0 && <p className="m-0 font-bold">取消後可退回 NT$ {refundable}</p>}
              {target?.status === "enrolled" && !(refundable != null && refundable > 0) && <p className="m-0 font-bold">取消後不退款</p>}
              {target && target.status !== "enrolled" && <p className="m-0 font-bold">尚未付款，取消不會產生退款</p>}
            </div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        {error && <p ref={errorRef} role="alert" tabIndex={-1} className="m-0 font-bold text-destructive outline-none">{error}</p>}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={submitting}>返回</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={submitting}
            onClick={(e) => {
              e.preventDefault();
              void confirm();
            }}
          >
            {submitting ? "處理中…" : "確認取消報名"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
