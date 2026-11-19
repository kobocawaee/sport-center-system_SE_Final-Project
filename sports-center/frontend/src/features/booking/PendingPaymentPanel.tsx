import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { EnrollPayAction, enrollSlotText, useMyEnrollments } from "../courses/enrollmentRows";
import { DeadlineSentence, PayAction, slotText, useMyReservations } from "./reservationRows";

type Item = { key: string; deadline: string; title: string; badge: string; what: string; source: "r" | "e"; action: (now: number) => React.ReactNode };

/** 會員首頁「待繳費」區（場地預約＋課程報名含候補遞補）。依期限由近到遠、最多 3 列；沒有待繳費整區不顯示。 */
export default function PendingPaymentPanel() {
  const res = useMyReservations();
  const enr = useMyEnrollments();
  const items: Item[] = [
    ...(res.data ?? []).filter((r) => r.status === "pending_payment" && r.payment_deadline).map((r): Item => ({
      key: `r${r.id}`, source: "r", deadline: r.payment_deadline!, title: slotText(r), badge: "場地預約", what: "預約",
      action: (now) => <PayAction r={r} nowMs={now} />,
    })),
    ...(enr.data ?? []).filter((r) => r.status === "pending_payment" && r.payment_deadline).map((r): Item => ({
      key: `e${r.id}`, source: "e", deadline: r.payment_deadline!, title: enrollSlotText(r), badge: "課程報名", what: "報名",
      action: (now) => <EnrollPayAction r={r} nowMs={now} />,
    })),
  ].sort((a, b) => new Date(a.deadline).getTime() - new Date(b.deadline).getTime());
  if (items.length === 0) return null;
  const clocks = { r: res.nowMs(), e: enr.nowMs() };
  return (
    <section aria-labelledby="pending-payment-title" className="mb-4 rounded-lg border border-warning bg-warning-tint p-3 text-warning-on-tint sm:p-4">
      <h2 id="pending-payment-title" className="m-0 mb-2 flex items-center gap-2 text-base">
        <span className="rounded-full bg-white px-3 py-0.5 font-bold">待繳費</span>
        <span>共 {items.length} 項</span>
      </h2>
      <ul className="m-0 flex list-none flex-col p-0">
        {items.slice(0, 3).map((it) => {
          const now = clocks[it.source];
          return (
            <li key={it.key} className="flex flex-col gap-1 border-t border-warning py-2 first:border-t-0 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <div className="flex flex-wrap items-center gap-2 font-bold text-foreground">
                  {it.title}
                  <Badge>{it.badge}</Badge>
                </div>
                <p className="m-0"><DeadlineSentence deadline={it.deadline} nowMs={now} what={it.what} /></p>
              </div>
              {it.action(now)}
            </li>
          );
        })}
      </ul>
      {items.length > 3 && (
        <Link to={items.every((i) => i.source === "e") ? "/m/records?tab=courses" : "/m/records?tab=reservations"} className="mt-1 flex min-h-11 items-center justify-end underline">
          查看全部（{items.length}）
        </Link>
      )}
    </section>
  );
}
