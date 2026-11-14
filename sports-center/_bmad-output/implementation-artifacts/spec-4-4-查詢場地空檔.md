---
title: 'Story 4.4 查詢場地空檔'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: 'e5c4369f700ea303d83f0282ba261288df002e07'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員無法查看各場地每小時的狀態與自己要付的金額；`reservation` 表也還不存在，4.5 以後無處寫入預約。

**Approach:** 建 `reservation` 表（含 EXCLUDE 約束）與 `GET /venues/{id}/slots?use_date=`（回各小時格狀態、金額、`booked_hours`、`cap_hours`），前端做會員空檔頁 `/m/venues`（日期選擇器＋場地×小時格、選連續時段、每日上限警示），並把入口接進會員殼。

## Boundaries & Constraints

**Always:**
- 權限鍵只用既有 `reserve`（僅會員）；訪客 401，員工 403。員工不能代預約（epics 無此功能、`permissions.py` 無對應鍵），員工 403 為最終行為。`GET /venues?venue_type=` 沿用 4.1 現有端點（維修／停用不出現已由其保證，補測試即可）。
- 窗口讀 `RuleParams` `reservation_window_days`、上限讀 `reservation_daily_cap_hours`，不寫死。使用日（台北日期）須 `今天 ≤ use_date ≤ 今天+窗口天數`，否則 422 `OUT_OF_WINDOW`（新錯誤碼，booking 註冊；前端 `shared/errors.ts` 補中文）。`use_date` 格式錯 400 `VALIDATION_ERROR`；場地不存在、非 `open`、非 `reservation` 制回 404 `NOT_FOUND`。
- API 每場地回全天 24 個整點格（00:00～23:00，使用日台北時間）；開放時間以外的格為 `closed`（epics AC）。狀態：`booked`（有 `pending_payment` 且 `payment_deadline` 未過、`confirmed`、`in_use`、`completed` 的預約重疊）；`closed`（開始時間 ≤ 現在、或該格無適用價格規則）；否則 `available`。優先序 `booked` > `closed` > `available`（已過去的已預約格仍顯示 `booked`）。逾期的 `pending_payment` 視為 `available`（惰性，AD-5）。
- 金額＝`domain.pricing.reservation_amount`（單格）× 會員當日折扣（`identity.public.get_discount_rate(uow, category, 今天)`，折扣取「查詢當天」生效）；整數，`closed`／`booked` 格金額為 `null`。價格規則經 booking repository 讀（`list_price_rules`），不改 `pricing.py`。
- `booked_hours`＝該會員、該 `use_date`、同場地類型（比對須經 venues 正規化，不分大小寫）、狀態 `pending_payment`（未逾期）＋`confirmed`＋`in_use`＋`completed` 的預約總小時；`cap_hours` 取規則參數。回應另帶 `venue`（id、name、venue_type、open_time、close_time）。
- `reservation` 欄位／約束／索引照 epics Story 4.4 分工原文（含 `EXCLUDE USING gist`，`btree_gist` 已安裝）；epics 未寫可否為 NULL，自行決定：`amount_payable` NOT NULL、`payment_deadline` 可為 NULL、`cancel_reason` 可為 NULL，並**加強** CHECK `status <> 'pending_payment' OR payment_deadline IS NOT NULL`（待繳費必有期限，否則永遠不逾期、占住時段；不在 epics CHECK 清單內，屬加強而非衝突）；列舉 CHECK：`status IN ('pending_payment','confirmed','in_use','completed','cancelled','no_show')`（`no_show` 見 Story 7.1）、`cancel_reason IS NULL OR cancel_reason IN ('payment_timeout','member_cancelled','staff_cancelled','venue_closed')`（`payment_timeout` 見 Story 4.8、`member_cancelled`／`staff_cancelled` 見 Story 6.2、`venue_closed` 見 Story 6.4）；`use_date` 與 `start_at` 台北日期一致的 CHECK 實作時驗證可行；migration `0012_reservation.py` 手寫，`down_revision="0011"`；`member_id` FK `member`、`venue_id` FK `venue`；本張不寫入任何預約。
- 時間只經 `Clock`；Router／Repository 不 commit；時間型別用 `TaipeiDatetime`；`amount_payable` 由 4.5 寫入。
- 前端：`/m/venues` 掛在 `RequireAuth`（會員）；日期選擇器容器 `role="group"` `aria-label="選擇使用日"`，15 個可選使用日，另照草圖多畫 5 個窗口外停用日期；格子區 `role="grid"`、roving tabindex、方向鍵、Space／Enter 切換；格名稱含場地、日期時段、狀態、金額；**畫哪些列**：以該場地類型下所有開放中場地的最早 `open_time` 到最晚 `close_time` 為列範圍（每列一個整點，結束時間不含），某場地自己開放時間外的格顯示「未開放」；全天 24 格中範圍以外的列不畫；**場地類型分頁**：類型清單取自 `GET /venues?usage_mode=reservation`（已只含開放中場地）的 `venue_type` 去重，依回傳順序；預設選第一個；用 shadcn `Tabs`（標準 tab 結構，方向鍵切換），tablist 帶隱藏的 `aria-label="選擇場地類型"`（僅給螢幕閱讀器，畫面不顯示；這是「不新增非定稿文案」的唯一例外）；換類型時清掉已選格子，換日期時停在原類型（選取同樣清除，因格狀態已刷新）；沒有任何可預約場地時顯示 EXPERIENCE.md 既有空狀態文案，不另寫新句；每場地各呼叫一次 slots；選取規則照 EXPERIENCE.md（同場地連續、只能從兩端取消、改選另一場地 Toast「已改選 {場地名稱}」、不相連提示「一次只能預約連續時段，請先送出這段，再預約下一段」）；選取後在預約摘要區顯示場地、時段、金額；依 `booked_hours`＋選取時數＞`cap_hours` 顯示琥珀警示（含已預約、本次選取、合計、上限四個數字，文案照 EXPERIENCE.md 第 364 行與草圖）；**一律渲染「確認預約」鈕，本張恆為停用**（尚未接送出功能，4.5 才接），超過上限時文字改為「超過每日上限」，減少選取後警示消失、文字恢復「確認預約」（仍停用）；不新增任何非定稿文案；空狀態（文案照 EXPERIENCE.md，皆附「請改選其他使用日」）：該類型沒有任何可預約場地 →「這一天沒有開放的時段」；有場地但沒有任何 `available` 格、且至少一格 `booked` →「這一天的時段都已被預約」；其餘沒有 `available` 格的情況 →「這一天沒有開放的時段」。用 `components/ui/` 與既有 Tailwind token；補入口進 `MemberShell`（桌面「預約場地」、手機底部左側「預約」格）。

