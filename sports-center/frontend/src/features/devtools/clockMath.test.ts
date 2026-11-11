import { describe, expect, it } from "vitest";
import { currentFrom, formatTaipei, localInputToTaipeiIso } from "./clockMath";

describe("clockMath", () => {
  it("以後端時間加上經過毫秒", () => {
    const d = currentFrom("2026-11-05T10:00:00+08:00", 5000);
    expect(formatTaipei(d)).toBe("2026-11-05 10:00:05");
  });

  it("以台北時區顯示（UTC 跨日）", () => {
    expect(formatTaipei(new Date("2026-11-04T16:30:00Z"))).toBe("2026-11-05 00:30:00");
  });

  it("datetime-local 轉成 +08:00", () => {
    expect(localInputToTaipeiIso("2026-11-05T10:00")).toBe("2026-11-05T10:00:00+08:00");
  });
});
