---
title: 'Story 4.5 預約場地（規則檢查鏈）'
type: 'feature'
created: '2026-11-14'
status: 'in-review'
baseline_commit: 'da9f6f3a688cdcb38081c81aaad387a30fba127c'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員在 `/m/venues` 選好時段後無法送出：後端沒有 `POST /reservations`，`reservation` 表從未被寫入，也沒有繳費期限的計算。

**Approach:** 依 epics Story 4.5 建 `POST /api/v1/reservations` 與規則檢查鏈（①～⑥，⑦ 留給 4.6）、惰性取消逾期待繳費、`payment_deadline` 純函式；前端把空檔頁的「確認預約」接成確認步驟與「待繳費」成功頁；`PATCH /venues` 在有未來預約時回 409。

## Boundaries & Constraints

**Always:**
- 權限鍵只用既有 `reserve`（僅會員）；訪客 401、員工 403。不新增權限鍵、套件。
- 請求 `venue_id`、`start_at`、`hours`；時間只經 `Clock`；金額＝`domain.pricing.reservation_amount`（多時段先加總再乘折扣、四捨五入一次），折扣取建立當天（`get_discount_rate(uow, category, 今天)`）。權威金額以回應 `amount_payable` 為準（deferred-work 4.4）。
- 檢查依序 ①場地開放（`VENUE_CLOSED`，`details.reason`＝`maintenance`｜`disabled`；入場制 `VENUE_NOT_RESERVABLE` 422）②營業時間內且整點、同日、`hours` 為正整數（`INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`，後者 `details` 含 `open_time`／`close_time`；跨出閉館一律後者）③停權（Story 7.2 才有 `ComplianceService`，本張不呼叫、清單留註解佔位）④R9 窗口（`OUT_OF_WINDOW`）⑤時段尚未開始（`SLOT_IN_PAST`，開始時間 ≤ 現在即失敗）⑥R1 不重疊（EXCLUDE 違反轉 409 `RESERVATION_OVERLAP`）；⑦R10 留給 4.6。第一個失敗者決定錯誤；失敗時資料庫無新列。
- 建立前，先在同一交易把與目標時段重疊且 `payment_deadline` ≤ 現在的 `pending_payment` 改為 `cancelled`、`cancel_reason='payment_timeout'`。
- 新增純函式 `payment_deadline(created_at, start_at)`＝`min(created_at + payment_deadline_hours（規則參數，預設 24）, start_at)`，放 `domain/`，無 I/O。寫入 `use_date`（台北日期）、`status='pending_payment'`、`amount_payable`、`payment_deadline`。限制 `hours` 為整數 1～至窗口內可行值（deferred-work 4.4：不接受非整點／非正）。
- 回應 201：`id`、`status`、`amount_payable`、`payment_deadline`、`use_date`、`start_at`、`end_at`、`venue`（id、name）、`server_now`（`Clock.now()`，`TaipeiDatetime`）。
- `PATCH /venues/{id}` 改為 `maintenance`／`disabled` 時，若有未來的 `pending_payment`／`confirmed` 預約，回 409 `VENUE_HAS_FUTURE_RESERVATIONS`、`details` 列出這些預約、狀態不變（Story 6.4 才改為自動取消）。跨模組經 booking 公開函式（第一參數 `uow`）。
- 錯誤皆 `DomainError`，於 `booking/errors.py` 註冊，前端 `shared/errors.ts` 補中文；`VENUE_CLOSED` 依 `details.reason` 在前端選建議行。
- 前端：空檔頁「確認預約」鈕改為可送出，進入確認步驟（場地、時段、實付金額、繳費期限）→ 呼叫 API → 成功頁只顯示「待繳費」與「請於 {deadline} 前完成繳費（剩約 {remaining}）」（以 `server_now` 算與瀏覽器的時差本地倒數），**不放「前往付款」**；另有「繼續預約同一天」（回同使用日、同場地類型，空檔與已預約時數已刷新）。一筆預約＝一段連續時段。畫面用 `components/ui/` 與既有 token，新文案以 EXPERIENCE.md／mock 為準。
- **開發用時間控制面板（人已決議 A，授權本張修改 Epic 1 檔案）**：授權修改 `frontend/src/features/devtools/ClockPanel.tsx`、`App.tsx` 中掛載面板的位置，以及這兩處對應的測試。範圍僅限：依 EXPERIENCE.md 第 419 行改成固定右下角、預設收合、會員殼與員工殼所有頁面可見，收合時顯示「開發用 HH:MM」小標籤。`set`／`advance`／`reset` 的行為與後端 dev 路由不得改動；僅在 dev tools 啟用時顯示（`GET /api/dev/clock` 回 404 則不渲染）的行為維持不變。完成後將 deferred-work「人工檢查發現（2026-11-13）」該條目標為已處理。
- 補權限矩陣、`gen:api` 更新 `schema.d.ts`；migration 非必要（0012 已含欄位與約束）。

