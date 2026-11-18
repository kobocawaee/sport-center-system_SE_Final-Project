import { describe, expect, it } from "vitest";
import { ApiError } from "../../shared/errors";
import { conflictSessions, mapCourseServerError, sessionStartLabel, validateCourse, type CourseValues } from "./courseRules";

const ok: CourseValues = { name: "瑜珈入門", coach_id: "1", classroom_id: "2", seat_limit: "2", price: "400", description: "" };

describe("courseRules", () => {
  it("合法值沒有錯誤；說明可空", () => {
    expect(validateCourse(ok)).toEqual({});
  });

  it("名稱空白、未選教練或教室、名額或價格不合法都擋下", () => {
    expect(validateCourse({ ...ok, name: "  " }).name).toBeTruthy();
    expect(validateCourse({ ...ok, name: "x".repeat(101) }).name).toBeTruthy();
    expect(validateCourse({ ...ok, coach_id: "" }).coach_id).toBeTruthy();
    expect(validateCourse({ ...ok, classroom_id: "" }).classroom_id).toBeTruthy();
    for (const bad of ["", "0", "1.5", "10000", "abc"]) expect(validateCourse({ ...ok, seat_limit: bad }).seat_limit).toBeTruthy();
    for (const bad of ["", "0", "1000001"]) expect(validateCourse({ ...ok, price: bad }).price).toBeTruthy();
    expect(validateCourse({ ...ok, description: "x".repeat(501) }).description).toBeTruthy();
  });

  it("伺服器的規則錯誤對應到欄位，其餘進 form", () => {
    expect(mapCourseServerError(new ApiError("INVALID_COACH", 422)).coach_id?.message).toBe("教練須為啟用中教練");
    expect(mapCourseServerError(new ApiError("COURSE_VENUE_NOT_CLASSROOM", 422)).classroom_id?.message).toBe("教室須為課程制場地");
    expect(mapCourseServerError(new ApiError("SEAT_LIMIT_EXCEEDS_CAPACITY", 422)).seat_limit?.message).toBe("名額不可超過教室容量");
    expect(mapCourseServerError(new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "classroom_id", reason: "教室不存在" }] })).classroom_id?.message).toBe("教室不存在");
    expect(mapCourseServerError(new ApiError("INTERNAL_ERROR", 500)).form).toBeTruthy();
  });

  it("衝突：form 帶 course_update 的建議行", () => {
    const e = new ApiError("COURSE_SCHEDULE_CONFLICT", 409, { context: "course_update", sessions: [] });
    expect(mapCourseServerError(e).form).toEqual({ message: "場次時間衝突", hint: "請改選其他教練或教室，或先調整衝突的場次。" });
  });

  it("衝突場次清單：解析台北時間字串，略過格式不符的列", () => {
    expect(sessionStartLabel("2026-11-20T10:00:00+08:00")).toBe("2026/11/20 10:00");
    const e = new ApiError("COURSE_SCHEDULE_CONFLICT", 409, {
      sessions: [
        { id: 5, course_name: "飛輪", start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", reason: "coach" },
        { id: "x", course_name: "壞資料", start_at: "2026-11-20T10:00:00+08:00" },
      ],
    });
    expect(conflictSessions(e)).toEqual([{ id: 5, course_name: "飛輪", start: "2026/11/20 10:00", end: "11:00", reason: "coach" }]);
  });
});
