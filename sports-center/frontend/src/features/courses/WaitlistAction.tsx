import { useEffect, useRef, useState } from "react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { joinWaitlist, type SessionOut } from "./courseApi";
import { sessionRangeLabel } from "./courseRules";

/** 額滿但已不開放候補時的說明（與後端 WAITLIST_CLOSED 同一組文案，小時數取自後端的 `waitlist_cutoff_hours`）。 */
export function WaitlistClosedNote({ cutoffHours }: { cutoffHours: number | null | undefined }) {
  const err = new ApiError("WAITLIST_CLOSED", 422, { waitlist_cutoff_hours: cutoffHours });
  return (
    <p className="m-0 text-sm text-ink-muted">
      {messageForError(err)}
      {suggestionForError(err.code) && ` ${suggestionForError(err.code)}`}
    </p>
  );
}

const STALE = new Set(["ALREADY_ENROLLED", "SESSION_NOT_FULL", "WAITLIST_CLOSED"]);

type Props = {
  session: SessionOut;
  onJoined: (position: number) => void; // 成功後由呼叫端重取清單
  onStale?: () => void; // 清單已過時（已報名、尚有名額、已截止）：呼叫端重取清單，對話維持開啟並顯示錯誤
  onUnauthenticated?: () => void;
};

/**
 * 候補詢問（會員場次頁與付款頁「名額被搶」共用）：「加入候補」鈕開 AlertDialog「候補確認」
 * （EXPERIENCE.md：候補不需先付款、遞補後須在繳費期限內付款、開始前 N 小時未遞補自動取消），
 * 執行鈕「確認加入候補」、放棄鈕「返回」（預設焦點）；失敗就地顯示錯誤、對話不關閉。
 * 已候補者顯示「候補順位 N」；本人已有有效報名（`already_enrolled`）不顯示候補區；額滿但 `waitlist_open=false` 顯示 WAITLIST_CLOSED 說明。
 */
export default function WaitlistAction({ session, onJoined, onStale, onUnauthenticated }: Props) {
  const [open, setOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const when = sessionRangeLabel(session.start_at, session.end_at);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function confirm() {
    setError(null);
    setSubmitting(true);
    try {
      const joined = await joinWaitlist(session.id);
      setOpen(false);
      onJoined(joined.position);
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED" && onUnauthenticated) return onUnauthenticated();
      if (STALE.has(e.code)) onStale?.();
      setError(e);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      {session.my_waitlist_position != null ? (
        <Badge variant="warning">候補順位 {session.my_waitlist_position}</Badge>
      ) : session.already_enrolled ? null : !session.waitlist_open ? (
        <WaitlistClosedNote cutoffHours={session.waitlist_cutoff_hours} />
      ) : (
        <Button
          type="button"
          variant="outline"
          aria-label={`加入候補 ${session.course_name} ${when}`}
          onClick={() => {
            setError(null);
            setOpen(true);
          }}
        >
          加入候補
        </Button>
      )}
      <AlertDialog open={open} onOpenChange={(o) => !submitting && setOpen(o)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>候補確認</AlertDialogTitle>
            <AlertDialogDescription asChild>
              <div>
                <p className="m-0">{`${session.course_name}　${when}　${session.classroom_name}`}</p>
                <p className="m-0">
                  候補不需先付款。有人取消而遞補到您時，須在繳費期限內付款；開始前 {session.waitlist_cutoff_hours} 小時仍未遞補，將自動取消候補。
                </p>
              </div>
            </AlertDialogDescription>
          </AlertDialogHeader>
          {error && (
            <p ref={errorRef} role="alert" tabIndex={-1} className="m-0 text-destructive outline-none">
              <strong>{messageForError(error)}</strong>
              {suggestionForError(error.code) && (
                <span className="block text-[13px] font-normal text-muted-foreground">{suggestionForError(error.code)}</span>
              )}
            </p>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={submitting}>返回</AlertDialogCancel>
            <AlertDialogAction
              disabled={submitting}
              onClick={(e) => {
                e.preventDefault(); // 成功才關，失敗留在對話內
                void confirm();
              }}
            >
              {submitting ? "處理中…" : "確認加入候補"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  );
}
