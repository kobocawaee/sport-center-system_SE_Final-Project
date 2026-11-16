import { api, type components } from "../../api/client";
import { type ApiError, parseApiError } from "../../shared/errors";

export type VenueOut = components["schemas"]["VenueOut"];
export type VenueCreate = components["schemas"]["VenueCreate"];
// 產生的型別把有預設值的 confirm 標為必填；請求端可省略（預設 false）
export type VenueUpdate = Omit<components["schemas"]["VenueUpdate"], "confirm"> & { confirm?: boolean };

export const VENUES_KEY = ["venues", "list", "all"];

/** 場地維護清單：`include_inactive=true`（僅 manage_venue），含維修中與停用。 */
export async function listAllVenues(): Promise<VenueOut[]> {
  const { data, error, response } = await api.GET("/api/v1/venues", { params: { query: { include_inactive: true } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function createVenue(body: VenueCreate): Promise<VenueOut> {
  const { data, error, response } = await api.POST("/api/v1/venues", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 後端 409 `VENUE_HAS_FUTURE_RESERVATIONS` 的受影響預約（Story 6.4）。 */
export type AffectedReservation = {
  id: number;
  status: "pending_payment" | "confirmed";
  use_date: string;
  start_at: string;
  end_at: string;
  member: { id: number; name: string; member_no: string };
  refundable_amount: number;
};
export type AffectedList = { reservations: AffectedReservation[]; refund_total: number };

/** 從錯誤取出受影響清單；不是該錯誤或格式不符回 null（前端不自行推算，一律用後端值）。 */
export function affectedFromError(err: ApiError): AffectedList | null {
  if (err.code !== "VENUE_HAS_FUTURE_RESERVATIONS") return null;
  const { reservations, refund_total } = err.details as { reservations?: unknown; refund_total?: unknown };
  if (!Array.isArray(reservations) || typeof refund_total !== "number") return null;
  return { reservations: reservations as AffectedReservation[], refund_total };
}

/** 場地狀態改變會影響到的快取：場地清單（維護、票種、空檔選場地）、空檔、預約、付款。 */
export const VENUE_RELATED_KEYS: readonly (readonly string[])[] = [
  ["venues"],
  ["booking"],
  ["pricing", "venues"],
  ["ticket-types"],
  ["reservations"],
  ["member-reservations"],
  ["payments"],
];

export async function updateVenue(id: number, body: VenueUpdate): Promise<VenueOut> {
  const { data, error, response } = await api.PATCH("/api/v1/venues/{venue_id}", {
    params: { path: { venue_id: id } },
    body: body as components["schemas"]["VenueUpdate"],
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
