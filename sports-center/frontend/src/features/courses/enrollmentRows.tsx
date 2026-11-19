import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { mmddWeekday, remainingLabel } from "../booking/bookingRules";
import { listMyEnrollments, MY_ENROLLMENTS_KEY, type MyEnrollmentOut } from "./courseApi";

export const ENROLLMENTS_RETURN_TO = "/m/records?tab=courses";

/** 本人報名（分頁與首頁共用同一個 query key）。`nowMs()`＝系統（伺服器）現在，算法同 `useMyReservations`。 */
export function useMyEnrollments(enabled = true) {
  const { logout } = useAuth();
  const q = useQuery({ queryKey: MY_ENROLLMENTS_KEY, queryFn: listMyEnrollments, enabled, retry: false, refetchOnMount: "always" });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setTick((n) => n + 1), 30_000);
    return () => clearInterval(t);
  }, []);
  const unauthenticated = q.error instanceof ApiError && q.error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined);
  }, [unauthenticated, logout]);
  const serverNow = q.data?.find((r) => r.server_now)?.server_now;
  const offsetMs = serverNow ? new Date(serverNow).getTime() - q.dataUpdatedAt : 0;
  // 待繳費列判定為已逾期後重新取得清單，以後端為準；每筆只觸發一次
  const refetched = useRef(new Set<number>());
  const { data, dataUpdatedAt, refetch } = q;
  useEffect(() => {
    if (!data) return;
    const now = Date.now() + offsetMs;
    const due = data.filter((r) => r.status === "pending_payment" && r.payment_deadline && new Date(r.payment_deadline).getTime() <= now && !refetched.current.has(r.id));
    if (due.length === 0) return;
    due.forEach((r) => refetched.current.add(r.id));
    void refetch();
  }, [data, dataUpdatedAt, offsetMs, refetch, tick]);
  return { ...q, unauthenticated, nowMs: () => Date.now() + offsetMs };
}

export const enrollPayUrl = (id: number) =>
  `/pay?source_type=enrollment&enrollment_id=${id}&return_to=${encodeURIComponent(ENROLLMENTS_RETURN_TO)}`;

/** 「瑜珈入門 11/07（六）10:00–11:00」 */
export const enrollSlotText = (r: MyEnrollmentOut) =>
  `${r.session.course_name} ${mmddWeekday(r.session.session_date)}${r.session.start_at.slice(11, 16)}–${r.session.end_at.slice(11, 16)}`;

/** 待繳費列的動作：未逾期＝「前往付款」；已逾期＝主訊息（不聲稱已取消）。 */
export function EnrollPayAction({ r, nowMs }: { r: MyEnrollmentOut; nowMs: number }) {
  if (r.payment_deadline && remainingLabel(r.payment_deadline, nowMs).overdue) {
    return <p className="m-0 font-bold text-destructive">已超過繳費期限，無法付款</p>;
  }
  return (
    <Button asChild size="sm">
      <Link to={enrollPayUrl(r.id)} aria-label={`前往付款：${enrollSlotText(r)}`}>前往付款</Link>
    </Button>
  );
}