**Never:**
- 不做 R10 每日上限檢查（4.6）、付款與「前往付款」（4.7）、逾時排程自動取消（4.8）、點交、預約紀錄頁、退款取消、停權檢查實作（7.2）。不改 Epic 1 程式，除非下方決議明確授權。不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 平日預約 | NOW=11-05 10:00，一般會員，羽球場A 08–22 平日 200，11-05 14:00 起 2 小時 | 201，`pending_payment`，400，`payment_deadline`=11-05 14:00（24h 後晚於開始取較早） | N/A |
| 假日預約 | 11-07（週六）10:00 起 1 小時 | `payment_deadline`=11-06 10:00，金額 400 | N/A |
| 長者折扣 | 同時段，長者 | `amount_payable`=200 | N/A |
| 期限邊界 | 建立後 24h 剛好＝開始／早 1 分／晚 1 分 | 期限＝開始／建立後 24h／開始 | 純函式單元測試 |
| 規則依序違反 | 維修中；14:30 或 21:00 起 2 小時或 23:00 後；使用日 11-20；開始＝現在 | `VENUE_CLOSED`(maintenance)；`INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`；`OUT_OF_WINDOW`；`SLOT_IN_PAST`（皆 422），無新列 | 同時違反窗口外與已過去 → `OUT_OF_WINDOW` |
| 停用場地／入場制 | `disabled`；健身房 | 422 `VENUE_CLOSED`(disabled)；422 `VENUE_NOT_RESERVABLE` | N/A |
| 重疊 | 已有 19:00–20:00（pending／confirmed／in_use／completed） | 預約 19–20、18–20 → 409 `RESERVATION_OVERLAP`；19:30 起 → `INVALID_SLOT` | N/A |
| 頭尾相接／已取消 | 預約 18–19 與 20–21；同時段有 `cancelled` | 皆成功 | N/A |
| 惰性逾期 | 他人 `pending_payment` 的 deadline ≤ NOW | 新預約成功；舊預約 `cancelled`／`payment_timeout`，同交易 | N/A |
| 場地改狀態 | 有未來待繳費／已確認預約，改 `maintenance`／`disabled` | 409 `VENUE_HAS_FUTURE_RESERVATIONS`，`details` 列預約，狀態不變 | 只有已過去／已取消時可成功 |
| 權限 | 訪客／員工 | 401／403 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/booking/{errors,schemas,repository,service,router}.py` -- 補錯誤碼、請求／回應型別、INSERT／惰性取消／未來預約查詢、`create` 入口、`POST /reservations`；`list_occupying_reservations` 可參考
- `backend/app/domain/`（新增 `reservation_rules.py` 或同類純函式檔）-- `payment_deadline`、時段與營業時間檢查純函式；不 import DB／clock；不改 `pricing.py`
- `backend/app/modules/booking/public.py`（新增）-- 供 venues 查未來預約（第一參數 `uow`）
- `backend/app/modules/venues/service.py`（`update_venue`）、`repository.py` -- 改 `maintenance`／`disabled` 時先檢查未來預約；`public.get_venue`、`list_venue_ids_of_same_type` 已有；注意避免 venues↔booking 循環 import
- `backend/app/modules/identity/public.py` -- `get_member_category`、`get_discount_rate` 重用
- `backend/app/platform/{rule_params,clock,uow}.py` -- `uow.rules.get("payment_deadline_hours" | "reservation_window_days")`、`uow.now`、`taipei_date`
- `backend/migrations/versions/0012_reservation.py` -- 欄位、`ex_reservation_no_overlap`、CHECK 已備（不新增 migration）；EXCLUDE 違反的 constraint 名稱用於轉 `RESERVATION_OVERLAP`
- `backend/tests/integration/{test_slots,test_permission_matrix}.py`、`tests/unit/` -- 範本；新增 `test_reservations.py`、純函式單元測試、場地改狀態測試
- `frontend/src/features/booking/{VenueBookingPage.tsx,bookingApi.ts,bookingRules.ts}` -- 第 330 行「確認預約」鈕目前恆停用；改接確認步驟、成功頁、「繼續預約同一天」
- `frontend/src/shared/errors.ts`、`api/schema.d.ts`（`npm run gen:api`）、`features/venues/` -- 錯誤訊息、型別、場地維護頁處理 409
- `_bmad-output/planning-artifacts/ux-designs/…/{EXPERIENCE.md,mockups/mock-member-venue-booking.html}` -- 確認步驟與待繳費成功頁的文案與版面
- `frontend/src/features/devtools/ClockPanel.tsx`、`App.tsx:80` -- 只在 Open Question 1 選 A 時修改

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/domain/*`（純函式）與單元測試 -- `payment_deadline`、時段檢查、清單順序
- [x] `backend/app/modules/booking/*`、`public.py` -- `ReservationService.create`、`POST /reservations`、惰性取消、EXCLUDE 轉錯誤、未來預約查詢
- [x] `backend/app/modules/venues/*` -- 狀態切換擋未來預約
- [x] `backend/tests/integration/test_reservations.py`、`test_permission_matrix.py` -- 覆蓋 I/O 矩陣各列與 `VENUE_HAS_FUTURE_RESERVATIONS`
- [x] `frontend/src/features/devtools/ClockPanel.tsx`、`App.tsx`（掛載處）與對應測試 -- 右下角可收合面板（授權範圍見 Boundaries）
- [x] `frontend/src/features/booking/*`、`shared/errors.ts`、`schema.d.ts`、場地維護頁 -- 確認步驟、成功頁、繼續預約同一天、錯誤建議行、元件測試

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，then 全綠
- Given 會員在 `/m/venues` 選連續時段並確認，when 送出，then 看到「待繳費」與繳費期限倒數，且無「前往付款」按鈕
- Given 兩筆請求搶同一時段，when 同時送出，then 恰有一個 201、另一個 409 `RESERVATION_OVERLAP`

