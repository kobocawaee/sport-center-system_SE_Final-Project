import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { fetchQuote, newKey, sellTicket, type TicketQuote } from "./counterSaleApi";
import { listActiveTicketTypes, type TicketTypeOut } from "./ticketShopApi";

const NETWORK_FAILED = "連線失敗，尚未確認是否已完成";
const NETWORK_SUGGESTION = "請先到付款查詢確認是否已收款，確認後再重送，避免重複售票。";
const RECENT_MAX = 5;
const money = (n: number) => `NT$ ${n.toLocaleString("zh-TW")}`;

type Panel = {
  tone: "allow" | "deny";
  title: string;
  detail?: string;
  suggestion?: string | null;
  register?: boolean; // 找不到會員：連到代註冊
  retry?: () => void; // 網路失敗才有；不自動重送
};
type Recent = { id: number; tone: "allow" | "deny"; text: string };
type Option = { type: TicketTypeOut; quote?: TicketQuote; error?: string };
type Found = { memberNo: string; name: string; category: string; options: Option[] };

const KIND_LABEL: Record<TicketTypeOut["kind"], string> = { single: "單次票", punch_card: "計次卡", monthly: "月票" };
const asError = (e: unknown) => (e instanceof ApiError ? e : null);

/** 櫃台售票頁 `/s/tickets`（EXPERIENCE.md 櫃台工作台「售票」模式的最小版本）。 */
export default function CounterSalePage() {
  const { logout } = useAuth();
  const [params] = useSearchParams();
  const [memberNo, setMemberNo] = useState(params.get("member_no") ?? "");
  const [inputError, setInputError] = useState<string | null>(null);
  const [found, setFound] = useState<Found | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [liveStatus, setLiveStatus] = useState("");
  const [liveAlert, setLiveAlert] = useState("");
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  // 冪等鍵依（會員編號，票種）保存：連點、網路失敗後重送（含重新查詢再選同票種）都帶同一個 key；該筆成功後才換新
  const keysRef = useRef(new Map<string, string>());
  function keyFor(memberNo: string, ticketTypeId: number): string {
    const id = `${memberNo}:${ticketTypeId}`;
    let key = keysRef.current.get(id);
    if (!key) {
      key = newKey();
      keysRef.current.set(id, key);
    }
    return key;
  }
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const seq = useRef(0);
  const nextId = useRef(0);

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

  function showError(err: unknown, retry: (() => void) | undefined, subject: string) {
    const apiErr = asError(err);
    if (!apiErr) {
      show({ tone: "deny", title: NETWORK_FAILED, suggestion: NETWORK_SUGGESTION, retry }, `${NETWORK_FAILED}。${NETWORK_SUGGESTION}`, `${subject}：${NETWORK_FAILED}`);
      return;
    }
    if (apiErr.code === "UNAUTHENTICATED") void logout().catch(() => undefined);
    const notFound = apiErr.code === "NOT_FOUND";
    // EXPERIENCE.md：查無會員的標題為「查無可用的會員」，售票情境的建議行為「請先代為註冊」並附連結
    const message = notFound ? "查無可用的會員" : messageForError(apiErr);
    const suggestion = notFound ? "請先代為註冊" : suggestionForError(apiErr.code, apiErr.details);
    show({ tone: "deny", title: message, suggestion, register: notFound }, `無法售票：${message}。${suggestion ?? ""}`, `${subject}：${message}`);
  }

  async function lookup(raw: string) {
    const mine = ++seq.current;
    clearResult();
    setFound(null);
    setSelected(null);
    busyRef.current = true;
    setBusy(true);
    try {
      const types = await listActiveTicketTypes();
      if (mine !== seq.current) return;
      if (types.length === 0) {
        show({ tone: "deny", title: "目前沒有上架的票券" }, "目前沒有上架的票券", `查詢 ${raw}：目前沒有上架的票券`);
        return;
      }
      // 每個票種各取一次報價（會員資料與折後金額都來自後端）
      const settled = await Promise.allSettled(types.map((t) => fetchQuote(raw, t.id)));
      if (mine !== seq.current) return;
      const first = settled.find((s): s is PromiseFulfilledResult<TicketQuote> => s.status === "fulfilled");
      if (!first) {
        showError((settled[0] as PromiseRejectedResult).reason, () => void lookup(raw), `查詢 ${raw}`);
        return;
      }
      setFound({
        memberNo: first.value.member_no,
        name: first.value.member_name,
        category: first.value.member_category,
        options: types.map((t, i) => {
          const s = settled[i];
          return s.status === "fulfilled"
            ? { type: t, quote: s.value }
            : { type: t, error: messageForError(asError(s.reason) ?? new ApiError("INTERNAL_ERROR", 0)) };
        }),
      });
    } catch (err) {
      if (mine === seq.current) showError(err, () => void lookup(raw), `查詢 ${raw}`);
    } finally {
      if (mine === seq.current) {
        busyRef.current = false;
        setBusy(false);
      }
    }
  }

  useEffect(() => {
    document.title = "櫃台售票｜運動中心";
    const preset = (params.get("member_no") ?? "").trim();
    if (preset) void lookup(preset);
    else h1Ref.current?.focus();
    // 只在進頁時依網址預填查詢一次
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const raw = memberNo.trim();
    if (!raw) {
      setInputError("請輸入會員編號");
      inputRef.current?.focus();
      return;
    }
    setInputError(null);
    void lookup(raw);
  }

  async function confirm(f: Found, o: Option, key: string) {
    if (!o.quote || busyRef.current) return;
    busyRef.current = true;
    clearResult();
    setBusy(true);
    const subject = `${f.name} ${o.type.name}`;
    try {
      const sale = await sellTicket(f.memberNo, o.type.id, key);
      show(
        { tone: "allow", title: `已收款 ${money(sale.amount)}`, detail: `${sale.member_name}（${sale.member_no}）${sale.item_name}` },
        `已收款 ${money(sale.amount)}：${subject}`,
        `${subject}：已收款 ${money(sale.amount)}`,
      );
      setFound(null);
      setSelected(null);
      setMemberNo("");
      keysRef.current.delete(`${f.memberNo}:${o.type.id}`);
    } catch (err) {
      showError(err, () => void confirm(f, o, key), subject);
    } finally {
      busyRef.current = false;
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  const option = found?.options.find((o) => o.type.id === selected);

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 mb-4 text-xl font-bold outline-none">櫃台售票</h1>

      <form role="search" aria-label="櫃台售票查詢" onSubmit={onSubmit} noValidate className="mb-4 flex flex-wrap items-start gap-3">
        <div className="grid gap-1">
          <Label htmlFor="sale-member-no">會員編號</Label>
          <Input
            id="sale-member-no"
            ref={inputRef}
            value={memberNo}
            autoComplete="off"
            className="w-72 max-w-full"
            onChange={(e) => setMemberNo(e.target.value)}
            aria-invalid={inputError ? "true" : undefined}
            aria-describedby={inputError ? "sale-no-error" : "sale-no-help"}
          />
          {inputError ? (
            <p id="sale-no-error" className="m-0 font-bold text-destructive">{inputError}</p>
          ) : (
            <p id="sale-no-help" className="m-0 text-[13px] text-muted-foreground">輸入或掃描會員 QR code（內容即會員編號）</p>
          )}
        </div>
        <Button type="submit" className="mt-[22px]" disabled={busy}>{busy ? "處理中…" : "查詢"}</Button>
      </form>

      <div role="status" className="sr-only">{liveStatus}</div>
      <div role="alert" className="sr-only">{liveAlert}</div>

      {panel && (
        <div
          data-testid={panel.tone === "allow" ? "sale-result-allow" : "sale-result-deny"}
          className={`mb-4 rounded-lg p-4 text-white ${panel.tone === "allow" ? "bg-success" : "bg-destructive"}`}
        >
          <p className="m-0 text-2xl font-bold">{panel.title}</p>
          {panel.detail && <p className="m-0 mt-1">{panel.detail}</p>}
          {panel.suggestion && <p className="m-0 mt-1">{panel.suggestion}</p>}
          {panel.register && (
            <p className="m-0 mt-2"><Link to="/s/members" className="text-white underline">前往代註冊</Link></p>
          )}
          {panel.retry && (
            <Button type="button" variant="outline" className="mt-3 text-foreground" onClick={panel.retry} disabled={busy}>重送</Button>
          )}
        </div>
      )}

      {found && (
        <section aria-labelledby="sale-member" className="mb-4">
          <h2 id="sale-member" className="m-0 mb-2 text-base font-bold">
            {found.name}（{found.memberNo}）<span className="ml-2 text-sm font-normal">身分別：{statusLabel("member_category", found.category)}</span>
          </h2>
          <fieldset className="m-0 mb-3 grid gap-2 border-0 p-0">
            <legend className="mb-1 font-bold">選擇票種</legend>
            {found.options.map((o) => (
              <label key={o.type.id} className="flex flex-wrap items-center gap-3 rounded-md border p-3">
                <input
                  type="radio"
                  name="sale-ticket-type"
                  checked={selected === o.type.id}
                  disabled={busy || !o.quote}
                  onChange={() => {
                    setSelected(o.type.id);
                    clearResult();
                  }}
                />
                <span className="font-bold">{o.type.name}</span>
                <span className="text-muted-foreground">{KIND_LABEL[o.type.kind]}｜{o.type.venue_name}</span>
                {o.quote ? (
                  <span className="ml-auto">
                    {o.quote.amount < o.type.price && (
                      <s className="mr-2 text-muted-foreground"><span className="sr-only">原價 </span>{money(o.type.price)}</s>
                    )}
                    <strong><span className="sr-only">折後金額 </span>{money(o.quote.amount)}</strong>
                  </span>
                ) : (
                  <span className="ml-auto text-destructive">{o.error}</span>
                )}
              </label>
            ))}
          </fieldset>
          <Button type="button" disabled={busy || !option?.quote} onClick={() => option && void confirm(found, option, keyFor(found.memberNo, option.type.id))}>
            {busy ? "處理中…" : option?.quote ? `確認收款 ${money(option.quote.amount)}` : "確認收款"}
          </Button>
        </section>
      )}

      {recent.length > 0 && (
        <section aria-labelledby="sale-recent">
          <h2 id="sale-recent" className="m-0 mb-2 text-base font-bold">最近結果</h2>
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
