---
title: 'Story 4.3 價格規則與身分別折扣維護'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: '1a01544a950d80b42da004f8a6e57091f57b6717'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 4.2 的計價函式需要價格規則與折扣資料，但 `price_rule` 表與維護入口都還沒有，營運主管無法調整定價與身分別折扣。

**Approach:** 新增 `price_rule` 表與 `booking` 模組的價格規則端點、`PUT/GET /category-discounts`（經 identity 公開函式寫 `category_discount`）、營運主管前端頁 `/s/pricing`，並在 `seed-demo` 補桌球室與三個場地的價格規則。

## Boundaries & Constraints

**Always:**
- 權限鍵只用既有 `manage_price`（營運主管）；`POST/GET /price-rules`、`PUT/GET /category-discounts` 皆掛此鍵；訪客 401，其餘角色 403。
- `price_rule`：`venue_id` FK `venue`、`time_type`（`weekday|holiday`）、`price`（int，1～1,000,000）、`effective_date`、`created_at`；唯一 `(venue_id, time_type, effective_date)`，另加 CHECK；重複回 409 `PRICE_RULE_EXISTS`（先查＋捕捉 `IntegrityError`，並行時也回 409）。場地不存在回 404 `NOT_FOUND`。價格規則的生效日不檢查是否為過去：價格規則只影響之後才建立的交易，已建立交易的金額不變（折扣才需擋過去日期，因為它的 AC 明訂 `PAST_EFFECTIVE_DATE`）；且 epics 範例的生效日 2026-11-01 已在今日之前。**已知限制：** 價格規則不提供修改／刪除，當天（含已生效）打錯價時，錯誤價格在該生效日起的使用日仍會生效，只能改用隔天（或更晚）生效日的新規則修正；若要修正過去使用日的價格需資料庫處理，不在本 Story 範圍。
- 折扣 `rate` 為 `Decimal`，須 0 < rate ≤ 1 且最多兩位小數，否則 400 `VALIDATION_ERROR`（自訂訊息不含輸入值）；`category` 限 `general|senior|disabled|local_resident`（資料庫代碼以 `disabled` 為準）。
- `PUT /category-discounts` 的 `effective_date` 早於今天（`Clock` 取台北日期）回 422 `PAST_EFFECTIVE_DATE`；同 `(category, effective_date)` 已有紀錄時**覆寫該筆 rate**（回 200），否則新增一筆。寫入只經 `identity.public.set_category_discount(uow, ...)`，booking 不直接碰 `category_discount`。已建立的交易不受影響（本 Story 不改交易）。
- `GET /category-discounts` 回全部紀錄，每筆附 `state`：`current`（該身分別今天已生效且最晚）、`scheduled`（生效日在今天之後）、`superseded`（已被取代）。`GET /price-rules` 可選 `venue_id` 篩選，依 `venue_id, time_type, effective_date desc` 排序，每筆同樣附 `state`（`current`＝該場地＋時段類型今天已生效且生效日最晚、`scheduled`＝生效日在今天之後、`superseded`＝已被取代；以台北日期的今天判定）。
- 新錯誤碼 `PRICE_RULE_EXISTS`（409）、`PAST_EFFECTIVE_DATE`（422）在 `booking/errors.py` 註冊；前端 `shared/errors.ts` 補中文訊息（依 EXPERIENCE.md 錯誤碼節）。Router／Repository 不 commit；時間只經 `Clock`。
- 前端：`/s/pricing`（需 `manage_price`）加入 `StaffShell` 側欄與 `ROUTE_PERMISSION`；價格規則表（場地 × 平日／假日，顯示目前生效價格與下一筆待生效）＋新增規則表單；折扣設定表＋設定表單；用 `components/ui/` shadcn 元件、`GET /venues` 取預約制場地；`npm run gen:api` 更新 `schema.d.ts`。
- 補 `tests/integration/test_permission_matrix.py`（`EXPECTED_ROLES`：四個端點皆 `ops_manager`）；`price_rule` 為新表，不加 `KEEP_TABLES`（測試會清表）。

