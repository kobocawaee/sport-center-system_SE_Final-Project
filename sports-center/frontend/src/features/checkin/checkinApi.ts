import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type CheckinCandidates = components["schemas"]["CheckinCandidatesOut"];
export type CheckinCandidate = components["schemas"]["CheckinCandidateOut"];
export type CheckinResult = components["schemas"]["CheckinOut"];

/** 查會員當日已確認的預約；查無候選（404 NO_CHECKIN_CANDIDATE）等錯誤以 ApiError 拋出。 */
export async function fetchCandidates(memberNo: string): Promise<CheckinCandidates> {
  const { data, error, response } = await api.GET("/api/v1/counter/checkin-candidates", {
    params: { query: { member_no: memberNo } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function checkIn(reservationId: number): Promise<CheckinResult> {
  const { data, error, response } = await api.POST("/api/v1/reservations/{reservation_id}/check-in", {
    params: { path: { reservation_id: reservationId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
