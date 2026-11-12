import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { roleLabel } from "../../shared/roles";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import ConfirmDisableDialog from "./ConfirmDisableDialog";
import StaffForm from "./StaffForm";
import { STAFF_KEY, listStaff, updateStaff, type StaffOut } from "./staffApi";

type Editing = { mode: "create" } | { mode: "edit"; staff: StaffOut } | null;

/** 系統管理員的員工帳號頁 `/s/staff`：清單、新增／編輯、停用（確認）、重新啟用。 */
export default function StaffAccountsPage() {
  const qc = useQueryClient();
  const { me, logout } = useAuth();
  const { data, error, isLoading } = useQuery({ queryKey: STAFF_KEY, queryFn: listStaff, retry: false });
  const [editing, setEditing] = useState<Editing>(null);
  const [disabling, setDisabling] = useState<StaffOut | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<{ message: string; hint: string | null } | null>(null);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const returnFocusTo = useRef<"row" | "title">("row");
  const lastTrigger = useRef<string | null>(null);
  const [enablingId, setEnablingId] = useState<number | null>(null);

  useEffect(() => {
    document.title = "員工帳號｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  // 工作階段已失效（例如停用了自己）→ 登出，由 RequireAuth 導回登入頁
  useEffect(() => {
    if (error instanceof ApiError && error.code === "UNAUTHENTICATED") void logout();
  }, [error, logout]);

  // 新增、修改、停用、重新啟用不論成功或失敗都重新抓清單：失敗常是因為畫面上的資料已過期（他人先改過）
  const refresh = () => void qc.invalidateQueries({ queryKey: STAFF_KEY });

  /** `endsSession`：改到的是自己的停用或角色，伺服器端已讓目前的登入失效或失去權限，直接登出。 */
  function saved(s: StaffOut, verb: string, endsSession = false) {
    refresh();
    setEditing(null);
    if (endsSession) {
      void logout(); // RequireAuth 會導回登入頁
      return;
    }
    setNotice(`已${verb}：${s.name}`);
    setTimeout(() => h1Ref.current?.focus(), 0);
  }

  async function enable(s: StaffOut) {
    if (enablingId !== null) return; // 防連點：請求進行中不重複送出
    setEnablingId(s.id);
    setNotice(null);
    setActionError(null);
    try {
      saved(await updateStaff(s.id, { status: "active" }), "重新啟用");
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      setActionError({ message: messageForError(e), hint: suggestionForError(e.code) });
      refresh();
    } finally {
      setEnablingId(null);
    }
  }

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-xl font-bold outline-none">員工帳號</h1>
        <Button onClick={() => { setNotice(null); setEditing({ mode: "create" }); }}>新增員工</Button>
      </div>

      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>
      {actionError && (
        <p role="alert" className="mb-3 mt-0 text-destructive">
          <strong>{actionError.message}</strong>
          {actionError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{actionError.hint}</span>}
        </p>
      )}

      {editing && (
        <StaffForm
          key={editing.mode === "edit" ? `edit-${editing.staff.id}` : "create"}
          mode={editing.mode}
          staff={editing.mode === "edit" ? editing.staff : undefined}
          isSelf={editing.mode === "edit" && editing.staff.id === me?.id}
          onFailed={refresh}
          onDone={(s) =>
            saved(
              s,
              editing.mode === "create" ? "新增" : "更新",
              editing.mode === "edit" && editing.staff.id === me?.id && s.role !== editing.staff.role,
            )
          }
          onCancel={() => setEditing(null)}
        />
      )}

      {isLoading && <p>載入中…</p>}
      {error && !(error instanceof ApiError && error.code === "UNAUTHENTICATED") && (
        <p role="alert" className="text-destructive"><strong>{messageForError(error instanceof ApiError ? error : null)}</strong></p>
      )}
      {data && (
        <div className="rounded-md border border-border bg-white">
          <Table>
            <caption className="sr-only">員工列表</caption>
            <TableHeader>
              <TableRow>
                <TableHead>姓名</TableHead>
                <TableHead>員工帳號</TableHead>
                <TableHead>角色</TableHead>
                <TableHead>電話</TableHead>
                <TableHead>狀態</TableHead>
                <TableHead>操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((s) => (
                <TableRow key={s.id}>
                  <TableCell className="font-medium">{s.name}</TableCell>
                  <TableCell>{s.username}</TableCell>
                  <TableCell>{roleLabel(s.role)}</TableCell>
                  <TableCell>{s.phone}</TableCell>
                  <TableCell>
                    <span
                      className={
                        "inline-block rounded-full px-2 py-0.5 text-xs font-bold " +
                        (s.status === "active" ? "bg-success-tint text-success-on-tint" : "bg-neutral-tint text-neutral-on-tint")
                      }
                    >
                      {statusLabel("staff_status", s.status)}
                    </span>
                  </TableCell>
                  <TableCell>
                    <div className="flex gap-2">
                      <Button variant="outline" size="sm" aria-label={`編輯：${s.name}`} onClick={() => { setNotice(null); setEditing({ mode: "edit", staff: s }); }}>
                        編輯
                      </Button>
                      {s.status === "active" ? (
                        <Button
                          id={`disable-${s.id}`}
                          variant="outline"
                          size="sm"
                          className="text-destructive"
                          aria-label={`停用：${s.name}`}
                          onClick={() => {
                            setNotice(null);
                            setActionError(null);
                            returnFocusTo.current = "row";
                            lastTrigger.current = `disable-${s.id}`;
                            setDisabling(s);
                          }}
                        >
                          停用
                        </Button>
                      ) : (
                        <Button variant="outline" size="sm" aria-label={`重新啟用：${s.name}`} disabled={enablingId !== null} onClick={() => void enable(s)}>
                          重新啟用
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

      <ConfirmDisableDialog
        staff={disabling}
        isSelf={disabling !== null && disabling.id === me?.id}
        onClose={() => setDisabling(null)}
        onFailed={refresh}
        onDisabled={(s) => {
          returnFocusTo.current = "title"; // 觸發鈕已改變（變成「重新啟用」），焦點改回頁面標題並以狀態訊息播報
          saved(s, "停用", s.id === me?.id);
          setDisabling(null);
        }}
        onCloseAutoFocus={(e) => {
          e.preventDefault();
          const target = returnFocusTo.current === "row" ? document.getElementById(lastTrigger.current ?? "") : h1Ref.current;
          (target ?? h1Ref.current)?.focus();
        }}
      />
    </div>
  );
}
