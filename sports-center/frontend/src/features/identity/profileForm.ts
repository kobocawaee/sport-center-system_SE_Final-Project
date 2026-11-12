// 個人資料表單：電話與 Email 的驗證與伺服器錯誤對應（規則與後端一致，伺服器端才是安全邊界）。
import { ApiError, messageForError } from "../../shared/errors";
import { normalizeEmail } from "./registerForm";

export type ProfileField = "phone" | "email";
export type ProfileErrors = Partial<Record<ProfileField, string>>;

export function validateProfile(v: Record<ProfileField, string>): ProfileErrors {
  const errors: ProfileErrors = {};
  if (!v.phone.trim()) errors.phone = "請填寫電話";
  else if (!/^[0-9+-]{8,20}$/.test(v.phone.trim())) errors.phone = "電話格式不正確（8～20 碼數字，可含 + 與 -）";
  if (!v.email.trim()) errors.email = "請填寫 Email";
  else if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(normalizeEmail(v.email))) errors.email = "Email 格式不正確";
  return errors;
}

/** 依 code 對應欄位；對不上的回 form 訊息。 */
export function mapProfileError(err: ApiError): ProfileErrors & { form?: string } {
  if (err.code === "EMAIL_TAKEN") return { email: messageForError(err) };
  if (err.code === "VALIDATION_ERROR") {
    const fields = (err.details as { fields?: { field?: string }[] }).fields ?? [];
    const out: ProfileErrors = {};
    for (const { field } of fields) {
      if (field === "phone") out.phone = "電話格式不正確";
      if (field === "email") out.email = "Email 格式不正確";
    }
    if (Object.keys(out).length > 0) return out;
  }
  return { form: messageForError(err) };
}
