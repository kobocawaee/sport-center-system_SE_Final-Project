// 員工角色鍵 → 中文名稱（EXPERIENCE.md 第 28 行）。中文只出現在前端；員工清單、角色下拉、頁首、示範帳號清單共用。
export const STAFF_ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"] as const;
export type StaffRole = (typeof STAFF_ROLES)[number];

export const ROLE_LABELS: Record<StaffRole, string> = {
  front_desk: "工作人員",
  coach: "教練",
  ops_manager: "營運主管",
  sys_admin: "系統管理員",
};

/** 查不到時回原值，避免畫面空白或崩潰 */
export function roleLabel(role: string | null | undefined): string {
  return (role && (ROLE_LABELS as Record<string, string>)[role]) || role || "";
}
