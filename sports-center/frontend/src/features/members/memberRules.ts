// 代註冊／編輯會員表單的驗證與伺服器錯誤對應（規則與後端一致；伺服器端才是安全邊界）。
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";
import { normalizeEmail } from "../identity/registerForm";

export type MemberField = "name" | "birth_date" | "phone" | "email";
export type MemberValues = Record<MemberField, string>;
type FieldError = { message: string; hint?: string };
export type MemberErrors = Partial<Record<MemberField, FieldError>>;
export const MEMBER_FIELD_ORDER: MemberField[] = ["name", "birth_date", "phone", "email"];

export function validateMember(v: MemberValues, mode: "create" | "edit"): MemberErrors {
  const e: MemberErrors = {};
  const name = v.name.trim();
  if (!name) e.name = { message: "請填寫姓名" };
  else if (name.length > 50) e.name = { message: "姓名不可超過 50 字" };
  if (!v.birth_date.trim()) e.birth_date = { message: "請填寫生日" };
  else if (!/^\d{4}-\d{2}-\d{2}$/.test(v.birth_date.trim())) e.birth_date = { message: "生日格式不正確" };
  if (!v.phone.trim()) e.phone = { message: "請填寫電話" };
  else if (!/^[0-9+-]{8,20}$/.test(v.phone.trim())) e.phone = { message: "電話格式不正確", hint: "請輸入 8～20 碼數字，可含 + 與 -。" };
  if (mode === "create") {
    if (!v.email.trim()) e.email = { message: "請填寫 Email" };
    else if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(normalizeEmail(v.email))) {
      e.email = { message: "Email 格式不正確", hint: "請輸入像 name@example.com 的信箱。" };
    }
  }
  return e;
}

/** 依 code 對應欄位；對不上的回 form。 */
export function mapMemberServerError(err: ApiError): MemberErrors & { form?: FieldError } {
  const hint = suggestionForError(err.code) ?? undefined;
  if (err.code === "EMAIL_TAKEN") return { email: { message: messageForError(err), hint } };
  if (err.code === "VALIDATION_ERROR") {
    const fields = (err.details as { fields?: { field?: string }[] }).fields ?? [];
    const out: MemberErrors = {};
    for (const { field } of fields) {
      if (field && (MEMBER_FIELD_ORDER as string[]).includes(field)) out[field as MemberField] = { message: "格式不正確或未填寫" };
    }
    if (Object.keys(out).length > 0) return out;
  }
  return { form: { message: messageForError(err), hint } };
}
