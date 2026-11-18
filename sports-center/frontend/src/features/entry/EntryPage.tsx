import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { entryScan, exitScan, listEntryVenues, type EntryScan, type EntryVenue, type ExitScan } from "./entryApi";
import { loadServiceVenue, saveServiceVenue } from "./serviceVenue";

const NETWORK_FAILED = "連線失敗，尚未確認是否已完成";
const NETWORK_SUGGESTION = "請先查看最近結果，確認後再重送，避免重複扣次。";
const MEMBER_NO = /^M[0-9]{6}$/;
const RECENT_MAX = 5;
const KIND_LABEL: Record<EntryScan["ticket"]["kind"], string> = { single: "單次票", punch_card: "計次卡", monthly: "月票" };

type Mode = "entry" | "exit";

type Panel = {
  tone: "allow" | "deny";
  title: string;
  detail?: string;
  suggestion?: string | null;
  occupancy?: string; // 入場成功：「目前 N／M」（入場後的人數）
  note?: string; // 離場次數不足：請引導現場補票
  link?: { to: string; label: string }; // NO_VALID_TICKET／離場還差小時：連到售票頁並預填會員編號
  retry?: () => void; // 網路失敗才有；不自動重送
};
type Recent = { id: number; tone: "allow" | "deny"; text: string };

/** 入場情境的文案：`VENUE_CLOSED`、`NOT_FOUND` 與預約情境不同，在此自行處理，不改預約用的既有文案。 */
function denyCopy(err: ApiError, memberNo: string): Pick<Panel, "title" | "suggestion" | "link"> {
  if (err.code === "NOT_FOUND") {
    return { title: "查無可用的會員", suggestion: "請確認會員編號是否正確，或請會員出示 QR code。" };
  }
  if (err.code === "VENUE_CLOSED") {
    const { reason, open_time: o, close_time: c } = err.details;
    if (reason === "outside_hours") {
      const hours = typeof o === "string" && typeof c === "string" ? `（開放 ${o}–${c}）` : "";
      return {
        title: `目前不在開放時間內${hours}`,
        suggestion: typeof o === "string" && typeof c === "string" ? `本場地開放時間為 ${o}–${c}。` : null,
      };
    }
    if (reason === "maintenance") return { title: "此場地維修中，暫停開放", suggestion: null };
    if (reason === "disabled") return { title: "此場地已停用", suggestion: null };
    return { title: "此場地目前無法入場", suggestion: null };
  }
  if (err.code === "VENUE_FULL") {
    const { current, capacity } = err.details;
    const count = typeof current === "number" && typeof capacity === "number" ? `（目前 ${current}／${capacity}）` : "";
    return { title: `${messageForError(err)}${count}`, suggestion: suggestionForError(err.code, err.details) };
  }
  const base = { title: messageForError(err), suggestion: suggestionForError(err.code, err.details) };
  if (err.code === "NO_VALID_TICKET") {
    return { ...base, link: { to: `/s/tickets?member_no=${encodeURIComponent(memberNo)}`, label: "前往櫃台售票" } };
  }
  return base;
}

function stayText(minutes: number): string {
  if (minutes < 60) return "停留未滿 1 小時";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return `停留 ${h} 小時${m > 0 ? ` ${m} 分` : ""}`;
}

