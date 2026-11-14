import { api, type components } from "../../api/client";
import { ApiError, parseApiError } from "../../shared/errors";
import type { VenueOut } from "../venues/venueApi";

export type SlotsOut = components["schemas"]["SlotsOut"];
export type SlotOut = components["schemas"]["SlotOut"];
export type ReservationOut = components["schemas"]["ReservationOut"];

export const BOOKING_VENUES_KEY = ["booking", "venues"];
export const slotsKey = (venueId: number, useDate: string) => ["booking", "slots", venueId, useDate];

/** 預約制且開放中的場地（`GET /venues` 對已登入者只回開放中），依回傳順序。 */
export async function listBookableVenues(): Promise<VenueOut[]> {
  const { data, error, response } = await api.GET("/api/v1/venues", { params: { query: { usage_mode: "reservation" } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 某場地某使用日的 24 個整點格。窗口外回 `OUT_OF_WINDOW`，其 `details` 帶 `today`、`window_days`。 */
export async function getSlots(venueId: number, useDate: string): Promise<SlotsOut> {
  const { data, error, response } = await api.GET("/api/v1/venues/{venue_id}/slots", {
    params: { path: { venue_id: venueId }, query: { use_date: useDate } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 從 OUT_OF_WINDOW 錯誤取回伺服器的今天與窗口天數；其他錯誤回 null。 */
export function boundsFromError(e: unknown): { today: string; windowDays: number } | null {
  if (!(e instanceof ApiError) || e.code !== "OUT_OF_WINDOW") return null;
  const { today, window_days } = e.details as { today?: unknown; window_days?: unknown };
  return typeof today === "string" && typeof window_days === "number" ? { today, windowDays: window_days } : null;
}

/** 建立待繳費預約：一筆＝同一場地的一段連續整點時段。 */
export async function createReservation(venueId: number, startAt: string, hours: number): Promise<ReservationOut> {
  const { data, error, response } = await api.POST("/api/v1/reservations", {
    body: { venue_id: venueId, start_at: startAt, hours },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export type MyReservationOut = components["schemas"]["MyReservationOut"];

export const MY_RESERVATIONS_KEY = ["reservations", "me"];

/** 本人的場地預約（由新到舊）。待繳費列附 `payment_deadline`、`server_now`。 */
export async function listMyReservations(): Promise<MyReservationOut[]> {
  const { data, error, response } = await api.GET("/api/v1/reservations/me");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
