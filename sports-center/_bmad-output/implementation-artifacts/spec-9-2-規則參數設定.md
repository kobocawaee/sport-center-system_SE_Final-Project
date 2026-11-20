---
title: 'Story 9.2 規則參數設定'
type: 'feature'
created: '2026-11-20'
baseline_commit: '23310abbf75784e04f8c49b5f74bfe6b79a7f74f'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-9-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 資料庫現有 10 個規則參數只能直接改資料庫：沒有範圍檢查（填 0、負數、`punch_card_fee_rate` 填 1.5 會讓退費、停權、預約流程回 500 或規則失效），也沒有修改紀錄。

**Approach:** 新增 `rule_parameter_log`（只能新增、trigger 擋 UPDATE／DELETE）與 `GET /api/v1/rule-parameters`、`PUT /api/v1/rule-parameters/{key}`（權限鍵 `manage_rule_params`＝營運主管）；Service 依參數檢查範圍，寫入與 log 同交易。前端新增規則參數頁。

## Boundaries & Constraints

**Always:**
- 可調參數＝資料庫現有全部 10 個：`reservation_window_days`、`reservation_daily_cap_hours`、`payment_deadline_hours`、`checkin_window_minutes`、`punch_card_fee_rate`、`suspension_threshold`、`suspension_days`、`reservation_cancel_refund_days_before`、`session_cancel_refund_hours_before`、`waitlist_cutoff_hours`。
- 範圍：`punch_card_fee_rate` 介於 0 到 1（含）；其餘 9 個皆為 ≥ 1 的整數（含 `checkin_window_minutes`）。上限逐參數如下（人工決定 A），超出與下限同回 422 `RULE_PARAMETER_OUT_OF_RANGE`：`reservation_window_days` ≤ 365、`reservation_cancel_refund_days_before` ≤ 365、`suspension_days` ≤ 3650、`payment_deadline_hours` ≤ 720、`session_cancel_refund_hours_before` ≤ 720、`waitlist_cutoff_hours` ≤ 720、`checkin_window_minutes` ≤ 1440、`reservation_daily_cap_hours` ≤ 24、`suspension_threshold` ≤ 1000。
- 請求 `{"value": 數字}`：JSON 數字但不符範圍（含整數參數收到 7.5）→ 422 `RULE_PARAMETER_OUT_OF_RANGE`；不是數字（字串、null、布林、缺欄位、NaN／Infinity）→ 400 `VALIDATION_ERROR`。錯誤訊息與 details 不含使用者輸入值。
- 權限：`require("manage_rule_params")` 掛在路由依賴，先於參數驗證；訪客 401，工作人員、教練、系統管理員、會員 403，無權者帶壞參數也是 403。只用既有權限鍵。
- 不存在的 key → 404 `NOT_FOUND`。`value_type` 不可改（PUT 只改 `param_value`）。
- 數值存入前正規化（Decimal 去除尾端 0：0.150 存 `0.15`；整數存 `7`）；`updated_at` 同步更新。
- PUT 在同一交易內先 `SELECT … FOR UPDATE` 鎖該參數列再讀舊值，寫 `rule_parameter` 與 `rule_parameter_log`（`param_key`、`old_value`、`new_value`、`changed_by`＝員工 id、`changed_at`＝`Clock.now()`）；兩個同時修改時第二筆的 `old_value` 是第一筆的 `new_value`。任一步失敗整筆回滾。
- 新值與舊值（正規化後，以 Decimal 數值比較）相同：不更新、不寫 log，回 200 與目前值（避免洗掉紀錄；不算錯誤）。
- 只影響之後建立的交易：既有 `pending_payment` 預約與遞補後待繳費報名的 `payment_deadline` 建立當下已存入資料列，不回溯，本張不改任何既有業務程式。
- `rule_parameter_log` 只靠 Alembic migration `0021` 建立；downgrade 要能還原（先 drop trigger／function 再 drop 表）；合併前在本機做一次 downgrade、upgrade。測試用清表（TRUNCATE）不受 trigger 影響。
- 新錯誤碼 `RULE_PARAMETER_OUT_OF_RANGE`（422）在新模組 `errors.py` 註冊並在 `app/main.py` 匯入；前端 `shared/errors.ts` 補中文訊息（EXPERIENCE 第 281 行：數值超出允許範圍），訊息不含輸入值。
- 範圍與說明由後端單一來源回傳（`GET` 每列含 `key`、`value`、`value_type`、`description`、`min`、`max`、`integer`、`updated_at`），前端顯示不另寫範圍表。
- 前端（EXPERIENCE Flow 5）：規則參數頁列出各參數、說明與允許範圍；儲存成功提示「已儲存，只影響之後建立的交易」；`RULE_PARAMETER_OUT_OF_RANGE` 時該欄位標紅並顯示「數值超出允許範圍」；連線失敗時錯誤型 Toast「連線失敗，請稍後再試」，欄位值保留、可重試。入口加進 `StaffShell.tsx` 側欄與 `routeAccess.ts`；用 `components/ui/` 元件；桌面與手機寬度可用。
- 新端點補 `test_permission_matrix.py` 的 `EXPECTED_ROLES`（`ops_manager`）；API 變動後 `npm run gen:api`、先 `git add frontend/src/api/schema.d.ts` 再 `npm run check:api`。
- 改參數的測試一律在 `finally` 還原（`rule_parameter` 不會被 truncate）。