/** 工作人員刷卡入場／離場頁 `/s/entry`（EXPERIENCE.md 櫃台工作台「入場／離場」模式的最小版本；整合進工作台留待後續）。 */
export default function EntryPage() {
  const { logout } = useAuth();
  const [venues, setVenues] = useState<EntryVenue[] | null>(null);
  const [venuesFailed, setVenuesFailed] = useState(false);
  const [mode, setMode] = useState<Mode>("entry");
  const [venueId, setVenueId] = useState<number | null>(null);
  const [memberNo, setMemberNo] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [liveStatus, setLiveStatus] = useState("");
  const [liveAlert, setLiveAlert] = useState("");
  const [busy, setBusy] = useState(false);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const nextId = useRef(0);
  // `logout` 每次 render 都是新函式（AuthProvider），不能放進 effect 依賴，否則場地清單會重複載入
  const logoutRef = useRef(logout);
  logoutRef.current = logout;

  useEffect(() => {
    document.title = "刷卡入場／離場｜運動中心";
    h1Ref.current?.focus();
    let alive = true;
    listEntryVenues()
      .then((list) => {
        if (!alive) return;
        setVenues(list);
        const saved = loadServiceVenue();
        setVenueId(saved !== null && list.some((v) => v.id === saved) ? saved : null); // 已不在清單的記憶視為未選
      })
      .catch((err) => {
        if (!alive) return;
        if (err instanceof ApiError && err.code === "UNAUTHENTICATED") void logoutRef.current().catch(() => undefined);
        setVenuesFailed(true);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (venueId !== null) inputRef.current?.focus();
  }, [venueId, mode]); // 切換模式後焦點回到輸入欄

  /** 單一面板：每次提交先清空面板與兩個 live 容器，再整句寫入其一 */
  function clearResult() {
    setPanel(null);
    setLiveStatus("");
    setLiveAlert("");
  }

  function show(next: Panel, sentence: string, listText: string) {
    setPanel(next);
    if (next.tone === "allow") setLiveStatus(sentence);
    else setLiveAlert(sentence);
    setRecent((r) => [{ id: nextId.current++, tone: next.tone, text: listText }, ...r].slice(0, RECENT_MAX));
  }

  function chooseVenue(value: string) {
    const id = value ? Number(value) : null;
    setVenueId(id);
    saveServiceVenue(id);
    clearResult();
  }

  function chooseMode(value: string) {
    if (value !== "entry" && value !== "exit") return;
    setMode(value);
    setInputError(null);
    clearResult();
  }

  async function submitExit(vid: number, no: string) {
    const r: ExitScan = await exitScan(vid, no);
    const t = r.ticket;
    const left = t.kind === "monthly" ? "不限" : `${t.remaining_uses} 次`;
    const detail = `${r.member_name}（${r.member_no}）${r.venue_name}`;
    const now = `目前 ${r.occupancy}／${r.capacity}`;
    const stay = `${stayText(r.stay_minutes)}｜計費 ${r.billable_hours} 小時｜扣 ${r.deducted} 次｜${KIND_LABEL[t.kind]}剩餘次數 ${left}`;
    const short = r.shortfall_hours > 0;
    const title = short ? `離場完成，還差 ${r.shortfall_hours} 小時` : "離場完成";
    const note = short ? "請引導會員現場補票（到「櫃台售票」）；不影響離場。" : undefined;
    const link = short ? { to: `/s/tickets?member_no=${encodeURIComponent(no)}`, label: "前往櫃台售票" } : undefined;
    show(
      { tone: "allow", title, detail, suggestion: stay, note, occupancy: now, link },
      `${title}：${detail}。${stay}。${note ?? ""}${now}`,
      `${detail}：${title}`,
    );
  }

  async function submit(vid: number, no: string, m: Mode = mode) {
    clearResult();
    setBusy(true);
    const verb = m === "entry" ? "入場" : "離場";
    try {
      if (m === "exit") {
        await submitExit(vid, no);
        setMemberNo("");
        return;
      }
      const r = await entryScan(vid, no);
      const t = r.ticket;
      const left = t.kind === "monthly" ? "不限" : `${t.remaining_uses} 次`;
      const detail = `${r.member_name}（${r.member_no}）${r.venue_name}`;
      const now = `目前 ${r.occupancy}／${r.capacity}`;
      const ticket = `${KIND_LABEL[t.kind]}｜剩餘次數 ${left}｜到期日 ${t.end_date}`;
      show({ tone: "allow", title: "允許入場", detail, suggestion: ticket, occupancy: now }, `允許入場：${detail}。${ticket}。${now}`, `${detail}：允許入場`);
      setMemberNo("");
    } catch (err) {
      if (!(err instanceof ApiError)) {
        // fetch 失敗、逾時等：結果未知（可能已扣次），保留輸入並提供手動重送
        show(
          { tone: "deny", title: NETWORK_FAILED, suggestion: NETWORK_SUGGESTION, retry: () => void submit(vid, no, m) },
          `${NETWORK_FAILED}。${NETWORK_SUGGESTION}`,
          `${no}：${NETWORK_FAILED}`,
        );
      } else {
        if (err.code === "UNAUTHENTICATED") void logout().catch(() => undefined);
        const copy = denyCopy(err, no);
        show(
          { tone: "deny", ...copy },
          `無法${verb}：${copy.title}。${copy.suggestion ?? ""}`,
          `${no}：${copy.title}`,
        );
      }
    } finally {
      setBusy(false);
      inputRef.current?.focus();
      inputRef.current?.select();
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (venueId === null) return;
    const no = memberNo.trim().toUpperCase();
    if (!MEMBER_NO.test(no)) {
      setInputError("會員編號格式為 M 加 6 位數字");
      inputRef.current?.focus();
      return;
    }
    setInputError(null);
    void submit(venueId, no);
  }

  const noVenues = venues !== null && venues.length === 0;
  const verbLabel = mode === "entry" ? "入場" : "離場";

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 mb-4 text-xl font-bold outline-none">刷卡入場／離場</h1>

      <div className="mb-4 grid gap-1">
        <Label htmlFor="entry-venue">目前服務場地</Label>
        <select
          id="entry-venue"
          className="h-9 w-72 max-w-full rounded-md border bg-background px-2"
          value={venueId ?? ""}
          disabled={venues === null || noVenues}
          onChange={(e) => chooseVenue(e.target.value)}
        >
          <option value="">請選擇場地</option>
          {(venues ?? []).map((v) => (
            <option key={v.id} value={v.id}>{v.name}</option>
          ))}
        </select>
        {venuesFailed && <p role="alert" className="m-0 font-bold text-destructive">無法載入場地清單，請重新整理頁面。</p>}
        {noVenues && <p className="m-0 text-muted-foreground">目前沒有開放的入場制場地。</p>}
      </div>

      {/* 兩個常駐、空的 live 容器（視覺隱藏，切換模式時不卸載）；面板本身不設 role */}
      <div role="status" className="sr-only">{liveStatus}</div>
      <div role="alert" className="sr-only">{liveAlert}</div>

      <Tabs value={mode} onValueChange={chooseMode}>
        <TabsList aria-label="刷卡模式">
          <TabsTrigger value="entry">入場</TabsTrigger>
          <TabsTrigger value="exit">離場</TabsTrigger>
        </TabsList>
        <TabsContent value={mode}>
          <form role="search" aria-label={`刷卡${verbLabel}`} onSubmit={onSubmit} noValidate className="mb-4 flex flex-wrap items-start gap-3">
            <div className="grid gap-1">
              <Label htmlFor="entry-member-no">會員編號</Label>
              <Input
                id="entry-member-no"
                ref={inputRef}
                value={memberNo}
                autoComplete="off"
                className="w-72 max-w-full"
                disabled={venueId === null}
                onChange={(e) => setMemberNo(e.target.value)}
                aria-invalid={inputError ? "true" : undefined}
                aria-describedby={inputError ? "entry-no-error" : "entry-no-help"}
              />
              {inputError ? (
                <p id="entry-no-error" className="m-0 font-bold text-destructive">{inputError}</p>
              ) : (
                <p id="entry-no-help" className="m-0 text-[13px] text-muted-foreground">
                  {venueId === null ? "請先選擇服務場地" : "輸入或掃描會員 QR code（內容即會員編號），按 Enter 送出"}
                </p>
              )}
            </div>
            <Button type="submit" className="mt-[22px]" disabled={busy || venueId === null}>{busy ? "處理中…" : verbLabel}</Button>
          </form>

          {panel && (
            <div
              data-testid={panel.tone === "allow" ? "scan-result-allow" : "scan-result-deny"}
              className={`mb-4 rounded-lg p-4 text-white ${panel.tone === "allow" ? "bg-success" : "bg-destructive"}`}
            >
              <p className="m-0 text-2xl font-bold">{panel.title}</p>
              {panel.detail && <p className="m-0 mt-1">{panel.detail}</p>}
              {panel.suggestion && <p className="m-0 mt-1">{panel.suggestion}</p>}
              {panel.note && <p className="m-0 mt-1">{panel.note}</p>}
              {panel.occupancy && <p className="m-0 mt-1 text-lg font-bold">{panel.occupancy}</p>}
              {panel.link && (
                <p className="m-0 mt-1">
                  <Link to={panel.link.to} className="font-bold text-white underline">{panel.link.label}</Link>
                </p>
              )}
              {panel.retry && (
                <Button type="button" variant="outline" className="mt-3 text-foreground" onClick={panel.retry} disabled={busy}>重送</Button>
              )}
            </div>
          )}
        </TabsContent>
      </Tabs>

      {recent.length > 0 && (
        <section aria-labelledby="entry-recent">
          <h2 id="entry-recent" className="m-0 mb-2 text-base font-bold">最近結果</h2>
          <ul className="m-0 flex list-none flex-col gap-1 p-0">
            {recent.map((r) => (
              <li key={r.id} className={r.tone === "allow" ? "text-success" : "text-destructive"}>{r.text}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
