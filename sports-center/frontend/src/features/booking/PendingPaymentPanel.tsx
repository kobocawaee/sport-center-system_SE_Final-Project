import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { DeadlineSentence, PayAction, slotText, RESERVATIONS_RETURN_TO, useMyReservations } from "./reservationRows";

/** 會員首頁「待繳費」區（Story 4.10：只含場地預約）。依期限由近到遠、最多 3 列；沒有待繳費整區不顯示。 */
export default function PendingPaymentPanel() {
  const { data, nowMs } = useMyReservations();
  const pending = (data ?? [])
    .filter((r) => r.status === "pending_payment" && r.payment_deadline)
    .sort((a, b) => new Date(a.payment_deadline!).getTime() - new Date(b.payment_deadline!).getTime());
  if (pending.length === 0) return null;
  const now = nowMs();
  return (
    <section aria-labelledby="pending-payment-title" className="mb-4 rounded-lg border border-warning bg-warning-tint p-3 text-warning-on-tint sm:p-4">
      <h2 id="pending-payment-title" className="m-0 mb-2 flex items-center gap-2 text-base">
        <span className="rounded-full bg-white px-3 py-0.5 font-bold">待繳費</span>
        <span>共 {pending.length} 項</span>
      </h2>
      <ul className="m-0 flex list-none flex-col p-0">
        {pending.slice(0, 3).map((r) => (
          <li key={r.id} className="flex flex-col gap-1 border-t border-warning py-2 first:border-t-0 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2 font-bold text-foreground">
                {slotText(r)}
                <Badge>場地預約</Badge>
              </div>
              <p className="m-0"><DeadlineSentence deadline={r.payment_deadline!} nowMs={now} /></p>
            </div>
            <PayAction r={r} nowMs={now} />
          </li>
        ))}
      </ul>
      {pending.length > 3 && (
        <Link to={RESERVATIONS_RETURN_TO} className="mt-1 flex min-h-11 items-center justify-end underline">
          查看全部（{pending.length}）
        </Link>
      )}
    </section>
  );
}
