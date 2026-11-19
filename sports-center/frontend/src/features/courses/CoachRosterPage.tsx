import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { getRoster, rollCall, rosterKey, type RosterOut } from "./courseApi";
import { sessionRangeLabel } from "./courseRules";

const asError = (e: unknown) => (e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));

const STATUS_LABEL: Record<RosterOut["members"][number]["status"], string> = {
  enrolled: "已報名",
  attended: "出席",
  absent: "缺席",
};

/** 教練的報名名單頁 `/s/schedule/:sessionId`：摘要（已報名／名額／候補）＋名單（會員編號→姓名→出缺席），不顯示其他個資。 */
export default function CoachRosterPage() {
  const id = Number(useParams().sessionId);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const valid = Number.isInteger(id) && id > 0;
  const q = useQuery({ queryKey: rosterKey(id), queryFn: () => getRoster(id), enabled: valid, retry: false, refetchOnMount: "always" });
  useEffect(() => {
    document.title = "報名名單｜運動中心";
    h1Ref.current?.focus();
  }, []);
  const qc = useQueryClient();
  const [choices, setChoices] = useState<Record<number, "attended" | "absent">>({});
  const [revoked, setRevoked] = useState<number[]>([]);
  const mutation = useMutation({
    mutationFn: (marks: { enrollment_id: number; result: "attended" | "absent" }[]) => rollCall(id, marks),
    onMutate: () => setRevoked([]),
    onSuccess: async (out) => {
      setRevoked(out.revoked_enrollment_ids);
      setChoices({});
      await qc.invalidateQueries({ queryKey: rosterKey(id) });
    },
    // 失敗（窗口已關、場次停課、報名狀態已變）後名單與 roll_call_open 都可能過期：重抓，讓畫面回到後端的現況
    onError: () => qc.invalidateQueries({ queryKey: rosterKey(id) }),
  });
  const r = q.data;
  const changes = r
    ? r.members.filter((m) => choices[m.enrollment_id] && choices[m.enrollment_id] !== m.status)
        .map((m) => ({ enrollment_id: m.enrollment_id, result: choices[m.enrollment_id] }))
    : [];
  const attended = r?.members.filter((m) => m.status === "attended").length ?? 0;
  const absent = r?.members.filter((m) => m.status === "absent").length ?? 0;
  const notFound = !valid || (q.error instanceof ApiError && q.error.code === "NOT_FOUND");

  return (
    <div className="flex w-full flex-col gap-4">
      <p className="m-0"><Link className="underline" to="/s/schedule">← 回我的課表</Link></p>
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-2xl font-bold outline-none">{r ? `${r.course_name} 報名名單` : "報名名單"}</h1>
      {valid && q.isLoading && <p className="m-0">載入中…</p>}
      {notFound && <p role="alert" className="m-0 text-destructive">找不到這個場次</p>}
      {!notFound && q.error && <p role="alert" className="m-0 text-destructive">{messageForError(asError(q.error))}</p>}
      {r && (
        <>
          <p className="m-0 text-sm text-ink-muted">{sessionRangeLabel(r.start_at, r.end_at)}｜{r.classroom_name}</p>
          {r.status === "cancelled" && (
            <p className="m-0">
              <span className="inline-block rounded-full bg-danger-tint px-2 py-0.5 text-xs font-bold text-danger-on-tint">
                {statusLabel("course_session", r.status)}
              </span>{" "}
              此場次已停課
            </p>
          )}
          <p className="m-0" aria-label="人數摘要">已報名 {r.enrolled_count}／名額 {r.seat_limit}，候補 {r.waitlist_count}</p>
          {(attended > 0 || absent > 0) && <p className="m-0" aria-label="出缺席摘要">出席 {attended}、缺席 {absent}</p>}
          {revoked.length > 0 && <p role="status" className="m-0">已撤銷違規（{revoked.length} 位）</p>}
          {mutation.error && <p role="alert" className="m-0 text-destructive">{messageForError(asError(mutation.error))}</p>}
          {r.members.length === 0 ? (
            <p className="m-0 text-muted-foreground">目前沒有已報名的會員</p>
          ) : (
            <Table aria-label="報名名單">
              <TableHeader>
                <TableRow>
                  <TableHead>會員編號</TableHead>
                  <TableHead>姓名</TableHead>
                  <TableHead>出缺席</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {r.members.map((m) => (
                  <TableRow key={m.enrollment_id}>
                    <TableCell>{m.member_no}</TableCell>
                    <TableCell>{m.name}</TableCell>
                    <TableCell>
                      {r.roll_call_open && r.status === "open" ? (
                        <span className="inline-flex gap-2" role="group" aria-label={`${m.name} 出缺席`}>
                          {(["attended", "absent"] as const).map((v) => {
                            const cur = choices[m.enrollment_id] ?? (m.status === "enrolled" ? null : m.status);
                            return (
                              <Button key={v} type="button" size="sm" variant={cur === v ? "default" : "outline"} aria-pressed={cur === v}
                                onClick={() => setChoices((c) => ({ ...c, [m.enrollment_id]: v }))}>
                                {STATUS_LABEL[v]}
                              </Button>
                            );
                          })}
                        </span>
                      ) : (
                        STATUS_LABEL[m.status]
                      )}
                      {revoked.includes(m.enrollment_id) && <span className="ml-2 text-xs text-ink-muted">已撤銷違規</span>}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
          {r.roll_call_open && r.status === "open" && r.members.length > 0 && (
            <div>
              <Button type="button" disabled={changes.length === 0 || mutation.isPending} onClick={() => mutation.mutate(changes)}>送出點名</Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