**Never:**
- 不做身分別折扣（Story 4.3）、不做規則參數異動紀錄與身分別審核紀錄的查閱畫面（NFR-9，維持 deferred-work 第 206 行 defer）。
- 不新增權限鍵、套件；不改 Epic 1 程式（`platform/rule_params.py` 讀取層維持唯讀不改）；不改 Epic 4、7、8 既有業務程式。
- 不 commit、不 push。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 比例合法 | `punch_card_fee_rate` 0.10 → 0.15／0.150／0／1 | 200，存 `0.15`／`0.15`／`0`／`1`，寫 1 列 log | N/A |
| 比例超界 | → 1.5／−0.1 | 422 `RULE_PARAMETER_OUT_OF_RANGE`，值與 log 不變 | N/A |
| 整數超界 | 任一整數參數 → 0／−3／7.5 | 422，值與 log 不變 | N/A |
| 整數合法 | `reservation_window_days` 14 → 7（7.0 視為 7） | 200，存 `7`，寫 log | N/A |
| 非數字 | `"7"`、null、true、缺 `value` | 400 `VALIDATION_ERROR`，不含輸入值 | 403 先於 400 |
| 值相同 | 現值 14 → 14 | 200，不寫 log、`updated_at` 不變 | N/A |
| key 不存在 | `PUT /rule-parameters/nope` | 404 | N/A |
| 無權限 | 訪客／其餘四種身分（含壞 body、不存在 key） | 401／403，不回資料 | 403 先於 400／404 |
| 同時修改 | 兩個請求同時改同一參數 | 兩列 log 的 old→new 串成鏈 | 鎖列 |
| log 被竄改 | SQL 直接 UPDATE／DELETE `rule_parameter_log` | trigger 拒絕 | N/A |
| 連線失敗（前端） | PUT 網路錯誤 | Toast「連線失敗，請稍後再試」，欄位值保留可重試 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/platform/rule_params.py` -- 讀取層，每次讀資料庫不快取；寫入後同一 uow 即可讀到新值。不改。
- `backend/migrations/versions/0001_baseline.py` -- `rule_parameter`（`param_key`、`param_value` text、`value_type`、`description`、`updated_at`）與 10 個預設值；最新 migration 是 `0020_enrollment_unique_attended_absent.py`，新增 `0021`，手寫。
- `backend/tests/unit/test_cross_module_join_guard.py:15,40` -- `OWNER` 以「實際寫入的模組」為準；9.2 起 `rule_parameter` 改登記 `rules`、新表 `rule_parameter_log` 登記 `rules`，不加 `ALLOWED`。
- `backend/app/platform/permissions.py:46` -- `manage_rule_params` 已存在（營運主管）；不新增。
- `backend/app/platform/uow.py` -- `open_uow(engine, clock)`、`UnitOfWork.session/now/rules`。
- `backend/app/modules/reporting/{router,service}.py` -- 9.1 的 router／service 寫法（`require` 掛依賴、`request.app.state.engine/clock`、`responses=` 錯誤文件）可照做。
- `backend/app/modules/booking/errors.py`、`backend/app/main.py` -- 錯誤註冊與匯入、`include_router`。
- 使用處（只讀，確認範圍檢查有涵蓋）：`booking/service.py`（window、cap、payment_deadline、checkin）、`booking/payable.py:44`、`compliance/service.py:52-54`、`courses/{service,jobs,repository}.py`（`make_interval(hours => :h)`）、`access/payable.py:71`＋`domain/refund.py`（fee_rate 0..1）。
- `backend/tests/conftest.py:16` -- `KEEP_TABLES` 不含新表，新表會被 truncate（正確）。`tests/unit/test_cross_module_join_guard.py:40` 的 `OWNER` 表→模組對照：新表須登記，否則「migration 建立的每張表都須登記」失敗。
- 既有改參數測試寫法（`finally` 還原）：`tests/integration/test_reservations.py:366`、`test_slots.py:132`。AC 8 用 `test_reservations.py` 的預約流程。
- `backend/tests/integration/test_permission_matrix.py:135` -- `EXPECTED_ROLES`。
- 前端：`features/staff/StaffShell.tsx`、`features/auth/routeAccess.ts`、`App.tsx`（`/s/dashboard` 的接法）、`features/dashboard/dashboardApi.ts`（`api.GET`＋`parseApiError`）、`shared/errors.ts`、`components/ui/`（card、input、label、button、toast、table）。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0021_rule_parameter_log.py` -- 建表、trigger function 拒絕 UPDATE／DELETE、downgrade 還原
- [x] `backend/app/modules/rules/{__init__,errors,schemas,repository,service,router}.py` -- 範圍表、鎖列、寫入與 log 同交易、兩個端點
- [x] `backend/app/main.py` -- 匯入錯誤、掛 router
- [x] `backend/tests/unit/test_cross_module_join_guard.py` -- `OWNER` 把 `rule_parameter` 由 `platform` 改為 `rules`，並登記 `rule_parameter_log`＝`rules`；不加 `ALLOWED`（見 Design Notes）
- [x] `backend/tests/unit/test_rule_param_ranges.py`、`tests/integration/test_rule_parameters.py` -- I/O 矩陣、AC 1～8（含 AC 7 用真實預約＋改繳費期限、AC 8 走真實預約流程）、同時修改、回滾、trigger 直接 SQL
- [x] `backend/tests/integration/test_permission_matrix.py` -- `EXPECTED_ROLES` 補兩列（AC 9）
- [x] 變異驗證 -- 範圍檢查、鎖列、log 寫入、trigger、同值不寫 log 各做一次
- [x] `frontend/src/api/schema.d.ts` -- `gen:api`、`git add`、`check:api`
- [x] `frontend/src/features/ruleParams/` -- 頁面、API、元件測試；`StaffShell.tsx`、`routeAccess.ts`、`App.tsx`、`shared/errors.ts`
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 第 623、656 行標記已處理；第 206 行維持 defer

