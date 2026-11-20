---
title: 'Story 9.1 檢視營運儀表板'
type: 'feature'
created: '2026-11-19'
baseline_commit: '36ea11f8365576442ee53c90ede008589cee3dfb'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-9-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 營運主管看不到即時在場人數、場地使用率、課程滿班率與營收，無法依數據調整票價、時段與開課；AD-1 也還沒有守門測試擋住新的跨模組 JOIN。

**Approach:** 新增 `reporting` 模組（`DashboardQueries` 只做唯讀查詢）與四個端點 `GET /api/v1/dashboard/{occupancy,utilization,fill-rate,revenue}`（權限鍵 `view_dashboard`＝營運主管）；前端新增儀表板頁（期間選擇器＋四區塊）。另寫 AD-1 守門測試，範圍採決定 (a)（見下）。

## Boundaries & Constraints

**Always:**
- 權限：`require("view_dashboard")` 掛在路由依賴，先於參數驗證；訪客 401，工作人員、教練、系統管理員、會員 403，不回資料、無權者不先回 400。只用既有權限鍵。
- 期間：`from`、`to` 為台北日期、含當天；未指定預設本月（`Clock.now()` 取台北本月第 1 日～最後 1 日）；格式錯誤或 `from` 晚於 `to` 回 400 `VALIDATION_ERROR`。時間只經 `Clock.now()`。
- 營收＝付款合計 − 退款合計（退款是 `payment` 另一列），依 `reservation`／`member_ticket`／`enrollment` 分列並給總額；期間以 `payment.created_at` 的台北日界計。
- 使用率：預約制場地只算 `confirmed`、`in_use`、`completed` 預約（以 `use_date` 落在期間計）時數 ÷（場地每日開放時數 × 期間天數）；開放時數取自 `venue.open_time`／`close_time`。入場制場地回入場人次（`entry_at` 在期間內）與尖峰在場人數（相對 `venue.capacity`）。
- 滿班率：只算 `enrolled`、`attended`、`absent`，不含 `pending_payment`、`waitlisted`、`cancelled`；分母為期間內未停課場次的 `course.seat_limit` 合計；分列各課程並給總計。
- 在場人數：後端 `/dashboard/occupancy` 經 `access/public.py` 新增的公開函式（第一參數 `uow`）取得與 Story 5.9 同一份數字；前端區塊重用 `features/occupancy/` 的元件與 `GET /venues/occupancy`，不另寫計算。
- 規則數字（容量、開放時數、名額）一律讀資料，不寫死。
- 錯誤用 `DomainError`；Router／Repository 不得有 `commit(`；入口 Service 用 `open_uow`。
- 新端點補 `test_permission_matrix.py` 的 `EXPECTED_ROLES`（寫明 `ops_manager`）；API 變動後 `npm run gen:api`、先 `git add frontend/src/api/schema.d.ts` 再 `npm run check:api`。
- 前端用 `components/ui/` 的 shadcn 元件，不裝圖表函式庫；CSS 長條、28px 數字依 EXPERIENCE／DESIGN；桌面與手機寬度都可用；單區塊失敗只該區塊顯示「此區塊載入失敗」與「重試」；無資料顯示 0 與「此期間沒有資料」；入口加進 `StaffShell.tsx` 側欄與 `ROUTE_PERMISSION`。
- 落地頁：營運主管登入後落地 `/s/dashboard`（EXPERIENCE.md 第 70 行、Flow 5 第 1 步）。比照 8.7 教練落地 `/s/schedule`，在 `features/auth/landing.ts` 以權限鍵 `view_dashboard` 判斷（不比對角色、僅限員工），並補 `landing.test.ts`；工作人員（front_desk）等其他員工的落地頁不動。
- 滿班率 `rate` 為 null（分母為 0）時，前端顯示「—」並附「此期間沒有資料」，不得顯示 0%。
- **AD-1 守門測試（決定 (a)，刻意偏離 epics.md 最後一條 AC）：** 掃描 `app/modules/` 所有模組的跨模組 JOIN；`reporting` 不受限；其他模組「現有」的跨模組 JOIN 列成白名單（檔案＋被 JOIN 的表），白名單以外出現新的跨模組 JOIN 即失敗。白名單由實際掃描產生。完成後做變異驗證（暫時加一個跨模組 JOIN → 測試失敗 → 還原）。

