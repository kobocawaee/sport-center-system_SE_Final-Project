// 「目前服務場地」的記憶（EXPERIENCE.md 櫃台工作台）。入場、之後的離場與櫃台工作台共用同一個鍵。
// localStorage 在私密視窗或被封鎖時會丟例外，一律 try/catch，失敗就當作沒有記憶。
export const SERVICE_VENUE_KEY = "sports-center:service-venue";

export function loadServiceVenue(): number | null {
  try {
    const raw = window.localStorage.getItem(SERVICE_VENUE_KEY);
    const n = raw === null ? NaN : Number(raw);
    return Number.isInteger(n) && n > 0 ? n : null;
  } catch {
    return null;
  }
}

export function saveServiceVenue(id: number | null): void {
  try {
    if (id === null) window.localStorage.removeItem(SERVICE_VENUE_KEY);
    else window.localStorage.setItem(SERVICE_VENUE_KEY, String(id));
  } catch {
    // 記不住就算了，不影響操作
  }
}
