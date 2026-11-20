// 前端錯誤處理：依 error.code 分支，絕不比對 message 字串（AD-12）
export type ApiErrorBody = { code: string; message: string; details: Record<string, unknown> };

export class ApiError extends Error {
  constructor(
    public readonly code: string,
    public readonly status: number,
    public readonly details: Record<string, unknown> = {},
  ) {
    super(code);
  }
}

// code → 中文訊息字典；各 Epic 在此補自己的錯誤碼
export const ERROR_MESSAGES: Record<string, string> = {
  VALIDATION_ERROR: "輸入的資料格式不正確",
  UNAUTHENTICATED: "請先登入",
  INVALID_CREDENTIALS: "帳號或密碼錯誤",
  FORBIDDEN: "您沒有權限執行此操作",
  NOT_FOUND: "找不到指定的資料",
  METHOD_NOT_ALLOWED: "不支援此操作",
  EMAIL_TAKEN: "此 Email 已被註冊",
  WEAK_PASSWORD: "密碼須為 8～128 碼，且須包含英文字母與數字",
  WRONG_OLD_PASSWORD: "目前的密碼不正確",
  FIELD_NOT_EDITABLE: "姓名與生日不可自行修改，請洽櫃檯",
  ACCOUNT_DISABLED: "此帳號已停用",
  TOO_MANY_ATTEMPTS: "嘗試次數過多，請稍後再試",
  USERNAME_TAKEN: "此員工帳號已存在",
  LAST_ADMIN: "至少需保留一位啟用中的系統管理員",
  FILE_TOO_LARGE: "檔案超過 5 MB",
  FILE_TYPE_NOT_ALLOWED: "僅接受 JPG、PNG 或 PDF 檔",
  APPLICATION_PENDING: "您已有一筆審核中的申請",
  INVALID_TARGET_CATEGORY: "不能申請目前的身分別或一般身分別",
  REASON_REQUIRED: "請填寫原因",
  ALREADY_REVOKED: "這筆違規紀錄已撤銷",
  ALREADY_REVIEWED: "此申請已被審核過",
  ALREADY_PAID: "這筆已經付款完成，不需重複付款",
  NO_PRICE_RULE: "此場地尚未設定價格",
  PRICE_RULE_EXISTS: "同場地、同時段類型、同生效日已有價格規則",
  RULE_PARAMETER_OUT_OF_RANGE: "數值超出允許範圍",
  OUT_OF_WINDOW: "僅開放今天至第 14 天的使用日",
  PAST_EFFECTIVE_DATE: "生效日不可早於今天",
  RESERVATION_OVERLAP: "時段已被預約",
  VENUE_CLOSED: "此場地目前無法預約",
  VENUE_NOT_RESERVABLE: "此場地目前不開放預約",
  INVALID_SLOT: "所選時段不是連續的整點時段",
  OUTSIDE_OPENING_HOURS: "所選時段不在開放時間內",
  SLOT_IN_PAST: "這個時段已開始或已過去",
  DAILY_CAP_EXCEEDED: "已超過每日預約上限",
  SUSPENDED: "您目前被停權，期間無法預約與報名",
  VENUE_HAS_FUTURE_RESERVATIONS: "此場地有未來的預約，請確認受影響的預約後再改為維修中或停用",
  PAYMENT_DEADLINE_PASSED: "已超過繳費期限，無法付款",
  RESERVATION_NOT_PAYABLE: "此預約目前無法付款",
  NO_CHECKIN_CANDIDATE: "查無可點交的場地預約",
  CHECKIN_WINDOW_CLOSED: "不在可點交時間內",
  RESERVATION_NOT_CONFIRMED: "這筆預約不是「已確認」狀態，無法點交",
  CANCEL_AFTER_START: "已開始，無法取消",
  RESERVATION_NOT_CANCELLABLE: "這筆預約目前無法取消",
  NO_PAYMENT_TO_REFUND: "無法退費：沒有可退的付款金額",
  REFUND_EXCEEDS_PAYMENT: "無法退費：沒有可退的付款金額",
  TICKET_VENUE_NOT_ENTRY: "票種只能適用於入場制場地",
  INVALID_COACH: "教練須為啟用中教練",
  COURSE_VENUE_NOT_CLASSROOM: "教室須為課程制場地",
  SEAT_LIMIT_EXCEEDS_CAPACITY: "名額不可超過教室容量",
  COURSE_SCHEDULE_CONFLICT: "場次時間衝突",
  SESSION_ALREADY_CANCELLED: "這個場次已停課",
  SESSION_FULL: "這個場次已額滿",
  SESSION_NOT_FULL: "還有名額",
  WAITLIST_CLOSED: "已額滿且不開放候補", // 帶 details.waitlist_cutoff_hours 時見 messageForError
  ALREADY_ENROLLED: "已報名或候補",
  ENROLLMENT_NOT_CANCELLABLE: "這筆報名目前無法取消",
  ENROLLMENT_NOT_PAYABLE: "這筆報名目前無法付款",
  ROLL_CALL_NOT_OPEN: "開始前 30 分鐘才開放點名",
  ROLL_CALL_CLOSED: "這個場次的點名已截止",
  ENROLLMENT_NOT_ROLLCALLABLE: "這筆報名目前無法點名，名單已重新整理",
  COURSE_INACTIVE: "這個課程或場次目前無法報名",
  SESSION_NOT_OPEN: "這個課程或場次目前無法報名",
  SESSION_STARTED: "這個課程或場次目前無法報名", // 停課對話另用專屬文案「場次已開始，無法停課」
  SESSION_ENROLLMENT_CHANGED: "報名狀況剛有變動，請重新確認後再停課",
  ALREADY_INSIDE: "會員已在場內",
  VENUE_FULL: "人數已滿",
  NO_ENTRY_RECORD: "查無在場紀錄",
  NO_VALID_TICKET: "會員沒有可用的票券",
  TICKET_EXPIRED: "會員的票券已過期",
  TICKET_EXHAUSTED: "會員的票券次數已用完",
  TICKET_TYPE_UNAVAILABLE: "此票券已下架，無法購買",
  TICKET_VENUE_UNAVAILABLE: "此場地目前不開放，無法購買票券",
  TICKET_NOT_REFUNDABLE: "這張票券目前無法退費",
  TICKET_USED_NOT_REFUNDABLE: "已使用的月票不可退費",
  IDEMPOTENCY_KEY_REQUIRED: "付款請求不完整，請重新整理頁面後再試",
  IDEMPOTENCY_KEY_REUSED: "付款請求已變更，請重新整理頁面後再試",
  HTTP_ERROR: "請求無法處理，請稍後再試",
  INTERNAL_ERROR: "系統發生錯誤，請稍後再試",
};