**Never:**
- 不改寫 Epic 1～8 既有查詢（`access/service.py` 只允許把 `list_occupancy` 的組裝抽成共用函式，行為不變）。
- 不做 Story 9.2（規則參數維護、`punch_card_fee_rate` 範圍檢查）、不做櫃台工作台整合（工作人員落地頁不動）、不新增權限鍵、migration、錯誤碼、套件（npm／Python）。
- 不 commit、不 push。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 營運主管預設期間 | 未帶 from／to | 200，期間為台北本月 | N/A |
| 無權限 | 訪客／其餘四種身分，含壞參數 | 401／403，不回資料 | 403 先於 400 |
| 壞參數 | `from=abc`、`from>to`、超出 2000-01-01～2100-12-31 | 400 `VALIDATION_ERROR` | 訊息不含輸入值 |
| 期間無資料 | 無付款／預約／入場／報名 | 營收、入場人次等數字顯示 0 並附「此期間沒有資料」；使用率分母依場地開放時數，不為 0 | N/A |
| 營運主管登入 | 登入成功、無指定來源頁 | 落地 `/s/dashboard`；front_desk 等其他員工、會員維持原落地頁 | N/A |
| 滿班率無資料 | 期間內沒有未停課場次（分母 0） | API `rate` 為 null、分子分母各 0；前端該區塊（總計與各課程列）顯示「—」並附「此期間沒有資料」，不顯示 0% 也不畫長條 | 後端不除以零 |
| 滿班率有場次但無人 | 有場次、分母 > 0、分子 0 | `rate` 為 0；前端顯示 0%（與無資料區分） | N/A |
| 退款多於付款 | 期間內只有退款列 | 該來源淨額為負數如實回 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/platform/permissions.py:46` -- `view_dashboard` 已存在（OM）；不新增。
- `backend/app/modules/access/service.py:102-114` -- `occupancy`、`list_occupancy`；抽出收 `uow` 的共用組裝，並於新 `access/public.py` 公開。
- `backend/app/modules/payments/router.py:15,54-55` -- `DATE_MIN/DATE_MAX`＋`Query(ge,le)` 日期參數、先 dependency 後驗證的作法；`service.py:223` 台北日界 helper。
- `backend/app/platform/clock.py` -- `TAIPEI`、`Clock.now()`；`platform/schemas.py` -- `TaipeiDatetime`。
- `backend/app/main.py:9-38,125-142` -- 匯入錯誤模組與 `include_router`；新增 reporting router（reporting 不新增錯誤碼，無 errors.py）。
- 資料表：`payment`（source_type, type, amount, created_at）、`reservation`（venue_id, use_date, start_at, end_at, status）、`venue`（usage_mode, capacity, open_time, close_time）、`entry`（venue_id, entry_at, exit_at）、`course_session`（course_id, session_date, status）、`course`（seat_limit, name）、`enrollment`（session_id, status）。
- `backend/tests/integration/test_payment_query.py` -- 測試資料直接 INSERT 的 `Env`／`add` 寫法可參考；`test_permission_matrix.py:135` `EXPECTED_ROLES`。
- `backend/tests/unit/test_no_commit_in_router_repository.py`、`test_occupancy_guard.py` -- 守門測試風格（掃描函式＋tmp_path 自測）。
- `frontend/src/features/staff/StaffShell.tsx`、`features/auth/routeAccess.ts`、`App.tsx` -- 側欄 `<Can>`、路由權限、`RequireAuth`。
- `frontend/src/features/auth/landing.ts`、`landing.test.ts` -- `landingPath`（`manage_staff`→`/s/staff`、`view_own_schedule`→`/s/schedule`）；由 `LoginPage.tsx:66`、`RequireAuth.tsx:18` 使用。既有測試以 `permissions: []` 斷言 ops_manager 為 `/`，加入新判斷後仍成立，但要核對 `menuByRole.test.tsx`、`App.test.tsx` 是否受影響。
- `frontend/src/features/occupancy/OccupancySection.tsx`、`OccupancyList.tsx`、`useOccupancy.ts` -- 在場人數區塊直接重用。
- `frontend/src/features/payments/StaffPaymentsPage.tsx`、`paymentsApi.ts` -- 員工頁、日期篩選、`api.GET`＋`parseApiError` 寫法。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/access/{service,public}.py` -- 抽共用組裝並公開 `list_open_entry_occupancy(uow)` -- reporting 不重算在場人數
- [x] `backend/app/modules/reporting/{__init__,schemas,queries,service,router}.py` -- `DashboardQueries` 唯讀查詢、四端點、期間解析 -- 唯一可 JOIN 多模組表者
- [x] `backend/app/main.py` -- 掛 reporting router
- [x] `backend/tests/unit/test_cross_module_join_guard.py` -- AD-1 守門（表→模組對照、白名單、掃描函式 tmp_path 自測）-- 決定 (a)
- [x] `backend/tests/integration/test_dashboard.py` -- 四端點數字、預設本月、壞參數、與明細逐筆加總比對 -- AC 1～6
- [x] `backend/tests/integration/test_permission_matrix.py` -- `EXPECTED_ROLES` 補四列（`ops_manager`）-- AC 7
- [x] 變異驗證 -- 暫時在非 reporting 模組加跨模組 JOIN，確認守門測試失敗後還原
- [x] `frontend/src/api/schema.d.ts` -- `docker compose exec web npm run gen:api`、`git add`、`npm run check:api`
- [x] `frontend/src/features/dashboard/` -- 頁面、四區塊、期間選擇器、API、元件測試；`StaffShell.tsx`、`routeAccess.ts`、`App.tsx` 加入口（`/s/dashboard`）
- [x] `frontend/src/features/auth/landing.ts`、`landing.test.ts` -- 有 `view_dashboard` 的員工落地 `/s/dashboard`；測試涵蓋 ops_manager 導向、front_desk 不變、會員帶該鍵也不導向、優先序不影響既有 `manage_staff`／`view_own_schedule` 案例
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 第 566 行「儀表板」部分標記已處理（其餘待整合項保留）

