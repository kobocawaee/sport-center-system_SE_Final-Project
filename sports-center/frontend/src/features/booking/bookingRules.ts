// 場地空檔頁的純函式：日期、列範圍、連續選取規則（不碰 DOM／網路，便於測試）
import type { SlotOut } from "./bookingApi";

const WEEKDAYS = ["日", "一", "二", "三", "四", "五", "六"];

/** `YYYY-MM-DD` 加 n 天（純日期運算，不受時區影響） */
export function addDays(date: string, n: number): string {
  const [y, m, d] = date.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
}

/** 「11/06」 */
export function mmdd(date: string): string {
  return `${date.slice(5, 7)}/${date.slice(8, 10)}`;
}

/** 「11/06（五）」 */
export function mmddWeekday(date: string): string {
  const [y, m, d] = date.split("-").map(Number);
  return `${mmdd(date)}（${WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()]}）`;
}

export const hh = (h: number) => `${String(h).padStart(2, "0")}:00`;

/** 時段開始的小時（台北；API 時間已為 +08:00） */
export const hourOf = (s: SlotOut) => Number(s.start_at.slice(11, 13));

/** 列範圍：所有場地最早開放小時到最晚閉館小時（結束不含；閉館非整點則進位） */
export function rowRange(venues: { open_time: string; close_time: string }[]): number[] {
  if (venues.length === 0) return [];
  const open = Math.min(...venues.map((v) => Number(v.open_time.slice(0, 2))));
  const close = Math.max(...venues.map((v) => Number(v.close_time.slice(0, 2)) + (v.close_time.slice(3, 5) === "00" ? 0 : 1)));
  return Array.from({ length: Math.max(0, close - open) }, (_, i) => open + i);
}

export type Selection = { venueId: number; hours: number[] } | null; // hours 遞增、連續

export type ClickEffect = "none" | "switched" | "noncontiguous" | "middle";

/** 點選一格後的新選取與提示。不可預約的格（available=false）不動作。 */
export function clickCell(sel: Selection, venueId: number, hour: number, available: boolean): { sel: Selection; effect: ClickEffect } {
  if (!available) return { sel, effect: "none" };
  if (!sel || sel.hours.length === 0) return { sel: { venueId, hours: [hour] }, effect: "none" };
  if (sel.venueId !== venueId) return { sel: { venueId, hours: [hour] }, effect: "switched" };
  const lo = sel.hours[0];
  const hi = sel.hours[sel.hours.length - 1];
  if (sel.hours.includes(hour)) {
    if (hour !== lo && hour !== hi) return { sel, effect: "middle" }; // 只能從兩端取消
    const rest = sel.hours.filter((h) => h !== hour);
    return { sel: rest.length ? { venueId, hours: rest } : null, effect: "none" };
  }
  if (hour === lo - 1) return { sel: { venueId, hours: [hour, ...sel.hours] }, effect: "none" };
  if (hour === hi + 1) return { sel: { venueId, hours: [...sel.hours, hour] }, effect: "none" };
  return { sel, effect: "noncontiguous" };
}

/** 每日上限警示的四個數字；超過才回 over=true */
export function capCheck(booked: number, selected: number, cap: number) {
  const total = booked + selected;
  return { booked, selected, total, cap, over: total > cap };
}
