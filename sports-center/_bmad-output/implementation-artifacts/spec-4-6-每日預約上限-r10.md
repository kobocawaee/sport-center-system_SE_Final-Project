---
title: 'Story 4.6 每日預約上限（R10）'
type: 'feature'
created: '2026-11-14'
status: 'done'
route: 'dispatch'
---

## Intent

依 `epics.md` Story 4.6：同一會員、同一使用日、同一場地類型，已占時數（`pending_payment` 未逾期＋`confirmed`＋`in_use`＋`completed`）加本次時數不得超過規則參數 `reservation_daily_cap_hours`（預設 2），否則 422 `DAILY_CAP_EXCEEDED`。

## 實作摘要

- `domain/reservation_rules.py`：純函式 `check_daily_cap`；`details` 含 `use_date`、`venue_type`、`booked_hours`、`requested_hours`、`cap_hours`。
- `booking/service.create_reservation`：檢查 ⑦。進交易先 `identity.lock_member`（`SELECT … FOR UPDATE`），再鎖 venue，鎖順序固定 member → venue → reservation；統計重用 4.4 的 `repo.sum_booked_hours`＋`venues.list_venue_ids_of_same_type`（類型正規化）。
- `identity` 新增 `public.lock_member`／`repository.lock_member`；`booking/errors.py` 註冊 `DAILY_CAP_EXCEEDED`（422）。
- 前端：空檔頁的「已預約 N 小時／上限」、選取即時警示與停用送出已於 4.4 完成；本張補 `shared/errors.ts` 的中文訊息（依 `details` 組出已預約、本次、上限小時數）與建議行。
- 測試：單元（邊界與規則參數）、整合（`test_reservations.py` 的 R10 各案例）、並行（同會員同時預約兩個羽球場各 2 小時，8 輪恰一筆成功）、`errors.test.ts`。

## 決定與偏離

- 後端錯誤註冊表的 message 為靜態字串，無法含本次時數；「文案含本次時數」改由前端 `messageForError` 依 `details` 組出。
- 補修 4.5 遺留的測試資料外洩（`test_slots`、`test_reservations` 改了 `rule_parameter`／`category_discount` 卻未還原，污染後續測試）。
- 4.5 的 `test_頭尾相接與已取消可預約` 原本同一會員同日預約 3 小時，改為不同會員。
- 無 migration、無新權限鍵、API 型別未變（不需 `gen:api`）。
- 未 commit；尚待獨立 `bmad-code-review`。

### Review Findings

- [x] [Review][Decision] 後端錯誤文案不含本次時數，與 epics.md 4.6「後端文案含本次時數」不一致 — 規格已記錄為偏離（後端註冊表為靜態字串，由前端 `messageForError` 依 `details` 組字）。直接讀 API 的 client／log 看不到時數。**已決定（2026-11-14）：接受偏離，並已修訂 epics.md 該句。** [backend/app/modules/booking/errors.py:15]
- [x] [Review][Patch] 並行測試只比對狀態碼 `[201, 422]`，未確認 422 的 code 是 `DAILY_CAP_EXCEEDED`；結尾 `total <= 2` 取各日最大值，無法指出哪一輪出錯 [backend/tests/concurrency/test_reservation_overlap_race.py:~99-104]
- [x] [Review][Patch] `test_R10_同類型不同場地合計_類型不分大小寫` 兩個場地類型字串完全相同，並未驗證大小寫；改名為「同類型不同場地合計」（大小寫另由 `test_slots.py::test_booked_hours不分類型大小寫` 覆蓋） [backend/tests/integration/test_reservations.py:~342]
- [x] [Review][Defer] 鎖順序 member → venue → reservation 目前只有 `create_reservation` 遵守；Story 4.7（付款）、4.8（逾時取消）、6.4（場地改狀態）若先鎖 venue／reservation 再鎖 member 會有死結風險 [backend/app/modules/booking/service.py:148] — deferred: 現行其他流程不碰 member 列，無環；於後續 Story 實作時守住
- [x] [Review][Defer] R10 與其他規則同時違反時的優先順序（⑦ 相對於 NO_PRICE_RULE、RESERVATION_OVERLAP）沒有測試鎖住 [backend/tests/integration/test_reservations.py] — deferred: 規格未規定 ⑦ 與 R1 的先後，低價值
- [x] [Review][Defer] 前端沒有元件測試覆蓋「送出後回 `DAILY_CAP_EXCEEDED`」的顯示（僅 `errors.test.ts` 單元測試），走既有 `setSubmitError` 路徑 [frontend/src/features/booking/VenueBookingPage.tsx:125] — deferred: 路徑為 4.5 既有、已有通用錯誤顯示測試

#### Rejected

- 規則參數缺漏／非數字會 500（false）：`RuleParams.get` 缺值拋 `RuleParameterNotFound`，`reservation_daily_cap_hours` 由 0001_baseline 種入且 `value_type=int` 已轉型。
- `err.details` 為 undefined 會拋錯（false）：`ApiError` 的 `details` 預設 `{}`，鄰近分支同寫法。
- 鎖定 member 過早、應移到 R10 統計前（false）：規格與 AD-3 要求 member → venue → reservation，member 必須先於 venue 鎖。
- `lock_member` 回 False 回 `NOT_FOUND` 語意不清／無測試（low）：有效 session 的會員必存在，無法由 API 到達，不值得加分支。
- 跨午夜預約繞過上限（false）：`check_slot_rules` 要求同日，`use_date` 即開始日。
- `check_daily_cap` 對 requested_hours≤0、cap<0 的防呆（low）：呼叫端 `hours` 由 schema 限制，加 guard 無實益。
- `typeof` 檢查放過 NaN（low）：後端 details 皆為整數，不可到達。
- `sum_booked_hours`／`list_venue_ids_of_same_type` 未在 diff 內（false）：均為 4.4 既有，已讀確認含四種占用狀態、逾期待繳費排除與類型不分大小寫。
- 4.5 測試 `頭尾相接` 換會員削弱 R1 邊界（false）：18 點頭尾相接仍由同一會員、20 點由另一會員、已取消重疊由原預約者驗證，覆蓋未減。
- 未更新 OpenAPI／`schema.d.ts`（false）：錯誤碼不在 schema 內，API 形狀未變，規格已說明無需 `gen:api`。
- 並行測試日期依賴 ROUNDS／claims 的「8 輪」無法驗證（false）：`ROUNDS = 8`，日期 11/06–11/13 在 14 天窗口內。
- `in_use`／`completed` 只與 `confirmed` 配對測試（low）：與 AC 的情境一致，足夠。
- 並行測試依賴預設上限 2（low）、`check_daily_cap` 簽名過長（low）：不值得處理。
