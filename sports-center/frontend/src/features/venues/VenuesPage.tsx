import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import ConfirmStatusDialog, { type StatusChange } from "./ConfirmStatusDialog";
import VenueForm from "./VenueForm";
import { VENUES_KEY, VENUE_RELATED_KEYS, listAllVenues, type VenueOut } from "./venueApi";
import { VENUE_STATUSES, distinctVenueTypes } from "./venueRules";

type Editing = { mode: "create" } | { mode: "edit"; venue: VenueOut } | null;

const BADGE: Record<VenueOut["status"], string> = {
  open: "bg-success-tint text-success-on-tint",
  maintenance: "bg-warning-tint text-warning-on-tint",
  disabled: "bg-neutral-tint text-neutral-on-tint",
};

/** 系統管理員的場地維護頁 `/s/venues`：清單（含維修中與停用）、新增／編輯、狀態切換（確認）。 */
export default function VenuesPage() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const { data, error, isLoading } = useQuery({ queryKey: VENUES_KEY, queryFn: listAllVenues, retry: false });
  const [editing, setEditing] = useState<Editing>(null);
  const [change, setChange] = useState<StatusChange | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const lastTrigger = useRef<string | null>(null);
  const types = useMemo(() => distinctVenueTypes(data ?? []), [data]);

  useEffect(() => {
    document.title = "場地維護｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  useEffect(() => {
    if (error instanceof ApiError && error.code === "UNAUTHENTICATED") void logout();
  }, [error, logout]);

  const onUnauthenticated = () => void logout().catch(() => undefined); // session 失效：清身分，RequireAuth 導回 /login

  // 不論成功或失敗都重新抓清單：失敗常是因為畫面上的資料已過期
  const refresh = () => void qc.invalidateQueries({ queryKey: VENUES_KEY });

  function saved(v: VenueOut, verb: string) {
    refresh();
    setEditing(null);
    setNotice(`已${verb}：${v.name}`);
    setTimeout(() => h1Ref.current?.focus(), 0);
  }

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-xl font-bold outline-none">場地維護</h1>
        <Button onClick={() => { setNotice(null); setEditing({ mode: "create" }); }}>新增場地</Button>
      </div>

      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>

      {editing && (
        <VenueForm
          key={editing.mode === "edit" ? `edit-${editing.venue.id}` : "create"}
          mode={editing.mode}
          venue={editing.mode === "edit" ? editing.venue : undefined}
          typeOptions={types}
          onFailed={refresh}
          onUnauthenticated={onUnauthenticated}
          onDone={(v) => saved(v, editing.mode === "create" ? "新增" : "更新")}
          onCancel={() => setEditing(null)}
        />
      )}

      {isLoading && <p>載入中…</p>}
      {error && !(error instanceof ApiError && error.code === "UNAUTHENTICATED") && (
        <p role="alert" className="text-destructive"><strong>{messageForError(error instanceof ApiError ? error : null)}</strong></p>
      )}
      {data && data.length === 0 && <p>尚無場地，請按「新增場地」。</p>}
      {data && data.length > 0 && (
        <div className="rounded-md border border-border bg-white">
          <Table>
            <caption className="sr-only">場地列表</caption>
            <TableHeader>
              <TableRow>
                <TableHead>名稱</TableHead>
                <TableHead>類型</TableHead>
                <TableHead>使用方式</TableHead>
                <TableHead>容量</TableHead>
                <TableHead>開放時間</TableHead>
                <TableHead>狀態</TableHead>
                <TableHead>操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((v) => (
                <TableRow key={v.id}>
                  <TableCell className="font-medium">{v.name}</TableCell>
                  <TableCell>{v.venue_type}</TableCell>
                  <TableCell>{statusLabel("usage_mode", v.usage_mode)}</TableCell>
                  <TableCell>{v.capacity}</TableCell>
                  <TableCell>{v.open_time}–{v.close_time}</TableCell>
                  <TableCell>
                    <span className={"inline-block rounded-full px-2 py-0.5 text-xs font-bold " + BADGE[v.status]}>
                      {statusLabel("venue_status", v.status)}
                    </span>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="outline" size="sm" aria-label={`編輯：${v.name}`} onClick={() => { setNotice(null); setEditing({ mode: "edit", venue: v }); }}>
                        編輯
                      </Button>
                      {VENUE_STATUSES.filter((s) => s !== v.status).map((s) => (
                        <Button
                          key={s}
                          id={`status-${v.id}-${s}`}
                          variant="outline"
                          size="sm"
                          className={s === "open" ? undefined : "text-destructive"}
                          aria-label={`改為${statusLabel("venue_status", s)}：${v.name}`}
                          onClick={() => {
                            setNotice(null);
                            lastTrigger.current = `status-${v.id}-${s}`;
                            setChange({ venue: v, to: s });
                          }}
                        >
                          {s === "open" ? "改為開放" : s === "maintenance" ? "改為維修中" : "停用"}
                        </Button>
                      ))}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <ConfirmStatusDialog
        change={change}
        onClose={() => setChange(null)}
        onFailed={refresh}
        onUnauthenticated={onUnauthenticated}
        onChanged={(v, cancelled) => {
          if (cancelled && cancelled.reservations.length > 0) {
            // 取消了預約：場地、空檔、預約、付款等相關快取都要更新；以 Toast 告知結果
            for (const key of VENUE_RELATED_KEYS) void qc.invalidateQueries({ queryKey: [...key] });
            setEditing(null);
            setNotice(null);
            setToast({
              id: ++toastSeq.current,
              text: `已將${v.name}改為${statusLabel("venue_status", v.status)}，取消 ${cancelled.reservations.length} 筆預約並通知會員`,
            });
            setTimeout(() => h1Ref.current?.focus(), 0);
          } else {
            for (const key of VENUE_RELATED_KEYS) void qc.invalidateQueries({ queryKey: [...key] });
            saved(v, `將狀態改為${statusLabel("venue_status", v.status)}`);
          }
          setChange(null);
        }}
        onCloseAutoFocus={(e) => {
          e.preventDefault(); // 觸發鈕在狀態改變後已不存在，找不到就回頁面標題
          const target = document.getElementById(lastTrigger.current ?? "");
          (target ?? h1Ref.current)?.focus();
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
