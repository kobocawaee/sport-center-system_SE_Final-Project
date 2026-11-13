import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type PendingApplication = components["schemas"]["PendingApplicationOut"];
export type ReviewedApplication = components["schemas"]["CategoryApplicationOut"];

/** 證明文件下載端點（需登入；圖片以 `<img>` 內嵌、PDF 以新分頁開啟，兩者皆同源帶 cookie）。 */
export const certificateUrl = (id: number) => `/api/v1/category-applications/${id}/certificate`;

export async function listPendingApplications(): Promise<PendingApplication[]> {
  const { data, error, response } = await api.GET("/api/v1/category-applications", {
    params: { query: { status: "pending" } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function reviewApplication(
  id: number,
  body: { decision: "approve" } | { decision: "reject"; reason: string },
): Promise<ReviewedApplication> {
  const { data, error, response } = await api.POST("/api/v1/category-applications/{application_id}/review", {
    params: { path: { application_id: id } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
