---
title: 'Story 5.1 票種維護'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: '48980bfffcc119461e655572c65a1645cfab1646'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 系統還沒有票種，會員與櫃台之後（5.3、5.4）無票可買；營運主管也無處新增、修改、下架票種。

**Approach:** 新增 `access` 模組與 `ticket_type` 表（migration 0013），提供 `POST/GET/PATCH /api/v1/ticket-types`（`manage_ticket_type`）與已登入者可用的 `GET ?status=active`；營運主管的票種頁 `/s/ticket-types` 接進員工側欄；`seed-demo` 冪等追加三種示範票種。

## Boundaries & Constraints

**Always:**
- `ticket_type` 欄位：`id`（Identity）、`name`、`venue_id`（FK venue）、`kind`、`uses`、`valid_days`、`price`、`status`（預設 `active`）、`created_at`。列舉一律 String＋CHECK（比照 `0010_venue.py`）：`kind IN ('single','punch_card','monthly')`、`status IN ('active','inactive')`；`(kind='punch_card' AND uses >= 1) OR (kind<>'punch_card' AND uses IS NULL)`；`valid_days >= 1`；`price >= 1`。
- 下架＝`PATCH {"status":"inactive"}`；可再改回 `active`。不刪除票種。
- 適用場地須為 `usage_mode='entry'`，否則 422 `TICKET_VENUE_NOT_ENTRY`（新增與 PATCH 改場地皆檢查；場地狀態維修中／停用不擋）。場地不存在 → 400 `VALIDATION_ERROR`（欄位 `venue_id`）。
- 欄位違規（計次卡缺次數、非計次卡帶次數、天數 0、價格 0、名稱空白）→ 400 `VALIDATION_ERROR`；PATCH 以合併後的值重新檢查（比照 `venues/service.py`）。
- `GET /ticket-types`：`status=active` 任何已登入者可用；不帶 `status` 或 `status=inactive` 須 `manage_ticket_type`，否則 403（權限檢查先於參數驗證，比照 `venue_list_principal`）；訪客 401。回應含 `venue_name`。
- 權限鍵只用既有 `manage_ticket_type`；錯誤碼註冊於 `access/errors.py` 並在 `main.py` 匯入；前端在 `errors.ts` 補 `TICKET_VENUE_NOT_ENTRY` 文案「票種只能適用於入場制場地」（EXPERIENCE L257）。
- 狀態徽章：上架 success、下架 neutral（EXPERIENCE L178）；空清單「尚無資料」＋「新增」（L346）；表單只有計次卡顯示「次數」欄、場地下拉只列入場制場地（L112）。
- seed：在 `demo-venues` 之後註冊 `demo-ticket-types`，以名稱判斷已存在則略過，不覆蓋營運主管改過的資料。

