import { describe, expect, it } from "vitest";
import { ApiError, errorMessage, GENERIC_ERROR_MESSAGE, messageForError, parseApiError, suggestionForError } from "./errors";
import { statusLabel } from "./statusLabels";

describe("錯誤處理", () => {
  it("已知 code 取對應中文", () => {
    expect(errorMessage("FORBIDDEN")).toBe("您沒有權限執行此操作");
  });
  it("後端通用碼 METHOD_NOT_ALLOWED、HTTP_ERROR 都有中文訊息", () => {
    expect(errorMessage("METHOD_NOT_ALLOWED")).not.toBe(GENERIC_ERROR_MESSAGE);
    expect(errorMessage("HTTP_ERROR")).not.toBe(GENERIC_ERROR_MESSAGE);
  });
  it("未知 code 顯示通用訊息且不拋例外", () => {
    expect(errorMessage("SOMETHING_NEW")).toBe(GENERIC_ERROR_MESSAGE);
    expect(errorMessage(undefined)).toBe(GENERIC_ERROR_MESSAGE);
  });
  it("依 code 解析、忽略 message", () => {
    const e = parseApiError(409, { error: { code: "RESERVATION_OVERLAP", message: "任意文字", details: { a: 1 } } });
    expect(e).toBeInstanceOf(ApiError);
    expect([e.code, e.status, e.details]).toEqual(["RESERVATION_OVERLAP", 409, { a: 1 }]);
  });
  it("body 格式不符時退為 INTERNAL_ERROR", () => {
    expect(parseApiError(502, "<html>").code).toBe("INTERNAL_ERROR");
    expect(parseApiError(500, null).code).toBe("INTERNAL_ERROR");
  });
  it("取消預約的錯誤碼有中文訊息（Story 6.2）", () => {
    expect(errorMessage("CANCEL_AFTER_START")).toBe("已開始，無法取消");
    expect(errorMessage("RESERVATION_NOT_CANCELLABLE")).toBe("這筆預約目前無法取消");
    expect(errorMessage("REFUND_EXCEEDS_PAYMENT")).toBe("無法退費：沒有可退的付款金額");
  });
  it("狀態字典查不到回原值", () => {
    expect(statusLabel("reservation", "unknown_state")).toBe("unknown_state");
  });
});

describe("messageForError", () => {
  it("TOO_MANY_ATTEMPTS 帶 retry_after_minutes 時顯示剩餘分鐘", () => {
    const e = new ApiError("TOO_MANY_ATTEMPTS", 429, { retry_after_minutes: 7 });
    expect(messageForError(e)).toBe("嘗試次數過多，請 7 分鐘後再試");
  });
  it("缺少或不合法的 details 退為不含數字的訊息", () => {
    expect(messageForError(new ApiError("TOO_MANY_ATTEMPTS", 429))).toBe("嘗試次數過多，請稍後再試");
    expect(messageForError(new ApiError("TOO_MANY_ATTEMPTS", 429, { retry_after_minutes: "x" }))).toBe(
      "嘗試次數過多，請稍後再試",
    );
  });
  it("其他 code 走字典；null 為通用訊息", () => {
    expect(messageForError(new ApiError("ACCOUNT_DISABLED", 403))).toBe("此帳號已停用");
    expect(messageForError(new ApiError("WRONG_OLD_PASSWORD", 422))).toBe("目前的密碼不正確");
    expect(messageForError(new ApiError("FIELD_NOT_EDITABLE", 422))).toBe("姓名與生日不可自行修改，請洽櫃檯");
    expect(messageForError(null)).toBe(GENERIC_ERROR_MESSAGE);
  });
});

describe("Story 2.4 員工帳號錯誤碼", () => {
  it("USERNAME_TAKEN、LAST_ADMIN 有專屬中文訊息", () => {
    expect(errorMessage("USERNAME_TAKEN")).toBe("此員工帳號已存在");
    expect(errorMessage("LAST_ADMIN")).toBe("至少需保留一位啟用中的系統管理員");
  });
});