export const GENERIC_ERROR_MESSAGE = "發生未預期的錯誤，請稍後再試";

/** 未知 code 回通用訊息，不拋例外 */
export function errorMessage(code: string | undefined | null): string {
  return (code && ERROR_MESSAGES[code]) || GENERIC_ERROR_MESSAGE;
}

/** 把回應 body 轉成 ApiError；格式不符（如代理回的 HTML）時退為 INTERNAL_ERROR */
export function parseApiError(status: number, body: unknown): ApiError {
  const err = (body as { error?: Partial<ApiErrorBody> } | null | undefined)?.error;
  if (err && typeof err.code === "string") {
    return new ApiError(err.code, status, (err.details as Record<string, unknown>) ?? {});
  }
  return new ApiError("INTERNAL_ERROR", status);
}

/** 依 code＋details 取訊息：TOO_MANY_ATTEMPTS 帶剩餘分鐘（由後端 details.retry_after_minutes 提供，不寫死） */
export function messageForError(err: ApiError | null | undefined): string {
  if (err?.code === "TOO_MANY_ATTEMPTS") {
    const n = err.details.retry_after_minutes;
    if (typeof n === "number" && Number.isFinite(n) && n > 0) return `嘗試次數過多，請 ${n} 分鐘後再試`;
  }
  if (err?.code === "VENUE_CLOSED") {
    if (err.details.reason === "maintenance") return "此場地維修中，暫停開放";
    if (err.details.reason === "disabled") return "此場地已停用";
  }
  if (err?.code === "OUTSIDE_OPENING_HOURS") {
    const { open_time: o, close_time: c } = err.details;
    if (typeof o === "string" && typeof c === "string") return `所選時段不在開放時間內（開放 ${o}–${c}）`;
  }
  if (err?.code === "DAILY_CAP_EXCEEDED") {
    const { booked_hours: b, requested_hours: r, cap_hours: c } = err.details;
    if ([b, r, c].every((n) => typeof n === "number")) return `已預約 ${b} 小時，本次 ${r} 小時，合計超過每日上限 ${c} 小時`;
  }
  if (err?.code === "SUSPENDED") {
    const d = err.details.end_date;
    const m = typeof d === "string" ? /^(\d{4})-(\d{2})-(\d{2})$/.exec(d) : null;
    if (m) return `您目前被停權至 ${m[1]}/${m[2]}/${m[3]}，期間無法預約與報名`; // 停權結束日一律完整年份（EXPERIENCE）
  }
  if (err?.code === "WAITLIST_CLOSED") {
    const n = err.details.waitlist_cutoff_hours;
    if (typeof n === "number" && Number.isFinite(n) && n > 0) return `距開始 ${n} 小時以內，已額滿且不開放候補`;
  }
  if (err?.code === "CHECKIN_WINDOW_CLOSED") {
    const { window_start: s, window_end: e } = err.details;
    const a = hhmm(s), b = hhmm(e);
    if (a && b) return `不在可點交時間內（可點交時間為 ${a}–${b}）`;
  }
  if (err?.code === "VALIDATION_ERROR") {
    const fields = err.details.fields;
    if (Array.isArray(fields) && fields.some((f) => (f as { field?: unknown })?.field === "Idempotency-Key")) {
      return errorMessage("IDEMPOTENCY_KEY_REQUIRED"); // 付款請求的 key 異常：請重新整理頁面取得新 key
    }
  }
  return errorMessage(err?.code);
}

