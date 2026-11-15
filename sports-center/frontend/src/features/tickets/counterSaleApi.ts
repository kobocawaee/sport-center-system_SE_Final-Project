import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type TicketQuote = components["schemas"]["TicketQuoteOut"];
export type CounterSale = components["schemas"]["CounterSaleOut"];

/** 櫃台報價：會員姓名、身分別與折後金額都由後端算（與線上購買、售票同一套），前端不自行計算。 */
export async function fetchQuote(memberNo: string, ticketTypeId: number): Promise<TicketQuote> {
  const { data, error, response } = await api.GET("/api/v1/counter/tickets/quote", {
    params: { query: { member_no: memberNo, ticket_type_id: ticketTypeId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 確認收款。同一次銷售（含網路失敗後重送）必須帶同一個 key。 */
export async function sellTicket(memberNo: string, ticketTypeId: number, idempotencyKey: string): Promise<CounterSale> {
  const { data, error, response } = await api.POST("/api/v1/counter/tickets", {
    params: { header: { "Idempotency-Key": idempotencyKey } },
    body: { member_no: memberNo, ticket_type_id: ticketTypeId },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

// 非安全來源（如區網 http）沒有 crypto.randomUUID，退回 getRandomValues（同 PaymentPage）
export function newKey(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}