**Never:**
- 不新增權限鍵、不改 Epic 1 程式、不改 `pricing.py` 與 4.2 的測試；不建場地空檔、預約、交易相關程式；不新增套件；不 commit。
- 不修改生效日早於今天的 `category_discount` 紀錄（含 2000-01-01 預設列）；不提供價格規則的修改／刪除端點（以新生效日新增）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 新增價格規則 | OM；羽球場A、`holiday`、400、2026-11-01 | 201，回傳該規則（含 `state`） | N/A |
| 重複規則 | 同場地＋時段類型＋生效日再新增（含並行） | N/A | 409 `PRICE_RULE_EXISTS` |
| 欄位不合法 | price ≤ 0、`time_type` 非 weekday／holiday、日期格式錯 | N/A | 400 `VALIDATION_ERROR` |
| 場地不存在 | `venue_id` 查無 | N/A | 404 `NOT_FOUND` |
| 設定折扣 | senior 0.6、生效日＝今天 | 200，新增一筆；`get_discount_rate` 今天起回 0.60 | N/A |
| 同日再設定 | 同身分別、同生效日、rate 0.7 | 200，該筆改為 0.70，不新增 | N/A |
| 折扣率不合法 | 0、1.01、−0.5、0.555 | N/A | 400 `VALIDATION_ERROR` |
| 生效日為過去 | 生效日＝昨天 | N/A | 422 `PAST_EFFECTIVE_DATE` |
| 權限 | 訪客／工作人員、系統管理員、教練、會員 | 訪客 401；其餘 403，不回資料 | `UNAUTHENTICATED`／`FORBIDDEN` |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0010_venue.py` -- migration 寫法範本；新增 `0011_price_rule.py`（`down_revision = "0010"`，手寫）
- `backend/app/modules/booking/errors.py` -- 已有 `NO_PRICE_RULE`；補兩個錯誤碼。新增同模組 `schemas.py`、`repository.py`、`service.py`、`router.py`，於 `app/main.py` 掛 router
- `backend/app/modules/identity/public.py`、`repository.py:204` -- 已有 `get_discount_rate`；補 `set_category_discount`、`list_category_discounts`（第一參數 `uow`）；migration `0006` 已有 CHECK 與唯一約束，DB 為最後防線
- `backend/app/modules/venues/schemas.py:UsageMode`、`venues/repository.py:get_venue` -- 驗證場地存在；跨模組讀場地用 venues 的公開入口，不自寫 SQL（若無公開函式則在 `venues/public.py` 加 `get_venue(uow, id)`）
- `backend/app/platform/clock.py:taipei_date`、`uow.now` -- 取「今天」
- `backend/app/cli/seed.py:DEMO_VENUES` -- 加「桌球室」（類型「桌球室」、預約制、容量 4、08:00–22:00）；新增價格規則的冪等 seed（羽球場A／B、桌球室，平日 200、假日 400，生效日 2026-01-01）
- `backend/tests/integration/test_venues.py` -- 整合測試範本（env fixture、各角色 client）；`test_permission_matrix.py:117` 補資料列
- `frontend/src/features/venues/{VenuesPage,VenueForm,venueApi,venueRules}.*` -- 頁面、表單、API、驗證規則的寫法範本（新增 `features/pricing/`）
- `frontend/src/features/staff/StaffShell.tsx`、`auth/routeAccess.ts`、`App.tsx` -- 補側欄入口、路由權限、路由；`shared/errors.ts`（+ `errors.test.ts`）補訊息

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0011_price_rule.py` -- 建 `price_rule`（FK、CHECK、唯一約束）；`test_migrations` 若寫死 head 版本一併更新
- [x] `backend/app/modules/booking/{schemas,repository,service,router}.py`、`errors.py`、`app/main.py` -- 價格規則與折扣端點、錯誤碼
- [x] `backend/app/modules/identity/{public,repository}.py`（＋`venues` 讀取入口如需）-- `set_category_discount`／`list_category_discounts`
- [x] `backend/app/cli/seed.py` -- 桌球室與價格規則（冪等）
- [x] `backend/tests/integration/test_price_rules.py`、`test_category_discount_admin.py`、`test_permission_matrix.py`、（並行）`tests/concurrency/test_price_rule_race.py` -- I/O 矩陣各列、權限矩陣、並行重複只一筆成功
- [x] `frontend/src/features/pricing/*`、`StaffShell.tsx`、`routeAccess.ts`、`App.tsx`、`shared/errors.ts`、`schema.d.ts` -- 營運主管價格設定頁；補元件測試（載入、新增成功、重複／過期錯誤顯示、無權限）

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，then 全綠
- Given 新增 `price_rule` 與折扣後，when 呼叫 4.2 的 `pick_price_rule`／`get_discount_rate`，then 取到新值（整合測試至少一例）
- Given `seed-demo` 重複執行，then 不重複新增場地與價格規則
- Given 營運主管登入，when 開 `/s/pricing`，then 可見價格規則表與折扣表、可新增並看到成功訊息

