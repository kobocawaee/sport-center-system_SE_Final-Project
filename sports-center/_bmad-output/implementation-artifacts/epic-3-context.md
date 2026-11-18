# Epic 3 Context: 模擬付款與付款紀錄（payments）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

任何服務（場地預約、會員票券、課程報名）都能經同一個模擬付款流程完成付款、防止重複付款，並查詢不可竄改的付款紀錄。本 Epic 用測試用的假來源（`FakeSource`）驗證，真實來源由 Epic 4、5、8 註冊。

## Stories

- Story 3.1: 付款帳本與 PayableSource 協定
- Story 3.2: 模擬付款畫面、失敗與重複送出
- Story 3.3: 付款紀錄查詢

## Requirements & Constraints

- `payment` 是只增不改的帳本：資料庫 trigger 拒絕 UPDATE／DELETE；金額必為正；付款（`type=payment`）必帶 `idempotency_key`，退款（`type=refund`）則為 NULL。
- 同一來源只能有一筆 `type=payment`（partial unique），退款列不受此限。
- 付款失敗不寫任何列、不改來源狀態。
- 日期篩選以台北日期為界。
- 權限鍵只用既有的 `view_own_payments`（會員）、`view_all_payments`（櫃台、營運主管）。

## Technical Decisions

- `payments` 模組是唯一寫入 `payment` 的地方，只依賴 `PayableSource` 協定（`prepare`／`apply_paid`／`apply_refunded`）與 registry，不得 import `booking`／`access`／`courses`（守門測試）。
- `pay(uow, payer, source_type, target, method, idempotency_key)` 收 `uow`，不自行開交易或 commit；來源的 `apply_paid` 與寫入 `payment` 在同一交易，任一失敗整筆回滾。
- `refund(...)` 於 3.1 只保留簽章並拋 `NotImplementedError`，Story 6.1 實作。
- `method` 為 `online_sim` 或 `counter`；`counter` 必帶 `staff_id`。
- 重複付款靠 partial unique index 兜底（並發下恰一個成功，另一個 `ALREADY_PAID` 409）。

## Cross-Story Dependencies

- Story 3.2 的 API 與畫面建立在 3.1 的 `pay`／registry 與 `FakeSource` 上。
- Epic 4、5、8 各自註冊真實 `PayableSource`；Story 6.1 實作 `refund`。
