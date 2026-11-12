import { describe, expect, it } from "vitest";
import { ApiError } from "../../shared/errors";
import { mapMemberServerError, validateMember } from "./memberRules";

const ok = { name: "周美華", birth_date: "1985-03-04", phone: "0922333444", email: "New@X.com" };

describe("validateMember", () => {
  it("合格資料無錯誤（Email 去空白轉小寫後比對）", () => {
    expect(validateMember({ ...ok, email: " New@X.com " }, "create")).toEqual({});
  });
  it("必填與格式", () => {
    const e = validateMember({ name: " ", birth_date: "", phone: "abc", email: "x" }, "create");
    expect(Object.keys(e).sort()).toEqual(["birth_date", "email", "name", "phone"]);
  });
  it("編輯不檢查 Email（不可改）", () => {
    expect(validateMember({ ...ok, email: "" }, "edit")).toEqual({});
  });
});

describe("mapMemberServerError", () => {
  it("EMAIL_TAKEN 對應 Email 欄並附建議行", () => {
    const e = mapMemberServerError(new ApiError("EMAIL_TAKEN", 409));
    expect(e.email?.message).toBe("此 Email 已被註冊");
    expect(e.email?.hint).toBe("請改用其他 Email。");
  });
  it("VALIDATION_ERROR 依 details 對應欄位；對不上時回 form", () => {
    expect(mapMemberServerError(new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "phone" }] })).phone).toBeTruthy();
    expect(mapMemberServerError(new ApiError("FORBIDDEN", 403)).form?.message).toBe("您沒有權限執行此操作");
  });
});
