// 註冊表單的欄位驗證與伺服器錯誤對應（純函式，便於測試）。規則與後端一致，伺服器端才是安全邊界。
import { ApiError } from "../../shared/errors";

export type RegisterField = "name" | "birth_date" | "phone" | "email" | "password";
export type RegisterValues = Record<RegisterField, string>;
export type FieldErrors = Partial<Record<RegisterField, { message: string; hint?: string; loginLink?: boolean }>>;

// 欄位順序即畫面順序，失敗後焦點移到第一個錯誤欄
export const FIELD_ORDER: RegisterField[] = ["name", "birth_date", "phone", "email", "password"];

export const PASSWORD_MAX = 128;
export const PASSWORD_RULE = "密碼須為 8～128 碼，且須包含英文字母與數字";
const REQUIRED_LABEL: Record<RegisterField, string> = {
  name: "姓名",
  birth_date: "生日",
  phone: "電話",
  email: "Email",
  password: "密碼",
};

export function normalizeEmail(email: string): string {
  return email.trim().toLowerCase();
}

export function validatePasswordRule(pw: string): string | null {
  if (pw.length > PASSWORD_MAX) return `密碼不可超過 ${PASSWORD_MAX} 碼`;
  if (pw.length < 8 || !/[A-Za-z]/.test(pw) || !/[0-9]/.test(pw)) return PASSWORD_RULE;
  return null;
}

export function validateRegister(v: RegisterValues): FieldErrors {
  const errors: FieldErrors = {};
  for (const f of FIELD_ORDER) {
    if (!v[f].trim()) errors[f] = { message: `請填寫${REQUIRED_LABEL[f]}` };
  }
  if (!errors.phone && !/^[0-9+-]{8,20}$/.test(v.phone.trim())) {
    errors.phone = { message: "電話格式不正確", hint: "請輸入 8～20 碼數字，可含 + 與 -" };
  }
  if (!errors.email && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(normalizeEmail(v.email))) {
    errors.email = { message: "Email 格式不正確", hint: "請輸入像 name@example.com 的信箱" };
  }
  if (!errors.password) {
    const msg = validatePasswordRule(v.password);
    if (msg) errors.password = { message: msg };
  }
  return errors;
}

/** 依 error.code 與 details 對應到欄位；不比對 message。 */
export function mapServerError(err: ApiError): FieldErrors {
  if (err.code === "EMAIL_TAKEN") {
    return { email: { message: "此 Email 已被註冊", hint: "請改用其他 Email，或直接登入。", loginLink: true } };
  }
  if (err.code === "WEAK_PASSWORD") return { password: { message: PASSWORD_RULE } };
  if (err.code === "VALIDATION_ERROR") {
    const fields = (err.details as { fields?: { field?: string }[] }).fields ?? [];
    const out: FieldErrors = {};
    for (const { field } of fields) {
      if (field && (FIELD_ORDER as string[]).includes(field)) {
        out[field as RegisterField] = { message: `${REQUIRED_LABEL[field as RegisterField]}格式不正確或未填寫` };
      }
    }
    return out;
  }
  return {};
}
