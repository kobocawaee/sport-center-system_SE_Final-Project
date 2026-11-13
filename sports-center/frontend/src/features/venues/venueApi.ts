import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type VenueOut = components["schemas"]["VenueOut"];
export type VenueCreate = components["schemas"]["VenueCreate"];
export type VenueUpdate = components["schemas"]["VenueUpdate"];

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

export async function updateVenue(id: number, body: VenueUpdate): Promise<VenueOut> {
  const { data, error, response } = await api.PATCH("/api/v1/venues/{venue_id}", {
    params: { path: { venue_id: id } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
