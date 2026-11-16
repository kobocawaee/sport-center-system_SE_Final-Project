import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { cn } from "@/lib/utils";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { formatDateTime } from "../payments/paymentsApi";
import { fetchMyEntries, fetchMyTickets, MY_TICKETS_KEY, type MemberTicketOut } from "./memberTicketsApi";
import TicketRefundDialog, { invalidateAfterRefund, type RefundTarget } from "./TicketRefundDialog";
import TicketStatusBadge, { usesText } from "./TicketStatusBadge";

const dateText = (iso: string) => iso.replaceAll("-", "/");
const errorText = (e: unknown) => messageForError(e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));

/**
 * 「申請退費」鈕（每列都有）。能不能退一律由後端的 `refundable` 決定，前端不自己判斷日期、次數或在場；
 * 不能退時用 aria-disabled（不用 disabled，鍵盤與螢幕閱讀器仍可聚焦並讀到原因），並在同一格以可見文字說明。
 */
function RefundAction({ t, onOpen }: { t: MemberTicketOut; onOpen: (t: MemberTicketOut) => void }) {
  const hintId = `refund-hint-${t.id}`;
  return (
    <div className="flex flex-col items-start gap-1">
      <Button
        variant="outline"
        size="sm"
        aria-label={`申請退費：${t.ticket_name} 到期 ${dateText(t.end_date)}`}
        aria-disabled={!t.refundable}
        aria-describedby={t.refundable ? undefined : hintId}
        className={cn(!t.refundable && "cursor-not-allowed bg-neutral-tint text-neutral-on-tint hover:bg-neutral-tint")}
        onClick={() => t.refundable && onOpen(t)}
      >
        申請退費
      </Button>
      {!t.refundable && <span id={hintId} className="text-sm text-muted-foreground">這張票券目前無法退費</span>}
    </div>
  );
}

/** 「我的紀錄」的票券與入場分頁（Story 5.10）：票券列表與最近入場紀錄。Story 6.3 加「申請退費」。 */
export default function MyTicketsTab() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const [target, setTarget] = useState<RefundTarget | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);
  const sectionRef = useRef<HTMLHeadingElement>(null);
  const tickets = useQuery({ queryKey: MY_TICKETS_KEY, queryFn: fetchMyTickets, retry: false, refetchOnMount: "always" });
  const entries = useQuery({ queryKey: ["entries", "me"], queryFn: () => fetchMyEntries(10), retry: false, refetchOnMount: "always" });
  const unauthenticated = [tickets.error, entries.error].some((e) => e instanceof ApiError && e.code === "UNAUTHENTICATED");
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：登出後由 RequireAuth 導回登入頁
  }, [unauthenticated, logout]);

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <h2 ref={sectionRef} tabIndex={-1} className="m-0 text-lg font-bold outline-none">票券</h2>
        {tickets.isLoading && <p className="m-0">載入中…</p>}
        {tickets.error && !unauthenticated && <p role="alert" className="m-0 text-destructive">{errorText(tickets.error)}</p>}
        {tickets.data && tickets.data.length === 0 && (
          <div className="flex flex-col items-start gap-2">
            <p className="m-0 text-muted-foreground">還沒有票券</p>
            <Button asChild><Link to="/m/tickets">購買票券</Link></Button>
          </div>
        )}
        {tickets.data && tickets.data.length > 0 && (
          <Table>
            <caption className="sr-only">票券列表</caption>
            <TableHeader>
              <TableRow>
                <TableHead scope="col">票種</TableHead>
                <TableHead scope="col">剩餘次數</TableHead>
                <TableHead scope="col">啟用日</TableHead>
                <TableHead scope="col">到期日</TableHead>
                <TableHead scope="col">狀態</TableHead>
                <TableHead scope="col">操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {tickets.data.map((t) => (
                <TableRow key={t.id}>
                  <TableCell className="font-bold">{t.ticket_name}</TableCell>
                  <TableCell className="tabular-nums">{usesText(t)}</TableCell>
                  <TableCell className="tabular-nums">{dateText(t.start_date)}</TableCell>
                  <TableCell className="tabular-nums">{dateText(t.end_date)}</TableCell>
                  <TableCell><TicketStatusBadge status={t.effective_status} /></TableCell>
                  <TableCell>
                    <RefundAction t={t} onOpen={setTarget} />
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </section>

      <TicketRefundDialog
        target={target}
        onClose={() => setTarget(null)}
        onUnauthenticated={() => void logout().catch(() => undefined)}
        onCloseAutoFocus={(e) => {
          e.preventDefault(); // 該列已變「已退費」、按鈕已不可按：焦點移到票券標題
          sectionRef.current?.focus();
        }}
        onRefunded={() => {
          setTarget(null);
          invalidateAfterRefund(qc);
          setToast({ id: ++toastSeq.current, text: "已完成退費" });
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

      <section className="flex flex-col gap-3">
        <h2 className="m-0 text-lg font-bold">最近入場紀錄</h2>
        {entries.isLoading && <p className="m-0">載入中…</p>}
        {entries.error && !unauthenticated && <p role="alert" className="m-0 text-destructive">{errorText(entries.error)}</p>}
        {entries.data && entries.data.length === 0 && <p className="m-0 text-muted-foreground">尚無入場紀錄</p>}
        {entries.data && entries.data.length > 0 && (
          <Table>
            <caption className="sr-only">最近入場紀錄</caption>
            <TableHeader>
              <TableRow>
                <TableHead scope="col">場地</TableHead>
                <TableHead scope="col">入場時間</TableHead>
                <TableHead scope="col">離場時間</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {entries.data.map((e) => (
                <TableRow key={e.id}>
                  <TableCell>{e.venue_name}</TableCell>
                  <TableCell className="tabular-nums"><time dateTime={e.entry_at}>{formatDateTime(e.entry_at)}</time></TableCell>
                  <TableCell className="tabular-nums">
                    {e.exit_at ? <time dateTime={e.exit_at}>{formatDateTime(e.exit_at)}</time> : "—"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </section>
    </div>
  );
}
