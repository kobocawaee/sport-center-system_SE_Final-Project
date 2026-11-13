import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { resetMemberPassword, type MemberOut } from "./memberApi";

type Props = {
  member: MemberOut | null; // null＝未開啟
  onClose: () => void;
  onReset: (member: MemberOut, initialPassword: string) => void; // 重設成功：由頁面關閉本對話並開啟初始密碼對話
  onCloseAutoFocus: (e: Event) => void;
  onUnauthenticated: () => void; // 登入已過期：由頁面登出並導回登入頁
};

/** 重設會員密碼的確認對話：焦點落在「返回」；失敗時保持開啟並就地以 role="alert" 顯示錯誤。 */
export default function ConfirmResetDialog({ member, onClose, onReset, onCloseAutoFocus, onUnauthenticated }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [member?.id]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!member) return;
    setError(null);
    setSubmitting(true);
    try {
      onReset(member, await resetMemberPassword(member.id));
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") onUnauthenticated();
      else setError(messageForError(apiErr));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AlertDialog open={member !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>重設密碼</AlertDialogTitle>
          <AlertDialogDescription>
            將為 {member?.name}（{member?.member_no}）產生新的初始密碼。舊密碼立即失效，會員目前的登入也會被登出；新密碼只顯示一次。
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
            disabled={submitting}
            onClick={(e) => {
              e.preventDefault(); // 成功才由頁面關閉；失敗留在對話內
              void confirm();
            }}
          >
            {submitting ? "處理中…" : "確認重設"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
