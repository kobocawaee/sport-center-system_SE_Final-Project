import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type MemberOut = components["schemas"]["MemberOut"];
export type MemberProvisioned = components["schemas"]["MemberProvisioned"];
export type MemberStaffUpdate = components["schemas"]["MemberStaffUpdate"];

/** 後端單次查詢的筆數上限（`SEARCH_LIMIT`）；回傳筆數等於它時，畫面提示縮小條件。 */
export const SEARCH_LIMIT = 20;

export type RegisterInput = { name: string; birth_date: string; phone: string; email: string };

export async function searchMembers(q: string): Promise<MemberOut[]> {
  const { data, error, response } = await api.GET("/api/v1/members", { params: { query: { q } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 工作人員代註冊：不帶密碼，回應含只出現這一次的 `initial_password`。 */
export async function registerMember(body: RegisterInput): Promise<MemberProvisioned> {
  const { data, error, response } = await api.POST("/api/v1/members", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data as MemberProvisioned;
}

export async function updateMember(id: number, body: MemberStaffUpdate): Promise<MemberOut> {
  const { data, error, response } = await api.PATCH("/api/v1/members/{member_id}", {
    params: { path: { member_id: id } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function resetMemberPassword(id: number): Promise<string> {
  const { data, error, response } = await api.POST("/api/v1/members/{member_id}/reset-password", {
    params: { path: { member_id: id } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data.initial_password;
}