## Implementation Notes

直接實作，未派 subagent，也未跑 step-04 的三個審查 subagent；獨立審查請另開對話跑 `bmad-code-review`。驗證：`docker compose exec api pytest -q` 893 通過、6 略過（api 容器以 `APP_ENV=demo` 啟動時，settings／auth／clock／dev 路由的 12 個測試會因環境變數失敗，與本張無關；以 `env -u APP_ENV -u ENABLE_DEV_TOOLS pytest` 執行即全綠）；`docker compose exec web npm test` 全綠（約 290 個）；`tsc --noEmit` 無錯。**尚未在瀏覽器實際操作**（請先 `docker compose restart web`，以 `demo.member@example.com` 登入開 `/m/venues` 試預約，並確認右下角開發用面板）。

決定與偏離：
- **並行死結（實測發現）**：兩人同時插入重疊時段時，EXCLUDE 約束偶爾讓雙方互相等待而 `DeadlockDetected`（回 500，約三分之一機率）。`create_reservation` 在檢查前先 `SELECT … FOR UPDATE` 鎖定場地列（`venues.public.get_venue(..., for_update=True)`），同場地的建立排隊後由約束正常回 409；`tests/concurrency/test_reservation_overlap_race.py` 重跑 25 次皆過。4.6 要補的 member 鎖須排在 venue 鎖之前（member → venue → reservation）。
- **`SlotsOut` 另加 `server_now`、`payment_deadline_hours`**（凍結區未列，純新增欄位）：EXPERIENCE 要求確認步驟就顯示繳費期限與剩餘時間，前端不能讀規則參數、不能用瀏覽器時間，故由 slots 回應提供；預估期限＝`min(server_now＋小時數, 使用開始)`，建立後以回應的 `payment_deadline` 為準。
- 無額外「確認步驟」畫面：依 mock，預約摘要（含繳費期限）即確認步驟，「確認預約」直接送出；成功後摘要區換成成功卡（「待繳費」徽章、場地時段、金額、期限句），只有「繼續預約同一天」，沒有「前往付款」。送出成功／失敗都會重新查詢 slots；失敗時清除選取。
- `VENUE_CLOSED` 目前後端只回 `reason`＝`maintenance`｜`disabled`（`outside_hours` 在本張走 `OUTSIDE_OPENING_HOURS`），前端仍保留 `outside_hours` 建議行。`RESERVATION_OVERLAP` 註冊於 booking（原先只在 `platform/errors.py` 文件範例與測試內）。`hours` 限 1～24 整數，超出回 400。
- `VENUE_HAS_FUTURE_RESERVATIONS`：未來＝開始時間 > 現在，且為 `confirmed` 或未逾期的 `pending_payment`；`details.reservations` 列 id、status、start_at、end_at。訊息與場地維護頁既有的錯誤顯示共用，**中文主文為自擬**（EXPERIENCE.md 無此碼，Story 6.4 改為受影響清單對話後會被取代）。
- ClockPanel（Epic 1 檔案，人已授權）：外殼改為固定右下角、預設收合、收合為「開發用 HH:MM」、可 Esc／「收合」鈕收合、<640px 隱藏；掛載點由 `Home` 移到 `App` 根（所有路由含登入頁都可見）。**人追加授權（完成後）**：`set`／`advance`／`reset` 成功後呼叫 `queryClient.invalidateQueries()`（其他行為不變、tick 與失敗不觸發）；預約頁的系統時差改取最新 slots 查詢的 `server_now`－`dataUpdatedAt`（確認步驟預估期限與成功卡共用），快轉後剩餘時間立即重算；建立回應的時差僅在沒有 slots 資料時作備援。其餘 `set`／`advance`／`reset` 行為與 404 不渲染維持原樣。
- ③ 停權檢查只留註解佔位（`ComplianceService` 屬 Story 7.2）；⑦ R10 留給 4.6。

## Spec Change Log

## Spec Change Log

## Review Triage Log