**Acceptance Criteria（與 epics.md 的 9 組一一對應）:**
1. Given 手續費比例 0.10，when 改為 0.15／1.5／−0.1，then 0.15 成功；1.5 與 −0.1 回 422 `RULE_PARAMETER_OUT_OF_RANGE`，值不變
2. Given 預約窗口天數，when 改為 0／−3／7.5／7，then 0、−3、7.5 被拒；7 成功
3. Given 每日預約上限、停權門檻、停權天數、繳費期限、候補截止、取消退費期限，when 各以 0 或負數修改，then 一律被拒
4. Given 修改成功，when 查詢 `rule_parameter_log`，then 有一列含 `param_key`、`old_value`、`new_value`、`changed_by`（營運主管）、`changed_at`
5. Given 直接對 `rule_parameter_log` 執行 UPDATE 或 DELETE，when SQL 層，then trigger 拒絕
6. Given 修改時寫入與 log 其中一步失敗，when 交易回滾，then 參數值與 log 都不變
7. Given 一筆 `pending_payment` 預約已用舊的繳費期限建立，when 繳費期限參數修改後，then 既有預約的 `payment_deadline` 不變，只有之後建立的交易使用新值（見 Design Notes）
8. Given 每日預約上限改為 3，when 會員已有 2 小時再預約 1 小時，then 成功（Story 4.6 無需改程式）
9. Given 工作人員、教練、系統管理員、會員、訪客，when 呼叫 `/rule-parameters`，then 訪客 401，其餘 403，不回資料

