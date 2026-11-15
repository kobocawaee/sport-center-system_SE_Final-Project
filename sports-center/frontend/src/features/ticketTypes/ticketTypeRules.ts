// 票種表單的驗證與伺服器錯誤對應（規則與後端一致；伺服器端才是安全邊界）。
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";

export const TICKET_KINDS = ["single", "punch_card", "monthly"] as const;
export const USES_MAX = 999;
export const VALID_DAYS_MAX = 3650;
export const PRICE_MAX = 1_000_000;

export type TicketField = "name" | "venue_id" | "kind" | "uses" | "valid_days" | "price";
export type TicketValues = Record<TicketField, string>;
type FieldError = { message: string; hint?: string };
export type TicketErrors = Partial<Record<TicketField, FieldError>>;
export const TICKET_FIELD_ORDER: TicketField[] = ["name", "venue_id", "kind", "uses", "valid_days", "price"];

const INT = /^[0-9]+$/;
const inRange = (raw: string, max: number) => INT.test(raw.trim()) && Number(raw) >= 1 && Number(raw) <= max;

export function validateTicketType(v: TicketValues): TicketErrors {
  const e: TicketErrors = {};
  const name = v.name.trim();
  if (!name) e.name = { message: "請填寫票種名稱" };
  else if (name.length > 100) e.name = { message: "票種名稱不可超過 100 字" };
  if (!v.venue_id) e.venue_id = { message: "請選擇適用場地" };
  if (!(TICKET_KINDS as readonly string[]).includes(v.kind)) e.kind = { message: "請選擇票種類型" };
  if (v.kind === "punch_card" && !inRange(v.uses, USES_MAX)) e.uses = { message: `次數須為 1～${USES_MAX} 的整數` };
  if (!inRange(v.valid_days, VALID_DAYS_MAX)) e.valid_days = { message: `有效天數須為 1～${VALID_DAYS_MAX} 的整數` };
  if (!inRange(v.price, PRICE_MAX)) e.price = { message: `價格須為 1～${PRICE_MAX.toLocaleString("en-US")} 的整數（元）` };
  return e;
}

/** 依 code＋details.fields 對應欄位；對不上的回 form。 */
export function mapTicketServerError(err: ApiError): TicketErrors & { form?: FieldError } {
  const hint = suggestionForError(err.code) ?? undefined;
  if (err.code === "VALIDATION_ERROR") {
    const fields = (err.details as { fields?: { field?: string; reason?: string }[] }).fields ?? [];
    const out: TicketErrors = {};
    for (const { field, reason } of fields) {
      // 後端 reason 為不含輸入值的中文說明（例如「計次卡須填寫次數」），有就直接顯示
      if ((TICKET_FIELD_ORDER as string[]).includes(field ?? "")) out[field as TicketField] = { message: reason || "格式不正確" };
    }
    if (Object.keys(out).length > 0) return out;
  }
  if (err.code === "TICKET_VENUE_NOT_ENTRY") return { venue_id: { message: messageForError(err), hint } };
  return { form: { message: messageForError(err), hint } };
}