**Acceptance Criteria（與 epics.md 的 8 組一一對應）:**
1. Given 健身房在場 42 人、容量 60，when 呼叫 `/dashboard/occupancy`，then 回 42／60
2. Given 羽球場 A 每日開放 14 小時、期間內 `confirmed`＋`in_use`＋`completed` 共 28 小時，`cancelled`、`no_show` 各 2 小時，when 呼叫 `/dashboard/utilization`，then 只計 28 小時；使用率＝28 ÷（14 × 期間天數）
3. Given 期間內 2 個場次名額各 10，`enrolled`＋`attended`＋`absent` 分別 8 與 6，另有 `cancelled`、`waitlisted` 者，when 呼叫 `/dashboard/fill-rate`，then 滿班率＝14 ÷ 20，不含 `cancelled`、`waitlisted`
4. Given 場地付款 1000、票券付款 2000、課程付款 800，場地退款 200、課程退款 400，when 呼叫 `/dashboard/revenue`，then 場地 800、票券 2000、課程 400，總營收 3200
5. Given 未指定期間，when 呼叫任一統計端點，then 預設為本月（台北時間）
6. Given 儀表板統計，when 抽樣與明細（付款紀錄、預約、入場紀錄、報名）逐筆加總比對，then 數字一致（整合測試）
7. Given 工作人員、教練、系統管理員、會員、訪客，when 呼叫儀表板端點，then 訪客 401，其餘 403，不回資料
8. Given reporting 模組之外的模組，when 掃描跨模組 JOIN，then 只有 reporting 出現（AD-1 守門測試）——**依 Design Notes 的人工決定，驗收改為：reporting 不受限、白名單內既有項目放行、白名單以外的新跨模組 JOIN 使測試失敗**

## Implementation Notes

