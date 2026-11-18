import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type TicketTypeOut = components["schemas"]["TicketTypeOut"];
export type TicketTypeCreate = components["schemas"]["TicketTypeCreate"];
export type TicketTypeUpdate = components["schemas"]["TicketTypeUpdate"];
export type VenueOut = components["schemas"]["VenueOut"];

export const TICKET_TYPES_KEY = ["ticket-types", "list", "all"];
export const ENTRY_VENUES_KEY = ["venues", "list", "entry"];

/** 票種維護清單：不帶 status（含上架與下架；僅 manage_ticket_type）。 */
export async function listTicketTypes(): Promise<TicketTypeOut[]> {
  const { data, error, response } = await api.GET("/api/v1/ticket-types");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 表單的場地下拉：只列入場制場地。 */
export async function listEntryVenues(): Promise<VenueOut[]> {
  const { data, error, response } = await api.GET("/api/v1/venues", { params: { query: { usage_mode: "entry" } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function createTicketType(body: TicketTypeCreate): Promise<TicketTypeOut> {
  const { data, error, response } = await api.POST("/api/v1/ticket-types", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function updateTicketType(id: number, body: TicketTypeUpdate): Promise<TicketTypeOut> {
  const { data, error, response } = await api.PATCH("/api/v1/ticket-types/{ticket_type_id}", {
    params: { path: { ticket_type_id: id } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
