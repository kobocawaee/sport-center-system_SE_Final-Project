import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type TicketTypeOut = components["schemas"]["TicketTypeOut"];

export const SHOP_TICKETS_KEY = ["ticket-types", "list", "active"];
export const shopPriceKey = (id: number) => ["payments", "preview", "member_ticket", id];

/** 票券商店：只列上架票種（任何已登入者可用）。 */
export async function listActiveTicketTypes(): Promise<TicketTypeOut[]> {
  const { data, error, response } = await api.GET("/api/v1/ticket-types", { params: { query: { status: "active" } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 會員自己的折後價：金額唯一來源是後端 prepare（與付款一致），前端不自行計算。 */
export async function fetchShopPrice(ticketTypeId: number): Promise<number> {
  const { data, error, response } = await api.GET("/api/v1/payments/preview", {
    params: { query: { source_type: "member_ticket", target: ticketTypeId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data.amount;
}
