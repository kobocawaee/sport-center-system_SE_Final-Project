import { useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { cn } from "@/lib/utils";
import { messageForError, type ApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { cancelledLabel } from "./cancelReason";
import CancelReservationDialog, { invalidateAfterCancel, type CancelTarget } from "./CancelReservationDialog";
import { DeadlineSentence, PayAction, slotText, useMyReservations } from "./reservationRows";
import type { MyReservationOut } from "./bookingApi";

const VARIANT = { pending_payment: "warning", confirmed: "success", in_use: "info", completed: "neutral", no_show: "danger", cancelled: "neutral" } as const;

const mmddSlash = (iso: string) => iso.slice(5, 10).replace("-", "/");

/**
 * 「取消預約」鈕（待繳費、已確認的列才顯示）。是否可取消一律由後端的 `cancellable` 決定，前端不自己判斷時間；
 * 不能取消時用 aria-disabled（不用 disabled，鍵盤與螢幕閱讀器仍可聚焦並讀到原因），並在同一列以可見文字說明。
 */
function CancelAction({ r, onOpen }: { r: MyReservationOut; onOpen: (r: MyReservationOut) => void }) {
  const hintId = `cancel-hint-${r.id}`;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button
        variant="outline"
        size="sm"
        aria-label={`取消預約：${r.venue.name} ${mmddSlash(r.start_at)} ${r.start_at.slice(11, 16)}–${r.end_at.slice(11, 16)}`}
        aria-disabled={!r.cancellable}
        aria-describedby={r.cancellable ? undefined : hintId}
        className={cn(!r.cancellable && "cursor-not-allowed bg-neutral-tint text-neutral-on-tint hover:bg-neutral-tint")}
        onClick={() => r.cancellable && onOpen(r)}
      >
        取消預約
      </Button>
      {!r.cancellable && <span id={hintId} className="text-sm text-ink-muted">{r.status === "pending_payment" ? "已超過繳費期限，系統將自動取消" : "已開始，無法取消"}</span>}
    </div>
  );
}

function Row({ r, nowMs, onCancel }: { r: MyReservationOut; nowMs: number; onCancel: (r: MyReservationOut) => void }) {
  const m = r.checkin_window_minutes;
  return (
    <li className="flex flex-col gap-1 rounded-md border border-border bg-white p-3">
      <div className="flex flex-wrap items-center gap-2">
        <strong>{slotText(r)}</strong>
        <Badge variant={VARIANT[r.status]}>{r.status === "cancelled" ? cancelledLabel(r.cancel_reason) : statusLabel("reservation", r.status)}</Badge>
      </div>
      <p className="m-0">NT$ {r.amount_payable}</p>
      {r.status === "pending_payment" && r.payment_deadline && (
        <>
          <p className="m-0"><DeadlineSentence deadline={r.payment_deadline} nowMs={nowMs} /></p>
          <PayAction r={r} nowMs={nowMs} />
        </>
      )}
      {r.status === "confirmed" && m != null && (
        <>
          <p className="m-0">到場時，請於預約開始前 {m} 分鐘起、開始後 {m} 分鐘內，到櫃台出示 QR code 完成點交。</p>
          <p className="m-0 text-sm text-ink-muted">開始後 {m} 分鐘仍未點交，預約會變成「未到場」並記違規點數 1 點。</p>
        </>
      )}
      {(r.status === "pending_payment" || r.status === "confirmed") && <CancelAction r={r} onOpen={onCancel} />}
    </li>
  );
}

/** 「我的紀錄」的場地預約分頁（Story 4.10；Story 6.2 加「取消預約」）。 */
export default function MyReservationsTab() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const { data, error, isLoading, unauthenticated, nowMs } = useMyReservations();
  const [target, setTarget] = useState<CancelTarget | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);
  const sectionRef = useRef<HTMLElement>(null);
  return (
    <section ref={sectionRef} tabIndex={-1} className="flex flex-col gap-3 outline-none">
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">{messageForError(error as ApiError)}</p>
      )}
      {data && data.length === 0 && (
        <div className="flex flex-col items-start gap-2">
          <p className="m-0 text-muted-foreground">目前沒有場地預約</p>
          <Button asChild><Link to="/m/venues">預約場地</Link></Button>
        </div>
      )}
      {data && data.length > 0 && (
        <ul aria-label="場地預約列表" className="m-0 flex list-none flex-col gap-2 p-0">
          {data.map((r) => <Row key={r.id} r={r} nowMs={nowMs()} onCancel={setTarget} />)}
        </ul>
      )}
      <CancelReservationDialog
        target={target}
        onClose={() => setTarget(null)}
        onUnauthenticated={() => void logout().catch(() => undefined)}
        onCloseAutoFocus={(e) => {
          e.preventDefault(); // 該列已變「已取消」或按鈕已不存在：焦點移到清單區
          sectionRef.current?.focus();
        }}
        onCancelled={() => {
          setTarget(null);
          invalidateAfterCancel(qc);
          setToast({ id: ++toastSeq.current, text: "已取消預約" });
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