## Implementation Notes

- 直接實作（未派子代理）。後端新模組 `rules/{ranges,schemas,repository,service,router,errors}.py`；`ranges.py` 是範圍的單一來源（含人工決定 A 的上限），GET 回傳 `min`／`max`／`integer`。`schemas.py` 的 `value` 用 `StrictInt | StrictFloat`（不接受字串、布林、NaN／Infinity）→ 400；範圍、非整數 → 422；`rule_parameter` 的 key 不在範圍表者不列出也不可改（404）。
- 同值判定用 Decimal 數值比較（`0.10` 與 `0.1` 相同），不更新也不寫 log，回目前值。
- migration `0021`：`rule_parameter_log`＋trigger function `rule_parameter_log_reject_modify`；已在 dev 資料庫做 downgrade -1 → upgrade head 各一次，成功。`param_key` 外鍵到 `rule_parameter`，`changed_by` 外鍵到 `staff`。
- 守門測試 `OWNER` 已改（`rule_parameter`、`rule_parameter_log` → `rules`），`ALLOWED` 未增項。
- 變異驗證（後端）：去上限、去下限、去整數檢查、去 `FOR UPDATE`、不寫 log、同值也寫、`changed_by` 寫錯、不正規化、key 不存在不回 404、DROP trigger（直接 SQL）——皆有測試失敗，還原後通過。（前端）：去 aria-invalid、失敗後清空欄位、不顯示範圍、改提示文字、超範圍當連線失敗、`parseInput` 放行 Infinity、不送數字——皆失敗；「欄位標紅」原先多寫的 class 變異存活，原因是 `Input` 元件本身已以 `aria-invalid` 上色，已刪除多餘 class，改以 `aria-invalid` 斷言。
- 前端：`features/ruleParams/`（`RuleParamsPage`、`ruleParamsApi`）；路由 `/s/rule-params`（`routeAccess.ts`、`App.tsx`），`StaffShell.tsx` 側欄「規則參數」（在票種設定之後、課程設定之前）；`errors.ts` 補 `RULE_PARAMETER_OUT_OF_RANGE`。成功提示用資訊型 Toast；連線失敗在該列就地顯示並附「關閉」（值保留）。
- `npm run gen:api` 已執行並 `git add frontend/src/api/schema.d.ts`；`check:api` 通過。
- deferred-work 第 623、656 行已標記處理；第 206 行（NFR-9 查閱介面）維持 defer。

## Spec Change Log

## Review Triage Log

審查方式：由實作者對照差異自行逐項檢查（未派審查子代理）。

