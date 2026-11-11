// 時間面板的純函式：以後端回的時間為基準，加上本地經過的毫秒數，讓畫面每秒走動

/** 後端時間（ISO，帶 +08:00）加上經過毫秒，回傳 Date */
export function currentFrom(serverNowIso: string, elapsedMs: number): Date {
  return new Date(new Date(serverNowIso).getTime() + elapsedMs);
}

/** 以台北時區顯示，例如「2026-11-05 11:30:00」 */
export function formatTaipei(d: Date): string {
  const parts = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Taipei",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(d);
  return parts;
}

/** `<input type="datetime-local">` 的值（視為台北時間）轉成帶 +08:00 的 ISO 字串 */
export function localInputToTaipeiIso(value: string): string {
  const withSeconds = value.length === 16 ? `${value}:00` : value;
  return `${withSeconds}+08:00`;
}
