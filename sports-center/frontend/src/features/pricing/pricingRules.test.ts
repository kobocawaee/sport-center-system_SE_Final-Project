import { describe, expect, it } from "vitest";
import type { CategoryDiscountOut, PriceRuleOut } from "./pricingApi";
import { discountCell, rateLabel, ruleCell, shortDate, validateDiscount, validatePriceRule } from "./pricingRules";

const rule = (id: number, venue_id: number, time_type: "weekday" | "holiday", price: number, effective_date: string, state: PriceRuleOut["state"]): PriceRuleOut => ({
  id, venue_id, time_type, price, effective_date, state, created_at: "2026-11-14T10:00:00+08:00",
});

describe("pricingRules", () => {
  it("ruleCell 取目前生效與最近一筆待生效", () => {
    const rules = [
      rule(1, 1, "weekday", 200, "2026-01-01", "superseded"),
      rule(2, 1, "weekday", 250, "2026-11-10", "current"),
      rule(3, 1, "weekday", 300, "2026-12-01", "scheduled"),
      rule(4, 1, "weekday", 280, "2026-11-20", "scheduled"),
      rule(5, 2, "weekday", 100, "2026-11-10", "current"),
    ];
    const cell = ruleCell(rules, 1, "weekday");
    expect(cell.current?.price).toBe(250);
    expect(cell.scheduled?.price).toBe(280);
    expect(ruleCell(rules, 1, "holiday")).toEqual({ current: null, scheduled: null });
  });

  it("discountCell 同樣取目前與待生效", () => {
    const rows: CategoryDiscountOut[] = [
      { id: 1, category: "senior", rate: "0.50", effective_date: "2000-01-01", state: "current" },
      { id: 2, category: "senior", rate: "0.40", effective_date: "2026-12-01", state: "scheduled" },
    ];
    const cell = discountCell(rows, "senior");
    expect(cell.current?.rate).toBe("0.50");
    expect(cell.scheduled?.rate).toBe("0.40");
    expect(discountCell(rows, "general").current).toBeNull();
  });

  it("shortDate 與 rateLabel", () => {
    expect(shortDate("2026-11-01")).toBe("11/1");
    expect(rateLabel("0.50")).toBe("0.50（5 折）");
    expect(rateLabel("0.85")).toBe("0.85（85 折）");
    expect(rateLabel("1.00")).toBe("1.00（10 折）");
    expect(rateLabel("0.05")).toBe("0.05（0.5 折）");
    expect(rateLabel("0.07")).toBe("0.07（0.7 折）");
  });

  it("validatePriceRule：價格須為 1～1,000,000 整數、日期必填", () => {
    const ok = { venue: "1", time_type: "weekday", price: "200", effective_date: "2026-11-14" };
    expect(validatePriceRule(ok)).toEqual({});
    for (const price of ["", "0", "-5", "1.5", "abc", "1000001", "２００"]) {
      expect(validatePriceRule({ ...ok, price }).price, price).toBeTruthy();
    }
    expect(validatePriceRule({ ...ok, price: "1000000" })).toEqual({});
    expect(Object.keys(validatePriceRule({ venue: "", time_type: "", price: "200", effective_date: "" })).sort()).toEqual(
      ["effective_date", "time_type", "venue"],
    );
  });

  it("validateDiscount：比例 0 < r ≤ 1、最多兩位小數", () => {
    const ok = { category: "senior", rate: "0.6", effective_date: "2026-11-14" };
    expect(validateDiscount(ok)).toEqual({});
    for (const rate of ["1", "1.0", "0.01", "0.85"]) expect(validateDiscount({ ...ok, rate }).rate, rate).toBeUndefined();
    for (const rate of ["", "0", "0.0", "1.01", "-0.5", "0.555", "abc", "2"]) {
      expect(validateDiscount({ ...ok, rate }).rate, rate).toBeTruthy();
    }
    expect(validateDiscount({ ...ok, category: "" }).category).toBeTruthy();
  });
});
