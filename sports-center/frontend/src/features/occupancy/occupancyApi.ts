import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type OccupancyItem = components["schemas"]["OccupancyOut"];

/** 公開端點（免登入）：開放中入場制場地的即時在場人數，順序以後端回傳為準。 */
export async function fetchOccupancy(): Promise<OccupancyItem[]> {
  const { data, error, response } = await api.GET("/api/v1/venues/occupancy");
  // 此端點的 OpenAPI 只宣告 200，error 型別為 never；非 2xx 時 data 為 undefined
  if (!response.ok || !data) throw parseApiError(response.status, error as unknown);
  return data;
}
