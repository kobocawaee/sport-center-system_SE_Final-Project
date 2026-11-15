import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { formatDateTime } from "../payments/paymentsApi";
import { fetchMyEntries, fetchMyTickets } from "./memberTicketsApi";
import TicketStatusBadge, { usesText } from "./TicketStatusBadge";

const dateText = (iso: string) => iso.replaceAll("-", "/");
const errorText = (e: unknown) => messageForError(e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));

/** 「我的紀錄」的票券與入場分頁（Story 5.10）：票券列表與最近入場紀錄。退費操作由 Epic 6 加入。 */
export default function MyTicketsTab() {
  const { logout } = useAuth();
  const tickets = useQuery({ queryKey: ["tickets", "me"], queryFn: fetchMyTickets, retry: false, refetchOnMount: "always" });
  const entries = useQuery({ queryKey: ["entries", "me"], queryFn: () => fetchMyEntries(10), retry: false, refetchOnMount: "always" });
  const unauthenticated = [tickets.error, entries.error].some((e) => e instanceof ApiError && e.code === "UNAUTHENTICATED");
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：登出後由 RequireAuth 導回登入頁
  }, [unauthenticated, logout]);

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <h2 className="m-0 text-lg font-bold">票券</h2>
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
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </section>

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
