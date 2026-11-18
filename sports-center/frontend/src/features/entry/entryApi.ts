import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type EntryScan = components["schemas"]["EntryScanOut"];
export type ExitScan = components["schemas"]["ExitScanOut"];
export type EntryVenue = components["schemas"]["VenueOut"];

/** 服務場地選單：只列開放中的入場制場地（後端對一般登入者只回開放中）。 */
export async function listEntryVenues(): Promise<EntryVenue[]> {
  const { data, error, response } = await api.GET("/api/v1/venues", { params: { query: { usage_mode: "entry" } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 刷卡入場；拒絕以 ApiError 拋出（`code` 與 `details` 決定畫面文案）。 */
export async function entryScan(venueId: number, memberNo: string): Promise<EntryScan> {
  const { data, error, response } = await api.POST("/api/v1/venues/{venue_id}/entry-scan", {
    params: { path: { venue_id: venueId } },
    body: { member_no: memberNo },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 刷卡離場；拒絕以 ApiError 拋出（`NO_ENTRY_RECORD` 等）。 */
export async function exitScan(venueId: number, memberNo: string): Promise<ExitScan> {
  const { data, error, response } = await api.POST("/api/v1/venues/{venue_id}/exit-scan", {
    params: { path: { venue_id: venueId } },
    body: { member_no: memberNo },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