| # | 發現 | 判定 | 證據／處置 |
|---|---|---|---|
| 1 | 同值判定與 `FOR UPDATE` 之間，第二個請求取鎖後看到的是第一個的新值，可能把「相同」判成有變更 | false | 取鎖後才讀舊值再比較；`test_PUT先鎖列再讀舊值`、`test_同時修改log串成鏈` 涵蓋 |
| 2 | `RuleParameterIn` 對超長整數（400 位）的行為 | false | `test_超長整數不回500` 通過，回 400 或 422 |
| 3 | 資料庫有、但不在 `RANGES` 的 key 不列出也不可改 | low（駁回） | 目前 10 個參數與 `RANGES` 一一對應（`test_GET列出10個參數`）；將來新增參數須同時補範圍，這是刻意的單一來源 |
| 4 | 欄位標紅 class 多餘 | low（已修） | `Input` 已用 `aria-invalid` 上色；變異驗證發現多餘 class 的變異存活，已刪除並改以 `aria-invalid` 斷言 |
| 5 | 前端連線失敗用就地 alert 而非 Toast | false | EXPERIENCE 寫「錯誤型 Toast … 並就地顯示」；現有 `components/ui/toast.tsx` 只有資訊型，故以就地 alert 附「關閉」呈現（需人工確認可接受） |
| 6 | 規則參數頁在 390px／1280px 未於瀏覽器實測 | maybe-false | 只有 jsdom 測試；版面為單欄／lg 兩欄卡片，需人工確認（列在 Verification 手動檢查） |

## Design Notes

**AC 7 的解讀：** epics.md 寫「預約窗口由 14 改為 7」卻檢查 `payment_deadline`，兩者不一致。依交接說明第 195 行，解讀為修改「繳費期限」（`payment_deadline_hours`）：既有 `pending_payment` 預約與遞補後待繳費報名的 `payment_deadline` 在建立當下已算好存在資料列上，改參數不回溯。測試改 `payment_deadline_hours` 並驗證舊預約的 `payment_deadline` 不變、新預約使用新值。另補一個測試：改 `reservation_window_days` 14→7 後，既有預約不受影響。

**同值不寫 log：** 避免重複送出洗滿紀錄；NFR-9 要的是「值被改變」的紀錄。回 200 與目前值，前端仍顯示已儲存。

**整數檢查：** 7.0 與 7 在 JSON 解析後等值，視為整數 7；7.5 為「數字但不是整數」→ 422。

**守門測試登記（人工決定）：** `rules` 模組的 repository 會讀寫 `rule_parameter`（`SELECT … FOR UPDATE`）。`test_cross_module_join_guard.py` 的 `OWNER` 依該檔第 15 行「以實際寫入的模組為準」，9.2 起由 `rules` 負責寫入，故 `rule_parameter` 改登記 `rules`、`rule_parameter_log` 也登記 `rules`，不放進 `ALLOWED` 白名單。其他模組只經 `platform/rule_params.py` 讀取層（不寫 SQL 直讀該表）。

**上限：** 採人工決定 A；上限表在 Boundaries，範圍由後端單一來源回傳 `min`／`max`／`integer`。

**生效方式標註（code review 決定 D1，偏離 EXPERIENCE Flow 5 文案）：** EXPERIENCE Flow 5 的提示「已儲存，只影響之後建立的交易」只對三個參數成立。實際查程式：`payment_deadline_hours`、`reservation_window_days`、`reservation_daily_cap_hours` 在建立交易時使用，是 `new_only`；其餘七個在執行當下才讀，是 `immediate`，既有預約與報名也適用——`checkin_window_minutes`（點交與未到場判定，`booking/service.py`、`no_show_job.py`）、`punch_card_fee_rate`（`access/payable.py`）、`suspension_threshold`／`suspension_days`（記點，`compliance/service.py`）、`reservation_cancel_refund_days_before`（`booking/payable.py`）、`session_cancel_refund_hours_before`（`courses/service.py`）、`waitlist_cutoff_hours`（遞補與 job）。因此單一來源 `rules/ranges.py` 的每個參數帶 `effect`，GET／PUT 回傳；畫面在說明下方顯示生效方式，儲存成功提示依 `effect` 顯示，頁首總述改為「每個參數的生效方式不同…」。`new_only` 的說明為「只影響之後建立的交易，既有預約與報名不受影響」，提示為「已儲存，只影響之後建立的交易」。`immediate` 的說明與提示（「已儲存，」＋說明）依參數分別寫，因為各參數影響的對象不同：
- `checkin_window_minutes`、`reservation_cancel_refund_days_before`、`session_cancel_refund_hours_before`、`waitlist_cutoff_hours`：「立即生效，既有預約／報名也適用」
- `punch_card_fee_rate`：「立即生效，已購買的票券退費也適用」
- `suspension_threshold`、`suspension_days`：「立即生效，之後的違規記點判定使用新值」

