import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Toast, ToastDescription, ToastProvider, ToastViewport } from "@/components/ui/toast";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";
import { formatTaipei } from "../devtools/clockMath";
import { FloorMap } from "../floorMaps/FloorMap";
import {
  BOOKING_VENUES_KEY, boundsFromError, createReservation, getSlots, listBookableVenues, slotsKey,
  type ReservationOut, type SlotOut, type SlotsOut,
} from "./bookingApi";
import {
  addDays, capCheck, clickCell, estimateDeadline, formatDeadline, hh, hourOf, mmdd, mmddWeekday, remainingLabel, rowRange,
  type ClickEffect, type Selection,
} from "./bookingRules";

const NOT_CONTIGUOUS = "一次只能預約連續時段，請先送出這段，再預約下一段";
const ONLY_ENDS = "只能從兩端取消已選格，以維持連續";
const NO_OPEN = "這一天沒有開放的時段";
const ALL_BOOKED = "這一天的時段都已被預約";
const ALL_ENDED = "今天的時段都已結束"; // 下方固定接「請改選其他使用日」
const EXTRA_DISABLED_DAYS = 5; // 窗口外仍畫出幾顆停用的日期鈕（EXPERIENCE.md：窗口外為停用態）

const focusRing = "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";

function browserToday(): string {
  return formatTaipei(new Date()).slice(0, 10);
}

