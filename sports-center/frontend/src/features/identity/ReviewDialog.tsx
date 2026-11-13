import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { reviewApplication, type PendingApplication, type ReviewedApplication } from "./categoryReviewApi";

export type ReviewTarget = { application: PendingApplication; decision: "approve" | "reject" } | null;

type Props = {
  target: ReviewTarget; // null＝未開啟
  onClose: () => void; // 「返回」或 Esc
  onDone: (application: PendingApplication, saved: ReviewedApplication) => void; // 審核成功
  onFailed: () => void; // 失敗（對話仍開著）；頁面藉此重新抓清單
  onCloseAutoFocus: (e: Event) => void;
};

/**
 * 通過／駁回的確認對話（AlertDialog，EXPERIENCE.md「確認步驟」「確認對話操作失敗」）。
 * 開啟時焦點在「返回」（駁回則先在原因欄）；失敗時對話保持開啟、就地以 role="alert" 顯示錯誤並把焦點移過去。
 */
export default function ReviewDialog({ target, onClose, onDone, onFailed, onCloseAutoFocus }: Props) {
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState<string | null>(null);
  const [error, setError] = useState<{ message: string; hint: string | null } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const { logout } = useAuth();
  const logoutRef = useRef(logout);
  logoutRef.current = logout;
  const errorRef = useRef<HTMLParagraphElement>(null);
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const key = target ? `${target.application.id}:${target.decision}` : "";

  useEffect(() => {
    setReason("");
    setReasonError(null);
    setError(null);
    setSubmitting(false);
  }, [key]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!target) return;
    const { application, decision } = target;
    const trimmed = reason.trim();
    if (decision === "reject" && !trimmed) {
      setReasonError("請填寫駁回原因");
      reasonRef.current?.focus();
      return;
    }
    setReasonError(null);
    setError(null);
    setSubmitting(true);
    try {
      const saved = await reviewApplication(
        application.id,
        decision === "approve" ? { decision } : { decision, reason: trimmed },
      );
      onDone(application, saved);
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") void logoutRef.current().catch(() => undefined); // 登出後由路由導向登入頁
      if (e.code === "REASON_REQUIRED") setReasonError(messageForError(e));
      else setError({ message: messageForError(e), hint: suggestionForError(e.code) });
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  const application = target?.application;
  const approve = target?.decision === "approve";
  const who = application ? `${application.member_name}（${application.member_no}）` : "";
  const wanted = application ? statusLabel("member_category", application.category) : "";

  return (
    <AlertDialog open={target !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>{approve ? "通過申請" : "駁回申請"}</AlertDialogTitle>
          <AlertDialogDescription>
            {approve
              ? `通過後，${who}的身分別會立即變為「${wanted}」，原有身分別被取代、折扣不疊加。`
              : `駁回 ${who} 申請「${wanted}」的證明文件。會員身分別不變，可重新申請，並會在個人頁看到駁回原因。`}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {!approve && (
          <div className="flex flex-col gap-1">
            <Label htmlFor="reject-reason">駁回原因（必填）</Label>
            <Textarea
              id="reject-reason"
              ref={reasonRef}
              value={reason}
              maxLength={500}
              aria-required="true"
              aria-invalid={reasonError ? true : undefined}
              aria-describedby={reasonError ? "reject-reason-error" : undefined}
              disabled={submitting}
              onChange={(e) => setReason(e.target.value)}
            />
            {reasonError && (
              <p id="reject-reason-error" className="m-0 text-[13px] text-destructive">
                {reasonError}
              </p>
            )}
          </div>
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
            variant={approve ? "default" : "destructive"}
            disabled={submitting}
            onClick={(e) => {
              e.preventDefault(); // 不自動關閉：成功才由頁面關，失敗留在對話內
              void confirm();
            }}
          >
            {submitting ? "處理中…" : approve ? "確認通過" : "確認駁回"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
