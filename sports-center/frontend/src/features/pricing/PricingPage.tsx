import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, messageForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import DiscountForm from "./DiscountForm";
import PriceRuleForm from "./PriceRuleForm";
import {
  DISCOUNTS_KEY, RESERVATION_VENUES_KEY, RULES_KEY, listDiscounts, listPriceRules, listReservationVenues,
} from "./pricingApi";
import { CATEGORIES, TIME_TYPES, TIME_TYPE_LABEL, discountCell, rateLabel, ruleCell, shortDate } from "./pricingRules";

type Editing = "rule" | "discount" | null;

function QueryError({ error }: { error: unknown }) {
  if (!error || (error instanceof ApiError && error.code === "UNAUTHENTICATED")) return null;
  return (
    <p role="alert" className="text-destructive"><strong>{messageForError(error instanceof ApiError ? error : null)}</strong></p>
  );
}

/** 營運主管的價格設定頁 `/s/pricing`：場地 × 時段類型的價格規則表、身分別折扣表，各附新增／設定表單。 */
export default function PricingPage() {
  const qc = useQueryClient();
  const { logout } = useAuth();
  const venues = useQuery({ queryKey: RESERVATION_VENUES_KEY, queryFn: listReservationVenues, retry: false });
  const rules = useQuery({ queryKey: RULES_KEY, queryFn: listPriceRules, retry: false });
  const discounts = useQuery({ queryKey: DISCOUNTS_KEY, queryFn: listDiscounts, retry: false });
  const [editing, setEditing] = useState<Editing>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const h1Ref = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    document.title = "價格設定｜運動中心";
    h1Ref.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  const unauthenticated = [venues.error, rules.error, discounts.error].some(
    (e) => e instanceof ApiError && e.code === "UNAUTHENTICATED",
  );
  useEffect(() => {
    if (unauthenticated) void logout();
  }, [unauthenticated, logout]);

  const onUnauthenticated = () => void logout().catch(() => undefined);
  // 不論成功或失敗都重新抓：失敗常是因為畫面上的資料已過期
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: RULES_KEY });
    void qc.invalidateQueries({ queryKey: DISCOUNTS_KEY });
  };

  function saved(message: string) {
    refresh();
    setEditing(null);
    setNotice(message);
    setTimeout(() => h1Ref.current?.focus(), 0);
  }

  const venueList = venues.data ?? [];
  const nameOf = (id: number) => venueList.find((x) => x.id === id)?.name ?? `場地 ${id}`;

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="mb-4 mt-0 text-xl font-bold outline-none">價格設定</h1>
      <p role="status" className="m-0 mb-3 min-h-5 text-success-on-tint">{notice}</p>
      <p className="m-0 mb-4 text-sm text-muted-foreground">價格規則表只列出開放中的預約制場地；維護中或停用的場地不會顯示。</p>

      <section aria-labelledby="rules-heading" className="mb-8">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 id="rules-heading" className="m-0 text-lg font-bold">價格規則</h2>
          <Button onClick={() => { setNotice(null); setEditing("rule"); }}>新增價格規則</Button>
        </div>
        {editing === "rule" && (
          <PriceRuleForm
            venues={venueList}
            onFailed={refresh}
            onUnauthenticated={onUnauthenticated}
            onDone={(r) => saved(`已新增價格規則：${nameOf(r.venue_id)}・${TIME_TYPE_LABEL[r.time_type]}・NT$ ${r.price}（${shortDate(r.effective_date)} 起）`)}
            onCancel={() => setEditing(null)}
          />
        )}
        {(venues.isLoading || rules.isLoading) && <p>載入中…</p>}
        <QueryError error={venues.error ?? rules.error} />
        {venues.data && rules.data && venueList.length === 0 && <p>尚無預約制場地，請先到「場地維護」新增。</p>}
        {venues.data && rules.data && venueList.length > 0 && (
          <div className="rounded-md border border-border bg-white">
            <Table>
              <caption className="sr-only">價格規則（場地 × 時段類型）</caption>
              <TableHeader>
                <TableRow>
                  <TableHead>場地</TableHead>
                  {TIME_TYPES.map((t) => (
                    <TableHead key={t}>{TIME_TYPE_LABEL[t]}（每小時）</TableHead>
                  ))}
                </TableRow>
              </TableHeader>
              <TableBody>
                {venueList.map((x) => (
                  <TableRow key={x.id}>
                    <TableCell className="font-medium">{x.name}</TableCell>
                    {TIME_TYPES.map((t) => {
                      const { current, scheduled } = ruleCell(rules.data, x.id, t);
                      return (
                        <TableCell key={t}>
                          {current ? <span>NT$ {current.price}<span className="text-muted-foreground">（{shortDate(current.effective_date)} 起）</span></span> : <span className="text-warning-on-tint">尚未設定</span>}
                          {scheduled && <span className="block text-[13px] text-muted-foreground">{shortDate(scheduled.effective_date)} 起改為 NT$ {scheduled.price}</span>}
                        </TableCell>
                      );
                    })}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </section>

      <section aria-labelledby="discounts-heading">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 id="discounts-heading" className="m-0 text-lg font-bold">身分別折扣</h2>
          <Button onClick={() => { setNotice(null); setEditing("discount"); }}>設定折扣</Button>
        </div>
        {editing === "discount" && (
          <DiscountForm
            onFailed={refresh}
            onUnauthenticated={onUnauthenticated}
            onDone={(r) => saved(`已設定折扣：${statusLabel("member_category", r.category)} ${rateLabel(r.rate)}（${r.effective_date} 起）`)}
            onCancel={() => setEditing(null)}
          />
        )}
        {discounts.isLoading && <p>載入中…</p>}
        <QueryError error={discounts.error} />
        {discounts.data && (
          <div className="rounded-md border border-border bg-white">
            <Table>
              <caption className="sr-only">身分別折扣</caption>
              <TableHeader>
                <TableRow>
                  <TableHead>身分別</TableHead>
                  <TableHead>目前折扣</TableHead>
                  <TableHead>待生效</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {CATEGORIES.map((c) => {
                  const { current, scheduled } = discountCell(discounts.data, c);
                  return (
                    <TableRow key={c}>
                      <TableCell className="font-medium">{statusLabel("member_category", c)}</TableCell>
                      <TableCell>{current ? rateLabel(current.rate) : "—"}</TableCell>
                      <TableCell>{scheduled ? `${scheduled.effective_date} 起 ${rateLabel(scheduled.rate)}` : "—"}</TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </div>
        )}
      </section>
    </div>
  );
}
