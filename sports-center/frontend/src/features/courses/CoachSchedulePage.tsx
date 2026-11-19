import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError } from "../../shared/errors";
import { COACH_SESSIONS_KEY, listCoachSessions } from "./courseApi";
import { sessionRangeLabel } from "./courseRules";

const asError = (e: unknown) => (e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));

/** 教練的課表頁 `/s/schedule`：只含本人授課、未停課、今天起的場次，附已報名／名額／候補人數，可進名單頁。 */
export default function CoachSchedulePage() {
  const h1Ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = "我的課表｜運動中心";
    h1Ref.current?.focus();
  }, []);
  const list = useQuery({ queryKey: COACH_SESSIONS_KEY, queryFn: listCoachSessions, retry: false, refetchOnMount: "always" });
  const sessions = list.data ?? [];

  return (
    <div className="flex w-full flex-col gap-4">
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-2xl font-bold outline-none">我的課表</h1>
      {list.isLoading && <p className="m-0">載入中…</p>}
      {list.error && <p role="alert" className="m-0 text-destructive">{messageForError(asError(list.error))}</p>}
      {list.data && sessions.length === 0 && <p className="m-0 text-muted-foreground">近期沒有您的授課場次</p>}
      {sessions.length > 0 && (
        <Table aria-label="我的授課場次">
          <TableHeader>
            <TableRow>
              <TableHead>時間</TableHead>
              <TableHead>課程</TableHead>
              <TableHead>教室</TableHead>
              <TableHead>已報名／名額</TableHead>
              <TableHead>候補</TableHead>
              <TableHead><span className="sr-only">操作</span></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {sessions.map((s) => {
              const when = sessionRangeLabel(s.start_at, s.end_at);
              return (
                <TableRow key={s.id}>
                  <TableCell>{when}</TableCell>
                  <TableCell>{s.course_name}</TableCell>
                  <TableCell>{s.classroom_name}</TableCell>
                  <TableCell>{s.enrolled_count}／{s.seat_limit}</TableCell>
                  <TableCell>{s.waitlist_count}</TableCell>
                  <TableCell>
                    <Link className="underline" to={`/s/schedule/${s.id}`} aria-label={`查看名單 ${s.course_name} ${when}`}>名單</Link>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