**Never:**
- 不寫入預約、不做預約送出／付款／確認步驟（4.5～4.7）；「確認預約」鈕的送出行為留給 4.5。不新增權限鍵、套件、不改 Epic 1 與 `pricing.py`、不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 窗口邊界 | NOW=11-05 10:00；use_date 11-05／11-19／11-20 | 前兩者 200；後者 | 422 `OUT_OF_WINDOW` |
| 已訂與已過去 | 羽球場A 08–22，11-05 19:00 有 confirmed | 19:00 `booked`；00–07、08、09、10、22–23 `closed`（開放時間外與已過去）；11–18、20–21 `available` | N/A |
| 惰性逾期 | `pending_payment` 且 deadline 已過 | 該格 `available` | N/A |
| 使用中／已完成 | `in_use`／`completed` | 該格 `booked` | N/A |
| 身分別金額 | 平日 17:00 價 200；一般 vs 長者(0.5)；週六 400 | 200 vs 100；400 vs 200 | N/A |
| 空狀態 | 有場地但無 available 格；是否有 booked 格 | 有 booked →「這一天的時段都已被預約」；無 →「這一天沒有開放的時段」 | N/A |
| 無價格規則 | 場地無規則 | 該場地全格 `closed`、金額 null，其他場地不受影響 | N/A |
| 每日上限 | 會員同日同類型已有 1 小時（pending＋confirmed 合計） | `booked_hours`=1、`cap_hours`=2；他人或他類型預約不計 | N/A |
| 場地非 open／非預約制 | 維修中、停用、入場制 | N/A | 404 `NOT_FOUND` |
| 權限 | 訪客／員工 | 訪客 401；員工 403 | `UNAUTHENTICATED`／`FORBIDDEN` |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0010_venue.py`、`0011_price_rule.py` -- migration 範本；新增 `0012_reservation.py`（`test_migrations` 若寫死 head 一併更新）
- `backend/app/modules/booking/{errors,schemas,repository,service,router}.py` -- 補 `OUT_OF_WINDOW`、slots 型別／查詢／入口；`repository.list_price_rules`、`with_state` 可重用
- `backend/app/domain/pricing.py` -- `reservation_amount`、`Slot`、`time_type`（唯讀，不改）
- `backend/app/modules/venues/{public,repository}.py` -- `get_venue(uow, id)`；同類型場地比對需在 venues 公開入口補 `list_venue_ids_by_type(uow, venue_id)`（正規化比對，不自寫 SQL）
- `backend/app/modules/identity/public.py` -- `get_discount_rate`；會員身分別需新增 `get_member_category(uow, member_id)`（或沿用既有函式）
- `backend/app/platform/{rule_params,clock}.py`、`app/main.py` -- `RuleParams.get`、`taipei_date`、router 已掛
- `backend/tests/integration/{test_price_rules,test_permission_matrix}.py` -- 整合測試與矩陣範本（補 `GET /api/v1/venues/{venue_id}/slots`：`member`）
- `frontend/src/features/venues/venueApi.ts`、`features/pricing/*` -- API／頁面寫法範本；新增 `features/booking/`
- `frontend/src/features/member/MemberShell.tsx`、`App.tsx`、`shared/errors.ts`、`api/schema.d.ts` -- 入口、路由、錯誤訊息、`gen:api`
- `_bmad-output/planning-artifacts/ux-designs/…/{EXPERIENCE.md,mockups/mock-member-venue-booking.html}` -- 格子與互動規格

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0012_reservation.py` -- 建 `reservation`、EXCLUDE、CHECK、索引
- [x] `backend/app/modules/booking/*`、`venues/public.py`、`identity/public.py` -- slots 端點、`OUT_OF_WINDOW`、跨模組公開函式
- [x] `backend/tests/integration/test_slots.py`、`test_permission_matrix.py`、migration／EXCLUDE 約束測試 -- 覆蓋 I/O 矩陣各列與約束（含 `cancel_reason`／`status` 列舉與待繳費期限 CHECK；逾期 `pending_payment` 於建立預約前先惰性改為 `cancelled`，見 epics Story 4.5，本張不實作）
- [x] `frontend/src/features/booking/*`、`MemberShell.tsx`、`App.tsx`、`shared/errors.ts`、`schema.d.ts` -- 空檔頁、元件測試（日期窗口、列範圍、格子鍵盤選取、改選 Toast、不相連提示、上限警示、「確認預約」鈕恆停用且超限時文字為「超過每日上限」）

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，then 全綠
- Given `alembic upgrade head`，then 升到 0012，且手動插入兩筆重疊的 `confirmed` 預約被 EXCLUDE 擋下
- Given 會員登入，when 開 `/m/venues` 選場地類型與使用日，then 可見格子狀態與金額，且上限警示依 `booked_hours`／`cap_hours` 顯示

## Implementation Notes

直接實作，未派 subagent（也未跑 step-04 的三個審查 subagent；獨立審查請另開對話跑 `bmad-code-review`）。容器內驗證：`docker compose exec api pytest -q` 855 通過、6 略過（原有）；`docker compose exec web npm test` 274 通過；`tsc --noEmit` 無錯；`alembic current` 為 0012。`gen:api` 已更新 `schema.d.ts`。**尚未在瀏覽器實際操作**（請先 `docker compose restart web`，以 `demo.member@example.com` 登入開 `/m/venues`）。

決定與偏離：
- **回應多帶 `today`、`window_days`，`OUT_OF_WINDOW` 的 `details` 帶 `today`、`window_days`**（凍結區未列）：前端不能讀規則參數、也不該用瀏覽器時鐘或寫死 14 天決定日期選擇器範圍（開發用時鐘偏移時瀏覽器與伺服器不同天）。第一次查詢用瀏覽器的台北今天，之後以伺服器值為準；若落在窗口外，依 details 重設為伺服器今天。
- `reservation` 另加 `amount_payable >= 0` CHECK（凍結區未列，防呆）。
- 場地類型清單改以 `GET /venues?usage_mode=reservation` 去重取得；每場地各呼叫一次 slots。
- 日期選擇器畫 15 顆可選＋5 顆停用（窗口外，`aria-describedby` 連到窗口文案）。
- 「確認預約」鈕恆停用；沒有選取時也渲染（文字「確認預約」）。「已改選」Toast 為頁內 `role="status"` 浮層，3 秒消失（專案尚無 Toast 元件，未新增套件）。
- 摘要的「實付金額」為各格金額加總（各格已各自折扣並四捨五入），多小時時可能與「先加總再乘折扣、四捨五入一次」差幾元，權威金額由 Story 4.5 建立預約時回傳；已記入 deferred-work。
- 會員殼：桌面導覽加「預約場地」，手機底部分頁「預約」（左側第二欄）；`ROUTE_PERMISSION` 加 `/m/venues → reserve`；同步更新 `menuByRole.test.tsx`、`App.test.tsx`。
- 逾期的 `pending_payment` 查詢時視為可預約；`reservation` 的 EXCLUDE 約束只對未取消狀態生效，建立預約前的惰性取消屬 Story 4.5。

## Spec Change Log

- 2026-11-14（code review，人已同意）：凍結段「日期選擇器…共 15 個按鈕、窗口外停用」改為「15 個可選使用日，另照草圖多畫 5 個窗口外停用日期」。原因：定稿草圖 mock-member-venue-booking.html 畫 20 天（i<20、i>14 停用），EXPERIENCE.md 第 306 行要求窗口外日期以停用態顯示；原文字面與草圖不一致。
- 2026-11-14（code review，人已同意）：「已改選」Toast 改用 shadcn／Radix Toast（`components/ui/toast.tsx`），約 6 秒消失、滑鼠移入暫停、容器常駐 DOM，符合 EXPERIENCE.md 第 316 行；原先自製浮層不符。

## Review Triage Log

## Design Notes

自行決定（使用者不一定在意）：slots 權限用 `reserve`（員工 403 是最終行為，不是暫時的）；金額折扣取「查詢當天」，畫面不加「實際金額以預約當下為準」小字；`closed` 不細分原因；已過去的已預約格仍顯示 `booked`；`reservation` 的 NULL 規則與待繳費期限 CHECK（見 Boundaries）；逾期的 `pending_payment` 在查詢畫面顯示為可預約（epics 4.4 AC），建立預約時由 epics Story 4.5 規定先惰性取消與目標時段重疊且已逾期的待繳費預約，故不會被 EXCLUDE 擋下，本張不處理。

本張不處理、延到 4.5：開發用時鐘面板（deferred-work「人工檢查發現」，4.5 開工前處理）；`reservation_amount` 不驗證整點、重複、跨場地（deferred-work 4.2 審查項，本張不建立預約；該條去向已更新為 Story 4.5）。

### Review Findings

（code review 2026-11-14；範圍：story-4.4 相對 main 的 commit 6465842）

- [x] [Review][Decision] （已決議 (b)：保留 20 顆，spec 凍結段已改，見 Spec Change Log）日期選擇器畫出 20 顆按鈕，spec 寫「15 個可選使用日，另照草圖多畫 5 個窗口外停用日期」 — `VenueBookingPage.tsx` 以 `windowDays + 1 + EXTRA_DISABLED_DAYS(5)` 畫出 15 顆可選＋5 顆停用，與 frozen 段落的字面「共 15 個」不符；Implementation Notes 已自述此偏離，EXPERIENCE.md 只說「窗口外日期為停用態」。選項：(a) 改成剛好 15 顆（窗口外不畫或不加額外停用鈕）；(b) 保留 20 顆並與人重新協商 spec 文字。 [VenueBookingPage.tsx:150]
- [x] [Review][Patch] （已修）沒有任何可預約場地時，使用日選擇器永遠停在 skeleton — `bounds` 只在 slots 回應或 OUT_OF_WINDOW 後才設定；無場地就沒有 slots 查詢，`animate-pulse` 佔位與空狀態文案並存且不會結束。無場地時不應渲染日期選擇器區（或隱藏 skeleton）；並補測試斷言。 [VenueBookingPage.tsx:176]
- [x] [Review][Patch] （已修）補多小時預約的測試 — `test_slots.py` 的 `reserve()` 預設 1 小時，從未驗證 2 小時以上預約會讓每個涵蓋的小時都 `booked`、`booked_hours` 能正確加總（把重疊判斷改成 `==` 或把 `sum_booked_hours` 改成 `COUNT(*)` 現有測試仍全過）。新增一個 `hours=2` 的 slots 案例，並在 `test_booked_hours依會員使用日同類型合計` 加一筆 2 小時列。 [backend/tests/integration/test_slots.py]
- [x] [Review][Patch] （已修，人追加）「已改選」Toast 改用 `components/ui/toast.tsx`（Radix Toast）：約 6 秒消失、滑鼠移入暫停、容器常駐 DOM；補 3 個測試。 [VenueBookingPage.tsx, toast.tsx]
- [x] [Review][Defer] 折扣取「今天」而非 use_date 沒有測試鎖定 — deferred: spec 已明定取查詢當天；可在 4.5 補「未來生效折扣」案例。（未驗證嚴重度 low） [service.py:325]
- [x] [Review][Defer] reservation 無整點／同日 CHECK，`sum_booked_hours` 以 `int()` 截斷 — deferred: 4.4 不寫入預約，4.5 建立預約時應限制整點與時長（或改用 `ceil`）；目前資料皆由 4.5 之後產生。（未驗證嚴重度 medium） [repository.py:204, 0012_reservation.py]

#### Rejected

- 閉館跨午夜／`close_time=00:00` 使 slots 全為 closed、`rowRange` 為空（Blind＋Edge）— false：venue 有 `CHECK (open_time < close_time)`（0010_venue.py），閉館不跨午夜，不會出現。
- `OUT_OF_WINDOW` 訊息寫死 14 天 — low：文案為 EXPERIENCE.md 第 211 行逐字，且修正需改定稿文案。
- 畫面出現非定稿文案 — false：「還沒選時段」「顯示您的實付金額」「日期與時段」「預約摘要」「方向鍵移動」等皆見於定稿的 `mock-member-venue-booking.html`／EXPERIENCE.md。
- `get_discount_rate` 的 `ValueError` 未處理 — false：`category_discount` 由 migration 0006 預置各身分別資料，當日必有生效列。
- `except DomainError` 範圍過寬 — low：`reservation_amount` 僅拋 `NO_PRICE_RULE`，修法需加分支，不值得。
- `boundsFromError` 在 `details` 為 null 時崩潰 — false：後端 `OUT_OF_WINDOW` 恆帶 `today`／`window_days`。
- Toast 同字串不重啟計時 — false：連續兩次相同字串需同場地不改選，不會觸發。
- 單一場地 slots 失敗讓整格被 alert 取代、focus 座標在列／欄縮小後越界、選取在刷新後悄悄復原 — low：需場地中途停用或刷新才會遇到，修法需加防護邏輯。
- 跨 spec 的 `cancel_reason` 與 `status` 一致性 CHECK — low：epics 已列定 CHECK 清單，加強屬 4.8／6.x 範圍。
- `ix_reservation_venue_date` 用不到、`btree_gist` 未 CREATE EXTENSION — false／low：索引為 epics 原文，擴充套件 spec 明載已安裝。
- `formatTaipei` 自 devtools 匯入 — low：純函式，搬動會動到 Epic 1 程式。
- 實付金額為逐格加總 — 已記於 deferred-work（Story 4.4 實作）。
- 1+N 請求、live region 重複播報、後端 `get_member_category` 為 None 與非整點閉館缺測試 — low：不常遇到，修法需加複雜度。