/** 會員的場地空檔頁 `/m/venues`：場地類型分頁、使用日選擇器、場地×小時格、預約摘要與送出（建立待繳費預約，付款在 Story 4.7）。 */
export default function VenueBookingPage() {
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const venuesQ = useQuery({ queryKey: BOOKING_VENUES_KEY, queryFn: listBookableVenues, retry: false });
  const [typeSel, setTypeSel] = useState<string | null>(null);
  const [useDate, setUseDate] = useState<string | null>(null);
  const [bounds, setBounds] = useState<{ today: string; windowDays: number } | null>(null);
  const [sel, setSel] = useState<Selection>(null);
  const [hint, setHint] = useState<ClickEffect>("none");
  const [toast, setToast] = useState<{ id: number; text: string } | null>(null);
  const toastSeq = useRef(0);
  const [focus, setFocus] = useState({ r: 0, c: 0 });
  const [done, setDone] = useState<{ res: ReservationOut; offsetMs: number } | null>(null); // offset＝伺服器時間－瀏覽器時間
  const [submitError, setSubmitError] = useState<{ message: string; hint: string | null } | null>(null);
  const [, setTick] = useState(0);
  const qc = useQueryClient();
  const doneRef = useRef<HTMLSpanElement>(null);
  const cellRefs = useRef(new Map<string, HTMLDivElement>());

  useEffect(() => {
    const t = setInterval(() => setTick((n) => n + 1), 30_000); // 剩餘時間不逐秒倒數，每 30 秒重算
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (done) doneRef.current?.focus();
  }, [done]);

  useEffect(() => {
    document.title = "預約場地｜運動中心";
    h1Ref.current?.focus();
  }, []);

  const venues = venuesQ.data ?? [];
  const types = useMemo(() => {
    const seen = new Set<string>();
    const out: string[] = [];
    for (const v of venuesQ.data ?? []) {
      const k = v.venue_type.toLowerCase();
      if (!seen.has(k)) {
        seen.add(k);
        out.push(v.venue_type);
      }
    }
    return out;
  }, [venuesQ.data]);
  const activeType = types.find((t) => t === typeSel) ?? types[0];
  const typeVenues = venues.filter((v) => activeType && v.venue_type.toLowerCase() === activeType.toLowerCase());
  const requested = useDate ?? bounds?.today ?? browserToday();

  const slotQs = useQueries({
    queries: typeVenues.map((v) => ({
      queryKey: slotsKey(v.id, requested),
      queryFn: () => getSlots(v.id, requested),
      retry: false,
    })),
  });

  // 日期選擇器的範圍取自伺服器（成功回應或 OUT_OF_WINDOW 的 details），不依賴瀏覽器時鐘與寫死的窗口
  const firstData = slotQs.find((q) => q.data)?.data;
  const windowError = slotQs.map((q) => boundsFromError(q.error)).find(Boolean) ?? null;
  const fresh = firstData ? { today: firstData.today, windowDays: firstData.window_days } : windowError;
  const freshToday = fresh?.today;
  const freshWindow = fresh?.windowDays;
  useEffect(() => {
    if (freshToday !== undefined && freshWindow !== undefined) {
      setBounds((b) => (b && b.today === freshToday && b.windowDays === freshWindow ? b : { today: freshToday, windowDays: freshWindow }));
    }
  }, [freshToday, freshWindow]);
  const errToday = windowError?.today;
  useEffect(() => {
    if (errToday) setUseDate(errToday); // 要求的日期在窗口外：改回伺服器的今天
  }, [errToday]);

  const slotsOf = (id: number): SlotsOut | undefined => slotQs[typeVenues.findIndex((v) => v.id === id)]?.data;
  const pending = slotQs.some((q) => q.isPending);
  const otherError = slotQs.map((q) => q.error).find((e) => e && !boundsFromError(e));
  const rows = rowRange(typeVenues);

  const slotAt = (venueId: number, h: number): SlotOut | undefined => slotsOf(venueId)?.slots.find((s) => hourOf(s) === h);
  const isAvailable = (venueId: number, h: number) => slotAt(venueId, h)?.status === "available";

  // 資料刷新後，選取的格若已不可預約就視為清除
  const effSel: Selection = sel && sel.hours.every((h) => isAvailable(sel.venueId, h)) ? sel : null;

  const submit = useMutation({
    mutationFn: (v: { venueId: number; startAt: string; hours: number }) => createReservation(v.venueId, v.startAt, v.hours),
    onSuccess: (r) => {
      setDone({ res: r, offsetMs: new Date(r.server_now).getTime() - Date.now() });
      setSubmitError(null);
      setSel(null);
      setHint("none");
      void qc.invalidateQueries({ queryKey: ["booking", "slots"] }); // 空檔與已預約時數刷新
    },
    onError: (e) => {
      const err = e instanceof ApiError ? e : null;
      setSubmitError({ message: messageForError(err), hint: suggestionForError(err?.code, err?.details) });
      setSel(null); // 失敗多半因時段狀態已變：清除選取並重抓最新格狀態
      void qc.invalidateQueries({ queryKey: ["booking", "slots"] });
    },
  });
  function onSubmit() {
    if (!effSel || !selData || cap?.over || submit.isPending) return;
    setSubmitError(null);
    submit.mutate({ venueId: effSel.venueId, startAt: `${requested}T${String(effSel.hours[0]).padStart(2, "0")}:00:00+08:00`, hours: effSel.hours.length });
  }
  function continueSameDay() {
    setDone(null);
    setSubmitError(null);
    setSel(null);
    setHint("none");
    cellRefs.current.get(`${focus.r}-${focus.c}`)?.focus();
  }

  function changeType(t: string) {
    setTypeSel(t);
    setSel(null);
    setSubmitError(null);
    setDone(null);
    setHint("none");
    setFocus({ r: 0, c: 0 });
  }
  function changeDate(d: string) {
    setUseDate(d);
    setSel(null);
    setSubmitError(null);
    setDone(null);
    setHint("none");
  }
  function click(venueId: number, h: number) {
    const r = clickCell(effSel, venueId, h, isAvailable(venueId, h));
    if (r.effect === "none" && r.sel === effSel) return;
    setDone(null);
    setSubmitError(null);
    setSel(r.sel);
    setHint(r.effect === "switched" || r.effect === "none" ? "none" : r.effect);
    if (r.effect === "switched") setToast({ id: ++toastSeq.current, text: `已改選 ${typeVenues.find((v) => v.id === venueId)?.name ?? ""}` });
  }
  function onKey(e: KeyboardEvent, r: number, c: number, venueId: number, h: number) {
    const move: Record<string, [number, number]> = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      click(venueId, h);
      return;
    }
    const d = move[e.key];
    if (!d) return;
    e.preventDefault();
    const nr = r + d[0];
    const nc = c + d[1];
    if (nr < 0 || nr >= rows.length || nc < 0 || nc >= typeVenues.length) return;
    setFocus({ r: nr, c: nc });
    cellRefs.current.get(`${nr}-${nc}`)?.focus();
  }

  const noVenues = venuesQ.isSuccess && types.length === 0;
  const anyAvailable = slotQs.some((q) => q.data?.slots.some((s) => s.status === "available"));
  // 「未來的已預約格」以該回應的 server_now 判斷（不用瀏覽器時間）；已過去的已預約格不算，才不會把整天已結束講成「都被預約」
  const anyFutureBooked = slotQs.some((q) => {
    const d = q.data;
    return d ? d.slots.some((s) => s.status === "booked" && new Date(s.start_at).getTime() > new Date(d.server_now).getTime()) : false;
  });
  const anyEnded = slotQs.some((q) => q.data?.slots.some((s) => s.status === "ended"));
  const loaded = !pending && slotQs.length > 0 && !otherError && !windowError;
  const empty = noVenues || (loaded && !anyAvailable);
  const emptyText = noVenues ? NO_OPEN : anyFutureBooked ? ALL_BOOKED : anyEnded ? ALL_ENDED : NO_OPEN;

  const selVenue = effSel ? typeVenues.find((v) => v.id === effSel.venueId) : undefined;
  const selData = effSel ? slotsOf(effSel.venueId) : undefined;
  const cap = effSel && selData ? capCheck(selData.booked_hours, effSel.hours.length, selData.cap_hours) : null;
  const amount = effSel ? effSel.hours.reduce((sum, h) => sum + (slotAt(effSel.venueId, h)?.amount ?? 0), 0) : 0;
  const day = requested;
  // 系統（伺服器）時間與瀏覽器時間的時差：取最新一次成功的 slots 查詢（server_now－取得當下的瀏覽器時間）。
  // slots 會在預約成功、時鐘面板快轉後重新查詢，故剩餘時間會依新系統時間立即重算；沒有 slots 資料時退回建立回應的時差
  const latest = slotQs.filter((q) => q.data).sort((a, b) => b.dataUpdatedAt - a.dataUpdatedAt)[0];
  const offsetMs = latest?.data ? new Date(latest.data.server_now).getTime() - latest.dataUpdatedAt : (done?.offsetMs ?? 0);
  // 確認步驟的預估期限（以後端建立回應為準）：以「現在的系統時間」估算
  const estDeadline =
    effSel && selData
      ? estimateDeadline(new Date(Date.now() + offsetMs).toISOString(), `${requested}T${String(effSel.hours[0]).padStart(2, "0")}:00:00+08:00`, selData.payment_deadline_hours)
      : null;
  const deadlineSentence = (iso: string, off: number) => {
    const rem = remainingLabel(iso, Date.now() + off);
    return (
      <>
        請於 <strong>{formatDeadline(iso)}</strong> 前完成繳費（{rem.text}）
        {rem.overdue && <span className="block text-sm text-ink-muted">系統將取消這筆預約</span>}
      </>
    );
  };

  const dates = bounds
    ? Array.from({ length: bounds.windowDays + 1 + EXTRA_DISABLED_DAYS }, (_, i) => ({ d: addDays(bounds.today, i), off: i > bounds.windowDays, i }))
    : [];

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="mb-4 mt-0 text-3xl font-extrabold outline-none">預約場地</h1>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start">
        <section aria-label="查空檔" className="rounded-3xl border border-border bg-white p-6 shadow-sm">
          {venuesQ.isPending ? (
            <div className="h-40 animate-pulse rounded-xl bg-neutral-tint" aria-hidden="true" />
          ) : venuesQ.isError ? (
            <p role="alert" className="text-destructive"><strong>{messageForError(venuesQ.error instanceof ApiError ? venuesQ.error : null)}</strong></p>
          ) : (
            <>
              {types.length > 0 && (
                <Tabs value={activeType} onValueChange={changeType}>
                  <TabsList aria-label="選擇場地類型">
                    {types.map((t) => (
                      <TabsTrigger key={t} value={t}>{t}</TabsTrigger>
                    ))}
                  </TabsList>
                  <TabsContent value={activeType} />
                </Tabs>
              )}
              {!noVenues && <h2 className="mb-3 mt-4 text-xl font-bold">選擇使用日</h2>}
              {noVenues ? null : bounds ? (
                <>
                  <div role="group" aria-label="選擇使用日" className="mb-2 flex gap-1.5 overflow-x-auto pb-2">
                    {dates.map(({ d, off, i }) => (
                      <button
                        key={d}
                        type="button"
                        disabled={off}
                        aria-pressed={d === requested}
                        aria-describedby={off ? "win-hint" : undefined}
                        onClick={() => changeDate(d)}
                        className={cn(
                          "min-h-14 min-w-16 shrink-0 cursor-pointer rounded-2xl border border-input bg-white px-2 text-sm leading-tight text-foreground",
                          focusRing,
                          d === requested && "border-member-primary bg-member-primary font-bold text-white",
                          off && "cursor-not-allowed border-dashed border-border bg-member-background text-ink-muted",
                        )}
                      >
                        <span className="block text-base">{mmddWeekday(d)}</span>
                        {i === 0 && <span>今天</span>}
                      </button>
                    ))}
                  </div>
                  <p id="win-hint" className="mb-4 mt-0 text-sm text-ink-muted">
                    僅開放今天至第 {bounds.windowDays} 天的使用日（共 {bounds.windowDays + 1} 個使用日）。
                  </p>
                </>
              ) : (
                <div className="mb-4 h-14 animate-pulse rounded-xl bg-neutral-tint" aria-hidden="true" />
              )}

              <h2 id="day-title" className="mb-2 mt-2 text-xl font-bold">
                {mmddWeekday(day)}{activeType ?? ""}　選擇時段
              </h2>
              <div role="status" aria-live="polite" className="mb-2 min-h-6">
                {hint === "noncontiguous" && <p className="m-0 rounded-lg bg-warning-tint px-3 py-2 text-warning-on-tint">{NOT_CONTIGUOUS}</p>}
                {hint === "middle" && <p className="m-0 rounded-lg bg-warning-tint px-3 py-2 text-warning-on-tint">{ONLY_ENDS}</p>}
              </div>

              {windowError ? null : otherError ? (
                <p role="alert" className="text-destructive"><strong>{messageForError(otherError instanceof ApiError ? otherError : null)}</strong></p>
              ) : empty ? (
                <div className="rounded-xl bg-neutral-tint p-6 text-center text-neutral-on-tint">
                  <p className="m-0 font-bold">{emptyText}</p>
                  <p className="m-0 mt-1">請改選其他使用日</p>
                </div>
              ) : pending ? (
                <div className="h-64 animate-pulse rounded-xl bg-neutral-tint" aria-hidden="true" />
              ) : (
                <>
                  <ul className="m-0 mb-3 flex list-none flex-wrap gap-x-4 gap-y-1 p-0 text-sm text-ink-muted">
                    {[
                      ["border-2 border-member-primary bg-white", "可預約（顯示您的實付金額）"],
                      ["border-2 border-member-primary bg-member-primary", "已選取"],
                      ["border-2 border-transparent bg-neutral-tint", "已預約"],
                      ["border-2 border-dashed border-input bg-member-background", "未開放"],
                      ["border-2 border-transparent bg-neutral-tint/50", "已結束"],
                    ].map(([swatch, label]) => (
                      <li key={label} className="flex items-center gap-1.5">
                        <span aria-hidden="true" className={cn("inline-block size-4 rounded", swatch)} />
                        {label}
                      </li>
                    ))}
                  </ul>
                  <div
                    role="grid"
                    aria-label="場地時段格（方向鍵移動，空白鍵或 Enter 選取）"
                    className="grid gap-1.5 overflow-x-auto p-1"
                    style={{ gridTemplateColumns: `3.5rem repeat(${typeVenues.length}, minmax(5.5rem, 1fr))` }}
                  >
                    <div role="row" className="contents">
                      <div role="columnheader" aria-label="時間" />
                      {typeVenues.map((v) => (
                        <div key={v.id} role="columnheader" className="text-center text-sm font-bold">{v.name}</div>
                      ))}
                    </div>
                    {rows.map((h, r) => (
                      <div key={h} role="row" className="contents">
                        <div role="rowheader" className="self-center text-sm text-ink-muted">{hh(h)}</div>
                        {typeVenues.map((v, c) => {
                          const s = slotAt(v.id, h);
                          const status = s?.status ?? "closed";
                          const selected = !!effSel && effSel.venueId === v.id && effSel.hours.includes(h);
                          const disabled = status !== "available";
                          const range = `${mmdd(day)} ${hh(h)}–${hh(h + 1)}`;
                          const name = selected
                            ? `${v.name}，${range}，已選取，NT$ ${s?.amount ?? 0}`
                            : status === "available"
                              ? `${v.name}，${range}，可預約，NT$ ${s?.amount ?? 0}`
                              : status === "booked"
                                ? `${v.name}，${range}，已預約`
                                : status === "ended"
                                  ? `${v.name}，${range}，已結束`
                                  : `${v.name}，${range}，未開放`;
                          return (
                            <div
                              key={v.id}
                              role="gridcell"
                              ref={(el) => {
                                if (el) cellRefs.current.set(`${r}-${c}`, el);
                                else cellRefs.current.delete(`${r}-${c}`);
                              }}
                              tabIndex={focus.r === r && focus.c === c ? 0 : -1}
                              aria-label={name}
                              aria-disabled={disabled || undefined}
                              aria-selected={status === "available" ? selected : undefined}
                              onFocus={() => setFocus({ r, c })}
                              onClick={() => click(v.id, h)}
                              onKeyDown={(e) => onKey(e, r, c, v.id, h)}
                              className={cn(
                                "flex min-h-11 items-center justify-center rounded-xl border-2 px-1 text-center text-sm",
                                focusRing,
                                selected && "cursor-pointer border-member-primary bg-member-primary font-bold text-white",
                                !selected && status === "available" && "cursor-pointer border-member-primary bg-white text-member-primary-strong",
                                status === "booked" && "border-transparent bg-neutral-tint text-neutral-on-tint",
                                status === "closed" && "border-dashed border-input bg-member-background text-ink-muted",
                                status === "ended" && "border-transparent bg-neutral-tint/50 text-ink-muted/70",
                              )}
                            >
                              {selected ? `已選 NT$ ${s?.amount ?? 0}` : status === "available" ? `NT$ ${s?.amount ?? 0}` : status === "booked" ? "已預約" : status === "ended" ? "已結束" : "未開放"}
                            </div>
                          );
                        })}
                      </div>
                    ))}
                  </div>
                </>
              )}
            </>
          )}
        </section>

        <div className="flex min-w-0 flex-col gap-6">
        <aside aria-label="預約摘要" className="rounded-3xl border border-border bg-white p-6 shadow-sm">
          <h2 className="mb-3 mt-0 text-xl font-bold">預約摘要</h2>
          {done ? (
            <div>
              <span ref={doneRef} tabIndex={-1} className="inline-block rounded-full bg-warning-tint px-3 py-1 text-sm font-bold text-warning-on-tint outline-none">待繳費</span>
              <p className="mb-1 mt-3">{done.res.venue.name}　{mmddWeekday(done.res.use_date)}{done.res.start_at.slice(11, 16)}–{done.res.end_at.slice(11, 16)}</p>
              <p className="mb-1 mt-0">實付金額 NT$ {done.res.amount_payable}</p>
              {done.res.payment_deadline && <p className="mb-3 mt-0">{deadlineSentence(done.res.payment_deadline, offsetMs)}</p>}
              {done.res.payment_deadline && remainingLabel(done.res.payment_deadline, Date.now() + offsetMs).overdue ? (
                <p role="alert" className="mb-3 mt-0 font-bold text-destructive">已超過繳費期限，無法付款</p>
              ) : (
                <Button asChild className="mb-2 w-full">
                  <Link to={`/pay?source_type=reservation&target=${done.res.id}&return_to=${encodeURIComponent("/m/records?tab=reservations")}`}>立即付款</Link>
                </Button>
              )}
              <Button type="button" variant="outline" className="w-full" onClick={continueSameDay}>繼續預約同一天</Button>
            </div>
          ) : (
            <>
          {effSel && selVenue && cap ? (
            <dl className="m-0 mb-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
              <dt className="text-ink-muted">場地</dt>
              <dd className="m-0">{selVenue.name}</dd>
              <dt className="text-ink-muted">日期與時段</dt>
              <dd className="m-0">
                {mmddWeekday(day)}{hh(effSel.hours[0])}–{hh(effSel.hours[effSel.hours.length - 1] + 1)}（{effSel.hours.length} 小時）
              </dd>
              <dt className="text-ink-muted">實付金額</dt>
              <dd className="m-0 font-bold">NT$ {amount}</dd>
              {estDeadline && (
                <>
                  <dt className="text-ink-muted">繳費期限</dt>
                  <dd className="m-0">{deadlineSentence(estDeadline, offsetMs)}</dd>
                </>
              )}
              <dt className="text-ink-muted">{selVenue.venue_type}已預約時數</dt>
              <dd className="m-0">{mmdd(day)} {selVenue.venue_type}已預約 {cap.booked} 小時／上限 {cap.cap} 小時</dd>
            </dl>
          ) : (
            <p className="mb-3 mt-0 text-ink-muted">還沒選時段。點選左邊可預約的格子，連續的整點時段可以一次選多格。</p>
          )}
          <div role="status" aria-live="polite">
            {cap?.over && selVenue && (
              <div className="mb-3 rounded-lg bg-warning-tint px-3 py-2 text-warning-on-tint">
                <b>
                  {mmdd(day)} {selVenue.venue_type}已預約 {cap.booked} 小時，本次選取 {cap.selected} 小時，合計 {cap.total} 小時，超過每日上限 {cap.cap} 小時。
                </b>
                <div>請減少選取的時段。</div>
              </div>
            )}
          </div>
          <div role="status" aria-live="polite">
            {submitError && (
              <div className="mb-3 rounded-lg bg-warning-tint px-3 py-2 text-warning-on-tint">
                <b>{submitError.message}</b>
                {submitError.hint && <div className="text-sm">{submitError.hint}</div>}
              </div>
            )}
          </div>
          <Button type="button" disabled={!effSel || !!cap?.over || submit.isPending} onClick={onSubmit} className="w-full">
            {submit.isPending ? "處理中…" : cap?.over ? "超過每日上限" : "確認預約"}
          </Button>
            </>
          )}
        </aside>
        {/* 樓層圖放在摘要下方（手機在主要內容之後），選了時段就高亮該場地 */}
        <FloorMap floor="3F" highlight={selVenue?.name} />
        </div>
      </div>
      <ToastProvider label="通知">
        {/* key 隨每次提示遞增：相同文字連續出現也會重新播報；Viewport 常駐 DOM */}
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
