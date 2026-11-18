import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type CourseOut = components["schemas"]["CourseOut"];
export type CourseCreate = components["schemas"]["CourseCreate"];
export type CourseUpdate = components["schemas"]["CourseUpdate"];
export type CoachOut = components["schemas"]["CoachOut"];
export type VenueOut = components["schemas"]["VenueOut"];

export const COURSES_KEY = ["courses", "list"];
export const COACHES_KEY = ["coaches", "list"];
export const CLASSROOMS_KEY = ["venues", "list", "course"];

/** 課程維護清單（含下架；僅 manage_course）。 */
export async function listCourses(): Promise<CourseOut[]> {
  const { data, error, response } = await api.GET("/api/v1/courses");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 教練下拉：只有啟用中的教練。 */
export async function listCoaches(): Promise<CoachOut[]> {
  const { data, error, response } = await api.GET("/api/v1/coaches");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 教室下拉：只列課程制場地。 */
export async function listClassrooms(): Promise<VenueOut[]> {
  const { data, error, response } = await api.GET("/api/v1/venues", { params: { query: { usage_mode: "course" } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function createCourse(body: CourseCreate): Promise<CourseOut> {
  const { data, error, response } = await api.POST("/api/v1/courses", { body });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function updateCourse(id: number, body: CourseUpdate): Promise<CourseOut> {
  const { data, error, response } = await api.PATCH("/api/v1/courses/{course_id}", {
    params: { path: { course_id: id } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
