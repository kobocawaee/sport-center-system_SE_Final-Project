import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/**
 * 「在地圖標示」切換鈕（課程頁、票券頁共用）。
 * 可見文字固定（「在地圖標示教室／場地」），可及名稱以可見文字開頭（WCAG 2.5.3），狀態只靠 aria-pressed；
 * 按下時另有看得見的樣式（萊姆底＋粗框＋✓），不只靠 aria-pressed。
 */
type Props = { kind: "教室" | "場地"; target: string; pressed: boolean; onToggle: () => void };

export function MapPickButton({ kind, target, pressed, onToggle }: Props) {
  return (
    <Button
      type="button"
      variant="outline"
      aria-pressed={pressed}
      aria-label={`在地圖標示${kind}：${target}`}
      onClick={onToggle}
      className={cn("aria-pressed:border-2 aria-pressed:border-foreground aria-pressed:bg-member-accent aria-pressed:font-bold aria-pressed:text-member-accent-foreground")}
    >
      {pressed && <span aria-hidden="true" data-testid="map-pick-check">✓</span>}
      在地圖標示{kind}
    </Button>
  );
}

/** 把地圖捲進畫面；偏好減少動態時不做動畫。 */
export function scrollMapIntoView(el: Element | null | undefined) {
  if (!el || typeof el.scrollIntoView !== "function") return;
  const reduce = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
}
