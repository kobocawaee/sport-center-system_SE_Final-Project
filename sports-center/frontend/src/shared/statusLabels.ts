// 狀態值（英文 snake_case）→ 中文字典骨架；中文只出現在前端。各 Epic 補自己的狀態。
export const STATUS_LABELS: Record<string, Record<string, string>> = {
  // 例：reservation: { pending_payment: "待付款", confirmed: "已確認" },
};

/** 查不到時回原值，避免畫面空白或崩潰 */
export function statusLabel(kind: string, value: string): string {
  return STATUS_LABELS[kind]?.[value] ?? value;
}