describe("規則參數錯誤", () => {
  it("RULE_PARAMETER_OUT_OF_RANGE 有中文訊息且不含輸入值", () => {
    expect(errorMessage("RULE_PARAMETER_OUT_OF_RANGE")).toBe("數值超出允許範圍");
  });
});

describe("計價相關錯誤", () => {
  it("PRICE_RULE_EXISTS、PAST_EFFECTIVE_DATE 有中文訊息", () => {
    expect(errorMessage("PRICE_RULE_EXISTS")).toBe("同場地、同時段類型、同生效日已有價格規則");
    expect(errorMessage("PAST_EFFECTIVE_DATE")).toBe("生效日不可早於今天");
  });

  it("OUT_OF_WINDOW 有中文訊息", () => {
    expect(errorMessage("OUT_OF_WINDOW")).toBe("僅開放今天至第 14 天的使用日");
  });

  it("NO_PRICE_RULE 有中文訊息", () => {
    expect(errorMessage("NO_PRICE_RULE")).toBe("此場地尚未設定價格");
  });
});

describe("每日預約上限（R10）", () => {
  it("預約付款的錯誤碼有中文訊息，逾期不聲稱已取消", () => {
    expect(errorMessage("PAYMENT_DEADLINE_PASSED")).toBe("已超過繳費期限，無法付款");
    expect(errorMessage("RESERVATION_NOT_PAYABLE")).toBe("此預約目前無法付款");
  });

  it("DAILY_CAP_EXCEEDED 有中文訊息；帶 details 時含已預約、本次與上限小時數", () => {
    expect(errorMessage("DAILY_CAP_EXCEEDED")).toBe("已超過每日預約上限");
    const e = new ApiError("DAILY_CAP_EXCEEDED", 422, { booked_hours: 1, requested_hours: 2, cap_hours: 2 });
    expect(messageForError(e)).toBe("已預約 1 小時，本次 2 小時，合計超過每日上限 2 小時");
    expect(suggestionForError("DAILY_CAP_EXCEEDED", e.details)).toBe("請減少選取的時段，或改選其他使用日。");
  });
});

describe("SUSPENDED（Story 7.2）", () => {
  it("帶結束日時顯示完整年份的結束日；建議行照 EXPERIENCE", () => {
    const e = new ApiError("SUSPENDED", 422, { end_date: "2026-12-16" });
    expect(messageForError(e)).toBe("您目前被停權至 2026/12/16，期間無法預約與報名");
    expect(suggestionForError("SUSPENDED", e.details)).toBe("停權期間仍可入場與取消既有預約；停權期滿後即可再預約與報名。");
  });
  it("缺結束日或格式不符時退回固定文案，不顯示 undefined", () => {
    expect(messageForError(new ApiError("SUSPENDED", 422, {}))).toBe("您目前被停權，期間無法預約與報名");
    expect(messageForError(new ApiError("SUSPENDED", 422, { end_date: "bad" }))).toBe("您目前被停權，期間無法預約與報名");
    expect(errorMessage("SUSPENDED")).toBe("您目前被停權，期間無法預約與報名");
  });
});

describe("付款相關錯誤", () => {
  it("ALREADY_PAID、IDEMPOTENCY_KEY_* 有中文訊息", () => {
    expect(errorMessage("ALREADY_PAID")).toBe("這筆已經付款完成，不需重複付款");
    expect(errorMessage("IDEMPOTENCY_KEY_REQUIRED")).not.toBe(GENERIC_ERROR_MESSAGE);
    expect(errorMessage("IDEMPOTENCY_KEY_REUSED")).not.toBe(GENERIC_ERROR_MESSAGE);
  });
  it("VALIDATION_ERROR 且 details 指出 Idempotency-Key 時改顯示付款請求訊息", () => {
    const e = new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "Idempotency-Key", reason: "x" }] });
    expect(messageForError(e)).toBe(errorMessage("IDEMPOTENCY_KEY_REQUIRED"));
    expect(messageForError(new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "name" }] }))).toBe(
      errorMessage("VALIDATION_ERROR"),
    );
  });
});

