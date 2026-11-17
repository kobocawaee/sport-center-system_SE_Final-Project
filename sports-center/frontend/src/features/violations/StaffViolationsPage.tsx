import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import RevokeViolationDialog from "./RevokeViolationDialog";
import SuspensionSummary from "./SuspensionSummary";
import { useMemberSuspension } from "./useViolationSummary";
import ViolationStatusBadge from "./ViolationStatusBadge";
import { fetchMemberViolations, formatDateTime, memberViolationsKey, REASON_LABELS, SOURCE_LABELS, VIOLATIONS_KEY, type ViolationOut } from "./violationsApi";

const MEMBER_NO = /^M[0-9]{6}$/;

/**
 * 員工違規撤銷頁 `/s/violations`（具 revoke_violation）：依會員編號查詢違規並撤銷。
 * 會員卡片的「違規撤銷」連結帶 `?member_no=` 進來並自動查詢；麵包屑「會員查詢 → 違規撤銷」。
 */
export default function StaffViolationsPage() {
  const { logout } = useAuth();
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const initial = (params.get("member_no") ?? "").trim().toUpperCase();
  const h1 = useRef<HTMLHeadingElement>(null);
  const [input, setInput] = useState(initial);
  const [memberNo, setMemberNo] = useState(MEMBER_NO.test(initial) ? initial : "");
  const [formError, setFormError] = useState<string | null>(null);
  const [target, setTarget] = useState<ViolationOut | null>(null);
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);

  useEffect(() => {
    document.title = "違規撤銷｜運動中心";
    h1.current?.focus();
  }, []);

  const { data, error, isLoading } = useQuery({
    queryKey: memberViolationsKey(memberNo),
    queryFn: () => fetchMemberViolations(memberNo),
    enabled: memberNo !== "",
    retry: false,
    refetchOnMount: "always",
  });
  const violations = data?.items;
  const summaryQuery = useMemberSuspension(data?.member?.id ?? null); // 與會員卡片共用快取；撤銷後隨 VIOLATIONS_KEY 失效
  const unauthenticated = error instanceof ApiError && error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined);
  }, [unauthenticated, logout]);

  function submit(e: FormEvent) {
    e.preventDefault();
    const no = input.trim().toUpperCase();
    if (!MEMBER_NO.test(no)) {
      setFormError("會員編號格式為 M 加 6 位數字，例如 M000001");
      return;
    }
    setFormError(null);
    setMemberNo(no);
  }

  const refetch = () => void qc.invalidateQueries({ queryKey: VIOLATIONS_KEY });
  const notFound = error instanceof ApiError && error.code === "NOT_FOUND";

  return (
    <div className="flex flex-col gap-4">
      <nav aria-label="麵包屑" className="text-sm text-muted-foreground">
        <Link to="/s/members" className="text-inherit underline">會員查詢</Link>
        <span aria-hidden="true"> → </span>
        <span aria-current="page">違規撤銷</span>
      </nav>
      <h1 ref={h1} tabIndex={-1} className="m-0 text-2xl font-bold outline-none">
        違規撤銷
      </h1>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3" aria-label="查詢會員違規">
        <div className="flex flex-col gap-1">
          <Label htmlFor="violation-member">會員編號</Label>
          <Input id="violation-member" value={input} placeholder="M000001" className="w-40" onChange={(e) => setInput(e.target.value)} />
        </div>
        <Button type="submit">查詢</Button>
      </form>
      {formError && <p role="alert" className="m-0 text-destructive">{formError}</p>}
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">
          {notFound ? "查無此會員" : messageForError(error as ApiError)}
        </p>
      )}
      {data?.member && (
        <section aria-label="違規點數與停權" className="rounded-md border border-border bg-white p-3">
          <p className="m-0 mb-1 text-sm text-muted-foreground">
            {data.member.name}（{data.member.member_no}）
          </p>
          {summaryQuery.data && <SuspensionSummary summary={summaryQuery.data} />}
          {summaryQuery.isLoading && <p className="m-0 text-sm text-muted-foreground">載入點數與停權狀態…</p>}
          {summaryQuery.error && <p role="alert" className="m-0 text-sm text-destructive">無法載入違規點數與停權狀態</p>}
        </section>
      )}
      {violations && violations.length === 0 && <p className="m-0 text-muted-foreground">沒有違規紀錄</p>}
      {violations && violations.length > 0 && (
        <ul aria-label="違規紀錄列表" className="m-0 flex list-none flex-col gap-2 p-0">
          {violations.map((v) => (
            <li key={v.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border border-border bg-white p-3">
              <b>{REASON_LABELS[v.reason]}</b>
              <span>{SOURCE_LABELS[v.source_type]}</span>
              <span className="tabular-nums text-muted-foreground">{formatDateTime(v.occurred_at)}</span>
              <ViolationStatusBadge v={v} />
              {v.revoked && v.revoked_by_name && (
                <span className="text-sm text-muted-foreground">
                  撤銷人：{v.revoked_by_name}
                  {v.revoked_at ? `（${formatDateTime(v.revoked_at)}）` : ""}
                </span>
              )}
              {!v.revoked && (
                <Button
                  variant="outline"
                  size="sm"
                  className="ml-auto"
                  aria-label={`撤銷違規：${REASON_LABELS[v.reason]} ${formatDateTime(v.occurred_at)}`}
                  onClick={() => setTarget(v)}
                >
                  撤銷
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      <RevokeViolationDialog
        target={target}
        onClose={() => setTarget(null)}
        onStale={refetch}
        onUnauthenticated={() => void logout().catch(() => undefined)}
        onRevoked={() => {
          setTarget(null);
          refetch(); // 整個 ["violations"] 前綴失效：本頁清單與會員的「我的紀錄」違規分頁
          setToast({ id: ++toastSeq.current, text: "已撤銷違規" });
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
