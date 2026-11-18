import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { cancelSession, type SessionOut } from "./courseApi";
import { sessionRangeLabel } from "./courseRules";

type Props = {
  session: SessionOut | null; // null＝未開啟
  onClose: () => void;
  onChanged: (saved: SessionOut) => void;
  onFailed: () => void; // 失敗（對話仍開著）；頁面藉此重新抓清單
  onUnauthenticated: () => void;
  onCloseAutoFocus: (e: Event) => void;
};

/**
 * 停課確認（AlertDialog，EXPERIENCE.md 確認步驟）：標題「停課」、執行鈕「確認停課」（destructive）、放棄鈕「返回」，
 * 預設焦點在「返回」；失敗時對話保持開啟、就地 role="alert" 顯示錯誤並把焦點移過去。
 * 受影響人數與退款總額待 Story 8.3 之後補。
 */
export default function ConfirmCancelSessionDialog({ session, onClose, onChanged, onFailed, onUnauthenticated, onCloseAutoFocus }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; hint: string | null } | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [session?.id]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!session) return;
    setError(null);
    setSubmitting(true);
    try {
      onChanged(await cancelSession(session.id));
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") return onUnauthenticated();
      setError({ message: messageForError(e), hint: suggestionForError(e.code) });
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AlertDialog open={session !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>停課</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div id="cancel-session-consequence">
              <p className="m-0">
                {session ? `${session.course_name}　${sessionRangeLabel(session.start_at, session.end_at)}　${session.classroom_name}` : ""}
              </p>
              <p className="m-0">停課後無法復原。</p>
            </div>
          </AlertDialogDescription>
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
            variant="destructive"
            disabled={submitting}
            onClick={(e) => {
              e.preventDefault(); // 成功才由頁面關，失敗留在對話內
              void confirm();
            }}
          >
            {submitting ? "處理中…" : "確認停課"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
