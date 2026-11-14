import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";
import type { VenueOut } from "../venues/venueApi";

export type PriceRuleOut = components["schemas"]["PriceRuleOut"];
export type PriceRuleCreate = components["schemas"]["PriceRuleCreate"];
export type CategoryDiscountOut = components["schemas"]["CategoryDiscountOut"];
export type CategoryDiscountSet = components["schemas"]["CategoryDiscountSet"];

export const RULES_KEY = ["pricing", "rules"];
export const DISCOUNTS_KEY = ["pricing", "discounts"];
export const RESERVATION_VENUES_KEY = ["pricing", "venues"];

/** 預約制且開放中的場地（`GET /venues` 對已登入者只回開放中）。 */
export async function listReservationVenues(): Promise<VenueOut[]> {
  const { data, error, response } = await api.GET("/api/v1/venues", { params: { query: { usage_mode: "reservation" } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function listPriceRules(): Promise<PriceRuleOut[]> {
  const { data, error, response } = await api.GET("/api/v1/price-rules");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function createPriceRule(body: PriceRuleCreate): Promise<PriceRuleOut> {
  const { data, error, response } = await api.POST("/api/v1/price-rules", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function listDiscounts(): Promise<CategoryDiscountOut[]> {
  const { data, error, response } = await api.GET("/api/v1/category-discounts");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function setDiscount(body: CategoryDiscountSet): Promise<CategoryDiscountOut> {
  const { data, error, response } = await api.PUT("/api/v1/category-discounts", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
