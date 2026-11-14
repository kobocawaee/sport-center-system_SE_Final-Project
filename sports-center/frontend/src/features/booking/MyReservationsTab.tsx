import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { messageForError, type ApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { cancelledLabel } from "./cancelReason";
import { DeadlineSentence, PayAction, slotText, useMyReservations } from "./reservationRows";
import type { MyReservationOut } from "./bookingApi";

const VARIANT = { pending_payment: "warning", confirmed: "success", in_use: "info", completed: "neutral", no_show: "danger", cancelled: "neutral" } as const;

function Row({ r, nowMs }: { r: MyReservationOut; nowMs: number }) {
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
    </li>
  );
}

/** 「我的紀錄」的場地預約分頁（Story 4.10）。 */
export default function MyReservationsTab() {
  const { data, error, isLoading, unauthenticated, nowMs } = useMyReservations();
  return (
    <section className="flex flex-col gap-3">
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
          {data.map((r) => <Row key={r.id} r={r} nowMs={nowMs()} />)}
        </ul>
      )}
    </section>
  );
}
