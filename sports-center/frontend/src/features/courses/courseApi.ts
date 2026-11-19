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

export type SessionOut = components["schemas"]["SessionOut"];

export type MyEnrollmentOut = components["schemas"]["MyEnrollmentOut"];
export type CancelEnrollmentOut = components["schemas"]["CancelEnrollmentOut"];

export const MY_ENROLLMENTS_KEY = ["enrollments", "me"];

/** 本人的報名紀錄（由新到舊）。待繳費列附 `payment_deadline`、`server_now`；已報名列附 `refundable_amount`。 */
export async function listMyEnrollments(): Promise<MyEnrollmentOut[]> {
  const { data, error, response } = await api.GET("/api/v1/enrollments/me");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 取消本人的報名（不需 Idempotency-Key：重送時狀態已是 cancelled）。 */
export async function cancelEnrollment(id: number): Promise<CancelEnrollmentOut> {
  const { data, error, response } = await api.POST("/api/v1/enrollments/{enrollment_id}/cancel", {
    params: { path: { enrollment_id: id } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export const MEMBER_SESSIONS_KEY = ["sessions", "list", "member"];

/** 會員可報名的場次（課程上架、開課、尚未開始），含剩餘名額與依身分別算的實付金額。 */
export async function listOpenSessions(): Promise<SessionOut[]> {
  const { data, error, response } = await api.GET("/api/v1/sessions");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export const sessionsKey = (courseId: number) => ["sessions", "list", courseId];

/** 某課程的全部場次（含停課、已過去；僅 manage_course；本張不含報名人數）。 */
export async function listSessions(courseId: number): Promise<SessionOut[]> {
  const { data, error, response } = await api.GET("/api/v1/sessions", { params: { query: { course_id: courseId } } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 排定場次；`start_at`、`end_at` 為帶 +08:00 的台北時間。 */
export async function createSession(courseId: number, body: { start_at: string; end_at: string }): Promise<SessionOut> {
  const { data, error, response } = await api.POST("/api/v1/courses/{course_id}/sessions", {
    params: { path: { course_id: courseId } },
    body,
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function cancelSession(sessionId: number): Promise<SessionOut> {
  const { data, error, response } = await api.POST("/api/v1/sessions/{session_id}/cancel", {
    params: { path: { session_id: sessionId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export type WaitlistOut = components["schemas"]["WaitlistOut"];

/** 額滿時加入候補（不付款）；回候補順位。 */
export async function joinWaitlist(sessionId: number): Promise<WaitlistOut> {
  const { data, error, response } = await api.POST("/api/v1/sessions/{session_id}/waitlist", {
    params: { path: { session_id: sessionId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export type CoachSessionOut = components["schemas"]["CoachSessionOut"];
export type RosterOut = components["schemas"]["RosterOut"];

export const COACH_SESSIONS_KEY = ["coach", "sessions"];
export const rosterKey = (sessionId: number) => ["sessions", "roster", sessionId];

/** 教練本人的課表（未停課、今天起）。 */
export async function listCoachSessions(): Promise<CoachSessionOut[]> {
  const { data, error, response } = await api.GET("/api/v1/coach/sessions");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 場次報名名單與人數摘要（僅授課教練本人；他人回 404）。 */
export async function getRoster(sessionId: number): Promise<RosterOut> {
  const { data, error, response } = await api.GET("/api/v1/sessions/{session_id}/roster", {
    params: { path: { session_id: sessionId } },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export type RollCallOut = components["schemas"]["RollCallOut"];

/** 教練點名：`marks` 只送有變動者；回應的 `revoked_enrollment_ids` 為本次因「缺席改出席」撤銷違規的報名。 */
export async function rollCall(
  sessionId: number,
  marks: { enrollment_id: number; result: "attended" | "absent" }[],
): Promise<RollCallOut> {
  const { data, error, response } = await api.POST("/api/v1/sessions/{session_id}/roll-call", {
    params: { path: { session_id: sessionId } },
    body: { marks },
  });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}