**Never:**
- 不建 `member_ticket`、不做購買（5.3）、櫃台售票（5.4）、入場（5.5）。
- 不新增權限鍵、不新增 `require_any`、不新增套件、不 commit。
- 不改 Epic 1 程式；改 Epic 2～4 檔案（`StaffShell.tsx`、`App.tsx`、`routeAccess.ts`、`statusLabels.ts`、`seed.py`、測試）只增不改既有行為。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 新增計次卡 | 營運主管 POST 健身房、`punch_card`、uses 10、90 天、1000 | 201，回票種含 `venue_name` | N/A |
| 欄位違規 | 計次卡無 uses／單次票或月票帶 uses／valid_days 0／price 0 | 各回 400 | `VALIDATION_ERROR`，訊息不含輸入值 |
| 預約制場地 | venue_id＝羽球場A | 422 | `TICKET_VENUE_NOT_ENTRY` |
| PATCH 合併違規 | 計次卡改 `kind=monthly` 但未清 uses | 400 | `VALIDATION_ERROR` |
| 下架後查詢 | 下架某票種，會員 GET `?status=active` | 不在清單 | N/A |
| 非管理者查全部 | 會員 GET 不帶 status | 403 | `FORBIDDEN` |
| 寫入權限 | 工作人員、教練、系統管理員、會員／訪客 POST、PATCH | 403／401 | N/A |
| seed 重跑 | 執行 seed-demo 兩次 | 示範票種各只有一筆 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/venues/{router,service,repository,schemas,public}.py` -- 範本：raw SQL `text()`＋`.mappings()`、`open_uow(engine, clock)`、`VenueUpdate`（`extra="forbid"`、不可 null）、`venue_list_principal`（allows 分流）；`public.get_venue(uow, id)` 取 `usage_mode`。
- `backend/app/modules/booking/{errors,schemas}.py` -- `register_errors`／`ErrorSpec` 範例；`PriceInt`（strict、上限）寫法，access 自定同樣上限，不跨模組 import schemas。
- `backend/app/platform/errors.py:103` -- ValueError → 400 `VALIDATION_ERROR` 的 `details.fields`。
- `backend/app/main.py` -- 匯入 `errors`（L9–16）、`include_router(prefix="/api/v1")`（L96–101）。
- `backend/migrations/versions/0010_venue.py`、`0012_reservation.py` -- 新檔 `0013_ticket_type.py`，down_revision `"0012"`。
- `backend/app/cli/seed.py:98-143` -- DEMO_VENUES 與 `demo-price-rules` 寫法；場地名稱無唯一約束，取 id 要 `ORDER BY id LIMIT 1`。
- `backend/tests/integration/test_cli.py:135-148` -- seed 計數斷言範本。
- `backend/tests/integration/test_venues.py` -- `env` fixture、`client(app, who)`。
- `backend/tests/integration/test_permission_matrix.py` -- `EXPECTED_ROLES`（L105）、`SPLIT`（L69，GET 類比 L85）；L59 Epic 5 預留的 `PLANNED_PUBLIC` 屬 5.9，不動。
- `frontend/src/features/venues/`、`frontend/src/features/pricing/` -- 頁面／表單／api／rules／測試範本（openapi-fetch `api`＋react-query；測試以 `vi.mock("../../api/client")`）。
- `frontend/src/features/staff/StaffShell.tsx:88-94`、`features/auth/routeAccess.ts`、`App.tsx:177-183`、`features/auth/menuByRole.test.tsx:37-45`、`App.test.tsx:205,339`、`shared/errors.ts`、`shared/statusLabels.ts`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0013_ticket_type.py` -- 建表、CHECK、FK、`ix_ticket_type_status` -- 資料約束。
- [x] `backend/app/modules/access/{__init__,schemas,repository,service,router,errors}.py` -- `TicketTypeCreate/Update/Out`（name trim 1–100、uses ≤999、valid_days ≤3650、price 上限同 PriceInt）、CRUD、列表依 id 排序 -- 端點本體。
- [x] `backend/app/main.py` -- 匯入 access errors、掛 router。
- [x] `backend/app/cli/seed.py` -- `DEMO_TICKET_TYPES`：健身房單次票（single、1 天、150）、健身房10次卡（punch_card、10 次、90 天、1000）、泳池月票（monthly、30 天、1500）。
- [x] `backend/tests/unit/test_ticket_type_schemas.py`、`backend/tests/integration/test_ticket_types.py` -- 涵蓋 I/O 矩陣、PATCH 改價後 GET 反映新值、下架後 `?status=active` 不含。
- [x] `backend/tests/integration/test_permission_matrix.py`、`test_cli.py` -- POST/PATCH 列 `{"ops_manager"}`；GET 列 SPLIT（不帶參數：ops_manager 200，其餘已登入 403，訪客 401）；seed 斷言 3 筆且重跑不增、改過的價格不被覆蓋。
- [x] `docker compose exec web npm run gen:api` -- 更新 `frontend/src/api/schema.d.ts`。
- [x] `frontend/src/features/ticketTypes/{TicketTypesPage,TicketTypeForm,ConfirmDelistDialog,ticketTypeApi,ticketTypeRules}.tsx/ts`＋測試 -- 清單、表單（類型切換顯示／清空次數）、下架確認「下架後會員將無法購買此票種，已售出的票券不受影響。」、上架直接送出。
- [x] `StaffShell.tsx`（價格設定之後加「票種設定」，`Can manage_ticket_type`）、`routeAccess.ts`、`App.tsx`、`statusLabels.ts`、`errors.ts`、`menuByRole.test.tsx`、`App.test.tsx` -- 接殼與斷言。
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 記錄「改價不影響已售出票券」的資料列斷言留給 5.2。

