import { describe, expect, it } from "vitest";
import { ApiError } from "../../shared/errors";
import { mapServerError, normalizeEmail, validateRegister, type RegisterValues } from "./registerForm";

const ok: RegisterValues = {
  name: "王小明",
  birth_date: "1990-05-01",
  phone: "0912345678",
  email: "A@x.com",
  password: "Abc12345",
};

describe("註冊表單驗證", () => {
  it("合格資料沒有錯誤", () => {
    expect(validateRegister(ok)).toEqual({});
  });
  it("Email 轉小寫並去空白", () => {
    expect(normalizeEmail("  A@X.com ")).toBe("a@x.com");
  });
  it("必填欄位缺漏逐欄回報", () => {
    const errors = validateRegister({ ...ok, name: "", birth_date: "" });
    expect(Object.keys(errors)).toEqual(["name", "birth_date"]);
  });
  it.each(["Ab12345", "12345678", "abcdefgh", "Ab1" + "x".repeat(126)])("弱密碼被擋：%s", (password) => {
    expect(validateRegister({ ...ok, password }).password).toBeDefined();
  });
  it("128 碼密碼通過", () => {
    expect(validateRegister({ ...ok, password: "Ab1" + "x".repeat(125) }).password).toBeUndefined();
  });
});

describe("伺服器錯誤對應", () => {
  it("EMAIL_TAKEN 標在 Email 欄並附登入連結", () => {
    const m = mapServerError(new ApiError("EMAIL_TAKEN", 409));
    expect(m.email?.loginLink).toBe(true);
  });
  it("WEAK_PASSWORD 標在密碼欄", () => {
    expect(mapServerError(new ApiError("WEAK_PASSWORD", 422)).password).toBeDefined();
  });
  it("VALIDATION_ERROR 依 details.fields 對應欄位", () => {
    const m = mapServerError(new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "phone" }, { field: "x" }] }));
    expect(Object.keys(m)).toEqual(["phone"]);
  });
  it("其他 code 不對應欄位", () => {
    expect(mapServerError(new ApiError("INTERNAL_ERROR", 500))).toEqual({});
  });
});
