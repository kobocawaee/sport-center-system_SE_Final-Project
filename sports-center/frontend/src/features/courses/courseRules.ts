// 課程表單的驗證與伺服器錯誤對應（規則與後端一致；伺服器端才是安全邊界）。
import { ApiError, hhmm, messageForError, suggestionForError } from "../../shared/errors";

export const SEAT_LIMIT_MAX = 9999;
export const PRICE_MAX = 1_000_000;
export const DESCRIPTION_MAX = 500;

export type CourseField = "name" | "coach_id" | "classroom_id" | "seat_limit" | "price" | "description";
export type CourseValues = Record<CourseField, string>;
export type FieldError = { message: string; hint?: string };
export type CourseErrors = Partial<Record<CourseField, FieldError>>;
export const COURSE_FIELD_ORDER: CourseField[] = ["name", "coach_id", "classroom_id", "seat_limit", "price", "description"];

/** 改教練或教室造成衝突時，後端 details.sessions 的一列。 */
export type ConflictSession = { id: number; course_name: string; start: string; end: string; reason: "coach" | "classroom" };

const INT = /^[0-9]+$/;
const inRange = (raw: string, max: number) => INT.test(raw.trim()) && Number(raw) >= 1 && Number(raw) <= max;

export function validateCourse(v: CourseValues): CourseErrors {
  const e: CourseErrors = {};
  const name = v.name.trim();
  if (!name) e.name = { message: "請填寫課程名稱" };
  else if (name.length > 100) e.name = { message: "課程名稱不可超過 100 字" };
  if (!v.coach_id) e.coach_id = { message: "請選擇教練" };
  if (!v.classroom_id) e.classroom_id = { message: "請選擇教室" };
  if (!inRange(v.seat_limit, SEAT_LIMIT_MAX)) e.seat_limit = { message: `名額須為 1～${SEAT_LIMIT_MAX} 的整數` };
  if (!inRange(v.price, PRICE_MAX)) e.price = { message: `價格須為 1～${PRICE_MAX.toLocaleString("en-US")} 的整數（元）` };
  if (v.description.trim().length > DESCRIPTION_MAX) e.description = { message: `說明不可超過 ${DESCRIPTION_MAX} 字` };
  return e;
}

/** 「2026-11-20T10:00:00+08:00」→「2026/11/20 10:00」（後端回台北時間 ISO 字串，不經時區換算）。 */
export function sessionStartLabel(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})T/.exec(iso);
  const t = hhmm(iso);
  return m && t ? `${m[1]}/${m[2]}/${m[3]} ${t}` : iso;
}

export function conflictSessions(err: ApiError): ConflictSession[] {
  const raw = err.details.sessions;
  if (!Array.isArray(raw)) return [];
  return raw.flatMap((s) => {
    const r = s as { id?: unknown; course_name?: unknown; start_at?: unknown; end_at?: unknown; reason?: unknown };
    if (typeof r.id !== "number" || typeof r.course_name !== "string" || typeof r.start_at !== "string") return [];
    return [{ id: r.id, course_name: r.course_name, start: sessionStartLabel(r.start_at), end: typeof r.end_at === "string" ? (hhmm(r.end_at) ?? "") : "", reason: r.reason === "coach" ? "coach" : "classroom" } as ConflictSession];
  });
}

const CODE_FIELD: Record<string, CourseField> = {
  INVALID_COACH: "coach_id",
  COURSE_VENUE_NOT_CLASSROOM: "classroom_id",
  SEAT_LIMIT_EXCEEDS_CAPACITY: "seat_limit",
};

/** 依 code＋details.fields 對應欄位；對不上的回 form（衝突場次另由 conflictSessions 取得）。 */
export function mapCourseServerError(err: ApiError): CourseErrors & { form?: FieldError } {
  const hint = suggestionForError(err.code, err.details) ?? undefined;
  if (err.code === "VALIDATION_ERROR") {
    const fields = (err.details as { fields?: { field?: string; reason?: string }[] }).fields ?? [];
    const out: CourseErrors = {};
    for (const { field, reason } of fields) {
      if ((COURSE_FIELD_ORDER as string[]).includes(field ?? "")) out[field as CourseField] = { message: reason || "格式不正確" };
    }
    if (Object.keys(out).length > 0) return out;
  }
  const field = CODE_FIELD[err.code];
  if (field) return { [field]: { message: messageForError(err), hint } };
  return { form: { message: messageForError(err), hint } };
}

// ── 場次排定（Story 8.2）──
export type SessionValues = { date: string; start: string; end: string };
export type SessionField = keyof SessionValues;
export type SessionErrors = Partial<Record<SessionField, string>>;

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

export function validateSession(v: SessionValues): SessionErrors {
  const e: SessionErrors = {};
  if (!DATE_RE.test(v.date)) e.date = "請選擇日期";
  if (!TIME_RE.test(v.start)) e.start = "請選擇開始時間";
  if (!TIME_RE.test(v.end)) e.end = "請選擇結束時間";
  else if (TIME_RE.test(v.start) && v.end <= v.start) e.end = "結束時間須晚於開始時間";
  return e;
}

/** 表單的日期＋時間（台北時間）→ 後端時間字串。 */
export const toTaipeiIso = (date: string, time: string) => `${date}T${time}:00+08:00`;

/** 場次清單的時間欄：「2026/11/20 10:00–11:00」。 */
export function sessionRangeLabel(startIso: string, endIso: string): string {
  const end = hhmm(endIso);
  return end ? `${sessionStartLabel(startIso)}–${end}` : sessionStartLabel(startIso);
}

/** 排定場次失敗的訊息與建議行：只有衝突有建議行（營業時間錯誤的既有建議行是「整點」，不適用於課程）。 */
export function sessionServerError(err: ApiError): { message: string; hint: string | null } {
  return {
    message: messageForError(err),
    hint: err.code === "COURSE_SCHEDULE_CONFLICT" ? suggestionForError(err.code, err.details) : null,
  };
}
