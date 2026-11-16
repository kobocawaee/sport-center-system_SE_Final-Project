import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { formatDateTime, REASON_LABELS, revokeViolation, SOURCE_LABELS, type ViolationOut } from "./violationsApi";

type Props = {
  target: ViolationOut | null; // null＝未開啟
  onClose: () => void;
  onRevoked: (v: ViolationOut) => void; // 成功：由頁面關閉對話、顯示 Toast、讓清單失效
  onStale?: () => void; // 後端回 ALREADY_REVOKED／NOT_FOUND：清單已過時，由頁面重新查詢
  onUnauthenticated?: () => void;
};

/**
 * 撤銷違規的確認對話（二次確認）：原因必填（空白前端也提示，實際以後端 REASON_REQUIRED 為準）；
 * 後端拒絕時對話保持開啟、就地以 role="alert" 顯示錯誤；成功才由頁面關閉。
 */
export default function RevokeViolationDialog({ target, onClose, onRevoked, onStale, onUnauthenticated }: Props) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setReason("");
    setError(null);
    setSubmitting(false);
  }, [target?.id]);
  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!target) return;
    if (!reason.trim()) {
      setError("請填寫撤銷原因"); // 前端提示；仍以後端 REASON_REQUIRED 為準
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      onRevoked(await revokeViolation(target.id, reason));
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") onUnauthenticated?.();
      else {
        setError(messageForError(apiErr));
        if (apiErr.code === "ALREADY_REVOKED" || apiErr.code === "NOT_FOUND") onStale?.();
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AlertDialog open={target !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>撤銷違規</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="flex flex-col gap-2 text-left">
              {target && (
                <p className="m-0">
                  {REASON_LABELS[target.reason]}｜{SOURCE_LABELS[target.source_type]}｜{formatDateTime(target.occurred_at)}。
                  撤銷後這筆違規不再計點；若它是造成目前停權的違規，停權會一併取消。
                </p>
              )}
            </div>
          </AlertDialogDescription>
        </AlertDialogHeader>
        <div className="flex flex-col gap-1">
          <Label htmlFor="revoke-reason">撤銷原因（必填）</Label>
          <Textarea id="revoke-reason" value={reason} maxLength={500} disabled={submitting} onChange={(e) => setReason(e.target.value)} />
        </div>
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
            {submitting ? "處理中…" : "確認撤銷"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
