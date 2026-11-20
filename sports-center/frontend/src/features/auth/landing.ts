import { can, type Me } from "./permissions";

/** 登入後的預設落地頁（EXPERIENCE.md）。依權限鍵判斷、不比對角色；員工帳號、教練課表、營運儀表板頁存在，其他員工維持 `/`。 */
export function landingPath(me: Me): string {
  if (me.kind === "staff" && can(me, "manage_staff")) return "/s/staff";
  if (me.kind === "staff" && can(me, "view_own_schedule")) return "/s/schedule";
  if (me.kind === "staff" && can(me, "view_dashboard")) return "/s/dashboard";
  return "/";
}
