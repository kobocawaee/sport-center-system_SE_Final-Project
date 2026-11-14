/** 預約取消原因的中文字典（Story 4.8）；供 4.10 預約紀錄頁顯示狀態用。 */
const CANCEL_REASON_LABELS: Record<string, string> = {
  payment_timeout: "逾時未繳費",
}

/** 已取消預約的狀態文字，例如「已取消（逾時未繳費）」；原因未知時只顯示「已取消」。 */
export function cancelledLabel(reason: string | null | undefined): string {
  const text = reason ? CANCEL_REASON_LABELS[reason] : undefined
  return text ? `已取消（${text}）` : "已取消"
}
