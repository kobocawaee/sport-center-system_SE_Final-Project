import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type MemberTicketOut = components["schemas"]["MemberTicketOut"];
export type MyEntryOut = components["schemas"]["MyEntryOut"];

/** 本人全部票券（後端已排序：有效者在前）。狀態由後端 `effective_status` 判定，前端不推算。 */
export async function fetchMyTickets(): Promise<MemberTicketOut[]> {
  const { data, error, response } = await api.GET("/api/v1/member-tickets/me");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 本人最近的入場紀錄（入場時間遞減）。 */
export async function fetchMyEntries(limit = 10): Promise<MyEntryOut[]> {
  const { data, error, response } = await api.GET("/api/v1/entries/me", { params: { query: { limit } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 工作人員的會員查詢卡片：該會員狀態為有效的票券（Epic 6.3 代辦退費沿用）。 */
export async function fetchMemberActiveTickets(memberNo: string): Promise<MemberTicketOut[]> {
  const { data, error, response } = await api.GET("/api/v1/counter/members/{member_no}/tickets", {
    params: { path: { member_no: memberNo } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export type RefundPreviewOut = components["schemas"]["RefundPreviewOut"];
export type RefundOut = components["schemas"]["RefundOut"];

export const MY_TICKETS_KEY = ["tickets", "me"];
export const memberTicketsKey = (memberNo: string) => ["member-tickets", memberNo];

/** 票券退費前的退款試算（唯讀，Story 6.3）。已無法退費時回 `TICKET_NOT_REFUNDABLE`／`TICKET_USED_NOT_REFUNDABLE`。 */
export async function getTicketRefundPreview(ticketId: number): Promise<RefundPreviewOut> {
  const { data, error, response } = await api.GET("/api/v1/payments/refund-preview", {
    params: { query: { source_type: "member_ticket", target: ticketId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 申請票券退費（會員本人與櫃台代辦共用）；不需 Idempotency-Key，重複送出會得到 `TICKET_NOT_REFUNDABLE`。 */
export async function refundTicket(ticketId: number): Promise<RefundOut> {
  const { data, error, response } = await api.POST("/api/v1/payments/refund", {
    body: { source_type: "member_ticket", target: ticketId },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
