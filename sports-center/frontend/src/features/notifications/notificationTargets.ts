/**
 * 通知事件 → 點擊後前往的頁面（EXPERIENCE.md「通知事件 → 對應頁面」，與狀態詞彙表同處維護）。
 *
 * 目標頁是「我的紀錄」的分頁（Story 4.10、7.x、8.9 才建立）。路徑為暫定值，建立分頁的 Story 可依實際路由調整。
 * 目標頁尚未建立時，該則通知顯示為純文字、不可點擊：待某個分頁建好後，把它的路徑加進 `AVAILABLE_TARGETS`，
 * 對應的 event_type 就會自動變成可點擊（記於 deferred-work）。
 */
export const NOTIFICATION_TARGETS: Record<string, string> = {
  waitlist_promoted: "/m/records?tab=courses", // 我的紀錄／課程報名（Story 8.9 已建立）
  promotion_expired: "/m/records?tab=courses",
  waitlist_cancelled: "/m/records?tab=courses",
  session_cancelled: "/m/records?tab=courses",
  reservation_venue_closed: "/m/records?tab=reservations", // 我的紀錄／場地預約（Story 4.10 已建立）
  violation_recorded: "/m/records?tab=violations", // 我的紀錄／違規（Story 7.3 已建立）
  suspension_started: "/m/records?tab=violations",
};

/** 已經建立的目標頁。場地預約（4.10）、違規（7.3）、課程報名（8.9）分頁皆已加入。 */
export const AVAILABLE_TARGETS: ReadonlySet<string> = new Set<string>(["/m/records?tab=reservations", "/m/records?tab=violations", "/m/records?tab=courses"]);

/** 可點擊時回傳目標路徑；未知 event_type 或目標頁尚未建立時回傳 null（純文字）。 */
export function notificationLink(eventType: string, available: ReadonlySet<string> = AVAILABLE_TARGETS): string | null {
  const target = Object.prototype.hasOwnProperty.call(NOTIFICATION_TARGETS, eventType)
    ? NOTIFICATION_TARGETS[eventType]
    : undefined;
  return target && available.has(target) ? target : null;
}
