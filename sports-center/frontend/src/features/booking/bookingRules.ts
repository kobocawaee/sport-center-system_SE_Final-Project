import { formatTaipei } from "../devtools/clockMath";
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

/** 台北時間的「MM/DD HH:mm」（繳費期限句用）。 */
export function formatDeadline(iso: string): string {
  const t = formatTaipei(new Date(iso)); // 2026-11-05 14:00:00
  return `${t.slice(5, 7)}/${t.slice(8, 10)} ${t.slice(11, 16)}`;
}

/**
 * 繳費剩餘時間（EXPERIENCE.md Voice）：≥1 小時「剩約 N 小時」（無條件捨去）、<1 小時「剩約 N 分鐘」、
 * <1 分鐘「即將逾期」、已逾期「已逾期」。nowMs 須是系統（伺服器）的現在，不是瀏覽器時間。
 */
export function remainingLabel(deadlineIso: string, nowMs: number): { text: string; overdue: boolean; urgent: boolean } {
  const diff = new Date(deadlineIso).getTime() - nowMs;
  if (diff <= 0) return { text: "已逾期", overdue: true, urgent: true };
  if (diff < 60_000) return { text: "即將逾期", overdue: false, urgent: true };
  if (diff < 3_600_000) return { text: `剩約 ${Math.floor(diff / 60_000)} 分鐘`, overdue: false, urgent: true };
  return { text: `剩約 ${Math.floor(diff / 3_600_000)} 小時`, overdue: false, urgent: false };
}

/** 確認步驟的預估期限（R16）：建立後 `deadlineHours` 小時，但不晚於使用開始；實際以建立回應為準。 */
export function estimateDeadline(serverNowIso: string, startIso: string, deadlineHours: number): string {
  const byHours = new Date(serverNowIso).getTime() + deadlineHours * 3_600_000;
  return new Date(Math.min(byHours, new Date(startIso).getTime())).toISOString();
}
