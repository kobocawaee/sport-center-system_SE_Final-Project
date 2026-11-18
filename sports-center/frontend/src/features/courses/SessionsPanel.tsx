import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import ConfirmCancelSessionDialog from "./ConfirmCancelSessionDialog";
import { createSession, listSessions, sessionsKey, type CourseOut, type SessionOut } from "./courseApi";
import {
  conflictSessions, sessionRangeLabel, sessionServerError, toTaipeiIso, validateSession,
  type ConflictSession, type SessionErrors, type SessionValues,
} from "./courseRules";

type Props = {
  course: CourseOut;
  onClose: () => void;
  onUnauthenticated: () => void;
};

const BADGE: Record<SessionOut["status"], string> = {
  open: "bg-success-tint text-success-on-tint",
  cancelled: "bg-danger-tint text-danger-on-tint",
};

/** 單一課程的場次面板：場次清單（GET /sessions?course_id=）、排定表單（台北時間）、停課（AlertDialog）。 */
export default function SessionsPanel({ course, onClose, onUnauthenticated }: Props) {
  const qc = useQueryClient();
  const key = sessionsKey(course.id);
  const list = useQuery({ queryKey: key, queryFn: () => listSessions(course.id), retry: false });
  const [v, setV] = useState<SessionValues>({ date: "", start: "", end: "" });
  const [errors, setErrors] = useState<SessionErrors>({});
  const [formError, setFormError] = useState<{ message: string; hint: string | null } | null>(null);
  const [conflicts, setConflicts] = useState<ConflictSession[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [cancelling, setCancelling] = useState<SessionOut | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const lastTrigger = useRef<string | null>(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, [course.id]);

  const unauthenticated = list.error instanceof ApiError && list.error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) onUnauthenticated();
  }, [unauthenticated, onUnauthenticated]);

  const refresh = () => void qc.invalidateQueries({ queryKey: key });
  const set = (k: keyof SessionValues, value: string) => setV((p) => ({ ...p, [k]: value }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setFormError(null);
    setConflicts([]);
    setNotice(null);
    const errs = validateSession(v);
    setErrors(errs);
    const first = (["date", "start", "end"] as const).find((f) => errs[f]);
    if (first) return void setTimeout(() => document.getElementById(`session-${first}`)?.focus(), 0);
    setSubmitting(true);
    try {
      const saved = await createSession(course.id, { start_at: toTaipeiIso(v.date, v.start), end_at: toTaipeiIso(v.date, v.end) });
      refresh();
      setNotice(`已排定：${sessionRangeLabel(saved.start_at, saved.end_at)}`);
      setV({ date: "", start: "", end: "" });
    } catch (err) {
      const apiErr = err instanceof ApiError ? err : parseApiError(0, null);
      if (apiErr.code === "UNAUTHENTICATED") return onUnauthenticated();
      setFormError(sessionServerError(apiErr));
      setConflicts(apiErr.code === "COURSE_SCHEDULE_CONFLICT" ? conflictSessions(apiErr) : []);
      setTimeout(() => errorRef.current?.focus(), 0);
      refresh();
    } finally {
      setSubmitting(false);
    }
  }

  const data = list.data;
  const fieldError = (f: keyof SessionValues, id: string) =>
    errors[f] ? <p id={id} className="m-0 text-destructive"><strong>{errors[f]}</strong></p> : null;
  const invalid = (f: keyof SessionValues) => (errors[f] ? "true" : undefined);

  return (
    <section aria-labelledby="sessions-heading" className="mt-6 rounded-md border border-border bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <h2 id="sessions-heading" ref={headingRef} tabIndex={-1} className="m-0 text-base font-bold outline-none">
          場次：{course.name}
        </h2>
        <Button variant="outline" size="sm" onClick={onClose}>返回</Button>
      </div>
      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>

      <form onSubmit={submit} noValidate aria-label="排定場次" className="mb-4">
        {formError && (
          <div className="mb-3">
            <p ref={errorRef} role="alert" tabIndex={-1} className="m-0 text-destructive outline-none">
              <strong>{formError.message}</strong>
              {formError.hint && <span className="block text-[13px] font-normal text-muted-foreground">{formError.hint}</span>}
            </p>
            {conflicts.length > 0 && (
              <ul aria-label="衝突場次" className="m-0 mt-2 list-disc pl-5 text-sm">
                {conflicts.map((s) => (
                  <li key={`${s.id}-${s.reason}`}>
                    {s.start}{s.end && `–${s.end}`}　{s.course_name}（{s.reason === "coach" ? "教練" : "教室"}衝突）
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="grid content-start gap-1">
            <Label htmlFor="session-date">日期</Label>
            <Input id="session-date" type="date" value={v.date} onChange={(e) => set("date", e.target.value)} aria-invalid={invalid("date")} aria-describedby={errors.date ? "session-date-error" : undefined} />
            {fieldError("date", "session-date-error")}
          </div>
          <div className="grid content-start gap-1">
            <Label htmlFor="session-start">開始時間</Label>
            <Input id="session-start" type="time" value={v.start} onChange={(e) => set("start", e.target.value)} aria-invalid={invalid("start")} aria-describedby={errors.start ? "session-start-error" : undefined} />
            {fieldError("start", "session-start-error")}
          </div>
          <div className="grid content-start gap-1">
            <Label htmlFor="session-end">結束時間</Label>
            <Input id="session-end" type="time" value={v.end} onChange={(e) => set("end", e.target.value)} aria-invalid={invalid("end")} aria-describedby={errors.end ? "session-end-error" : undefined} />
            {fieldError("end", "session-end-error")}
          </div>
        </div>
        <p className="m-0 mt-2 text-[13px] text-muted-foreground">時間為台北時間；教室與教練沿用課程設定（{course.classroom_name}、{course.coach_name}）。</p>
        <div className="mt-3">
          <Button type="submit" disabled={submitting}>{submitting ? "處理中…" : "新增"}</Button>
        </div>
      </form>

      {list.isLoading && <p>載入中…</p>}
      {list.error && !unauthenticated && (
        <p role="alert" className="text-destructive"><strong>{messageForError(list.error instanceof ApiError ? list.error : null)}</strong></p>
      )}
      {data && data.length === 0 && <p className="m-0">尚無資料，請在上方排定場次並按「新增」。</p>}
      {data && data.length > 0 && (
        <div className="rounded-md border border-border">
          <Table>
            <caption className="sr-only">場次列表</caption>
            <TableHeader>
              <TableRow>
                <TableHead>時間</TableHead>
                <TableHead>教室</TableHead>
                <TableHead>教練</TableHead>
                <TableHead>狀態</TableHead>
                <TableHead>人數</TableHead>
                <TableHead>操作</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.map((s) => (
                <TableRow key={s.id}>
                  <TableCell>{sessionRangeLabel(s.start_at, s.end_at)}</TableCell>
                  <TableCell>{s.classroom_name}</TableCell>
                  <TableCell>{s.coach_name}</TableCell>
                  <TableCell>
                    <span className={"inline-block rounded-full px-2 py-0.5 text-xs font-bold " + BADGE[s.status]}>
                      {statusLabel("course_session", s.status)}
                    </span>
                  </TableCell>
                  <TableCell>已報名 {s.enrolled_count ?? 0}／候補 {s.waitlist_count ?? 0}</TableCell>
                  <TableCell>
                    {s.status === "open" && (
                      <Button
                        id={`cancel-session-${s.id}`}
                        variant="outline"
                        size="sm"
                        className="text-destructive"
                        aria-label={`停課：${sessionRangeLabel(s.start_at, s.end_at)}`}
                        onClick={() => { setNotice(null); lastTrigger.current = `cancel-session-${s.id}`; setCancelling(s); }}
                      >
                        停課
                      </Button>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <ConfirmCancelSessionDialog
        session={cancelling ? (data?.find((x) => x.id === cancelling.id) ?? cancelling) : null}
        onClose={() => setCancelling(null)}
        onFailed={refresh}
        onUnauthenticated={onUnauthenticated}
        onChanged={(s) => {
          refresh();
          setCancelling(null);
          setNotice(`已停課：${sessionRangeLabel(s.start_at, s.end_at)}`);
        }}
        onCloseAutoFocus={(e) => {
          e.preventDefault();
          (document.getElementById(lastTrigger.current ?? "") ?? headingRef.current)?.focus();
        }}
      />
    </section>
  );
}
