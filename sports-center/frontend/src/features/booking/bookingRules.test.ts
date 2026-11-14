import { describe, expect, it } from "vitest";
import { addDays, capCheck, clickCell, mmddWeekday, rowRange } from "./bookingRules";

describe("日期", () => {
  it("addDays 跨月、跨年", () => {
    expect(addDays("2026-11-05", 14)).toBe("2026-11-19");
    expect(addDays("2026-12-30", 3)).toBe("2027-01-02");
  });
  it("mmddWeekday", () => {
    expect(mmddWeekday("2026-11-05")).toBe("11/05（四）");
    expect(mmddWeekday("2026-11-07")).toBe("11/07（六）");
  });
});

describe("rowRange", () => {
  it("取所有場地開放時間的聯集", () => {
    const r = rowRange([{ open_time: "08:00", close_time: "22:00" }, { open_time: "06:00", close_time: "23:00" }]);
    expect(r[0]).toBe(6);
    expect(r[r.length - 1]).toBe(22);
    expect(r).toHaveLength(17);
  });
  it("閉館非整點則進位；無場地回空", () => {
    expect(rowRange([{ open_time: "08:00", close_time: "21:30" }]).at(-1)).toBe(21);
    expect(rowRange([])).toEqual([]);
  });
});

describe("clickCell", () => {
  const sel = { venueId: 1, hours: [18, 19] };
  it("不可預約的格不動作", () => {
    expect(clickCell(null, 1, 18, false)).toEqual({ sel: null, effect: "none" });
  });
  it("第一次選取、向兩端延伸", () => {
    expect(clickCell(null, 1, 18, true).sel).toEqual({ venueId: 1, hours: [18] });
    expect(clickCell({ venueId: 1, hours: [18] }, 1, 19, true).sel).toEqual({ venueId: 1, hours: [18, 19] });
    expect(clickCell({ venueId: 1, hours: [18] }, 1, 17, true).sel).toEqual({ venueId: 1, hours: [17, 18] });
  });
  it("不相連：選取不變並提示", () => {
    expect(clickCell(sel, 1, 21, true)).toEqual({ sel, effect: "noncontiguous" });
  });
  it("只能從兩端取消；點中間格不動作", () => {
    const three = { venueId: 1, hours: [17, 18, 19] };
    expect(clickCell(three, 1, 18, true)).toEqual({ sel: three, effect: "middle" });
    expect(clickCell(three, 1, 19, true).sel).toEqual({ venueId: 1, hours: [17, 18] });
    expect(clickCell({ venueId: 1, hours: [18] }, 1, 18, true).sel).toBeNull();
  });
  it("改選另一場地：清除原選取", () => {
    expect(clickCell(sel, 2, 15, true)).toEqual({ sel: { venueId: 2, hours: [15] }, effect: "switched" });
  });
});

describe("capCheck", () => {
  it("合計超過上限才警示", () => {
    expect(capCheck(0, 2, 2).over).toBe(false);
    expect(capCheck(1, 2, 2)).toEqual({ booked: 1, selected: 2, total: 3, cap: 2, over: true });
  });
});
