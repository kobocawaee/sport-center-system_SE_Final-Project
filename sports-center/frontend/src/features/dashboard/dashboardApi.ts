import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type Utilization = components["schemas"]["UtilizationOut"];
export type FillRate = components["schemas"]["FillRateOut"];
export type Revenue = components["schemas"]["RevenueOut"];

/** 統計期間；兩端都不送＝後端預設本月（台北時間）。 */
export type Period = { from?: string; to?: string };

export const SOURCE_LABELS: Record<string, string> = {
  reservation: "場地預約",
  member_ticket: "會員票券",
  enrollment: "課程報名",
};

const query = (p: Period) => ({ ...(p.from ? { from: p.from } : {}), ...(p.to ? { to: p.to } : {}) });

export async function fetchUtilization(p: Period): Promise<Utilization> {
  const { data, error, response } = await api.GET("/api/v1/dashboard/utilization", { params: { query: query(p) } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function fetchFillRate(p: Period): Promise<FillRate> {
  const { data, error, response } = await api.GET("/api/v1/dashboard/fill-rate", { params: { query: query(p) } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function fetchRevenue(p: Period): Promise<Revenue> {
  const { data, error, response } = await api.GET("/api/v1/dashboard/revenue", { params: { query: query(p) } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 比例 → 百分比文字（一位小數）；null（分母為 0、無資料）→ 「—」，不顯示 0%。 */
export function percent(rate: number | null | undefined): string {
  return rate == null ? "—" : `${(rate * 100).toFixed(1)}%`;
}

export const hours = (n: number) => `${Number.isInteger(n) ? n : n.toFixed(1)} 小時`;
export const money = (n: number) => `NT$ ${n.toLocaleString("zh-TW")}`;
