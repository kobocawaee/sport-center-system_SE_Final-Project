import { ChevronDown, Users } from "lucide-react";
import { useState } from "react";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import { OccupancyFigure, OccupancyList, UpdateFailed } from "./OccupancyList";
import { useOccupancy } from "./useOccupancy";

const focusRing = "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";
const EMPTY = "目前沒有開放的入場制場地";
const SHOWN = 2; // 桌面頁首並列的場地數

/**
 * 頁首在場人數（`occupancy-chip`，會員殼與員工殼共用；EXPERIENCE.md 第 75、305 行）。
 * ≥1024px（lg）：並列前 2 個場地，超過 2 個加「+N」開非模態 Popover 列全部；
 * <1024px：只放「在場人數」按鈕（不顯示數字），開 modal Sheet 列全部。
 * 輪詢失敗保留最後值並標示「更新失敗」。本元件不設 live region，播報見 OccupancyStatusRegion。
 */
export function OccupancyChip({ className }: { className?: string }) {
  const { data, isError } = useOccupancy();
  const [popOpen, setPopOpen] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const items = data ?? [];
  const rest = items.length - SHOWN;

  if (!data && !isError) return null; // 首次載入中
  return (
    <div className={cn("flex min-w-0 items-center gap-3", className)} data-testid="occupancy-chip">
      {/* 桌面（≥1024px，lg） */}
      <div className="hidden items-center gap-4 lg:flex" data-testid="occupancy-desktop">
        {items.slice(0, SHOWN).map((v) => (
          <span key={v.venue_id} className="flex items-baseline gap-1.5 text-sm">
            <span>{v.name}</span>
            <OccupancyFigure item={v} />
          </span>
        ))}
        {rest > 0 && (
          <Popover open={popOpen} onOpenChange={setPopOpen}>
            <PopoverTrigger
              aria-expanded={popOpen}
              aria-label={`查看全部場地在場人數（還有 ${rest} 個場地）`}
              className={cn("flex min-h-9 cursor-pointer items-center gap-1 rounded-full border border-input bg-white px-3 text-sm text-foreground", focusRing)}
            >
              <span aria-hidden="true">+{rest}</span>
              <ChevronDown className="size-4" aria-hidden="true" />
            </PopoverTrigger>
            <PopoverContent align="end" role="group" aria-label="各場地在場人數" className="w-72 p-4">
              <p className="mb-3 mt-0 font-bold">各場地在場人數</p>
              <OccupancyList items={items} />
            </PopoverContent>
          </Popover>
        )}
        {items.length === 0 && !isError && <span className="text-sm text-ink-muted">{EMPTY}</span>}
      </div>

      {/* 手機與平板（<1024px）：只有按鈕，不顯示數字 */}
      <div className="lg:hidden" data-testid="occupancy-compact">
        <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
          <SheetTrigger
            aria-expanded={sheetOpen}
            className={cn("flex min-h-11 cursor-pointer items-center gap-1.5 rounded-full border border-input bg-white px-3 text-sm text-foreground", focusRing)}
          >
            <Users className="size-4" aria-hidden="true" />
            <span>在場人數</span>
          </SheetTrigger>
          <SheetContent side="bottom">
            <SheetHeader>
              <SheetTitle>各場地在場人數</SheetTitle>
              <SheetDescription className="sr-only">每 5 秒自動更新</SheetDescription>
            </SheetHeader>
            {items.length > 0 && <OccupancyList items={items} />}
            {items.length === 0 && !isError && <p className="m-0">{EMPTY}</p>}
            {isError && <UpdateFailed />}
            <SheetClose className={cn("min-h-11 cursor-pointer rounded-md border border-input bg-white px-4 text-foreground", focusRing)}>
              關閉
            </SheetClose>
          </SheetContent>
        </Sheet>
      </div>

      {isError && (
        <span className="hidden lg:inline">
          <UpdateFailed />
        </span>
      )}
    </div>
  );
}
