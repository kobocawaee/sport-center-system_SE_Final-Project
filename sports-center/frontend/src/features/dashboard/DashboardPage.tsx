import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { OccupancySection } from "../occupancy/OccupancySection";
import { Bar } from "./Bar";
import {
  fetchFillRate, fetchRevenue, fetchUtilization, hours, money, percent, SOURCE_LABELS, type Period,
} from "./dashboardApi";

const NO_DATA = "此期間沒有資料";
const bigNumber = "text-[28px] font-bold leading-tight tabular-nums";

/** 單一區塊的查詢：失敗只影響該區塊；session 失效（401）時登出，由 RequireAuth 導回登入頁。 */
function useSection<T>(name: string, period: Period, fn: (p: Period) => Promise<T>) {
  const { logout } = useAuth();
  const q = useQuery({ queryKey: ["dashboard", name, period], queryFn: () => fn(period), retry: false });
  const unauthenticated = q.error instanceof ApiError && q.error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined);
  }, [unauthenticated, logout]);
  return q;
}

function Section({
  id, title, q, children,
}: {
  id: string;
  title: string;
  q: { isLoading: boolean; isError: boolean; refetch: () => unknown };
  children: ReactNode;
}) {
  return (
    <Card aria-labelledby={id} role="region">
      <CardTitle id={id}>{title}</CardTitle>
      {q.isLoading && <p className="m-0">載入中…</p>}
      {q.isError && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <span>此區塊載入失敗</span>
          <Button variant="outline" size="sm" onClick={() => void q.refetch()}>
            重試
          </Button>
        </div>
      )}
      {!q.isLoading && !q.isError && children}
    </Card>
  );
}

const NoData = () => <p className="m-0 text-muted-foreground">{NO_DATA}</p>;

