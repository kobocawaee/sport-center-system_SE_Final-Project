import { can, type Me } from "./permissions";

/**
 * 需要權限鍵的頁面（路徑 → 權限鍵）。`App.tsx` 的 `RequireAuth` 與登入後「能不能回到來源頁」都讀這一份，
 * 不在別處另寫一份；它只記「這頁要哪個鍵」，不是權限表（誰有哪些鍵由後端 /auth/me 決定）。
 */
export const ROUTE_PERMISSION = {
  "/m/profile": "edit_profile",
  "/m/venues": "reserve",
  "/m/courses": "enroll",
  "/m/tickets": "buy_ticket",
  "/s/members": "maintain_member",
  "/s/checkin": "venue_checkin",
  "/s/tickets": "sell_ticket",
  "/s/entry": "entry_scan",
  "/s/payments": "view_all_payments",
  "/s/violations": "revoke_violation",
  "/s/category-review": "review_category",
  "/s/venues": "manage_venue",
  "/s/staff": "manage_staff",
  "/s/pricing": "manage_price",
  "/s/ticket-types": "manage_ticket_type",
  "/s/courses": "manage_course",
  "/s/schedule": "view_own_schedule",
  "/s/schedule/:sessionId": "view_roster",
  "/s/dashboard": "view_dashboard",
  "/s/rule-params": "manage_rule_params",
} as const;

/**
 * 登入後能否進入 `path`：會員不進 `/s/` 開頭的頁面、員工不進 `/m/` 開頭的頁面，且須具備該頁要求的權限鍵。
 * 只改善使用體驗（避免導到「無權限」頁），不是安全邊界。
 */
export function canEnter(me: Me, path: string): boolean {
  if (path.startsWith("/s/") && me.kind !== "staff") return false;
  if (path.startsWith("/m/") && me.kind !== "member") return false;
  const permission = (ROUTE_PERMISSION as Record<string, string | undefined>)[path];
  return !permission || can(me, permission);
}
