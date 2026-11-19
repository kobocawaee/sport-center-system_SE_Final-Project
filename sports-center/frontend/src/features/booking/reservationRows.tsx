import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { formatDeadline, mmddWeekday, remainingLabel } from "./bookingRules";
import { listMyReservations, MY_RESERVATIONS_KEY, type MyReservationOut } from "./bookingApi";

export const RESERVATIONS_RETURN_TO = "/m/records?tab=reservations";

/** 本人預約（分頁與首頁共用同一個 query key）。`nowMs()`＝系統（伺服器）現在：以最新 server_now 與取得當下瀏覽器時間的時差推算。 */
export function useMyReservations(enabled = true) {
  const { logout } = useAuth();
  const q = useQuery({
    queryKey: MY_RESERVATIONS_KEY,
    queryFn: listMyReservations,
    enabled,
    retry: false,
    refetchOnMount: "always",
  });
  // 剩餘時間不逐秒倒數，每 30 秒重算一次（與 VenueBookingPage 同法），頁面開著時期限跨過也會更新
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setTick((n) => n + 1), 30_000);
    return () => clearInterval(t);
  }, []);
  const unauthenticated = q.error instanceof ApiError && q.error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：登出後由 RequireAuth 導回登入頁
  }, [unauthenticated, logout]);
  const serverNow = q.data?.find((r) => r.server_now)?.server_now;
  const offsetMs = serverNow ? new Date(serverNow).getTime() - q.dataUpdatedAt : 0;
  // 待繳費列判定為已逾期後重新取得清單，狀態以後端為準（EXPERIENCE.md L365）；每筆逾期列只觸發一次，避免無限重查
  const refetched = useRef(new Set<number>());
  const { data, dataUpdatedAt, refetch } = q;
  useEffect(() => {
    if (!data) return;
    const now = Date.now() + offsetMs;
    const due = data.filter(
      (r) => r.status === "pending_payment" && r.payment_deadline && new Date(r.payment_deadline).getTime() <= now && !refetched.current.has(r.id),
    );
    if (due.length === 0) return;
    due.forEach((r) => refetched.current.add(r.id));
    void refetch();
  }, [data, dataUpdatedAt, offsetMs, refetch, tick]);
  return { ...q, unauthenticated, nowMs: () => Date.now() + offsetMs };
}

export const payUrl = (id: number) =>
  `/pay?source_type=reservation&target=${id}&return_to=${encodeURIComponent(RESERVATIONS_RETURN_TO)}`;

export const slotText = (r: MyReservationOut) =>
  `${r.venue.name} ${mmddWeekday(r.use_date)}${r.start_at.slice(11, 16)}–${r.end_at.slice(11, 16)}`;

/** 「請於 MM/DD HH:mm 前完成繳費（剩約 N 小時）」；已逾期另附小字。 */
export function DeadlineSentence({ deadline, nowMs, what = "預約" }: { deadline: string; nowMs: number; what?: string }) {
  const rem = remainingLabel(deadline, nowMs);
  return (
    <>
      請於 <strong>{formatDeadline(deadline)}</strong> 前完成繳費（
      {rem.urgent ? <span className="rounded-full bg-danger-tint px-2 text-danger-on-tint">{rem.text}</span> : rem.text}）
      {rem.overdue && <span className="block text-sm text-ink-muted">系統將取消這筆{what}</span>}
    </>
  );
}

/** 待繳費列的動作：未逾期＝「前往付款」；已逾期＝主訊息（不聲稱已取消）。 */
export function PayAction({ r, nowMs }: { r: MyReservationOut; nowMs: number }) {
  if (r.payment_deadline && remainingLabel(r.payment_deadline, nowMs).overdue) {
    return <p className="m-0 font-bold text-destructive">已超過繳費期限，無法付款</p>;
  }
  return (
    <Button asChild size="sm">
      <Link to={payUrl(r.id)} aria-label={`前往付款：${slotText(r)}`}>前往付款</Link>
    </Button>
  );
}
