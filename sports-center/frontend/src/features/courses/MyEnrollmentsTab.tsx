import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { messageForError, type ApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { DeadlineSentence } from "../booking/reservationRows";
import CancelEnrollmentDialog from "./CancelEnrollmentDialog";
import { MY_ENROLLMENTS_KEY, type MyEnrollmentOut } from "./courseApi";
import { EnrollPayAction, enrollSlotText, useMyEnrollments } from "./enrollmentRows";

const VARIANT = { enrolled: "success", waitlisted: "warning", pending_payment: "warning", attended: "success", absent: "danger", cancelled: "neutral" } as const;

function Row({ r, nowMs, onCancel }: { r: MyEnrollmentOut; nowMs: number; onCancel: (r: MyEnrollmentOut) => void }) {
  const hintId = `cancel-hint-${r.id}`;
  const canTry = r.status === "enrolled" || r.status === "waitlisted" || r.status === "pending_payment";
  return (
    <li className="flex flex-col gap-1 rounded-md border border-border bg-white p-3">
      <div className="flex flex-wrap items-center gap-2">
        <strong>{enrollSlotText(r)}</strong>
        <Badge variant={VARIANT[r.status]}>{r.status === "waitlisted" ? `候補順位 ${r.waitlist_position ?? ""}`.trim() : statusLabel("enrollment", r.status)}</Badge>
        {r.session.status === "cancelled" && <Badge variant="neutral">場次已停課</Badge>}
      </div>
      <p className="m-0 text-sm text-ink-muted">{r.session.classroom_name}｜教練 {r.session.coach_name}</p>
      {r.amount_payable != null && <p className="m-0">NT$ {r.amount_payable}</p>}
      {r.status === "pending_payment" && r.payment_deadline && (
        <>
          <p className="m-0"><DeadlineSentence deadline={r.payment_deadline} nowMs={nowMs} what="報名" /></p>
          <EnrollPayAction r={r} nowMs={nowMs} />
        </>
      )}
      {canTry && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            aria-label={`取消報名：${enrollSlotText(r)}`}
            aria-disabled={!r.cancellable}
            aria-describedby={r.cancellable ? undefined : hintId}
            className={!r.cancellable ? "cursor-not-allowed bg-neutral-tint text-neutral-on-tint hover:bg-neutral-tint" : undefined}
            onClick={() => r.cancellable && onCancel(r)}
          >
            取消報名
          </Button>
          {!r.cancellable && <span id={hintId} className="text-sm text-ink-muted">已開始，無法取消</span>}
        </div>
      )}
    </li>
  );
}

/** 「我的紀錄」的課程報名分頁（Story 8.9）：狀態、候補順位、待繳費付款入口、取消報名。 */
export default function MyEnrollmentsTab() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const { data, error, isLoading, unauthenticated, nowMs } = useMyEnrollments();
  const [target, setTarget] = useState<MyEnrollmentOut | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const seq = useRef(0);
  const sectionRef = useRef<HTMLElement>(null);
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: MY_ENROLLMENTS_KEY });
    void qc.invalidateQueries({ queryKey: ["payments"] });
    void qc.invalidateQueries({ queryKey: ["sessions"] });
  };
  return (
    <section ref={sectionRef} tabIndex={-1} className="flex flex-col gap-3 outline-none">
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && <p role="alert" className="m-0 text-destructive">{messageForError(error as ApiError)}</p>}
      {data && data.length === 0 && (
        <div className="flex flex-col items-start gap-2">
          <p className="m-0 text-muted-foreground">目前沒有報名紀錄</p>
          <Button asChild><Link to="/m/courses">瀏覽課程</Link></Button>
        </div>
      )}
      {data && data.length > 0 && (
        <ul aria-label="課程報名列表" className="m-0 flex list-none flex-col gap-2 p-0">
          {data.map((r) => <Row key={r.id} r={r} nowMs={nowMs()} onCancel={setTarget} />)}
        </ul>
      )}
      <CancelEnrollmentDialog
        target={target}
        onClose={() => setTarget(null)}
        onStale={refresh}
        onUnauthenticated={() => void logout().catch(() => undefined)}
        onCloseAutoFocus={(e) => {
          e.preventDefault();
          sectionRef.current?.focus();
        }}
        onCancelled={(res) => {
          setTarget(null);
          refresh();
          setToast({ id: ++seq.current, text: res.refund_amount > 0 ? `已取消報名，已退款 NT$ ${res.refund_amount}` : "已取消報名" });
        }}
      />
      <ToastProvider label="通知">
        {toast && (
          <Toast key={toast.id} open onOpenChange={(o) => !o && setToast(null)}>
            <ToastDescription>{toast.text}</ToastDescription>
          </Toast>
        )}
        <ToastViewport />
      </ToastProvider>
    </section>
  );
}
