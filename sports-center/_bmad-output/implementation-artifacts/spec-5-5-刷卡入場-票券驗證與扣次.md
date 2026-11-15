---
title: 'Story 5.5 刷卡入場（票券驗證與扣次）'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: 'c6fabf2f6e1f91c86ece6a0f8fc3c168ab18dead'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員買了票卻不能入場：`entry` 表與刷卡入場流程都不存在，票券無法驗證、無法扣次。

**Approach:** 建 `entry` 表與 `POST /venues/{venue_id}/entry-scan`（`entry_scan`），依固定檢查順序驗證並選票、扣次、建立入場紀錄；前端新增獨立的刷卡入場頁 `/s/entry` 並加入員工側欄。

## Boundaries & Constraints

**Always:**
- 檢查順序：找得到會員（404 `NOT_FOUND`）→ 場地存在且為入場制（否則 404 `NOT_FOUND`）→ 場地 `status=open` 且在開放時間內（`VENUE_CLOSED`）→ 不在場內（409 `ALREADY_INSIDE`）→ 〔容量：5.6 預留〕→ 選票（`NO_VALID_TICKET`／`TICKET_EXPIRED`／`TICKET_EXHAUSTED`，皆 422）。任何拒絕整筆回滾：無 `entry`、無扣次。
- 鎖順序 member → venue → member_ticket：`identity.lock_member` → 取場地（本張不鎖；5.6 只需把該呼叫改成 `for_update=True`，不改順序）→ `_check_capacity(uow, venue)` 空函式預留在「不在場內」之後、選票之前 → 鎖該會員在該場地的非退費 `member_ticket`（`FOR UPDATE`，依 id 升冪），鎖完**另一個 statement** 才讀 `member_ticket_effective(today)`。不 JOIN `ticket_type`；讀票券自己的 `venue_id`、`kind`；已下架票種的有效票券照樣可入場。
- 有效狀態只用 `member_ticket_effective(on_date)`／`effective_status`（`today` 取自 Clock 的台北日期），不另寫條件。選票：有效（`active`）且 `venue_id` 等於本場地的票中，月票 → 到期日最早的計次卡（同日取 id 小）→ 單次票。計次卡、單次票 `remaining_uses` 扣 1，月票不扣（維持 NULL）。停權不檢查。
- 開放時間：台北時間，`open_time ≤ 入場時間 < close_time`（22:00 整點已關）；入場時間 `uow.now`（Clock）。`VENUE_CLOSED` 沿用 booking 已註冊的碼，`details` 一律含 `reason`（`outside_hours`｜`maintenance`｜`disabled`）、`open_time`、`close_time`（HH:MM）；狀態優先於時間。
- 「全部票失效」的原因以 Design Notes 的「最近失效」算法決定；已退費、其他場地的票視同不存在。
- `entry` 表：`member_id`、`member_ticket_id`、`venue_id`、`entry_at`、`exit_at`；partial unique `(member_id, venue_id) WHERE exit_at IS NULL`；索引 `(venue_id) WHERE exit_at IS NULL`；`INSERT … ON CONFLICT DO NOTHING` 無列即 `ALREADY_INSIDE`。
- 路由 `require("entry_scan")`，成功 201 回 `entry_id`、會員編號與姓名、場地名稱、`entry_at`、使用的票（id、`kind`、`remaining_uses`、`end_date`）；不回在場人數。新錯誤碼 `ALREADY_INSIDE`（409）、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED` 在 `access/errors.py` 註冊；`TICKET_VENUE_NOT_ENTRY` 不沿用。
- 前端 `/s/entry`（`ROUTE_PERMISSION` 加 `entry_scan`、`StaffShell` 側欄「刷卡入場」、`Can entry_scan`）：頂端「服務場地」下拉只列 `GET /venues?usage_mode=entry`，選擇存 localStorage（鍵 `sports-center:service-venue`，供 5.7 與櫃台工作台共用；存取皆 try/catch，已不在清單的 id 視為未選）；未選時輸入欄與送出鈕停用。會員編號輸入欄自動聚焦，格式 `^M[0-9]{6}$`（去空白、轉大寫），不符不送出並顯示行內錯誤；Enter 即送出；結果面板、兩個 live 容器、「連線失敗，尚未確認是否已完成」手動重送、最近結果，皆比照 `CheckinPage`。成功綠色大字「允許入場」＋會員、場地、使用的票、剩餘次數（月票「不限」）；`NO_VALID_TICKET` 建議行連 `/s/tickets?member_no=<M…>`；`TICKET_EXPIRED`／`TICKET_EXHAUSTED` 建議行僅文字；`VENUE_CLOSED` 的主文與建議行在入場頁自行依 `details` 處理（不改預約用的既有文案）：`outside_hours` 建議行「本場地開放時間為 ‹open›–‹close›。」，`maintenance`／`disabled` 不放建議行；`ALREADY_INSIDE` 建議行依 EXPERIENCE。`shared/errors.ts` 補四個碼的中文訊息。
- 不新增權限鍵、套件；migration 手寫；API 有變後容器內 `gen:api` 並 `git add schema.d.ts`；文件／註解／訊息用繁體中文；不 commit。

**Never:**
- 不做容量與 `access.occupancy`（5.6）、離場（5.7）、閉館自動離場（5.8）、票券查詢頁（5.10）、櫃台工作台整合；入場結果不顯示「目前 N／M」（待 5.6）。不改 Epic 1 程式；不改 booking 的 `VENUE_CLOSED` 訊息；不在入場時鎖 `venue`。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 計次卡入場 | 開放 08:00–22:00、剩 3 次、到期日今天、NOW=10:00 | 201；建 `entry`（`exit_at` NULL）、剩 2 | N/A |
| 到期日隔天 | 同一張卡、隔天 | 無寫入 | 422 `TICKET_EXPIRED` |
| 最後一次 | 剩 1 次，入場後以 SQL 補 `exit_at` | 剩 0（`exhausted`）；再刷 | 422 `TICKET_EXHAUSTED` |
| 月票 | 入場、補 `exit_at`，共 3 次 | 皆成功，`remaining_uses` 仍 NULL | N/A |
| 選票順序 | 月票、12-10 計次卡、12-01 計次卡、單次票 | 依序使用；月票失效後 12-01 → 12-10 → 單次（參數化） | N/A |
| 他場地的票 | 只有泳池票，刷健身房 | 無寫入 | 422 `NO_VALID_TICKET` |
| 全部失效 | 全過期／全 0 次／只剩退費票 | 無寫入 | `TICKET_EXPIRED`／`TICKET_EXHAUSTED`／`NO_VALID_TICKET` |
| 開放時間 | 07:59、08:00、21:59、22:00 | 08:00、21:59 成功 | 07:59、22:00 422 `VENUE_CLOSED`（`outside_hours`＋`open_time=08:00`、`close_time=22:00`） |
| 場地狀態 | `maintenance`／`disabled` | 無寫入 | `VENUE_CLOSED`，`reason` 同狀態 |
| 已在場內 | 同場地有未離場紀錄 | 無寫入 | 409 `ALREADY_INSIDE` |
| 票種已下架 | 票券有效、票種下架 | 201 | N/A |
| 會員／場地不存在或非入場制 | 不存在編號、不存在或預約制場地 | 無寫入 | 404 `NOT_FOUND` |
| 小寫／空白編號 | ` m000001 ` | 同 `M000001` | N/A |
| 無權 | 會員、教練、營運主管、系統管理員、訪客 | 不回資料 | 403／訪客 401 |
| 例外回滾 | 扣次後、建 `entry` 前拋錯 | 剩餘次數不變、無 `entry` | N/A |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0015_entry.py`（新）-- 建 `entry`；下一版號接 0014。
- `backend/app/domain/entry_rules.py`（新）-- 純函式：`is_open`、`pick_ticket`、`rejection_reason`（最近失效）；無 I/O、不取時間。
- `backend/app/modules/access/{repository,service,schemas,router,errors}.py`、`app/main.py` -- 鎖票、讀 `member_ticket_effective`、扣次、插 `entry`；`entry_router`（prefix `/venues`）；`service.entry_scan(engine, clock, member_no, venue_id)`。重用 `identity.find_member_by_no_or_qr`／`lock_member`、`venues.get_venue`。
- `backend/tests/integration/test_entry_scan.py`（新）、`tests/unit/test_entry_rules.py`（新）、`test_permission_matrix.py` -- 矩陣加 `POST /api/v1/venues/{venue_id}/entry-scan: front_desk`；重用 `test_counter_ticket_sale` 的建資料輔助與 `FixedClock`。
- `frontend/src/features/entry/`（新 `EntryPage.tsx`、`entryApi.ts`、`serviceVenue.ts`＋測試）、`StaffShell.tsx`、`App.tsx`、`auth/routeAccess.ts`、`shared/errors.ts`、`auth/menuByRole.test.tsx` -- 範本 `features/checkin/CheckinPage.tsx`；`/s/checkin` 是 4.9 點交，勿混淆。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0015_entry.py` -- 手寫建 `entry`（FK、index、partial unique）與 downgrade
- [x] `backend/app/domain/entry_rules.py`＋`tests/unit/test_entry_rules.py` -- 開放時間邊界、選票順序、最近失效各情形
- [x] `backend/app/modules/access/*`、`app/main.py` -- 入場 Service／端點、錯誤碼、`_check_capacity` 預留
- [x] `backend/tests/integration/test_entry_scan.py`、`test_permission_matrix.py` -- 逐列涵蓋矩陣（含回滾、下架票種、鎖後重讀）
- [x] `frontend` 入場頁、服務場地記憶、路由、側欄、錯誤訊息＋元件測試（格式錯誤不送出、未選場地停用、各錯誤碼建議行與連結、網路失敗重送、localStorage 讀寫失敗不崩潰）
- [x] `npm run gen:api`（容器）、`deferred-work.md` 補 5.5 條目、`sprint-status.yaml`

**Acceptance Criteria:**
- Given 有效票與開放中的入場制場地，when 工作人員刷卡，then 建立入場紀錄並扣次，畫面顯示綠色「允許入場」與剩餘次數。
- Given 任何拒絕，when 檢查資料庫，then 無 `entry` 新增、無扣次。
- Given `NO_VALID_TICKET`，when 查看結果，then 建議行連到 `/s/tickets?member_no=…` 並預填。

### Review Findings

（2026-11-15 `/bmad-code-review`，範圍 c6fabf2..HEAD；四層：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

- [x] [Review][Patch] 補「已在場內且票已用完／過期」仍回 `ALREADY_INSIDE` 的測試，釘住「不在場內」先於「選票」的檢查順序 [backend/tests/integration/test_entry_scan.py] — 已補 `test_已在場內且票已失效_仍回ALREADY_INSIDE_不回票券錯誤`（用完、過期兩例）；暫把 `has_open_entry` 移到選票後，兩例失敗、其餘 26 通過，還原後全通過；完整 `pytest -q` 1194 通過、6 略過。

**Rejected：**
- `is_open` 跨夜／00:00 關門一律判閉館（blind、edge）— false：`venue` 有 `ck_venue_hours_order`（open_time < close_time），不存在跨夜場地。
- `deduct_use` 的 `scalar_one()` 遇 `remaining_uses` NULL 會 500（blind、edge）— false：`ck_member_ticket_uses` 保證非月票 `remaining_uses` 非 NULL，且已持有 FOR UPDATE、選票只選 active（`remaining_uses` > 0）。
- `kind` 不在 `_KIND_RANK`／未生效票券（edge）— false：`ck_member_ticket_kind` 限三種；`member_ticket_effective` 本就無「未生效」狀態，屬 5.2 既有設計。
- `ALREADY_INSIDE` 建議行指向尚無的「離場」模式（blind、acceptance）— false：與 EXPERIENCE.md 錯誤表第 215 行逐字一致；離場為 5.7，使用者已同意本張不做。
- `denyCopy` 解構 `err.details` 可能丟例外（edge）— false：`ApiError.details` 預設 `{}`，不會是 undefined。
- 處理中再按 Enter 重複送出（edge）— false：送出鈕 `disabled={busy}` 為表單預設按鈕，瀏覽器的隱式送出在預設按鈕停用時不會觸發。
- `VENUE_CLOSED` 排在 `ALREADY_INSIDE` 之前（blind）— false：這是 spec 與 epics.md 固定的檢查順序（2026-11-05 決定）。
- 不檢查會員停權／審核中（blind、edge）— reject：spec 明定「停權不檢查」，要改須改 spec。
- 網路失敗後重送無冪等保護（blind）— low／reject：面板已提示先看最近結果，加冪等鍵屬新增公開介面，且網路失敗重送本就是手動。
- 開放時間在標題與建議行重複、localStorage spy 還原順序（blind、verification-gap）— low／reject：僅外觀或測試脆弱，已實測正常。
- 狀態 `done` 與 sprint-status `review` 不一致、Code Map 寫 `rejection_reason`（blind）— reject：修正方式是改 spec。
- 殘留未離場紀錄、venue 鎖、並行與鎖後重讀測試、NOT_FOUND 文案（edge、verification-gap、acceptance）— 已在使用者列出的已知事項（5.6／5.8／5.11、triage log），不重複回報。

## Implementation Notes

- 直接實作（未派子代理）。後端：migration 0015 `entry`；`domain/entry_rules.py`（開放時間、選票、最近失效）；`access` 的 repository／service `entry_scan`／router `entry_router`／錯誤碼；`_check_capacity` 空函式預留 5.6。前端：`features/entry/`（`EntryPage`、`entryApi`、`serviceVenue`）、路由 `/s/entry`、側欄「刷卡入場」、`shared/errors.ts` 四個碼。
- 沒有新增權限鍵或套件；`gen:api` 已執行並 `git add schema.d.ts`。
- 驗證：`pytest -q` 1192 通過、6 略過；`npm test` 385 通過；`tsc --noEmit` 無輸出。測試中時鐘前進會讓登入工作階段過期，測試以 `jump()` 重新登入。
- 未做瀏覽器手動確認；沒有並行測試（見 deferred-work）。

## Spec Change Log

## Review Triage Log

本次未啟動 code-review 的獨立子代理（使用者未要求），由實作者自行檢視 diff（延續 5.3、5.4 的作法）；建議另開 session 跑 `/code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `EntryPage` 的載入場地 effect 依賴 `logout`，而 `AuthProvider` 每次 render 都產生新的 `logout`，會重複請求 `GET /venues` | medium／patch | 已改為掛載時只載一次（`logoutRef`），並補「場地清單只載入一次」測試。 |
| 2 | 場地不存在或非入場制回 404 `NOT_FOUND`，入場頁一律顯示「查無可用的會員」 | low／reject | 下拉只列入場制場地，實際只有場地被刪／改模式後的舊頁面才會遇到；訊息修正要加分支。 |
| 3 | 最近失效以最後入場時間計、不看 `exit_at` | low／defer | 已在 Design Notes 與 deferred-work 記錄。 |

## Design Notes

**「最近失效」算法（請確認）**：候選＝該會員、`venue_id` 為本場地、`status≠refunded` 的票，且此時皆非 `active`（否則已選票）。每張票的「失效時刻」：
- `expired`：到期日隔天 00:00（台北）＝ `end_date + 1 日`；
- `exhausted`：該票最後一次入場的 `entry_at`（`MAX(entry.entry_at)`）；找不到入場紀錄（資料異常）退回 `created_at`。

取失效時刻最晚者；同刻取 id 較大者；其 `effective_status` 決定 `TICKET_EXPIRED`／`TICKET_EXHAUSTED`。無候選則 `NO_VALID_TICKET`。`member_ticket_effective` 把「過期且剩 0 次」判為 `expired`，沿用不改。已知取捨：5.7 離場加扣讓次數歸零時，失效時刻仍以最後入場計（不看 `exit_at`），差別僅在極端並列時。

**決定（非使用者可見者）**：場地不存在或非入場制 → 404 `NOT_FOUND`（與預約查空檔一致，不新增錯誤碼）；下拉只列開放中場地，故 `maintenance`／`disabled` 僅 API 層可達；鎖票採「先 `FOR UPDATE` 鎖列、再另一 statement 讀函式」，避免 READ COMMITTED 下讀到鎖前的舊值。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠（api 不可為 demo 模式）
- `docker compose exec web npm test` -- 全綠
- `cd frontend && npm run check:api` -- 無差異