這些文字的單一來源是 `frontend/src/features/ruleParams/ruleParamsApi.ts`（`effectText`、`savedText`），`RuleParamsPage.test.tsx` 對 7 個 `immediate` 參數與 3 個 `new_only` 參數逐一斷言。`tests/unit/test_rule_param_ranges.py` 對 10 個參數逐一斷言。若日後某個參數的消費端改成建立時快照，要同步改 `effect`。

**參數組合不加限制（code review 決定 D2）：** 參數之間的組合（例如場地預約全額退費期限大於預約窗口，使新預約一建立就已過全額退費截止）不會造成錯誤，只會讓某些規則不成立，屬營運判斷，不加限制。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過
- `docker compose exec web npm test` -- expected: 全部通過
- `docker compose exec web npm run gen:api`，`git add frontend/src/api/schema.d.ts`，`npm run check:api`（主機 `frontend/`）-- expected: 無差異
- `docker compose exec api alembic downgrade -1` 再 `alembic upgrade head` -- expected: 兩個方向皆成功

**Manual checks (if no CLI):**
- `APP_ENV=demo ENABLE_DEV_TOOLS=true docker compose up`，營運主管進「規則參數」：每日預約上限 2→3 顯示「已儲存，只影響之後建立的交易」；填 0 欄位標紅；於 1280px 與 390px 無橫向溢出。

### Review Findings

（code review 2026-11-20；4 層審查＋人工查核 6 個重點）