function UtilizationSection({ period }: { period: Period }) {
  const q = useSection("utilization", period, fetchUtilization);
  const d = q.data;
  const empty = d && d.reservation_venues.every((v) => v.reserved_hours === 0) && d.entry_venues.every((v) => v.visits === 0);
  return (
    <Section id="dash-utilization" title="場地使用率" q={q}>
      {d && (
        <>
          {empty && <NoData />}
          <Table aria-label="預約制場地使用率">
            <TableHeader>
              <TableRow>
                <TableHead>預約制場地</TableHead>
                <TableHead className="text-right">預約時數</TableHead>
                <TableHead className="text-right">開放時數</TableHead>
                <TableHead>使用率</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {d.reservation_venues.map((v) => (
                <TableRow key={v.venue_id}>
                  <TableCell>{v.name}</TableCell>
                  <TableCell className="text-right tabular-nums">{hours(v.reserved_hours)}</TableCell>
                  <TableCell className="text-right tabular-nums">{hours(v.open_hours)}</TableCell>
                  <TableCell>
                    <Bar rate={v.rate} label={`${v.name}使用率`} />
                  </TableCell>
                </TableRow>
              ))}
              {d.reservation_venues.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4}>尚無預約制場地</TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
          <Table aria-label="入場制場地入場人次與尖峰在場人數">
            <TableHeader>
              <TableRow>
                <TableHead>入場制場地</TableHead>
                <TableHead className="text-right">入場人次</TableHead>
                <TableHead className="text-right">尖峰在場／容量</TableHead>
                <TableHead>尖峰占容量</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {d.entry_venues.map((v) => (
                <TableRow key={v.venue_id}>
                  <TableCell>{v.name}</TableCell>
                  <TableCell className="text-right tabular-nums">{v.visits}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {v.peak_occupancy}／{v.capacity}
                  </TableCell>
                  <TableCell>
                    <Bar rate={v.peak_rate} label={`${v.name}尖峰占容量`} />
                  </TableCell>
                </TableRow>
              ))}
              {d.entry_venues.length === 0 && (
                <TableRow>
                  <TableCell colSpan={4}>尚無入場制場地</TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </>
      )}
    </Section>
  );
}

function FillRateSection({ period }: { period: Period }) {
  const q = useSection("fill-rate", period, fetchFillRate);
  const d = q.data;
  return (
    <Section id="dash-fill-rate" title="課程滿班率" q={q}>
      {d && (
        <>
          <div>
            <div className={bigNumber} data-testid="fill-total">
              {percent(d.rate)}
            </div>
            <div className="text-muted-foreground">
              {d.rate == null ? NO_DATA : `${d.filled}／${d.seat_total} 名額（${d.session_count} 個場次）`}
            </div>
          </div>
          {d.courses.length > 0 && (
            <Table aria-label="各課程滿班率">
              <TableHeader>
                <TableRow>
                  <TableHead>課程</TableHead>
                  <TableHead className="text-right">場次</TableHead>
                  <TableHead className="text-right">有效人數／名額</TableHead>
                  <TableHead>滿班率</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {d.courses.map((c) => (
                  <TableRow key={c.course_id}>
                    <TableCell>{c.name}</TableCell>
                    <TableCell className="text-right tabular-nums">{c.session_count}</TableCell>
                    <TableCell className="text-right tabular-nums">
                      {c.filled}／{c.seat_total}
                    </TableCell>
                    <TableCell>
                      <Bar rate={c.rate} label={`${c.name}滿班率`} />
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </>
      )}
    </Section>
  );
}

function RevenueSection({ period }: { period: Period }) {
  const q = useSection("revenue", period, fetchRevenue);
  const d = q.data;
  const empty = d && d.rows.every((r) => r.payments === 0 && r.refunds === 0);
  return (
    <Section id="dash-revenue" title="營收" q={q}>
      {d && (
        <>
          <div>
            <div className={bigNumber} data-testid="revenue-total">
              {money(d.total)}
            </div>
            <div className="text-muted-foreground">總營收＝付款 − 退款</div>
          </div>
          {empty && <NoData />}
          <Table aria-label="各來源營收">
            <TableHeader>
              <TableRow>
                <TableHead>來源</TableHead>
                <TableHead className="text-right">付款</TableHead>
                <TableHead className="text-right">退款</TableHead>
                <TableHead className="text-right">營收</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {d.rows.map((r) => (
                <TableRow key={r.source_type}>
                  <TableCell>{SOURCE_LABELS[r.source_type] ?? r.source_type}</TableCell>
                  <TableCell className="text-right tabular-nums">{money(r.payments)}</TableCell>
                  <TableCell className="text-right tabular-nums">{money(r.refunds)}</TableCell>
                  <TableCell className="text-right font-bold tabular-nums">{money(r.net)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      )}
    </Section>
  );
}

/** 統計期間文字：一律顯示後端實際採用的期間（`period`），不在前端推算預設值（只給一端時後端取該日所在月份）。
 *  與營收區塊共用同一個 queryKey，不會多送請求；載入失敗時不顯示期間（各區塊自己會顯示失敗）。 */
function PeriodLine({ period }: { period: Period }) {
  const q = useQuery({ queryKey: ["dashboard", "revenue", period], queryFn: () => fetchRevenue(period), retry: false });
  if (q.isError) return null;
  const p = q.data?.period;
  return (
    <p className="m-0 text-muted-foreground">{p ? `統計期間：${p.date_from} ～ ${p.date_to}` : "統計期間：載入中…"}</p>
  );
}

/** 營運儀表板 `/s/dashboard`（view_dashboard）：期間選擇器（預設本月）＋四區塊。各區塊獨立載入、獨立失敗。 */
export default function DashboardPage() {
  const h1 = useRef<HTMLHeadingElement>(null);
  const [draft, setDraft] = useState({ from: "", to: "" });
  const [period, setPeriod] = useState<Period>({});
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "營運儀表板｜運動中心";
    h1.current?.focus();
  }, []);

  function apply(e: FormEvent) {
    e.preventDefault();
    if (draft.from && draft.to && draft.from > draft.to) {
      setFormError("起日不可晚於迄日");
      return;
    }
    setFormError(null);
    setPeriod({ from: draft.from || undefined, to: draft.to || undefined });
  }

  function reset() {
    setDraft({ from: "", to: "" });
    setFormError(null);
    setPeriod({});
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 ref={h1} tabIndex={-1} className="m-0 text-2xl font-bold outline-none">
        營運儀表板
      </h1>
      <form onSubmit={apply} aria-label="統計期間" className="flex flex-wrap items-end gap-3" noValidate>
        <div className="flex flex-col gap-1">
          <Label htmlFor="dash-from">起日</Label>
          <Input id="dash-from" type="date" value={draft.from} onChange={(e) => setDraft({ ...draft, from: e.target.value })} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="dash-to">迄日</Label>
          <Input id="dash-to" type="date" value={draft.to} onChange={(e) => setDraft({ ...draft, to: e.target.value })} />
        </div>
        <Button type="submit">套用</Button>
        <Button type="button" variant="outline" onClick={reset}>
          本月
        </Button>
      </form>
      <PeriodLine period={period} />
      {formError && (
        <p role="alert" className="m-0 text-destructive">
          {formError}
        </p>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <OccupancySection />
        <UtilizationSection period={period} />
        <FillRateSection period={period} />
        <RevenueSection period={period} />
      </div>
    </div>
  );
}