- 直接實作（未派子代理）。後端：`reporting/{queries,service,schemas,router}.py`、`access/public.py`（`list_open_entry_occupancy`）；`access/service.py` 只把 `list_occupancy` 的組裝抽成 `occupancy_items(uow)`，行為不變。
- 守門測試 `tests/unit/test_cross_module_join_guard.py` 另有「migration 建立的每張表都須登記所屬模組」與「白名單不得過期」兩個檢查，避免漏掃與白名單腐爛。實際掃描只有 5 個模組（access、booking、compliance、courses、payments）有跨模組 JOIN；identity 沒有。
- 變異驗證：暫時在 `identity/repository.py` 加 `member JOIN venue` → 守門測試失敗並指出 `('identity/repository.py', 'venue')`；還原後通過，`git diff` 該檔無差異。
- 尖峰在場人數：`peak_occupancy`（單元測試 `tests/unit/test_peak_occupancy.py`），整合測試另以「期間起點與各入場時刻取樣」的獨立算法比對。
- 營收明細比對用現有 `GET /payments`（營運主管看全部）逐頁加總；預約、入場、報名明細直接查表。
- 前端：`features/dashboard/`（`DashboardPage`、`Bar`、`dashboardApi`）；在場人數區塊直接重用 `OccupancySection`（輪詢 `/venues/occupancy`），`/dashboard/occupancy` 前端不呼叫。`landing.ts` 以 `view_dashboard` 落地 `/s/dashboard`（優先序在 `manage_staff`、`view_own_schedule` 之後）；`menuByRole.test.tsx` 補儀表板項目。
- `npm run gen:api` 已執行並 `git add frontend/src/api/schema.d.ts`。

## Spec Change Log

## Review Triage Log

審查方式：由實作者對照差異自行逐項檢查（未派審查子代理）。

| # | 發現 | 判定 | 證據／處置 |
|---|---|---|---|
| 1 | 儀表板頁三個區塊各自在 401 時呼叫 `logout`，可能連呼三次 | low（駁回） | 登出可重複呼叫、無害；修正需加跨區塊協調，複雜度大於收益 |
| 2 | `entry_intervals` 把期間內所有重疊的入場區間讀進 Python 掃描，超長期間＋大量入場時偏慢 | low（駁回） | 資料量為專案規模；以 SQL 視窗函式改寫會增加複雜度，且無證據造成問題 |
| 3 | 入場制場地統計含維修／停用場地 | false | 規格 Boundaries 只說「入場制場地」；歷史入場人次不應因場地停用消失，與預約制納入全部場地同一取捨（Design Notes） |
| 4 | 使用率以 `use_date` 計期間、時數以 `end_at − start_at` 計，跨日預約會歸起始日 | false | 場地閉館不跨午夜（`ck_venue_hours_order`），預約不會跨日 |
| 5 | `/dashboard/occupancy` 前端不呼叫、與 `/venues/occupancy` 並存 | false | 規格明定（使用者要求前端重用 5.9 元件與端點）；後端端點經 `access` 公開函式同源，由整合測試比對兩者相同 |
| 6 | 手機寬度、桌面版面未在瀏覽器實測 | maybe-false | 只有 jsdom 測試；表格外層為 `overflow-x-auto`，需人工在 1280px／390px 確認（已列在 Verification 手動檢查） |

## Design Notes

**AD-1 守門測試偏離原 AC 的原因（人工決定 (a)）：** 現況有 5 個模組的 `repository.py` 已直接 JOIN 其他模組的表，照 AC 字面寫會立刻失敗；全面改寫要動 Epic 1～8 的既有查詢，範圍太大。故改為「新增即擋」：reporting 不受限，既有項目列白名單。白名單為實際掃描結果（`app/modules` 下，非 reporting；表所屬模組依各模組 repository 的寫入表判定）：

| 檔案 | 被 JOIN 的他模組表 |
|---|---|
| `access/repository.py` | `venue` |
| `booking/repository.py` | `venue` |
| `compliance/repository.py` | `staff` |
| `courses/repository.py` | `staff`、`venue` |
| `payments/repository.py` | `member`、`staff` |

