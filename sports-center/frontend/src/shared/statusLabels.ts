// 狀態值（英文 snake_case）→ 中文字典骨架；中文只出現在前端。各 Epic 補自己的狀態。
export const STATUS_LABELS: Record<string, Record<string, string>> = {
  // 例：reservation: { pending_payment: "待付款", confirmed: "已確認" },
  reservation: {
    pending_payment: "待繳費", confirmed: "已確認", in_use: "使用中", completed: "已完成", cancelled: "已取消", no_show: "未到場",
  },
  // 課程報名（Story 8.9）；候補另以「候補順位 N」呈現
  enrollment: { enrolled: "已報名", waitlisted: "候補", pending_payment: "待繳費", attended: "出席", absent: "缺席", cancelled: "已取消" },
  staff_status: { active: "啟用中", disabled: "已停用" },
  member_category: { general: "一般", senior: "長者", disabled: "身心障礙", local_resident: "在地居民" },
  venue_status: { open: "開放", maintenance: "維修中", disabled: "停用" },
  usage_mode: { reservation: "預約制", entry: "入場制", course: "課程制" },
  ticket_kind: { single: "單次票", punch_card: "計次卡", monthly: "月票" },
  ticket_status: { active: "上架", inactive: "下架" },
  course_status: { active: "上架", inactive: "下架" },
  course_session: { open: "開課", cancelled: "停課" }, // Story 8.2：場次狀態（徽章：開課 success、停課 danger）
  // 會員票券（Story 5.10）：後端 effective_status 直接對應，前端不另寫判斷條件（AD-8）；狀態詞維持「有效／失效」，已退費另有狀態
  member_ticket: { active: "有效", expired: "失效", exhausted: "失效", refunded: "已退費" },
  member_ticket_sub: { expired: "已過期", exhausted: "次數用完" },
  category_application: { pending: "審核中", approved: "已通過", rejected: "已駁回" },
};

/** 查不到時回原值，避免畫面空白或崩潰 */
export function statusLabel(kind: string, value: string): string {
  return STATUS_LABELS[kind]?.[value] ?? value;
}
