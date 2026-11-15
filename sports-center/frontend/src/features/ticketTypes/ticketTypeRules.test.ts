import { describe, expect, it } from "vitest";
import { ApiError } from "../../shared/errors";
import { mapTicketServerError, validateTicketType, type TicketValues } from "./ticketTypeRules";

const ok: TicketValues = { name: "健身房10次卡", venue_id: "1", kind: "punch_card", uses: "10", valid_days: "90", price: "1000" };

describe("ticketTypeRules", () => {
  it("合法值沒有錯誤；單次票與月票不檢查次數", () => {
    expect(validateTicketType(ok)).toEqual({});
    expect(validateTicketType({ ...ok, kind: "single", uses: "" })).toEqual({});
    expect(validateTicketType({ ...ok, kind: "monthly", uses: "" })).toEqual({});
  });

  it("計次卡缺次數或次數為 0 擋下", () => {
    expect(validateTicketType({ ...ok, uses: "" }).uses).toBeTruthy();
    expect(validateTicketType({ ...ok, uses: "0" }).uses).toBeTruthy();
    expect(validateTicketType({ ...ok, uses: "1000" }).uses).toBeTruthy();
  });

  it("名稱空白、天數 0、價格 0、未選場地或類型都擋下", () => {
    const e = validateTicketType({ name: "  ", venue_id: "", kind: "", uses: "", valid_days: "0", price: "0" });
    expect(Object.keys(e).sort()).toEqual(["kind", "name", "price", "valid_days", "venue_id"]);
  });

  it("伺服器錯誤：欄位對應、非入場制場地掛在場地欄、其他為表單層級", () => {
    const fields = new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "uses", reason: "計次卡須填寫次數" }] });
    expect(mapTicketServerError(fields).uses?.message).toBe("計次卡須填寫次數");
    const noReason = new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "price" }] });
    expect(mapTicketServerError(noReason).price?.message).toBe("格式不正確");
    expect(mapTicketServerError(new ApiError("TICKET_VENUE_NOT_ENTRY", 422)).venue_id?.message).toBe("票種只能適用於入場制場地");
    expect(mapTicketServerError(new ApiError("FORBIDDEN", 403)).form?.message).toBeTruthy();
  });
});
