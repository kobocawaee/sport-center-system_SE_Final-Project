import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { updateTicketType, type TicketTypeOut } from "./ticketTypeApi";

type Props = {
  ticket: TicketTypeOut | null; // null＝未開啟
  onClose: () => void;
  onChanged: (saved: TicketTypeOut) => void;
  onFailed: () => void; // 失敗（對話仍開著）；頁面藉此重新抓清單
  onUnauthenticated: () => void;
  onCloseAutoFocus: (e: Event) => void;
};

/** 下架確認（AlertDialog）：焦點落在「返回」；失敗時對話保持開啟、就地 role="alert" 顯示錯誤。 */
export default function ConfirmDelistDialog({ ticket, onClose, onChanged, onFailed, onUnauthenticated, onCloseAutoFocus }: Props) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ message: string; hint: string | null } | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    setError(null);
    setSubmitting(false);
  }, [ticket?.id]);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    if (!ticket) return;
    setError(null);
    setSubmitting(true);
    try {
      onChanged(await updateTicketType(ticket.id, { status: "inactive" }));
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
    <AlertDialog open={ticket !== null} onOpenChange={(open) => !open && !submitting && onClose()}>
      <AlertDialogContent onCloseAutoFocus={onCloseAutoFocus}>
        <AlertDialogHeader>
          <AlertDialogTitle>下架「{ticket?.name}」</AlertDialogTitle>
          <AlertDialogDescription>下架後會員將無法購買此票種，已售出的票券不受影響。</AlertDialogDescription>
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
            {submitting ? "處理中…" : "確認下架"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