**Acceptance Criteria:**
- Given 營運主管開 `/s/ticket-types`，when 選「計次卡」，then 出現次數欄；改選單次票或月票時次數欄消失且不送出。
- Given 場地下拉，when 開啟，then 只列入場制場地（健身房、泳池）。
- Given 非營運主管的員工，when 看側欄，then 沒有「票種設定」；直接開網址得權限不足頁。
- Given AC「已售出的會員票券不受改價影響」，when 本 Story，then 因 `member_ticket` 尚未建立而不驗證，記入 deferred-work 由 5.2 補測（`ticket_type` 不存任何會被票券引用的派生值，5.2 建票時需複製 uses／valid_days／price）。

## Design Notes

PATCH 合併驗證放在 Service（schema 只檢查單欄位）：`kind` 改為非計次卡時，前端送 `uses: null`；後端 Update schema 對 `uses` 允許 null（其他欄位不可 null）。

## Verification

**Commands:**
- `docker compose exec api alembic upgrade head` -- 到 0013
- `docker compose exec api pytest -q` -- 全綠（api 非 demo 模式）
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 無差異
- `docker compose exec api python -m app.cli seed-demo` 執行兩次 -- 示範票種仍 3 筆

## Implementation Notes

## Spec Change Log

## Review Triage Log

| # | 發現（來源） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `ticket_type.name` 無唯一約束、可重名（Blind、Edge） | low／reject | 與場地同為既有慣例（4.1 deferred 已記）；規格已決定不設唯一；修正需新錯誤碼與索引，複雜度大於效益。 |
| 2 | seed 找不到場地時靜默插入 0 筆（Blind、Edge） | low／reject | 須先跑 demo-venues（docstring 與註冊順序保證）；只有手動改名場地才會發生。 |
| 3 | 停用場地仍可建票種（Blind、Edge） | low／reject | 規格已決定維修中／停用不擋；票種掛在停用場地只是暫時不能入場，無資料損害。 |
| 4 | 場地改非入場制後，票種仍可上架（Blind） | maybe-false／defer | `VenueUpdate` 可改 `usage_mode`，且場地改模式時沒有檢查既有票種（Epic 4 行為）；需與場地維護一併決定，已記入 deferred-work。 |
| 5 | 表單把後端 `VALIDATION_ERROR` 一律顯示「格式不正確」（Blind、Edge、Gap） | low／patch | 已修：`mapTicketServerError` 改顯示後端 `reason`（不含輸入值），無 reason 才用預設；補單元測試。 |
| 6 | 場地清單載入失敗沒有提示（Blind、Edge） | medium／patch | 已修：`venues.error` 顯示錯誤列；補測試。 |
| 7 | 上架／下架成功會關掉其他列正在填寫的表單（Edge） | medium／patch | 已修：`saved()` 加 `closeForm`，上下架不關表單；補測試。 |
| 8 | 連點上架送出重複 PATCH（Blind、Edge） | low／reject | 上架為冪等操作，只會多一次請求與提示。 |
| 9 | 下架失敗分支沒有測試（Blind、Gap） | medium／patch | 已補：對話保持開啟、顯示 alert、重新抓清單。 |
| 10 | 其他前端測試缺口（再上架失敗、無變更取消、場地不在下拉）（Blind） | low／reject | 皆為低風險路徑；邏輯簡單。 |
| 11 | API 範圍上限未寫進 DB CHECK；`venue_id` 無索引（Blind） | low／reject | 規格只要求 ≥1 的 CHECK；上限屬 API 驗證，資料量小。 |
| 12 | PATCH `FOR UPDATE` 無並行測試；DB CHECK 無直接測試；無 migration 測試（Blind、Gap） | medium（未驗證）／defer | 窄窗口、僅營運主管觸發；已記入 deferred-work。 |
| 13 | 無 `updated_at`／稽核（Blind） | low／reject | epics 5.1 未要求；5.2 起票券複製票種欄位，已售出票不受影響。 |
| 14 | 編輯表單以過期 `ticket` 比對差異（Edge） | low／reject | 兩位營運主管同時編輯同列才會發生，且失敗時已重新抓清單。 |
| 15 | `TicketTypeCreate` 未 `extra="forbid"`（Edge） | low／reject | 多送欄位被忽略不造成錯誤資料，status 一律為 active。 |
| 16 | seed 以名稱判斷，改名後重跑會重複（Edge） | low／reject | 與 #1 同；示範資料。 |
| 17 | `err.details` 可能 undefined（Edge） | false | `parseApiError` 一律以 `?? {}` 給預設值（`errors.ts:72`、建構式預設）。 |
| 18 | 已被他人下架時仍顯示「已下架」（Edge） | low／reject | PATCH 冪等，結果仍正確。 |
| 19 | 編輯改類型時送 `uses:null` 與 AC 字面不同（Edge） | false | 規格 Design Notes 明定編輯時送 `uses: null`。 |

