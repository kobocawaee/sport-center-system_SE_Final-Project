import { percent } from "./dashboardApi";

/**
 * CSS 長條（EXPERIENCE.md：高 12px、主色填色、灰色底軌，右側以文字標示百分比，不只靠長度）。
 * `rate` 為 null（無資料）時不畫長條，只顯示「—」。
 */
export function Bar({ rate, label }: { rate: number | null; label: string }) {
  const pct = rate == null ? 0 : Math.min(100, Math.max(0, rate * 100));
  return (
    <div className="flex min-w-32 items-center gap-2">
      {rate != null && (
        <div role="img" aria-label={`${label} ${percent(rate)}`} className="h-3 flex-1 rounded-full bg-neutral-tint">
          <div className="h-3 rounded-full bg-primary" style={{ width: `${pct}%` }} />
        </div>
      )}
      <span className="w-14 shrink-0 text-right tabular-nums">{percent(rate)}</span>
    </div>
  );
}