describe("課程錯誤碼（Story 8.1）", () => {
  it("四個碼都有中文訊息", () => {
    expect(errorMessage("INVALID_COACH")).toBe("教練須為啟用中教練");
    expect(errorMessage("COURSE_VENUE_NOT_CLASSROOM")).toBe("教室須為課程制場地");
    expect(errorMessage("SEAT_LIMIT_EXCEEDS_CAPACITY")).toBe("名額不可超過教室容量");
    expect(errorMessage("COURSE_SCHEDULE_CONFLICT")).toBe("場次時間衝突");
    expect(errorMessage("SESSION_ALREADY_CANCELLED")).toBe("這個場次已停課"); // EXPERIENCE.md 第 279 行，無建議行
    expect(suggestionForError("SESSION_ALREADY_CANCELLED")).toBeNull();
  });
  it("COURSE_SCHEDULE_CONFLICT 的建議行依 details.context 分支：course_update 與其他情況（8.2）不同", () => {
    expect(suggestionForError("COURSE_SCHEDULE_CONFLICT", { context: "course_update" })).toBe("請改選其他教練或教室，或先調整衝突的場次。");
    expect(suggestionForError("COURSE_SCHEDULE_CONFLICT", {})).toBe("請調整場次時間後再儲存。");
    expect(suggestionForError("COURSE_SCHEDULE_CONFLICT")).toBe("請調整場次時間後再儲存。");
    expect(suggestionForError("COURSE_SCHEDULE_CONFLICT", { context: "other" })).toBe("請調整場次時間後再儲存。");
  });
});

describe("課程報名錯誤碼（Story 8.3）", () => {
  it("ENROLLMENT_NOT_CANCELLABLE 有中文訊息（Story 8.5）", () => {
    expect(errorMessage("ENROLLMENT_NOT_CANCELLABLE")).toBe("這筆報名目前無法取消");
  });

  it("ENROLLMENT_NOT_PAYABLE 有中文訊息（Story 8.6）", () => {
    expect(errorMessage("ENROLLMENT_NOT_PAYABLE")).toBe("這筆報名目前無法付款");
  });

  it("SESSION_FULL 帶候補建議行；SESSION_NOT_FULL、WAITLIST_CLOSED 文案（N 取自 details）", () => {
    expect(errorMessage("SESSION_FULL")).toBe("這個場次已額滿");
    expect(suggestionForError("SESSION_FULL")).toBe("您可以加入候補，候補不需先付款。");
    expect(errorMessage("SESSION_NOT_FULL")).toBe("還有名額");
    expect(suggestionForError("SESSION_NOT_FULL")).toBe("請直接報名。");
    expect(messageForError(new ApiError("WAITLIST_CLOSED", 422, { waitlist_cutoff_hours: 3 }))).toBe("距開始 3 小時以內，已額滿且不開放候補");
    expect(suggestionForError("WAITLIST_CLOSED")).toBe("請改選其他場次。");
  });
  it("ALREADY_ENROLLED 與不可報名三碼的訊息與建議行（EXPERIENCE.md 第 217、270 行）", () => {
    expect(errorMessage("ALREADY_ENROLLED")).toBe("已報名或候補");
    expect(suggestionForError("ALREADY_ENROLLED")).toBe("請到「我的紀錄」的課程報名分頁查看目前狀態。");
    for (const code of ["COURSE_INACTIVE", "SESSION_NOT_OPEN", "SESSION_STARTED"]) {
      expect(errorMessage(code)).toBe("這個課程或場次目前無法報名");
      expect(suggestionForError(code)).toBe("請改選其他場次。");
    }
  });
  it("SESSION_ENROLLMENT_CHANGED 有中文訊息", () => {
    expect(errorMessage("SESSION_ENROLLMENT_CHANGED")).toBe("報名狀況剛有變動，請重新確認後再停課");
  });
});
