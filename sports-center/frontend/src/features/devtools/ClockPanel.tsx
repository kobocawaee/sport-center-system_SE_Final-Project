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

  if (!enabled || !anchor) return null;
  void tick; // 每秒觸發重新渲染
  const shown = currentFrom(anchor.serverNow, performance.now() - anchor.at);

  return (
    <section className="card" aria-label="時間控制（開發用）">
      <h2>時間控制（開發用）</h2>
      <p>
        系統時間：<strong>{formatTaipei(shown)}</strong>（台北）
      </p>
      <div className="row">
        <input
          type="datetime-local"
          value={target}
          onChange={(e) => setTarget(e.target.value)}
          aria-label="設定時間"
        />
        <button
          disabled={!target}
          onClick={() => void act({ action: "set", at: localInputToTaipeiIso(target) })}
        >
          設定
        </button>
      </div>
      <div className="row">
        <input
          type="number"
          value={minutes}
          onChange={(e) => setMinutes(e.target.value)}
          aria-label="快轉分鐘數"
        />
        <button
          disabled={minutes === "" || Number.isNaN(Number(minutes))}
          onClick={() => void act({ action: "advance", minutes: Number(minutes) })}
        >
          快轉（分鐘）
        </button>
        <button onClick={() => void act({ action: "reset" })}>重設為真實時間</button>
      </div>
      <div className="row">
        <button onClick={() => void triggerTick()}>觸發 tick</button>
      </div>
      {tickResult && <p>{tickResult}</p>}
      {message && <p role="alert">{message}</p>}
    </section>
  );
}