### Review Findings

第二輪審查（commit range `48980bf..HEAD`，Blind Hunter／Edge Case Hunter／Verification Gap／Acceptance Auditor；結果：0 decision 待決、1 patch 已修、1 decision 已裁決、其餘拒絕或不成立）。

- [x] [Review][Patch] 場地下拉只列入場制的過濾沒有測試守住 [frontend/src/features/ticketTypes/TicketTypesPage.test.tsx] — 已修：新增測試斷言 `GET /api/v1/venues` 帶 `usage_mode=entry`；人工拿掉參數時新測試失敗、還原後全綠；`npm test` 37 檔 347 測試通過。
- [x] [Review][Decision] `sprint-status.yaml` 的 `epic-4` 改為 `done`（Blind、Acceptance） — 裁決：保留。依交接說明第五節的整理，為人有意修改。

#### Rejected

| # | 發現（來源） | 裁決 | 理由 |
|---|---|---|---|
| R1 | 重複 `?status=` 使授權與過濾取值不一致（Blind、Edge） | false | Starlette `query_params.get` 與 FastAPI 純量參數綁定皆取同一值（最後一個），兩者一致。 |
| R2 | `epic-5-context.md` 成為第二份規格來源（Blind） | false | 該檔不在本次 diff 的 32 個變更檔內。 |
| R3 | 前端 `inRange` 對 `"10 "`、`"007"` 的處理（Blind、Edge） | false | `Number()` 本身會 trim，結果正確，無實際壞結果。 |
| R4 | 編輯時下拉補回已不在入場清單的原場地（Acceptance） | low／reject | 有意設計，避免下拉空白；與 deferred-work 場地改模式項目同源。 |
| R5 | 建立／修改與場地改模式之間的並行競態（Edge） | low／reject | 窄窗口；修法需鎖場地列，複雜度大於效益。 |
| R6 | create 與 PATCH 的錯誤優先順序不同（Blind） | low／reject | 兩者皆回有效錯誤，僅同時違規時回哪一個不同。 |
| R7 | 場地清單載入中時表單無提示（Edge） | low／reject | 載入失敗已有錯誤列（#6）；載入中僅短暫。 |
| R8 | 下架後焦點回 h1、載入失敗無重試鈕、列表無建立日期（Blind） | low／reject | 純 UX 細節，規格未要求。 |
| R9 | 列表無分頁（Blind） | low／reject | 票種數量少；示範資料。 |
| R10 | 其餘與 Triage Log #1、#2、#4、#8、#11、#12、#15、#16 重複者（Blind、Edge、Gap） | — | 已有裁決，不重複列。 |
| R11 | spec `status: done` 與 sprint-status `review` 不一致（Blind、Edge、Acceptance） | — | 本輪結束後兩處皆為 `done`，不一致消除。 |
| R12 | Implementation Notes 無驗證執行紀錄（Blind） | — | 人已另行重跑 alembic 0013、pytest、npm test、tsc 皆通過，不補。 |
