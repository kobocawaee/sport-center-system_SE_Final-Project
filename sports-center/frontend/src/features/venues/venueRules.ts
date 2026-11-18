// 場地表單的驗證與伺服器錯誤對應（規則與後端一致；伺服器端才是安全邊界）。
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";

export const USAGE_MODES = ["reservation", "entry", "course"] as const;
export const VENUE_STATUSES = ["open", "maintenance", "disabled"] as const;
export const CAPACITY_MAX = 100_000;

export type VenueField = "name" | "venue_type" | "usage_mode" | "capacity" | "open_time" | "close_time";
export type VenueValues = Record<VenueField, string>;
type FieldError = { message: string; hint?: string };
export type VenueErrors = Partial<Record<VenueField, FieldError>>;
export const VENUE_FIELD_ORDER: VenueField[] = ["name", "venue_type", "usage_mode", "capacity", "open_time", "close_time"];

/** 與後端 `normalize_venue_type` 同規則：NFKC 全形半形正規化＋去頭尾空白（「羽球場 」與全形「羽球場」同一類型）。 */
export function normalizeVenueType(raw: string): string {
  return raw.normalize("NFKC").trim();
}

/** 在既有類型中不分大小寫找出相符者，回傳既有的寫法（與後端同規則：既有寫法優先）。 */
export function findExistingType(options: string[], typed: string): string | undefined {
  const key = normalizeVenueType(typed).toLowerCase();
  return options.find((o) => o.toLowerCase() === key);
}

/** 由場地清單去重取得既有類型（已正規化、不分大小寫，保留首次出現的寫法與順序）。 */
export function distinctVenueTypes(venues: { venue_type: string }[]): string[] {
  const seen = new Map<string, string>();
  for (const v of venues) {
    const t = normalizeVenueType(v.venue_type);
    if (!seen.has(t.toLowerCase())) seen.set(t.toLowerCase(), t);
  }
  return [...seen.values()];
}

const HHMM = /^([01][0-9]|2[0-3]):[0-5][0-9]$/;

export function validateVenue(v: VenueValues): VenueErrors {
  const e: VenueErrors = {};
  const name = v.name.trim();
  if (!name) e.name = { message: "請填寫場地名稱" };
  else if (name.length > 50) e.name = { message: "場地名稱不可超過 50 字" };
  const type = normalizeVenueType(v.venue_type);
  if (!type) e.venue_type = { message: "請選擇或輸入場地類型" };
  else if (type.length > 30) e.venue_type = { message: "場地類型不可超過 30 字" };
  if (!(USAGE_MODES as readonly string[]).includes(v.usage_mode)) e.usage_mode = { message: "請選擇使用方式" };
  const cap = v.capacity.trim();
  if (!cap) e.capacity = { message: "請填寫容量" };
  else if (!/^[0-9]+$/.test(cap) || Number(cap) < 1 || Number(cap) > CAPACITY_MAX) {
    e.capacity = { message: `容量須為 1～${CAPACITY_MAX} 的整數` };
  }
  if (!HHMM.test(v.open_time)) e.open_time = { message: "請填寫開放時間（HH:MM）" };
  if (!HHMM.test(v.close_time)) e.close_time = { message: "請填寫關閉時間（HH:MM）" };
  if (!e.open_time && !e.close_time && v.open_time >= v.close_time) {
    e.close_time = { message: "關閉時間須晚於開放時間（不可跨午夜）" };
  }
  return e;
}

/** 依 code＋details.fields 對應欄位；對不上的回 form。 */
export function mapVenueServerError(err: ApiError): VenueErrors & { form?: FieldError } {
  const hint = suggestionForError(err.code) ?? undefined;
  if (err.code === "VALIDATION_ERROR") {
    const fields = (err.details as { fields?: { field?: string }[] }).fields ?? [];
    const out: VenueErrors = {};
    for (const { field } of fields) {
      if ((VENUE_FIELD_ORDER as string[]).includes(field ?? "")) {
        out[field as VenueField] = { message: "格式不正確" };
      }
    }
    if (out.close_time && !fields.some((f) => f.field === "open_time")) {
      out.close_time = { message: "關閉時間須晚於開放時間（不可跨午夜）" };
    } else if (out.open_time && !fields.some((f) => f.field === "close_time")) {
      out.open_time = { message: "開放時間須早於關閉時間（不可跨午夜）" };
    }
    if (Object.keys(out).length > 0) return out;
  }
  return { form: { message: messageForError(err), hint } };
}