- [x] [Review][Decision] （已處理：選 1，並擴大為 10 個參數逐一標註 `effect`，見 Design Notes）退費期限、候補截止在「執行當下」才讀取，改值會追溯影響既有預約／報名，與畫面文案「只影響之後建立的交易」不符 — `booking/payable.py:44`（`reservation_cancel_refund_days_before`）、`courses/service.py:306,328`（`session_cancel_refund_hours_before`）、`courses/jobs.py:16,28` 與 `courses/service.py:195,216,252`（`waitlist_cutoff_hours`）都是取消／遞補／排程當下讀目前值。例：已付款預約的退費期限由 3 天改成 7 天，該預約取消時就改用 7 天；候補截止調高，既有候補會被 job 取消並通知。選項：(a) 只改文案，把畫面與 API 說明改成準確描述（繳費期限、預約窗口、每日上限確實只影響新交易，退費期限／候補截止則是即時生效）；(b) 在交易建立時快照該值（要加欄位與 migration，影響 Epic 4／8）；(c) 維持現狀並接受。
- [x] [Review][Decision] （已處理：選 3，不加限制，記於 Design Notes）參數之間的關係沒有檢查：「場地預約全額退費期限（天）」大於「預約窗口（天）」時，新預約一建立就已過全額退費截止，「全額退費」永遠不成立（`reservation_refund` 以 `use_date − days` 為截止）。同理「課程全額退費期限（小時）」大於可報名的提前量時也一樣。候補截止與繳費期限的組合不會出錯（`min(now+繳費期限, start_at)`），只是行為改變。選項：(a) 後端加關係限制（要定義規則與錯誤碼）；(b) 只在畫面提示；(c) 不處理。你說明不要自行加限制，所以只列決策。
- [x] [Review][Patch] （已修正並做變異驗證）`punch_card_fee_rate` 傳 JSON `-0.0` 會存成字串 `"-0"` 並寫一筆 log — `rules/ranges.py` `normalize`；`float("-0")` 回傳 `-0.0`。修法：結果為 0 時回 `"0"`；並補測試。
- [x] [Review][Patch] （已修正並做變異驗證）前端 `parseInput` 接受 `0x10`、`1e2`、`0b11`，會送出與畫面文字不同的數字 — `frontend/src/features/ruleParams/ruleParamsApi.ts`。修法：只接受十進位文字（正則）；並補測試。
- [x] [Review][Patch] （已修正並做變異驗證）`errors.ts` 的 `OUT_OF_WINDOW` 訊息寫死「第 14 天」，預約窗口可調後會誤導 — `frontend/src/shared/errors.ts:41`。修法：改成不含天數的文字（後端 booking 的訊息已是「使用日不在可預約的範圍內」）；先確認是否有畫面直接顯示它。
- [x] [Review][Patch] （已修正並做變異驗證）測試補強：(1) 超過 4300 位的整數（Python JSON 位數上限）回 400、(2) `-0.0` 不寫 `-0`、(3) `test_非數字回400_訊息不含輸入值` 的 `"7" not in res.text` 太弱、(4) 前端「儲存成功後欄位以伺服器值重置」沒有斷言。
- [x] [Review][Defer] 允許範圍的邊界值（手續費 0／1、停權 3650、候補 720、點交 1440 等）沒有跑過消費端流程的整合測試 — deferred: 上限是人工決定 A；只需參數化測試，風險限邊界值。以我讀的程式看，`date + 3650 天`、`make_interval(hours=>720)`、費率 0／1 都不會溢位。

**Rejected（附理由）**
- 資料庫的 `param_value` 被手動改成非數字 → GET／PUT 回 500（Blind、Edge）：該欄位只由 migration 種子與本 PUT 寫入，PUT 只寫 `normalize` 後的數字；所有消費端本來就 `int()`／`Decimal()` 它。這不是並行問題，只有人工改庫才會發生，不值得加防呆。
- `float` 誤差（0.15000000000000002）：實測 `float(Decimal("0.15"))` 為 `0.15`；資料庫存字串，轉換只發生在輸出，輸入以 `Decimal(repr(raw))` 處理。
- 儲存後多一次 `lock_one`：同一交易內已持鎖，只多一次查詢，不會 500 或資料錯誤。
- 另一位主管同時改同一參數，畫面欄位被重置：key 只含該列自己的 `updated_at`，自己存別列不會重置；只有同一參數被別人改過才換成伺服器新值，不會寫錯資料也不會 500。
- 400 `VALIDATION_ERROR` 的欄位文字不是「數值超出允許範圍」：UI 只送有限數字，這個 400 在畫面上走不到。
- migration downgrade 順序與 spec 字面不同：實際順序（DROP TRIGGER → drop_table → DROP FUNCTION）可正確執行，函式被 trigger 引用所以在 trigger 之後才能 drop；DROP TABLE 本身也會帶走 trigger。TRUNCATE 不觸發 row trigger，`conftest` 用 `TRUNCATE … CASCADE` 清表。
- AC 7「遞補後待繳費報名」沒測：`payment_deadline` 在遞補時寫入欄位，之後沒有程式重算，改規則參數碰不到。
- spec `status: done` 與 sprint-status 不一致、deferred-work 用行號：只改文件，且修法是改 spec。
- 403 中途失效導向、焦點、空清單、dirty 指示、log 沒有讀取 API（NFR-9 已 defer）、`old<>new` CHECK、`changed_by` FK、RANGES 與種子漂移測試：沒有實際會發生的壞結果，或屬已同意的範圍；GET 已有「列出 10 個參數」測試。
- 「390／1280px 沒在瀏覽器測」：你已人工實測。
