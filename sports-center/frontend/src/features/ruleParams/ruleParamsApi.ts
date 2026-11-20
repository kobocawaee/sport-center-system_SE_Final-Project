import { api, type components } from "../../api/client";
import { parseApiError } from "../../shared/errors";

export type RuleParameter = components["schemas"]["RuleParameterOut"];

export const RULE_PARAMS_KEY = ["rule-parameters"];

/** 參數的中文名稱與單位；說明與允許範圍一律取自後端（不在前端另寫範圍表）。 */
export const PARAM_LABELS: Record<string, { name: string; unit: string }> = {
  reservation_window_days: { name: "預約窗口", unit: "天" },
  reservation_daily_cap_hours: { name: "每日預約上限", unit: "小時" },
  payment_deadline_hours: { name: "繳費期限", unit: "小時" },
  checkin_window_minutes: { name: "點交時間範圍", unit: "分鐘" },
  punch_card_fee_rate: { name: "計次卡退費手續費比例", unit: "" },
  suspension_threshold: { name: "停權門檻", unit: "點" },
  suspension_days: { name: "停權天數", unit: "天" },
  reservation_cancel_refund_days_before: { name: "場地預約全額退費期限", unit: "天" },
  session_cancel_refund_hours_before: { name: "課程全額退費期限", unit: "小時" },
  waitlist_cutoff_hours: { name: "候補截止", unit: "小時" },
};

const NEW_ONLY_TEXT = "只影響之後建立的交易，既有預約與報名不受影響";
const IMMEDIATE_TEXT = "立即生效，既有預約／報名也適用";

/** 「立即生效」參數的專屬說明（依消費端實際影響的對象分別寫）；未列出者用 IMMEDIATE_TEXT。 */
const IMMEDIATE_TEXT_BY_KEY: Record<string, string> = {
  punch_card_fee_rate: "立即生效，已購買的票券退費也適用",
  suspension_threshold: "立即生效，之後的違規記點判定使用新值",
  suspension_days: "立即生效，之後的違規記點判定使用新值",
};

/** 生效方式文字：`effect` 取自後端（單一來源在 backend rules/ranges.py），立即生效者再依參數別寫。 */
export function effectText(p: Pick<RuleParameter, "key" | "effect">): string {
  return p.effect === "new_only" ? NEW_ONLY_TEXT : (IMMEDIATE_TEXT_BY_KEY[p.key] ?? IMMEDIATE_TEXT);
}

/** 儲存成功提示：「已儲存，」＋生效方式（新交易者只留短句）。 */
export function savedText(p: Pick<RuleParameter, "key" | "effect">): string {
  return p.effect === "new_only" ? "已儲存，只影響之後建立的交易" : `已儲存，${effectText(p)}`;
}

export async function listRuleParameters(): Promise<RuleParameter[]> {
  const { data, error, response } = await api.GET("/api/v1/rule-parameters");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export async function saveRuleParameter(key: string, value: number): Promise<RuleParameter> {
  const { data, error, response } = await api.PUT("/api/v1/rule-parameters/{key}", { params: { path: { key } }, body: { value } });
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

/** 允許範圍的說明文字，例：「1～365 的整數」「0～1 之間（含）」。 */
export function rangeText(p: Pick<RuleParameter, "min" | "max" | "integer">): string {
  return p.integer ? `${p.min}～${p.max} 的整數` : `${p.min}～${p.max} 之間（含）`;
}

/** 輸入文字轉數字；只接受十進位（不收 0x10、1e2 這類會變成別的數字的寫法），不是有限數字回 null（不送出）。 */
export function parseInput(text: string): number | null {
  const t = text.trim();
  if (!/^-?(\d+\.?\d*|\.\d+)$/.test(t)) return null;
  const n = Number(t);
  return Number.isFinite(n) ? n : null;
}