注意：`identity` 掃描結果**沒有**跨模組 JOIN（`category_application JOIN member` 同屬 identity），與委託描述的六個模組不同，白名單不含 identity。

**其他決定（使用者不會察覺的取捨）：** 預設期間取本月全月（第 1～最後 1 日），使用率分母＝每日開放時數 × 該天數。使用率納入全部預約制場地（不論目前狀態），避免已停用場地的歷史預約從明細消失。`/dashboard/occupancy` 與前端區塊數字同源（`access.occupancy`），前端區塊仍走 `/venues/occupancy`（重用元件），`/dashboard/occupancy` 供儀表板契約與測試使用。尖峰在場人數由 `entry` 區間掃描計算，含期間開始前已入場者；未離場者視為至期間末仍在場。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過
- `docker compose exec web npm test` -- expected: 全部通過
- `docker compose exec web npm run gen:api`，`git add frontend/src/api/schema.d.ts`，`npm run check:api`（主機 `frontend/`）-- expected: 無差異

**Manual checks (if no CLI):**
- 以 `APP_ENV=demo ENABLE_DEV_TOOLS=true docker compose up` 登入營運主管（確認直接落地儀表板），於 1280px 與 390px 看儀表板：期間選擇、四區塊、無橫向溢出。

## Review Findings

（code review 2026-11-20；審查範圍：commit 0a8f1af 與 main 的差異，27 個檔案；四層：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

### Decision needed

- [x] [Review][Decision] （已處理：選 (1)，守門測試擴大到單表 FROM；單表讀取實測僅 `(payments/repository.py, member)` 一處、已在白名單，白名單不增項；自測案例新增「單表 FROM 他模組表→違規」「單表 FROM 自己模組表→放行」；變異驗證：在 `booking/repository.py` 暫加 `SELECT id FROM course …` 測試失敗，守門函式改回只掃 JOIN 自測失敗，皆已還原。）守門測試只掃 JOIN，掃不到「單表直接 FROM 他模組表」 — `payments/repository.py:73` 的 `SELECT member_no FROM member` 不經 JOIN，守門測試看不到。實測：除 JOIN 外，其他模組「單表讀他模組表」目前只有這一處，且 `(payments/repository.py, member)` 已在 `ALLOWED`，所以把掃描擴大到 FROM 不需新增任何白名單項目。選項：(1) 擴大到 FROM 並補一個 `test_掃描函式…` 案例；(2) 維持只掃 JOIN，在測試 docstring 寫明範圍並記為 defer；(3) 維持現狀。建議 (1)。[test_cross_module_join_guard.py:_JOIN/find_cross_module_joins]
- [x] [Review][Decision] （已處理：選 (1)，前端「統計期間」一律顯示 API 回傳的 `period`（`date_from ～ date_to`），不自行推算；`PeriodLine` 與營收區塊共用 queryKey，不多送請求；新增「只給一端」測試，未選期間的測試也改斷言後端回傳日期；變異驗證：改回前端推算 3 個測試失敗，已還原。）只給 `from` 或只給 `to` 時，前端期間文字與後端實際期間不一致 — 後端取「所給日期所在月份」的月初／月底（`resolve_period`，`test_dashboard.py:344-345` 明確斷言），前端 `DashboardPage.tsx:264` 卻寫「（本月月初）／（本月月底）」。spec 只定義兩端皆未指定＝本月。選項：(1) 後端維持，前端改成顯示 API 回傳的實際 `period`（或文字改「該日所在月份」）；(2) 後端改成缺的一端取「本月」，同步改測試與 docstring。建議 (1)。[DashboardPage.tsx:264, reporting/service.py:resolve_period]

### Patch