## Implementation Notes

直接實作，未派 subagent（也未跑 step-04 的三個審查 subagent；獨立審查請另開對話跑 `bmad-code-review`）。容器內驗證：`docker compose exec api pytest -q` 822 通過、6 略過（原有）；`docker compose exec web npm test` 247 通過；`tsc --noEmit` 無錯。`gen:api` 已更新 `schema.d.ts`，重新產生內容不變；`npm run check:api` 因比對的是 git 索引，未提交前必定顯示差異，提交後才會過。

決定與偏離：
- 錯誤回應的 code 在 `error.code`（非頂層），測試依此。
- 驗證錯誤文字刻意與下拉選單的 placeholder 不同（「請先選擇…」），避免畫面上同一句出現兩次。
- 前端驗證與後端一致（價格 1～1,000,000 整數、折扣 0＜r≤1 且至多兩位小數）；生效日預設不帶入，由使用者選（後端為最終裁決，過去日期回 `PAST_EFFECTIVE_DATE`）。
- 價格設定頁只列開放中的預約制場地（`GET /venues` 對已登入者只回開放中）；維修中／停用場地的既有規則不在此頁顯示。
- 新增 `venues/public.py:get_venue(uow, id)` 供 booking 跨模組讀場地；折扣讀寫經 `identity/public.py`。
- `test_category_discount_admin.py` 未另建，折扣測試併入 `test_price_rules.py`。
- 示範資料：`seed-demo` 新增桌球室（預約制，容量 2）與三個場地的價格規則；`test_cli.py` 的場地數由 5 改 6。開發用資料庫已執行過 `seed-demo`。
- `category_discount` 屬 `KEEP_TABLES`，測試改動折扣後於 fixture 前後刪除生效日晚於 2000-01-01 的列。

## Spec Change Log

## Review Triage Log

## Design Notes

決定（使用者不一定在意，已自行決定）：折扣同日再設定採覆寫而非 409，避免多一個錯誤碼與 UI 分支；`GET` 兩端點都要 `manage_price`（會員看價格走 4.4）；價格規則不提供修改／刪除，更正價格以新生效日新增；兩個 `GET` 端點都以 `state` 讓前端不必自己算「今天」。處理 deferred-work：折扣範圍驗證（0＜rate≤1）與價格規則唯一約束（4.2 審查延後項）皆在本 Story 完成。

## Verification

**Commands:**
- `docker compose exec api alembic upgrade head` -- expected: 升到 0011
- `docker compose exec api pytest -q` -- expected: 全綠
- `docker compose exec web npm run gen:api`、`npm run check:api`（主機 `frontend/`）-- expected: 無差異
- `docker compose exec web npm test` -- expected: 全綠

**Manual checks:**
- `APP_ENV=demo` 以 `demo_ops` 登入，開 `/s/pricing`：新增規則、設定折扣、看到錯誤訊息；先 `docker compose restart web`
