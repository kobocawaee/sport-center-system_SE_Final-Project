// 員工表單的驗證與伺服器錯誤對應（規則與後端一致；伺服器端才是安全邊界）。
import { ApiError, messageForError, suggestionForError } from "../../shared/errors";
import { STAFF_ROLES } from "../../shared/roles";
import { PASSWORD_RULE, validatePasswordRule } from "../identity/registerForm";

export type StaffField = "name" | "role" | "phone" | "username" | "password";
export type StaffValues = Record<StaffField, string>;
type FieldError = { message: string; hint?: string };
export type StaffErrors = Partial<Record<StaffField, FieldError>>;
export const STAFF_FIELD_ORDER: StaffField[] = ["name", "role", "phone", "username", "password"];

export const USERNAME_RULE = "1～50 碼，不可含空白；英文字母一律轉為小寫";

/** 與後端 `normalize_username` 同規則：去頭尾空白、轉小寫、1～50 碼、不可含空白。 */
export function normalizeUsername(raw: string): string {
  return raw.trim().toLowerCase();
}

export function validateStaff(v: StaffValues, mode: "create" | "edit"): StaffErrors {
  const e: StaffErrors = {};
  const name = v.name.trim();
  if (!name) e.name = { message: "請填寫姓名" };
  else if (name.length > 50) e.name = { message: "姓名不可超過 50 字" };
  if (!(STAFF_ROLES as readonly string[]).includes(v.role)) e.role = { message: "請選擇角色" };
  if (!v.phone.trim()) e.phone = { message: "請填寫電話" };
  else if (!/^[0-9+-]{8,20}$/.test(v.phone.trim())) e.phone = { message: "電話格式不正確（8～20 碼數字，可含 + 與 -）" };
  if (mode === "create") {
    const u = normalizeUsername(v.username);
    if (!u) e.username = { message: "請填寫員工帳號" };
    else if (u.length > 50 || /\s/.test(u)) e.username = { message: `員工帳號格式不正確（${USERNAME_RULE}）` };
    if (!v.password) e.password = { message: "請輸入初始密碼" };
    else {
      const rule = validatePasswordRule(v.password);
      if (rule) e.password = { message: rule };
    }
  }
  return e;
}

/** 依 code 對應欄位；對不上的回 form。 */
export function mapStaffServerError(err: ApiError): StaffErrors & { form?: FieldError } {
  const hint = suggestionForError(err.code) ?? undefined;
  switch (err.code) {
    case "USERNAME_TAKEN":
      return { username: { message: messageForError(err), hint } };
    case "WEAK_PASSWORD":
      return { password: { message: PASSWORD_RULE } };
    case "LAST_ADMIN":
      return { role: { message: messageForError(err), hint } };
    case "VALIDATION_ERROR": {
      const fields = (err.details as { fields?: { field?: string }[] }).fields ?? [];
      const out: StaffErrors = {};
      for (const { field } of fields) {
        if (field === "name" || field === "role" || field === "phone" || field === "username") {
          out[field] = { message: "格式不正確" };
        }
      }
      if (Object.keys(out).length > 0) return out;
      break;
    }
  }
  return { form: { message: messageForError(err), hint } };
}
