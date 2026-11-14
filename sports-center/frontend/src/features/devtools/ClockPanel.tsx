import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { api } from "../../api/client";
import { currentFrom, formatTaipei, localInputToTaipeiIso } from "./clockMath";

const RESYNC_MS = 30_000;

type Anchor = { serverNow: string; at: number };

/**
 * demo／手動測試用的時間控制面板（僅 dev tools 啟用時顯示）。
 * 以 GET /api/dev/clock 探測：404 代表後端未啟用 dev tools，整個面板不渲染。
 */
export default function ClockPanel() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [anchor, setAnchor] = useState<Anchor | null>(null);
  const [tick, setTick] = useState(0);
  const [target, setTarget] = useState("");
  const [minutes, setMinutes] = useState("60");
  const [message, setMessage] = useState("");
  const [tickResult, setTickResult] = useState("");
  const [open, setOpen] = useState(false); // 預設收合
  const queryClient = useQueryClient();

  const sync = useCallback(async () => {
    const { data, response } = await api.GET("/api/dev/clock");
    if (response.status === 404) {
      setEnabled(false);
      return;
    }
    if (data) {
      setEnabled(true);
      setAnchor({ serverNow: data.now, at: performance.now() });
    }
  }, []);

  useEffect(() => {
    void sync();
  }, [sync]);

  useEffect(() => {
    if (!enabled) return;
    const second = setInterval(() => setTick((n) => n + 1), 1000);
    const resync = setInterval(() => void sync(), RESYNC_MS);
    return () => {
      clearInterval(second);
      clearInterval(resync);
    };
  }, [enabled, sync]);

  async function act(body: { action: "set" | "advance" | "reset"; at?: string; minutes?: number }) {
    setMessage("");
    const { data, error } = await api.POST("/api/dev/clock", { body });
    if (error || !data) {
      setMessage("操作失敗");
      return;
    }
    setAnchor({ serverNow: data.now, at: performance.now() });
    // 系統時間改變後，含 server_now／payment_deadline 的資料要重新查詢，剩餘時間才會立即以新時間重算
    void queryClient.invalidateQueries();
  }

  async function triggerTick() {
    setMessage("");
    setTickResult("");
    const { data, error } = await api.POST("/api/dev/scheduler/tick");
    if (error || !data) {
      setMessage("觸發 tick 失敗");
      return;
    }
    if (data.skipped) {
      setTickResult("tick 略過：已有其他實例執行中");
      return;
    }
    setTickResult(data.jobs.map((j) => `${j.name}：處理 ${j.processed}、失敗 ${j.failed}`).join("；"));
  }

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false); // Esc 收合
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  if (!enabled || !anchor) return null;
  void tick; // 每秒觸發重新渲染
  const shown = currentFrom(anchor.serverNow, performance.now() - anchor.at);

  // 固定於右下角；<640px 手機寬度隱藏，以免遮住底部分頁與 QR 鈕
  const dock = "fixed bottom-4 right-4 z-50 hidden sm:block";
  if (!open) {
    return (
      <div className={dock}>
        <button
          type="button"
          className="cursor-pointer rounded-md border border-input bg-white px-3 py-1 text-sm shadow-md hover:bg-accent"
          aria-expanded={false}
          aria-label="展開時間控制（開發用）"
          onClick={() => setOpen(true)}
        >
          開發用 {formatTaipei(shown).slice(11, 16)}
        </button>
      </div>
    );
  }

  return (
    <div className={dock}>
    <section
      className="max-h-[80vh] w-80 overflow-y-auto rounded-md border border-border bg-white p-4 shadow-lg [overflow-wrap:anywhere]"
      aria-label="時間控制（開發用）"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="mt-0 text-xl font-bold">時間控制（開發用）</h2>
        <button
          type="button"
          className="cursor-pointer rounded-md border border-input bg-white px-2 py-1 text-sm hover:bg-accent"
          aria-expanded
          onClick={() => setOpen(false)}
        >
          收合
        </button>
      </div>
      <p>
        系統時間：<strong>{formatTaipei(shown)}</strong>（台北）
      </p>
      <div className="my-2 flex flex-wrap gap-2">
        <input
          className="rounded-md border border-input bg-white px-2 py-1"
          type="datetime-local"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          aria-label="設定時間"
        />
        <button
          className="cursor-pointer rounded-md border border-input bg-white px-3 py-1 hover:bg-accent disabled:cursor-not-allowed disabled:border-transparent disabled:bg-neutral-tint disabled:text-neutral-on-tint"
          disabled={!target}
          onClick={() => void act({ action: "set", at: localInputToTaipeiIso(target) })}
        >
          設定
        </button>
      </div>
      <div className="my-2 flex flex-wrap gap-2">
        <input
          className="rounded-md border border-input bg-white px-2 py-1"
          type="number"
          value={minutes}
          onChange={(e) => setMinutes(e.target.value)}
          aria-label="快轉分鐘數"
        />
        <button
          className="cursor-pointer rounded-md border border-input bg-white px-3 py-1 hover:bg-accent disabled:cursor-not-allowed disabled:border-transparent disabled:bg-neutral-tint disabled:text-neutral-on-tint"
          disabled={minutes === "" || Number.isNaN(Number(minutes))}
          onClick={() => void act({ action: "advance", minutes: Number(minutes) })}
        >
          快轉（分鐘）
        </button>
        <button className="cursor-pointer rounded-md border border-input bg-white px-3 py-1 hover:bg-accent disabled:cursor-not-allowed disabled:border-transparent disabled:bg-neutral-tint disabled:text-neutral-on-tint" onClick={() => void act({ action: "reset" })}>重設為真實時間</button>
      </div>
      <div className="my-2 flex flex-wrap gap-2">
        <button className="cursor-pointer rounded-md border border-input bg-white px-3 py-1 hover:bg-accent disabled:cursor-not-allowed disabled:border-transparent disabled:bg-neutral-tint disabled:text-neutral-on-tint" onClick={() => void triggerTick()}>觸發 tick</button>
      </div>
      {tickResult && <p>{tickResult}</p>}
      {message && <p role="alert">{message}</p>}
    </section>
    </div>
  );
}
