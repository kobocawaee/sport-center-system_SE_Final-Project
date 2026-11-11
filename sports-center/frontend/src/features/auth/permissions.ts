// 前端只依後端 /auth/me 回傳的權限鍵判斷「顯示與否」，不複製權限表；真正的檢查在伺服器端（NFR-5）
export type Me = {
  kind: "member" | "staff";
  id: number;
  role: string | null;
  permissions: string[];
};

export function can(me: Me | null | undefined, permission: string): boolean {
  return !!me && me.permissions.includes(permission);
}
