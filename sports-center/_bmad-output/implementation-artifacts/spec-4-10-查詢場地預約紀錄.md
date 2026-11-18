---
title: 'Story 4.10 查詢場地預約紀錄'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: '79eff09b0c2525eb75e6115b140236b26667836b'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員預約後，離開預約成功卡就沒有地方查看預約狀態；待繳費預約沒有付款入口（含逾期訊息），首頁也沒有「待繳費」提醒。

**Approach:** 依 `epics.md` Story 4.10：`GET /reservations/me`；「我的紀錄」新增「場地預約」分頁；會員首頁新增「待繳費」區（本 Story 只含場地預約）。並處理 deferred-work 對 4.10 的條目：付款回跳改指預約分頁、`reservation_venue_closed` 通知可點擊。

## Boundaries & Constraints

**Always:**
- `GET /reservations/me` 掛既有權限鍵 `reserve`（僅會員；訪客 401、員工 403）；只回本人資料；可選 `status` 篩選（限預約狀態值，其餘 400）；依 `use_date`、`start_at` 由新到舊。
- 每筆含 `id`、`status`、`venue{id,name}`、`use_date`、`start_at`、`end_at`、`amount_payable`、`cancel_reason`、`payment_deadline`、`server_now`；僅 `pending_payment` 列的 `payment_deadline`、`server_now` 有值，其餘欄位仍存在、值為 `null`（已確認：epics.md AC「其他狀態不含此欄位」解讀為值為 `null`）。`checkin_window_minutes` 為本 Story 新增的 API 回應欄位，只在 `confirmed` 列有值，其餘為 `null`；epics 4.10 的「不新增欄位」指首頁待繳費區的資料來源只用 `status`＋`payment_deadline`，與此不衝突。無 migration／新權限鍵。
- 前端只依 `status`、`cancel_reason`、`payment_deadline`；狀態字詞用 `statusLabel("reservation", …)`（徽章不只靠顏色）；已取消用 `cancelledLabel(cancel_reason)`（逾時 →「已取消（逾時未繳費）」）。
- 文案（EXPERIENCE.md L93，對照 `mockups/mock-member-records.html`）：「前往付款」鈕 `aria-label`＝「前往付款：‹場地› ‹MM/DD›（‹週›）‹時段›」（例：「前往付款：羽球場B 11/06（五）19:00–20:00」）；金額寫成「NT$ ‹金額›」，不加欄位標籤；分頁列 `aria-label`＝「我的紀錄分頁」（`RecordsPage` 已有，加測試鎖定）。
- 待繳費列：「請於 ‹MM/DD HH:mm› 前完成繳費（剩約 ‹remaining›）」＋「前往付款」→ `/pay?source_type=reservation&target={id}&return_to=/m/records?tab=reservations`；剩餘時間用 `remainingLabel`，現在時間＝`server_now`－取得資料當下的瀏覽器時間之時差（與 `VenueBookingPage` 同法），不用瀏覽器時間。已逾期：期限句顯示「已逾期」＋小字「系統將取消這筆預約」，以主訊息「已超過繳費期限，無法付款」取代「前往付款」，不聲稱已取消。待繳費列判定為「已逾期」時（EXPERIENCE.md L365），前端須重新取得清單（`GET /reservations/me`），狀態以後端為準（已被取消則改顯示已取消）；每筆逾期列只觸發一次重新取得，避免無限重查。
- 已確認列附點交白話說明與未到場副行（EXPERIENCE.md L162 原文；分鐘數取規則參數，不寫死）；分鐘數取自回應列的 `checkin_window_minutes`，不另開端點。
- 分頁登記於 `recordTabs.ts`（`value: "reservations"`，順序第一，`permission: "reserve"`）；空狀態「目前沒有場地預約」＋「預約場地」按鈕（連 `/m/venues`）；載入中、錯誤用既有慣例；UNAUTHENTICATED 時登出。
- 首頁待繳費區（EXPERIENCE.md L86、L327；DESIGN.md `pending-payment-*`）：僅會員（`reserve`）顯示；只取待繳費場地預約；依期限由近到遠、最多 3 列，超過顯示「查看全部（N）」連到 `/m/records?tab=reservations`；每列＝場地時段名稱＋類型徽章「場地預約」＋期限句＋「前往付款」；無待繳費整區不顯示；`section`＋`aria-labelledby`、`h2`、不設 live region。
- 付款回跳：`VenueBookingPage` 「立即付款」的 `return_to` 改為 `/m/records?tab=reservations`（epics 4.7）。
- 通知：`NOTIFICATION_TARGETS.reservation_venue_closed` 改為 `/m/records?tab=reservations` 並加入 `AVAILABLE_TARGETS`；更新 `NotificationsPage.test.tsx`。

