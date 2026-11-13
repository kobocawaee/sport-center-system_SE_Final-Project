import { describe, expect, it } from "vitest";
import { ApiError } from "../../shared/errors";
import { distinctVenueTypes, findExistingType, mapVenueServerError, normalizeVenueType, validateVenue, type VenueValues } from "./venueRules";

const ok: VenueValues = { name: "羽球場A", venue_type: "羽球場", usage_mode: "reservation", capacity: "4", open_time: "08:00", close_time: "22:00" };

describe("venueRules", () => {
  it("類型 NFKC＋trim：尾端空白與全形視為同一類型，並可去重", () => {
    expect(normalizeVenueType("羽球場 ")).toBe("羽球場");
    expect(normalizeVenueType("　羽球場　")).toBe("羽球場");
    expect(normalizeVenueType("ＢＡＤ")).toBe("BAD");
    expect(distinctVenueTypes([{ venue_type: "羽球場" }, { venue_type: "羽球場 " }, { venue_type: "健身房" }])).toEqual(["羽球場", "健身房"]);
  });

  it("類型不分大小寫：去重保留首次寫法，並能找出既有類型", () => {
    expect(distinctVenueTypes([{ venue_type: "Badminton" }, { venue_type: "badminton" }, { venue_type: "Yoga" }])).toEqual(["Badminton", "Yoga"]);
    expect(findExistingType(["Badminton", "Yoga"], " badminton ")).toBe("Badminton");
    expect(findExistingType(["Badminton"], "Squash")).toBeUndefined();
  });

  it("合法資料沒有錯誤", () => {
    expect(validateVenue(ok)).toEqual({});
  });

  it("缺漏、容量非正整數、開放不早於關閉都有欄位錯誤", () => {
    const e = validateVenue({ ...ok, name: " ", venue_type: " ", usage_mode: "", capacity: "0" });
    expect(Object.keys(e).sort()).toEqual(["capacity", "name", "usage_mode", "venue_type"]);
    expect(validateVenue({ ...ok, capacity: "1.5" }).capacity).toBeTruthy();
    expect(validateVenue({ ...ok, open_time: "22:00", close_time: "08:00" }).close_time).toBeTruthy();
    expect(validateVenue({ ...ok, open_time: "08:00", close_time: "08:00" }).close_time).toBeTruthy();
  });

  it("伺服器 VALIDATION_ERROR 依 details.fields 對應欄位，其他 code 歸為表單錯誤", () => {
    const e = mapVenueServerError(new ApiError("VALIDATION_ERROR", 400, { fields: [{ field: "close_time" }] }));
    expect(e.close_time?.message).toContain("關閉時間");
    expect(mapVenueServerError(new ApiError("FORBIDDEN", 403)).form?.message).toBe("您沒有權限執行此操作");
  });
});