/** 後端以台北時間 ISO 字串（例 2026-11-05T18:45:00+08:00）傳時間；只取 HH:mm 顯示 */
export function hhmm(v: unknown): string | null {
  const m = typeof v === "string" ? /T(\d{2}:\d{2})/.exec(v) : null;
  return m ? m[1] : null;
}

// 失敗訊息的「建議行」（EXPERIENCE.md 錯誤碼節）；無可靠建議者不列
export const ERROR_SUGGESTIONS: Record<string, string> = {
  USERNAME_TAKEN: "請改用其他帳號。",
  EMAIL_TAKEN: "請改用其他 Email。", // 代註冊、個人頁；註冊頁另有自己的建議行（含登入連結）
  LAST_ADMIN: "請先新增另一位系統管理員。",
  ALREADY_REVIEWED: "請按「返回」，清單已重新整理。",
  FILE_TOO_LARGE: "請換一個較小的檔案（JPG、PNG 或 PDF，5 MB 以內）。",
  FILE_TYPE_NOT_ALLOWED: "請改上傳 JPG、PNG 或 PDF，5 MB 以內。",
  ALREADY_PAID: "請到「我的紀錄」查看狀態。",
  PRICE_RULE_EXISTS: "價格規則不能修改；要更正請改用其他生效日新增。",
  PAST_EFFECTIVE_DATE: "請選今天或之後的日期。",
  RESERVATION_OVERLAP: "請改選其他時段或其他場地。",
  VENUE_NOT_RESERVABLE: "請改選其他場地。",
  INVALID_SLOT: "一次只能預約同一場地的連續整點時段，請重新選擇。",
  OUTSIDE_OPENING_HOURS: "請改選開放時間內的整點時段。",
  SLOT_IN_PAST: "請改選其他時段（時段狀態已更新）。",
  NO_PRICE_RULE: "請改選其他場地。",
  DAILY_CAP_EXCEEDED: "請減少選取的時段，或改選其他使用日。",
  SUSPENDED: "停權期間仍可入場與取消既有預約；停權期滿後即可再預約與報名。",
  ENROLLMENT_NOT_PAYABLE: "請到「我的紀錄」的課程報名分頁查看目前狀態。",
  ALREADY_ENROLLED: "請到「我的紀錄」的課程報名分頁查看目前狀態。",
  COURSE_INACTIVE: "請改選其他場次。",
  SESSION_NOT_OPEN: "請改選其他場次。",
  SESSION_STARTED: "請改選其他場次。",
  SESSION_FULL: "您可以加入候補，候補不需先付款。",
  SESSION_NOT_FULL: "請直接報名。",
  WAITLIST_CLOSED: "請改選其他場次。",
  PAYMENT_DEADLINE_PASSED: "請重新預約。",
  RESERVATION_NOT_PAYABLE: "請重新預約。",
  TICKET_TYPE_UNAVAILABLE: "請回到票券商店，改選其他票券。",
  TICKET_VENUE_UNAVAILABLE: "請改選其他場地的票券，或待場地恢復開放後再購買。",
  ALREADY_INSIDE: "若會員是忘了刷卡離場，請先切到「離場」補刷，再重新入場。",
  VENUE_FULL: "請會員稍候，有人離場後再刷卡入場。",
  NO_ENTRY_RECORD: "請確認會員編號與目前服務場地；閉館時系統已自動離場。",
  NO_VALID_TICKET: "請引導會員購票（到「櫃台售票」）。",
  TICKET_EXPIRED: "請引導會員購買新的票券。",
  TICKET_EXHAUSTED: "請引導會員購買新的票券。",
  NO_CHECKIN_CANDIDATE: "請確認會員編號；僅「已確認」且為今天的預約可點交。",
};

export function suggestionForError(code: string | undefined | null, details?: Record<string, unknown>): string | null {
  if (code === "COURSE_SCHEDULE_CONFLICT") {
    // 8.1 改課程的教練或教室造成衝突（details.context）：使用者無法「調整場次時間」，改給換教練／教室的建議；
    // 8.2 排定場次的衝突沒有 context，維持 EXPERIENCE 原句。與 EXPERIENCE 有意不同，見 spec-8-1
    return details?.context === "course_update"
      ? "請改選其他教練或教室，或先調整衝突的場次。"
      : "請調整場次時間後再儲存。";
  }
  if (code === "VENUE_CLOSED") {
    // 預約：維修中／停用→改選其他場地；不在開放時間→改選開放時間內時段（EXPERIENCE.md 錯誤碼節）
    if (details?.reason === "outside_hours") return "請改選開放時間內的時段。";
    return "請改選其他場地。";
  }
  if (code === "CHECKIN_WINDOW_CLOSED") {
    // too_early 才有建議；too_late 不給建議（預約將由排程改為「未到場」）
    const s = hhmm(details?.window_start);
    return details?.reason === "too_early" && s ? `請於 ${s} 起辦理。` : null;
  }
  if (code === "RESERVATION_NOT_CONFIRMED") {
    return details?.reservation_status === "pending_payment" ? "請會員先在線上完成付款（櫃台無法代收）。" : null;
  }
  return (code && ERROR_SUGGESTIONS[code]) || null;
}
