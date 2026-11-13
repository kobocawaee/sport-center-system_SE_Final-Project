import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { Pager, PaymentsTable } from "./PaymentsTable";
import { fetchPayments, SOURCE_LABELS, type PaymentFilters, type SourceType } from "./paymentsApi";

const MEMBER_NO = /^M[0-9]{6}$/;
const ALL = "all";

/** 員工付款查詢頁 `/s/payments`（具 view_all_payments）：篩選（會員編號、起訖日期、來源類型）＋表格＋分頁。 */
export default function StaffPaymentsPage() {
  const { logout } = useAuth();
  const h1 = useRef<HTMLHeadingElement>(null);
  const [draft, setDraft] = useState({ member: "", date_from: "", date_to: "", source_type: ALL });
  const [applied, setApplied] = useState<PaymentFilters>({});
  const [offset, setOffset] = useState(0);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "付款查詢｜運動中心";
    h1.current?.focus();
  }, []);

  const { data, error, isLoading } = useQuery({
    queryKey: ["payments", "all", applied, offset],
    queryFn: () => fetchPayments(applied, offset),
    retry: false,
    placeholderData: keepPreviousData, // 換頁或套用篩選時保留舊資料，避免表格與分頁按鈕卸載而遺失焦點
  });
  const unauthenticated = error instanceof ApiError && error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：登出後由 RequireAuth 導回登入頁
  }, [unauthenticated, logout]);

  function submit(e: FormEvent) {
    e.preventDefault();
    const member = draft.member.trim().toUpperCase();
    if (member && !MEMBER_NO.test(member)) {
      setFormError("會員編號格式為 M 加 6 位數字，例如 M000001");
      return;
    }
    if (draft.date_from && draft.date_to && draft.date_from > draft.date_to) {
      setFormError("起日不可晚於迄日");
      return;
    }
    setFormError(null);
    setOffset(0);
    setApplied({
      member,
      date_from: draft.date_from,
      date_to: draft.date_to,
      source_type: draft.source_type === ALL ? "" : (draft.source_type as SourceType),
    });
  }

  function reset() {
    setDraft({ member: "", date_from: "", date_to: "", source_type: ALL });
    setApplied({});
    setOffset(0);
    setFormError(null);
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 ref={h1} tabIndex={-1} className="m-0 text-2xl font-bold outline-none">
        付款查詢
      </h1>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3" aria-label="付款篩選">
        <div className="flex flex-col gap-1">
          <Label htmlFor="pay-member">會員編號</Label>
          <Input id="pay-member" value={draft.member} placeholder="M000001" className="w-40" onChange={(e) => setDraft({ ...draft, member: e.target.value })} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="pay-from">起日</Label>
          <Input id="pay-from" type="date" value={draft.date_from} className="w-44" onChange={(e) => setDraft({ ...draft, date_from: e.target.value })} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="pay-to">迄日</Label>
          <Input id="pay-to" type="date" value={draft.date_to} className="w-44" onChange={(e) => setDraft({ ...draft, date_to: e.target.value })} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="pay-source">來源類型</Label>
          <Select value={draft.source_type} onValueChange={(v) => setDraft({ ...draft, source_type: v })}>
            <SelectTrigger id="pay-source" className="w-40">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>全部</SelectItem>
              {(Object.keys(SOURCE_LABELS) as SourceType[]).map((s) => (
                <SelectItem key={s} value={s}>
                  {SOURCE_LABELS[s]}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <Button type="submit">查詢</Button>
        <Button type="button" variant="outline" onClick={reset}>
          清除篩選
        </Button>
      </form>
      {formError && (
        <p role="alert" className="m-0 text-destructive">
          {formError}
        </p>
      )}
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(error as ApiError)}
        </p>
      )}
      {data && data.total === 0 && (
        <div className="flex flex-col gap-1">
          <p className="m-0 font-bold">查無資料</p>
          <p className="m-0 text-muted-foreground">請放寬篩選條件，例如清除會員編號或擴大日期區間。</p>
        </div>
      )}
      {data && data.total > 0 && (
        <>
          <PaymentsTable data={data} staffView caption="付款紀錄列表" />
          <Pager data={data} onOffset={setOffset} />
        </>
      )}
    </div>
  );
}
