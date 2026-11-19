import type { ComponentType } from "react";
import MyReservationsTab from "../booking/MyReservationsTab";
import MyEnrollmentsTab from "../courses/MyEnrollmentsTab";
import MyTicketsTab from "../tickets/MyTicketsTab";
import MyPaymentsTab from "../payments/MyPaymentsTab";
import MyViolationsTab from "../violations/MyViolationsTab";

export type RecordTab = {
  /** `?tab=` 的值，唯一 */
  value: string;
  label: string;
  /** 具備此權限鍵才顯示分頁（前端只改善顯示，伺服器端才是安全邊界） */
  permission: string;
  Component: ComponentType;
};

/**
 * 「我的紀錄」分頁登記處。EXPERIENCE.md 規定的順序：場地預約／票券與入場／課程報名／付款紀錄／違規。
 * 後續 Story 只要在對應位置加一項（課程報名已於 8.9 加入）。
 * 新分頁的元件自己負責資料載入、空狀態與錯誤顯示，不需要改 RecordsPage。
 */
export const RECORD_TABS: RecordTab[] = [
  { value: "reservations", label: "場地預約", permission: "reserve", Component: MyReservationsTab },
  { value: "tickets", label: "票券與入場", permission: "buy_ticket", Component: MyTicketsTab },
  { value: "courses", label: "課程報名", permission: "enroll", Component: MyEnrollmentsTab },
  { value: "payments", label: "付款紀錄", permission: "view_own_payments", Component: MyPaymentsTab },
  { value: "violations", label: "違規", permission: "reserve", Component: MyViolationsTab }, // 無「看自己違規」的權限鍵（不新增），暫用只有會員具備的 reserve
];
