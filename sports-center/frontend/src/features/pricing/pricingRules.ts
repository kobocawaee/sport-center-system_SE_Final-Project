import type { ApiError } from "../../shared/errors";
import { messageForError, suggestionForError } from "../../shared/errors";
import type { CategoryDiscountOut, PriceRuleOut } from "./pricingApi";

export const TIME_TYPES = ["weekday", "holiday"] as const;
export const TIME_TYPE_LABEL: Record<string, string> = { weekday: "平日", holiday: "假日" };
export const CATEGORIES = ["general", "senior", "disabled", "local_resident"] as const;
export const PRICE_MAX = 1_000_000;

export type PricingErrors = Partial<Record<"venue" | "time_type" | "price" | "effective_date" | "category" | "rate", string>>;

/** 「M/D」格式的生效日（輸入為 YYYY-MM-DD；不經 Date，避免時區偏移）。 */
export function shortDate(iso: string): string {
  const [, m, d] = iso.split("-");
  return `${Number(m)}/${Number(d)}`;
}

export type RuleCell = { current: PriceRuleOut | null; scheduled: PriceRuleOut | null };

/** 場地 × 時段類型的格子：目前生效者與最近一筆待生效者（生效日最早的 scheduled）。 */
export function ruleCell(rules: PriceRuleOut[], venueId: number, timeType: string): RuleCell {
  const mine = rules.filter((r) => r.venue_id === venueId && r.time_type === timeType);
  const current = mine.find((r) => r.state === "current") ?? null;
  const scheduled = mine
    .filter((r) => r.state === "scheduled")
    .sort((a, b) => a.effective_date.localeCompare(b.effective_date))[0] ?? null;
  return { current, scheduled };
}

/** 身分別的目前與最近待生效折扣。 */
export function discountCell(rows: CategoryDiscountOut[], category: string) {
  const mine = rows.filter((r) => r.category === category);
  const current = mine.find((r) => r.state === "current") ?? null;
  const scheduled = mine
    .filter((r) => r.state === "scheduled")
    .sort((a, b) => a.effective_date.localeCompare(b.effective_date))[0] ?? null;
  return { current, scheduled };
}

/** 折扣比例顯示：0.50 → 「0.50（5 折）」；0.85 → 「0.85（85 折）」；0.05 → 「0.05（0.5 折）」。 */
export function rateLabel(rate: string): string {
  const n = Number(rate);
  const fold = Math.round(n * 100);
  return `${n.toFixed(2)}（${fold % 10 === 0 || fold < 10 ? fold / 10 : fold} 折）`;
}

export function validatePriceRule(v: { venue: string; time_type: string; price: string; effective_date: string }): PricingErrors {
  const e: PricingErrors = {};
  if (!v.venue) e.venue = "請先選擇場地";
  if (!v.time_type) e.time_type = "請先選擇時段類型";
  if (!/^[0-9]+$/.test(v.price.trim()) || Number(v.price) < 1 || Number(v.price) > PRICE_MAX) {
    e.price = `價格須為 1～${PRICE_MAX.toLocaleString("en-US")} 的整數（元）`;
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v.effective_date)) e.effective_date = "請選擇生效日";
  return e;
}

export function validateDiscount(v: { category: string; rate: string; effective_date: string }): PricingErrors {
  const e: PricingErrors = {};
  if (!v.category) e.category = "請先選擇身分別";
  const rate = v.rate.trim();
  if (!/^(0(\.\d{1,2})?|1(\.0{1,2})?)$/.test(rate) || Number(rate) <= 0) {
    e.rate = "折扣比例須大於 0 且不超過 1，最多兩位小數（例：0.85）";
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(v.effective_date)) e.effective_date = "請選擇生效日";
  return e;
}

export type FormLine = { message: string; hint?: string };

/** 後端錯誤 → 表單層級訊息（含建議行）。VALIDATION_ERROR 因前端已先驗證，視為一般格式錯誤。 */
export function serverErrorLine(err: ApiError): FormLine {
  const hint = suggestionForError(err.code);
  return { message: messageForError(err), ...(hint ? { hint } : {}) };
}
