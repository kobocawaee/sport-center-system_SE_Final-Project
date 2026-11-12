import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { updateStaff, type StaffOut } from "./staffApi";

type Props = {
  staff: StaffOut | null; // null＝未開啟
  onClose: () => void; // 使用者按「返回」或 Esc
  onDisabled: (saved: StaffOut) => void; // 停用成功
  onFailed: () => void; // 停用失敗（對話仍開著）；頁面藉此重新抓清單
  isSelf: boolean; // 停用的是自己：加警告，成功後由頁面登出
  onCloseAutoFocus: (e: Event) => void; // 關閉後的焦點由頁面決定
};

/**
 * 停用員工的確認對話（AlertDialog，EXPERIENCE.md）：開啟時焦點落在「返回」；
 * 失敗時對話保持開啟、就地以 role="alert" 顯示錯誤並把焦點移過去，可重試或返回。
 */
export default function ConfirmDisableDialog({ staff, onClose, onDisabled, onFailed, isSelf, onCloseAutoFocus }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; hint: string | null } | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [staff?.id]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!staff) return;
    setError(null);
    setSubmitting(true);
    try {
      onDisabled(await updateStaff(staff.id, { status: "disabled" }));
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      setError({ message: messageForError(e), hint: suggestionForError(e.code) });
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AlertDialog open={staff !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>停用員工</AlertDialogTitle>
          <AlertDialogDescription>
            停用後，{staff?.name}（{staff?.username}）將無法再登入，已登入的連線也會立即失效；帳號資料會保留，之後可重新啟用。
          </AlertDialogDescription>
        </AlertDialogHeader>
        {isSelf && (
          <p className="m-0 font-bold text-destructive">這是你自己的帳號：停用後你會立即被登出，無法再登入。</p>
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
            variant="destructive"
            disabled={submitting}
            onClick={(e) => {
              e.preventDefault(); // 不自動關閉：成功才由頁面關，失敗留在對話內
              void confirm();
            }}
          >
            {submitting ? "處理中…" : "確認停用"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