**Never:**
- 不做「取消預約」鈕、退款、`member_cancelled`／`staff_cancelled`／`venue_closed` 的原因文案（Story 6.x）；不做課程報名待繳費（Story 8.9）、違規／未到場處理（7.x）；不做首頁「我的預約」卡與首頁／課程導覽入口；不新增套件、權限鍵、migration；不改 Epic 1 程式；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 只回本人 | A 有 5 種狀態各一筆，B 有 1 筆 | A 得 5 筆；欄位齊全 | N/A |
| 期限欄位 | `pending_payment` 與其他狀態 | 僅待繳費有 `payment_deadline`、`server_now`，其餘 `null` | N/A |
| 篩選 | `?status=confirmed` | 只回已確認 | `?status=foo` → 400 |
| 無預約 | 新會員 | `[]`；前端空狀態 | N/A |
| 權限 | 訪客／員工 | 401／403，不回資料 | `UNAUTHENTICATED`／`FORBIDDEN` |
| 逾時取消 | `cancelled`＋`payment_timeout` | 顯示「已取消（逾時未繳費）」 | N/A |
| 待繳費逾期未被取消 | now ≥ deadline、狀態仍 `pending_payment` | 「已逾期」＋主訊息，無「前往付款」 | N/A |
| 逾期後重新取得 | 待繳費列判定為已逾期（含快轉後） | 重新呼叫 `GET /reservations/me` 一次；回應若已 `cancelled` 則改顯示「已取消（逾時未繳費）」，仍待繳費則維持已逾期＋主訊息 | N/A |
| 時鐘快轉 | ClockPanel 快轉後 | 重新查詢，剩餘時間／逾期依新 `server_now` | N/A |
| 首頁超過 3 筆 | 4 筆待繳費 | 依期限近→遠前 3 列＋「查看全部（4）」 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/booking/{schemas,repository,service,router}.py` -- 新增 `MyReservationOut`、`list_member_reservations`（`WHERE member_id`、可選 status、JOIN venue）、`list_my_reservations`、路由；仿 `list_checkin_candidates`。`ReservationOut` 不改。
- `checkin_window_minutes`（`uow.rules.get`）：每筆列新增的回應欄位，僅 `confirmed` 列有值，其餘 `null`；列表型別維持陣列（AC「空陣列」）。
- `backend/tests/integration/test_reservations_me.py`（新）、`test_permission_matrix.py` 補 `GET /api/v1/reservations/me`＝`member` -- 沿用 `test_reservations.py` 的 `env`、`seed_reservation`、`client`。
- `frontend/src/features/booking/{bookingApi.ts,MyReservationsTab.tsx,PendingPaymentPanel.tsx,reservationRows.ts}` + 測試 -- API 呼叫、分頁、首頁區塊、共用的期限句／時差 hook；重用 `bookingRules.ts` 的 `formatDeadline`、`remainingLabel`、`cancelReason.ts` 的 `cancelledLabel`。
- `frontend/src/features/records/recordTabs.ts` -- 加場地預約分頁（第一個）。
- `frontend/src/App.tsx` `Home()` -- 會員顯示 `PendingPaymentPanel`。
- `frontend/src/features/booking/VenueBookingPage.tsx` -- `return_to` 改指預約分頁（改對應測試）。
- `frontend/src/features/notifications/{notificationTargets.ts,NotificationsPage.test.tsx}` -- 事件可點擊。
- `frontend/src/api/schema.d.ts` -- `docker compose exec web npm run gen:api`。

## Tasks & Acceptance

**Execution:**
- [x] 後端 `booking` 路由／service／repository／schemas -- `GET /reservations/me`
- [x] 後端整合測試與權限矩陣列（依矩陣）
- [x] `gen:api` 更新 `schema.d.ts`
- [x] 前端 API、`MyReservationsTab`、`PendingPaymentPanel`、`recordTabs`、`Home`
- [x] `VenueBookingPage` `return_to`、通知目標與測試
- [x] 前端元件測試（待繳費／逾期／已確認說明／已取消原因／空狀態／首頁 3 列上限）
- [x] `sprint-status.yaml` 4-10 改 `review`

**Acceptance Criteria:**
- Given 全套後端／前端測試，when 執行，then 全綠
- Given 後端 API 已變，when `npm run check:api`，then 無差異

## Implementation Notes

- deferred-work.md 第 404 行（4.10 須確認 epics.md 補上前往付款／逾期訊息）：已確認——「前往付款」寫在 Story 4.10，逾期主訊息「已超過繳費期限，無法付款」寫在 Story 4.7。
- 本規格於 2026-11-14 經人要求修訂（上述 1～5 點）；修訂前已有一版實作（後端、前端、測試），待核准後依本版補差異：逾期後重新取得清單（尚未實作）、為前往付款 `aria-label`（現行格式已與草圖一致）與分頁列 `aria-label` 補測試、確認金額顯示為「NT$ ‹金額›」。

- 差異已補完：逾期後重新取得清單（`useMyReservations`，每筆逾期列只觸發一次；測試含重取後變已取消、仍待繳費、ClockPanel 快轉）、前往付款 aria-label、金額「NT$ ‹金額›」、分頁列 aria-label 測試。
- 驗證：後端全套 1000 通過、6 略過、0 失敗；前端 327 通過；`tsc` 無誤；`npm run check:api` 無差異。
- 先前同時開了數個 pytest 互相卡住，已全部終止並只重跑一次；未執行 step-04 獨立審查，待另開對話 `/bmad-code-review`。

## Spec Change Log

## Review Triage Log

## Design Notes

- epics.md AC「其他狀態不含此欄位」解讀為「值為 null」（欄位存在）：OpenAPI 型別單一、前端不需處理欄位缺漏；已由人確認。
- 列表維持純陣列（對齊 epics AC「回空陣列」），所以 `server_now` 與 `checkin_window_minutes` 放在每筆列內、僅適用狀態有值，不加外層包裝。
- 首頁待繳費區與分頁共用同一個 query key，避免付款後兩處不一致；付款成功回到預約分頁會重新載入（`refetchOnMount: "always"`）。

## Verification

**Commands:**
- `docker compose exec api env -u APP_ENV -u ENABLE_DEV_TOOLS pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠
- `docker compose exec web npm run gen:api`、主機 `frontend/` 執行 `npm run check:api` -- expected: 無差異

