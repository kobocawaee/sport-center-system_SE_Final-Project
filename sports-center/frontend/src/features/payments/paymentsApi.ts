import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type PaymentItem = components["schemas"]["PaymentItemOut"];
export type PaymentList = components["schemas"]["PaymentListOut"];
export type SourceType = PaymentItem["source_type"];

/** 前端固定每頁 20 筆（後端 limit 允許 1～100，預設 50）。 */
export const PAGE_SIZE = 20;

export type PaymentFilters = { member?: string; date_from?: string; date_to?: string; source_type?: SourceType | "" };

export const SOURCE_LABELS: Record<SourceType, string> = {
  reservation: "場地預約",
  member_ticket: "會員票券",
  enrollment: "課程報名",
};
export const TYPE_LABELS: Record<PaymentItem["type"], string> = { payment: "付款", refund: "退款" };
export const METHOD_LABELS: Record<PaymentItem["method"], string> = { online_sim: "線上模擬付款", counter: "櫃台現場付款" };

/** 空字串的篩選不送出；會員自己的查詢不傳 member。 */
export async function fetchPayments(filters: PaymentFilters, offset: number): Promise<PaymentList> {
  const query = {
    ...(filters.member ? { member: filters.member } : {}),
    ...(filters.date_from ? { date_from: filters.date_from } : {}),
    ...(filters.date_to ? { date_to: filters.date_to } : {}),
    ...(filters.source_type ? { source_type: filters.source_type } : {}),
    limit: PAGE_SIZE,
    offset,
  };
  const { data, error, response } = await api.GET("/api/v1/payments", { params: { query } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("zh-TW", {
    timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(d);
}
