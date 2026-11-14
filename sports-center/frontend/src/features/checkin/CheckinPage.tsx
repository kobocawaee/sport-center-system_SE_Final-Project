import { useEffect, useRef, useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, hhmm, messageForError, suggestionForError } from "../../shared/errors";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { checkIn, fetchCandidates, type CheckinCandidate, type CheckinCandidates } from "./checkinApi";

const NETWORK_FAILED = "連線失敗，尚未確認是否已完成";
const NETWORK_SUGGESTION = "請先查看最近結果，確認後再重送，避免重複點交。";
const RECENT_MAX = 5;

type Panel = {
  tone: "allow" | "deny";
  title: string; // 成功大字或拒絕原因
  detail?: string;
  suggestion?: string | null;
  statusBadge?: string; // RESERVATION_NOT_CONFIRMED：目前狀態徽章文字
  retry?: () => void; // 網路失敗才有；不自動重送
};
type Recent = { id: number; tone: "allow" | "deny"; text: string };

const range = (c: CheckinCandidate) => `${hhmm(c.start_at)}–${hhmm(c.end_at)}`;

/** 工作人員點交頁 `/s/checkin`（EXPERIENCE.md 櫃台工作台「點交」模式的最小版本）。 */
export default function CheckinPage() {
  const { logout } = useAuth();
  const [memberNo, setMemberNo] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);
  const [found, setFound] = useState<CheckinCandidates | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [liveStatus, setLiveStatus] = useState("");
  const [liveAlert, setLiveAlert] = useState("");
  const [busy, setBusy] = useState(false);
  const h1Ref = useRef<HTMLHeadingElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const seq = useRef(0);
  const nextId = useRef(0);

  useEffect(() => {
    document.title = "場地點交｜運動中心";
    h1Ref.current?.focus();
  }, []);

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

  function showError(err: unknown, retry: () => void, subject: string) {
    if (!(err instanceof ApiError)) {
      // fetch 失敗、逾時等：結果未知，保留輸入並提供手動重送
      show({ tone: "deny", title: NETWORK_FAILED, suggestion: NETWORK_SUGGESTION, retry }, `${NETWORK_FAILED}。${NETWORK_SUGGESTION}`, `${subject}：${NETWORK_FAILED}`);
      return;
    }
    if (err.code === "UNAUTHENTICATED") void logout().catch(() => undefined);
    const message = messageForError(err);
    const suggestion = suggestionForError(err.code, err.details);
    const raw = err.details.reservation_status;
    const statusBadge = err.code === "RESERVATION_NOT_CONFIRMED" && typeof raw === "string" ? statusLabel("reservation", raw) : undefined;
    show(
      { tone: "deny", title: message, suggestion, statusBadge },
      `無法點交：${message}。${statusBadge ? `目前狀態：${statusBadge}。` : ""}${suggestion ?? ""}`,
      `${subject}：${message}${statusBadge ? `（${statusBadge}）` : ""}`,
    );
  }

  async function lookup(raw: string) {
    const mine = ++seq.current;
    clearResult();
    setBusy(true);
    try {
      const data = await fetchCandidates(raw);
      if (mine === seq.current) setFound(data);
    } catch (err) {
      if (mine !== seq.current) return;
      setFound(null);
      showError(err, () => void lookup(raw), `查詢 ${raw}`);
    } finally {
      if (mine === seq.current) setBusy(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const raw = memberNo.trim();
    if (!raw) {
      setInputError("請輸入會員編號");
      inputRef.current?.focus();
      return;
    }
    setInputError(null);
    setFound(null);
    void lookup(raw);
  }

  async function submitCheckin(member: CheckinCandidates["member"], c: CheckinCandidate) {
    clearResult();
    setBusy(true);
    const subject = `${member.name} ${c.venue.name} ${range(c)}`;
    try {
      await checkIn(c.id);
      show({ tone: "allow", title: "點交完成", detail: subject }, `點交完成：${subject}`, `${subject}：點交完成`);
      setFound((f) => (f ? { ...f, candidates: f.candidates.filter((x) => x.id !== c.id) } : f));
    } catch (err) {
      showError(err, () => void submitCheckin(member, c), subject);
      // 已非「已確認」（例如網路失敗後其實已點交）：該筆不可再點交，自清單移除避免重複按
      if (err instanceof ApiError && err.code === "RESERVATION_NOT_CONFIRMED") {
        setFound((f) => (f ? { ...f, candidates: f.candidates.filter((x) => x.id !== c.id) } : f));
      }
    } finally {
      setBusy(false);
      inputRef.current?.focus(); // 切換後焦點回到會員編號輸入欄
      inputRef.current?.select();
    }
  }

  return (
    <div>
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 mb-4 text-xl font-bold outline-none">場地點交</h1>

      <form role="search" aria-label="場地點交查詢" onSubmit={onSubmit} noValidate className="mb-4 flex flex-wrap items-start gap-3">
        <div className="grid gap-1">
          <Label htmlFor="checkin-member-no">會員編號</Label>
          <Input
            id="checkin-member-no"
            ref={inputRef}
            value={memberNo}
            autoComplete="off"
            className="w-72 max-w-full"
            onChange={(e) => setMemberNo(e.target.value)}
            aria-invalid={inputError ? "true" : undefined}
            aria-describedby={inputError ? "checkin-no-error" : "checkin-no-help"}
          />
          {inputError ? (
            <p id="checkin-no-error" className="m-0 font-bold text-destructive">{inputError}</p>
          ) : (
            <p id="checkin-no-help" className="m-0 text-[13px] text-muted-foreground">輸入或掃描會員 QR code（內容即會員編號）</p>
          )}
        </div>
        <Button type="submit" className="mt-[22px]" disabled={busy}>{busy ? "處理中…" : "查詢"}</Button>
      </form>

      {/* 兩個常駐、空的 live 容器（視覺隱藏）；面板本身不設 role */}
      <div role="status" className="sr-only">{liveStatus}</div>
      <div role="alert" className="sr-only">{liveAlert}</div>

      {panel && (
        <div
          data-testid={panel.tone === "allow" ? "scan-result-allow" : "scan-result-deny"}
          className={`mb-4 rounded-lg p-4 text-white ${panel.tone === "allow" ? "bg-success" : "bg-destructive"}`}
        >
          <p className="m-0 text-2xl font-bold">{panel.title}</p>
          {panel.statusBadge && (
            <p className="m-0 mt-2">
              目前狀態：<Badge variant="neutral">{panel.statusBadge}</Badge>
            </p>
          )}
          {panel.detail && <p className="m-0 mt-1">{panel.detail}</p>}
          {panel.suggestion && <p className="m-0 mt-1">{panel.suggestion}</p>}
          {panel.retry && (
            <Button type="button" variant="outline" className="mt-3 text-foreground" onClick={panel.retry} disabled={busy}>重送</Button>
          )}
        </div>
      )}

      {found && found.candidates.length > 0 && (
        <section aria-labelledby="checkin-candidates" className="mb-4">
          <h2 id="checkin-candidates" className="m-0 mb-2 text-base font-bold">{found.member.name}（{found.member.member_no}）今日已確認的預約</h2>
          <ul className="m-0 flex list-none flex-col gap-2 p-0">
            {found.candidates.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center gap-3 rounded-md border p-3">
                <span className="font-bold">{c.venue.name}</span>
                <span>{range(c)}</span>
                <span className="text-muted-foreground">可點交時間 {hhmm(c.window_start)}–{hhmm(c.window_end)}</span>
                {!c.in_window && <Badge variant="warning">目前不在可點交時間內</Badge>}
                <Button
                  type="button"
                  className="ml-auto"
                  disabled={busy}
                  aria-label={`點交：${c.venue.name} ${range(c)}`}
                  onClick={() => void submitCheckin(found.member, c)}
                >
                  點交
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {recent.length > 0 && (
        <section aria-labelledby="checkin-recent">
          <h2 id="checkin-recent" className="m-0 mb-2 text-base font-bold">最近結果</h2>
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
