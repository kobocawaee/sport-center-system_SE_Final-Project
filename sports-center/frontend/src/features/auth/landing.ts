import { can, type Me } from "./permissions";

/** 登入後的預設落地頁（EXPERIENCE.md）。依權限鍵判斷、不比對角色；目前只有員工帳號頁存在，其他員工維持 `/`。 */
export function landingPath(me: Me): string {
  if (me.kind === "staff" && can(me, "manage_staff")) return "/s/staff";
  return "/";
}
