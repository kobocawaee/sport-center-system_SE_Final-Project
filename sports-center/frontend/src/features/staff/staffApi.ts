import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type StaffOut = components["schemas"]["StaffOut"];
export type StaffCreate = components["schemas"]["StaffCreate"];
export type StaffUpdate = components["schemas"]["StaffUpdate"];

export const STAFF_KEY = ["staff", "list"];

export async function listStaff(): Promise<StaffOut[]> {
  const { data, error, response } = await api.GET("/api/v1/staff");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function createStaff(body: StaffCreate): Promise<StaffOut> {
  const { data, error, response } = await api.POST("/api/v1/staff", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function updateStaff(id: number, body: StaffUpdate): Promise<StaffOut> {
  const { data, error, response } = await api.PATCH("/api/v1/staff/{staff_id}", {
    params: { path: { staff_id: id } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