- [x] [Review][Patch] （已套用：新增使用率空狀態測試，含「全為 0」「預約制同列表有零有非零」「入場制同列表有零有非零」三種反向案例；變異驗證：刪 `NoData`、`every→some`（預約制、入場制各一）皆失敗，已還原；首版反向案例太弱，`every→some` 存活，已補強。）場地使用率「此期間沒有資料」空狀態沒有測試 — 現有測試只有非空的使用率 fixture；刪掉 `{empty && <NoData />}` 或把 `every` 改 `some`，前端測試仍全過。補一個全為 0 的案例（預約制 `reserved_hours: 0`、入場制 `visits: 0`）斷言出現「此期間沒有資料」，再補一個有非零列時不出現的案例；需做變異驗證。[DashboardPage.test.tsx / DashboardPage.tsx:60]

### Defer

- [x] [Review][Defer] 使用率與滿班率用場地「目前」的 `open_time`／`close_time` 與課程「目前」的 `seat_limit` 計算，修改後歷史期間數字會被回溯重算 [reporting/queries.py:reservation_hours/course_fill] — deferred: spec 明定讀目前值，無歷史／快照資料表；要準確需新增異動歷史，超出 9.1。待有「異動紀錄／稽核」類需求（Epic 10）時一併決定。

### Rejected

- `peak_rate` 除以零：false — `ck_venue_capacity_positive`（capacity > 0）擋住。
- `peak_rate` 可能超過 1：low — 需容量事後調低才會發生；長條夾在 100%、文字顯示真值，不值得加分支。
- 營收漏掉其他 `source_type`／`type`：false — `ck_payment_source_type` 只允許三種、`ck_payment_type` 只允許 payment／refund。
- 其他 `usage_mode` 的場地不在使用率中：false — `ck_venue_usage_mode` 只有 reservation／entry／course，course 場地不在 spec 的使用率範圍。
- 場次狀態寫死 `open`：false — `ck_course_session_status` 只有 open／cancelled。
- 已下架課程仍計入滿班率：low — spec 以場次狀態（未停課）定義分母，非課程狀態；改動即改指標定義。
- 忘記離場者拉高尖峰人數：false — 5.8 閉館自動離場 job（`access/jobs.py`）會結案；`ck_entry_exit_after_entry` 擋 exit < entry。
- 守門測試漏掉 ORM `.join()`／f-string：low — 各模組目前只用 `text()` 原生 SQL（grep 無 ORM join），測試 docstring 已寫明掃描字串字面值。
- 守門測試對 docstring 內 SQL 誤報：low — 會明確失敗且只在 modules 內，非靜默漏掃。
- `create_table` 比對只認雙引號：low — 現有 migration 全為雙引號，且測試有 `assert created` 防失效。
- `OWNER` 是第二份表格歸屬：low — 已由「每張 migration 建立的表都有登記」測試約束。
- spec `status: done` 與 sprint-status `review` 不一致：rejected — 是流程中間狀態，本次審查結束會同步，且修法是改 spec。
- `queries.py` 註解「(b) 名詞解釋」無對應：false — (b)＝軟體需求分析文件，見 `epics.md` 第 16、2843 行。
- 在場人數每場地一次查詢（N+1）：low／既有 — 沿用 5.9 的邏輯，場地數很少。
- 401 時三個區塊各呼叫一次 logout、無測試：low — 作者已判定無害，logout 重複呼叫不影響結果。
- 403／400 時重試按鈕無意義：low — 需權限在使用中被撤銷才會遇到。
- 日期輸入超出 2000～2100 時前端只顯示通用失敗：low — 需手打超界日期，修法要加前端驗證。
- 期間跨度過大（百年）、`payment.created_at`／`entry.entry_at` 無索引：low／未驗證 — 本專案資料量小，沒有證據顯示會慢。
- 測試缺單日期間、閏年／28 天月份、其他壞日期的訊息斷言：low — 邏輯單純，補測試不改行為。
- 「只有尖峰人數非零卻顯示『此期間沒有資料』」：false — 閉館自動離場使停留不跨日，尖峰 > 0 必有期間內入場，`visits` 不會是 0。

### 決定的附帶事項

- 營收淨額為負：照實顯示負數，格式為「NT$ -200」（`money()` 不變）；新增測試斷言總額與場地預約列都顯示 `NT$ -200` 且不出現「此期間沒有資料」；變異驗證：`money()` 改成取絕對值，該測試失敗，已還原。
