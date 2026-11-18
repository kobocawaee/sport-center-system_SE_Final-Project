import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import ConfirmDelistDialog from "./ConfirmDelistDialog";
import CourseForm from "./CourseForm";
import SessionsPanel from "./SessionsPanel";
import {
  CLASSROOMS_KEY, COACHES_KEY, COURSES_KEY, listClassrooms, listCoaches, listCourses, updateCourse, type CourseOut,
} from "./courseApi";

type Editing = { mode: "create" } | { mode: "edit"; course: CourseOut } | null;

const BADGE: Record<CourseOut["status"], string> = {
  active: "bg-success-tint text-success-on-tint",
  inactive: "bg-neutral-tint text-neutral-on-tint",
};

const isUnauth = (e: unknown) => e instanceof ApiError && e.code === "UNAUTHENTICATED";
const loadError = (e: unknown) => messageForError(e instanceof ApiError ? e : null);

/** 營運主管的課程頁 `/s/courses`：清單（含下架）、新增／編輯、下架（確認）與上架（直接送出）。 */
export default function CoursesPage() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const list = useQuery({ queryKey: COURSES_KEY, queryFn: listCourses, retry: false });
  const coaches = useQuery({ queryKey: COACHES_KEY, queryFn: listCoaches, retry: false });
  const classrooms = useQuery({ queryKey: CLASSROOMS_KEY, queryFn: listClassrooms, retry: false });
  const [editing, setEditing] = useState<Editing>(null);
  const [delist, setDelist] = useState<CourseOut | null>(null);
  const [sessionsOf, setSessionsOf] = useState<CourseOut | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const lastTrigger = useRef<string | null>(null);

  useEffect(() => {
    document.title = "課程設定｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  const unauthenticated = [list.error, coaches.error, classrooms.error].some(isUnauth);
  useEffect(() => {
    if (unauthenticated) void logout();
  }, [unauthenticated, logout]);

  const onUnauthenticated = () => void logout().catch(() => undefined);
  // 不論成功或失敗都重新抓清單：失敗常是因為畫面上的資料已過期
  const refresh = () => void qc.invalidateQueries({ queryKey: COURSES_KEY });

  // closeForm：新增／編輯成功才關表單；上架、下架成功不動畫面上其他列的未送出表單
  function saved(c: CourseOut, verb: string, closeForm = true) {
    refresh();
    if (closeForm) setEditing(null);
    setNotice(`已${verb}：${c.name}`);
    setTimeout(() => h1Ref.current?.focus(), 0);
  }

  async function relist(c: CourseOut) {
    setNotice(null);
    setActionError(null);
    try {
      saved(await updateCourse(c.id, { status: "active" }), "上架", false);
    } catch (err) {
      const e = err instanceof ApiError ? err : parseApiError(0, null);
      if (e.code === "UNAUTHENTICATED") return onUnauthenticated();
      setActionError(messageForError(e));
      refresh();
    }
  }

  const startEdit = (next: Editing) => {
    setNotice(null);
    setActionError(null);
    setEditing(next);
  };

  const data = list.data;
  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-xl font-bold outline-none">課程設定</h1>
        <Button onClick={() => startEdit({ mode: "create" })}>新增</Button>
      </div>

      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>
      {actionError && <p role="alert" className="mb-3 mt-0 text-destructive"><strong>{actionError}</strong></p>}

      {editing && (
        <CourseForm
          key={editing.mode === "edit" ? `edit-${editing.course.id}` : "create"}
          mode={editing.mode}
          course={editing.mode === "edit" ? editing.course : undefined}
          coaches={coaches.data ?? []}
          classrooms={classrooms.data ?? []}
          onFailed={refresh}
          onUnauthenticated={onUnauthenticated}
          onDone={(c) => saved(c, editing.mode === "create" ? "新增" : "更新")}
          onCancel={() => setEditing(null)}
        />
      )}

      {(coaches.error || classrooms.error) && !unauthenticated && (
        <p role="alert" className="text-destructive">
          <strong>教練或教室清單載入失敗，暫時無法新增或編輯課程：{loadError(coaches.error ?? classrooms.error)}</strong>
        </p>
      )}
      {list.isLoading && <p>載入中…</p>}
      {list.error && !isUnauth(list.error) && (
        <p role="alert" className="text-destructive"><strong>{loadError(list.error)}</strong></p>
      )}
      {data && data.length === 0 && <p>尚無資料，請按「新增」。</p>}
      {data && data.length > 0 && (
        <div className="rounded-md border border-border bg-white">
          <Table>
            <caption className="sr-only">課程列表</caption>
            <TableHeader>
              <TableRow>
                <TableHead>課程名稱</TableHead>
                <TableHead>教練</TableHead>
                <TableHead>教室</TableHead>
                <TableHead>名額</TableHead>
                <TableHead>價格</TableHead>
                <TableHead>狀態</TableHead>
                <TableHead>操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((c) => (
                <TableRow key={c.id}>
                  <TableCell className="font-medium">{c.name}</TableCell>
                  <TableCell>{c.coach_name}</TableCell>
                  <TableCell>{c.classroom_name}</TableCell>
                  <TableCell>{c.seat_limit}</TableCell>
                  <TableCell>NT$ {c.price}</TableCell>
                  <TableCell>
                    <span className={"inline-block rounded-full px-2 py-0.5 text-xs font-bold " + BADGE[c.status]}>
                      {statusLabel("course_status", c.status)}
                    </span>
                  </TableCell>
                  <TableCell>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="outline" size="sm" aria-label={`編輯：${c.name}`} onClick={() => startEdit({ mode: "edit", course: c })}>
                        編輯
                      </Button>
                      <Button variant="outline" size="sm" aria-label={`場次：${c.name}`} onClick={() => { setNotice(null); setActionError(null); setSessionsOf(c); }}>
                        場次
                      </Button>
                      {c.status === "active" ? (
                        <Button
                          id={`delist-${c.id}`}
                          variant="outline"
                          size="sm"
                          className="text-destructive"
                          aria-label={`下架：${c.name}`}
                          onClick={() => { setNotice(null); setActionError(null); lastTrigger.current = `delist-${c.id}`; setDelist(c); }}
                        >
                          下架
                        </Button>
                      ) : (
                        <Button variant="outline" size="sm" aria-label={`上架：${c.name}`} onClick={() => void relist(c)}>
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

      {sessionsOf && <SessionsPanel key={sessionsOf.id} course={sessionsOf} onClose={() => setSessionsOf(null)} onUnauthenticated={onUnauthenticated} />}

      <ConfirmDelistDialog
        course={delist}
        onClose={() => setDelist(null)}
        onFailed={refresh}
        onUnauthenticated={onUnauthenticated}
        onChanged={(c) => {
          saved(c, "下架", false);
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
