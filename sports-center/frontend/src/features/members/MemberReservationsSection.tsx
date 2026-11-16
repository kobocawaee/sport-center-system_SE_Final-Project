import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { cn } from "@/lib/utils";
import { ApiError, messageForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { listMemberReservations, memberReservationsKey, type CounterReservationOut } from "../booking/bookingApi";
import { mmddWeekday } from "../booking/bookingRules";
import CancelReservationDialog, { invalidateAfterCancel, type CancelTarget } from "../booking/CancelReservationDialog";

const VARIANT = { pending_payment: "warning", confirmed: "success", in_use: "info", completed: "neutral", no_show: "danger", cancelled: "neutral" } as const;
const mmddSlash = (iso: string) => iso.slice(5, 10).replace("-", "/");

type Props = {
  memberNo: string;
  memberName: string;
  onDone: () => void; // 取消成功後：由卡片把焦點移到卡片標題
};

/**
 * 會員卡片的「代取消預約」（Story 6.2，僅具 cancel_reservation_for_member 者由卡片渲染）：展開鈕＋該會員未來與進行中的預約清單。
 * 每列的「取消預約」是否可按由後端 `cancellable` 決定；不能按時用 aria-disabled 並於同列說明原因。
 */
export default function MemberReservationsSection({ memberNo, memberName, onDone }: Props) {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const panelId = useId();
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState<CancelTarget | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: memberReservationsKey(memberNo),
    queryFn: () => listMemberReservations(memberNo),
    enabled: open,
    retry: false,
    refetchOnMount: "always",
  });

  return (
    <div className="border-t border-border p-4">
      <Button
        variant="outline"
        size="sm"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`代取消預約：${memberName}`}
        onClick={() => setOpen((v) => !v)}
      >
        代取消預約
      </Button>
      <div id={panelId} hidden={!open} className="mt-3">
        {open && (
          <>
            <h4 className="m-0 mb-2 text-sm font-bold">未來與進行中的預約</h4>
            {isLoading && (
              <div role="status" aria-label="載入預約清單" className="flex flex-col gap-2">
                <div className="h-12 animate-pulse rounded-md bg-neutral-tint" />
                <div className="h-12 animate-pulse rounded-md bg-neutral-tint" />
              </div>
            )}
            {error && (
              <div className="flex flex-wrap items-center gap-3">
                <p role="alert" className="m-0 text-destructive">
                  {error instanceof ApiError && error.code === "UNAUTHENTICATED" ? messageForError(error) : "預約清單載入失敗"}
                </p>
                <Button variant="outline" size="sm" onClick={() => void refetch()}>重試</Button>
              </div>
            )}
            {data && data.length === 0 && <p className="m-0 text-muted-foreground">這位會員目前沒有可取消的預約</p>}
            {data && data.length > 0 && (
              <ul aria-label="預約清單" className="m-0 flex list-none flex-col gap-2 p-0">
                {data.map((r) => <ReservationRow key={r.id} r={r} onCancel={setTarget} />)}
              </ul>
            )}
          </>
        )}
      </div>
      <CancelReservationDialog
        target={target}
        memberNo={memberNo}
        onClose={() => setTarget(null)}
        onUnauthenticated={() => void logout().catch(() => undefined)}
        onCloseAutoFocus={(e) => {
          e.preventDefault();
          onDone(); // 觸發的按鈕可能已消失：焦點移到卡片標題（EXPERIENCE 焦點規則）
        }}
        onCancelled={() => {
          setTarget(null);
          invalidateAfterCancel(qc, memberNo);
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
    </div>
  );
}

function ReservationRow({ r, onCancel }: { r: CounterReservationOut; onCancel: (r: CounterReservationOut) => void }) {
  const hintId = `reservation-hint-${r.id}`;
  const hint = r.status === "in_use" ? "使用中的預約無法取消" : r.status === "pending_payment" ? "已超過繳費期限，系統將自動取消" : "已開始，無法取消";
  const time = `${r.start_at.slice(11, 16)}–${r.end_at.slice(11, 16)}`;
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border border-border p-3">
      <b>{mmddWeekday(r.use_date)} {time}</b>
      <span>{r.venue.name}</span>
      <span className="tabular-nums">NT$ {r.amount_payable}</span>
      <Badge variant={VARIANT[r.status]}>{statusLabel("reservation", r.status)}</Badge>
      <Button
        variant="outline"
        size="sm"
        aria-label={`取消預約：${r.venue.name} ${mmddSlash(r.start_at)} ${time}`}
        aria-disabled={!r.cancellable}
        aria-describedby={r.cancellable ? undefined : hintId}
        className={cn("ml-auto", !r.cancellable && "cursor-not-allowed bg-neutral-tint text-neutral-on-tint hover:bg-neutral-tint")}
        onClick={() => r.cancellable && onCancel(r)}
      >
        取消預約
      </Button>
      {!r.cancellable && <span id={hintId} className="basis-full text-sm text-ink-muted">{hint}</span>}
    </li>
  );
}
