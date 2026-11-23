import { cn } from "@/lib/utils";
import { UpdateFailed } from "../occupancy/OccupancyList";
import { isFull, useOccupancy } from "../occupancy/useOccupancy";
import type { OccupancyItem } from "../occupancy/occupancyApi";

/** 依占比給白話提示與進度條顏色（人數文字另有，不只靠顏色）。 */
function describe(v: OccupancyItem) {
  if (isFull(v)) return { hint: "目前已額滿，請稍後再來", bar: "bg-destructive" };
  const ratio = v.capacity > 0 ? v.current / v.capacity : 0;
  if (ratio >= 0.75) return { hint: "人有點多", bar: "bg-warning" };
  if (ratio >= 0.4) return { hint: "人數適中", bar: "bg-success" };
  return { hint: "還很空，現在去剛好", bar: "bg-success" };
}

/**
 * 首頁「現在人多嗎？」：卡片樣式的即時在場人數（資料與 5 秒輪詢沿用 useOccupancy，與頁首 chip 共用快取）。
 * 不設 live region（輪詢不得反覆重讀）；輪詢失敗保留最後值並顯示「更新失敗」。
 */
export function HomeOccupancy({ className }: { className?: string }) {
  const { data, isError, isLoading } = useOccupancy();
  return (
    <section aria-labelledby="occupancy-heading" className={className}>
      <h2 id="occupancy-heading" className="m-0 mb-1 text-2xl font-extrabold">
        現在人多嗎？
      </h2>
      <p className="mb-6 mt-0 text-muted-foreground">入場制場地的即時人數，出門前先看一眼</p>
      {isLoading && <p>載入中…</p>}
      {data && data.length === 0 && <p>目前沒有開放的入場制場地</p>}
      {data && data.length > 0 && (
        <ul className="m-0 grid list-none grid-cols-[repeat(auto-fit,minmax(min(100%,15rem),1fr))] gap-4 p-0">
          {data.map((v) => {
            const { hint, bar } = describe(v);
            const pct = v.capacity > 0 ? Math.min(100, Math.round((v.current / v.capacity) * 100)) : 0;
            return (
              <li key={v.venue_id} className="rounded-lg border border-border bg-white p-5 [overflow-wrap:anywhere]">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="text-lg font-bold">
                    {v.name}
                    {isFull(v) && (
                      <span className="ml-2 rounded-full bg-danger-tint px-2.5 py-0.5 align-middle text-sm font-bold text-danger-on-tint">已滿</span>
                    )}
                  </span>
                  <span className="whitespace-nowrap font-number text-number-xl tabular-nums">{v.current}／{v.capacity}</span>
                </div>
                <div className="mb-2 mt-3.5 h-2.5 overflow-hidden rounded-full bg-neutral-tint" aria-hidden="true">
                  <div className={cn("h-full rounded-full", bar)} style={{ width: `${pct}%` }} />
                </div>
                <span className="text-sm text-muted-foreground">{hint}</span>
              </li>
            );
          })}
        </ul>
      )}
      <p className="mb-0 mt-3 flex gap-3 text-sm text-ink-muted">
        <span>每 5 秒自動更新</span>
        {isError && <UpdateFailed />}
      </p>
    </section>
  );
}