### Review Findings

（code review 2026-11-14；4 層審查：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

- [x] [Review][Patch] 頁面開著時期限跨過沒有重算：`nowMs()` 只在 render 時求值、重取 effect 只依 `data` 變動，待繳費列跨過期限後仍顯示「前往付款」與舊的剩餘時間，直到別的事件觸發 render。`VenueBookingPage` 已有 30 秒 tick 的作法，可照辦 [frontend/src/features/booking/reservationRows.tsx:555-583]
- [x] [Review][Patch] 首頁 `can(me, "reserve") && <PendingPaymentPanel />` 沒有測試：現有測試都直接 render `PendingPaymentPanel`；拿掉權限判斷時，員工進首頁會多打一次 `/reservations/me`（403）而測試不會失敗。補一個 render `Home` 的測試：會員出現待繳費區、員工不出現且不呼叫該端點 [frontend/src/App.tsx:69-74]
- [x] [Review][Defer] 列表沒有分頁／筆數上限：長期會員每次進首頁（`refetchOnMount: "always"`）都下載全部預約 [backend/app/modules/booking/repository.py:229-242] — deferred: 規格與 epics 明定回純陣列、首頁只取待繳費不新增欄位；資料量大時再加分頁或首頁專用查詢

### Rejected

- schema.d.ts／sprint-status.yaml 不在 diff（Blind Hunter、Acceptance Auditor）：false，兩者在 `main...HEAD` 內有變動，是審查時刻意排除於 diff 檔之外。
- 路由 `/reservations/me` 被 `/reservations/{id}` 吃掉：false，router 內沒有 `GET /reservations/{id}`。
- `?tab=reservations` 未被 RecordsPage 讀取：false，`RecordsPage.tsx:14` 依 `params.get("tab")` 選分頁。
- 規則 `checkin_window_minutes` 缺值會讓整個列表 500：low，同樣的讀法已用於 `check_in`、候選清單，規則由 seed 提供；修法要加分支。
- 逾期重取失敗後不再重查／每個 hook 實例各自一份 `refetched`：low，規格要求「每筆只觸發一次，避免無限重查」，行為符合。
- 首頁待繳費區忽略錯誤與載入中：low，規格寫「無待繳費整區不顯示」；UNAUTHENTICATED 仍會登出。
- 「違規點數 1 點」寫死：false，規格指定採 EXPERIENCE.md L162 原文，只要求分鐘數取規則參數。
- `pending_payment` 無期限時沒有動作、未知狀態的 `VARIANT`、`slice(11,16)` 取時間、無待繳費列時時差為 0：low／false，後端保證待繳費列有期限，`TaipeiDatetime` 固定格式，時差只在有待繳費列時被使用。
- 後端測試缺 `no_show`、`use_date`／`id` 排序、`status=pending_payment` 篩選，前端缺 `UNAUTHENTICATED`／錯誤／首頁逾期列測試：low，覆蓋面較窄但沒有未驗證的規格條款。
