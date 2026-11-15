import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import ConfirmDelistDialog from "./ConfirmDelistDialog";
import TicketTypeForm from "./TicketTypeForm";
import {
  ENTRY_VENUES_KEY, TICKET_TYPES_KEY, listEntryVenues, listTicketTypes, updateTicketType, type TicketTypeOut,
} from "./ticketTypeApi";

type Editing = { mode: "create" } | { mode: "edit"; ticket: TicketTypeOut } | null;

const BADGE: Record<TicketTypeOut["status"], string> = {
  active: "bg-success-tint text-success-on-tint",
  inactive: "bg-neutral-tint text-neutral-on-tint",
};

/** 營運主管的票種頁 `/s/ticket-types`：清單（含下架）、新增／編輯、下架（確認）與上架（直接送出）。 */
export default function TicketTypesPage() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const list = useQuery({ queryKey: TICKET_TYPES_KEY, queryFn: listTicketTypes, retry: false });
  const venues = useQuery({ queryKey: ENTRY_VENUES_KEY, queryFn: listEntryVenues, retry: false });
  const [editing, setEditing] = useState<Editing>(null);
  const [delist, setDelist] = useState<TicketTypeOut | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const lastTrigger = useRef<string | null>(null);

  useEffect(() => {
    document.title = "票種設定｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  const unauthenticated = [list.error, venues.error].some((e) => e instanceof ApiError && e.code === "UNAUTHENTICATED");
  useEffect(() => {
    if (unauthenticated) void logout();
  }, [unauthenticated, logout]);

  const onUnauthenticated = () => void logout().catch(() => undefined);
  // 不論成功或失敗都重新抓清單：失敗常是因為畫面上的資料已過期
  const refresh = () => void qc.invalidateQueries({ queryKey: TICKET_TYPES_KEY });

  // closeForm：新增／編輯成功才關表單；上架、下架成功不動畫面上其他列的未送出表單
  function saved(t: TicketTypeOut, verb: string, closeForm = true) {
    refresh();
    if (closeForm) setEditing(null);
    setNotice(`已${verb}：${t.name}`);
    setTimeout(() => h1Ref.current?.focus(), 0);
  }

  async function relist(t: TicketTypeOut) {
    setNotice(null);
    setActionError(null);
    try {
      saved(await updateTicketType(t.id, { status: "active" }), "上架", false);
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") return onUnauthenticated();
      setActionError(messageForError(e));
      refresh();
    }
  }

  const data = list.data;
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-xl font-bold outline-none">票種設定</h1>
        <Button onClick={() => { setNotice(null); setActionError(null); setEditing({ mode: "create" }); }}>新增</Button>
      </div>

      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>
      {actionError && <p role="alert" className="mb-3 mt-0 text-destructive"><strong>{actionError}</strong></p>}

      {editing && (
        <TicketTypeForm
          key={editing.mode === "edit" ? `edit-${editing.ticket.id}` : "create"}
          mode={editing.mode}
          ticket={editing.mode === "edit" ? editing.ticket : undefined}
          venues={venues.data ?? []}
          onFailed={refresh}
          onUnauthenticated={onUnauthenticated}
          onDone={(t) => saved(t, editing.mode === "create" ? "新增" : "更新")}
          onCancel={() => setEditing(null)}
        />
      )}

      {venues.error && !(venues.error instanceof ApiError && venues.error.code === "UNAUTHENTICATED") && (
        <p role="alert" className="text-destructive"><strong>場地清單載入失敗，暫時無法新增或編輯票種：{messageForError(venues.error instanceof ApiError ? venues.error : null)}</strong></p>
      )}
      {list.isLoading && <p>載入中…</p>}
      {list.error && !(list.error instanceof ApiError && list.error.code === "UNAUTHENTICATED") && (
        <p role="alert" className="text-destructive"><strong>{messageForError(list.error instanceof ApiError ? list.error : null)}</strong></p>
      )}
      {data && data.length === 0 && <p>尚無資料，請按「新增」。</p>}
      {data && data.length > 0 && (
        <div className="rounded-md border border-border bg-white">
          <Table>
            <caption className="sr-only">票種列表</caption>
            <TableHeader>
              <TableRow>
                <TableHead>名稱</TableHead>
                <TableHead>適用場地</TableHead>
                <TableHead>類型</TableHead>
                <TableHead>次數</TableHead>
                <TableHead>有效天數</TableHead>
                <TableHead>價格</TableHead>
                <TableHead>狀態</TableHead>
                <TableHead>操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((t) => (
                <TableRow key={t.id}>
                  <TableCell className="font-medium">{t.name}</TableCell>
                  <TableCell>{t.venue_name}</TableCell>
                  <TableCell>{statusLabel("ticket_kind", t.kind)}</TableCell>
                  <TableCell>{t.uses ?? "—"}</TableCell>
                  <TableCell>{t.valid_days}</TableCell>
                  <TableCell>NT$ {t.price}</TableCell>
                  <TableCell>
                    <span className={"inline-block rounded-full px-2 py-0.5 text-xs font-bold " + BADGE[t.status]}>
                      {statusLabel("ticket_status", t.status)}
                    </span>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="outline" size="sm" aria-label={`編輯：${t.name}`} onClick={() => { setNotice(null); setActionError(null); setEditing({ mode: "edit", ticket: t }); }}>
                        編輯
                      </Button>
                      {t.status === "active" ? (
                        <Button
                          id={`delist-${t.id}`}
                          variant="outline"
                          size="sm"
                          className="text-destructive"
                          aria-label={`下架：${t.name}`}
                          onClick={() => { setNotice(null); setActionError(null); lastTrigger.current = `delist-${t.id}`; setDelist(t); }}
                        >
                          下架
                        </Button>
                      ) : (
                        <Button variant="outline" size="sm" aria-label={`上架：${t.name}`} onClick={() => void relist(t)}>
                          上架
                        </Button>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <ConfirmDelistDialog
        ticket={delist}
        onClose={() => setDelist(null)}
        onFailed={refresh}
        onUnauthenticated={onUnauthenticated}
        onChanged={(t) => {
          saved(t, "下架", false);
          setDelist(null);
        }}
        onCloseAutoFocus={(e) => {
          e.preventDefault(); // 觸發鈕在狀態改變後已不存在，找不到就回頁面標題
          const target = document.getElementById(lastTrigger.current ?? "");
          (target ?? h1Ref.current)?.focus();
        }}
      />
    </div>
  );
}
