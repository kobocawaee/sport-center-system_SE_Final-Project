import { cn } from "@/lib/utils";
import type { OccupancyItem } from "./occupancyApi";
import { isFull } from "./useOccupancy";

/** 人數／容量：「42／60」，已滿時另加「已滿」文字（不只靠顏色）。 */
export function OccupancyFigure({ item, className }: { item: OccupancyItem; className?: string }) {
  return (
    <span className={cn("inline-flex items-baseline gap-1.5", className)}>
      <span className="text-xl font-bold tabular-nums">
        {item.current}／{item.capacity}
      </span>
      {isFull(item) && <span className="rounded-sm bg-destructive/10 px-1.5 text-sm font-bold text-destructive">已滿</span>}
    </span>
  );
}

/** 全部場地一列一個：場地名稱＋人數／容量。不設 live region（5 秒輪詢不得反覆重讀）。 */
export function OccupancyList({ items, className }: { items: OccupancyItem[]; className?: string }) {
  return (
    <ul className={cn("m-0 flex list-none flex-col gap-2 p-0", className)}>
      {items.map((v) => (
        <li key={v.venue_id} className="flex items-baseline justify-between gap-4">
          <span>{v.name}</span>
          <OccupancyFigure item={v} />
        </li>
      ))}
    </ul>
  );
}

export function UpdateFailed() {
  return <span className="text-xs text-ink-muted">更新失敗</span>;
}
