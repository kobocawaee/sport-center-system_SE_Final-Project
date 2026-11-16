import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type ViolationOut = components["schemas"]["ViolationOut"];

/** 違規清單的快取鍵前綴；撤銷成功後整個前綴失效（會員分頁與員工頁都是它的子鍵）。 */
export const VIOLATIONS_KEY = ["violations"] as const;
export const MY_VIOLATIONS_KEY = ["violations", "me"] as const;
export const memberViolationsKey = (memberNo: string) => ["violations", "member", memberNo] as const;

export const REASON_LABELS: Record<ViolationOut["reason"], string> = { no_show: "未到場", absent: "缺席" };
export const SOURCE_LABELS: Record<ViolationOut["source_type"], string> = { reservation: "場地預約", enrollment: "課程報名" };

/** 本人違規（後端依登入身分限定，不傳 member）。 */
export async function fetchMyViolations(): Promise<ViolationOut[]> {
  const { data, error, response } = await api.GET("/api/v1/violations");
  if (error || !data) throw parseApiError(response.status, error);
  return data.items;
}

/** 員工依會員編號查詢（具 revoke_violation）。 */
export async function fetchMemberViolations(memberNo: string): Promise<ViolationOut[]> {
  const { data, error, response } = await api.GET("/api/v1/violations", { params: { query: { member: memberNo } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data.items;
}

export async function revokeViolation(id: number, reason: string): Promise<ViolationOut> {
  const { data, error, response } = await api.POST("/api/v1/violations/{violation_id}/revoke", {
    params: { path: { violation_id: id } },
    body: { reason },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 日期時間（台北時區）：YYYY/MM/DD HH:mm。 */
export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const p = Object.fromEntries(
    new Intl.DateTimeFormat("zh-TW", { timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
      .formatToParts(d).map((x) => [x.type, x.value]),
  );
  return `${p.year}/${p.month}/${p.day} ${p.hour}:${p.minute}`;
}
