---
title: '6-4 場地停用時取消既有場地預約'
type: 'feature'
created: '2026-11-16'
baseline_commit: '027f358b54d706f00461c65444433f1483d521af'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-6-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `PATCH /venues/{id}` 把場地改為維修中／停用時，只要有未來預約就回 409，管理員無法處理；前端只顯示通用訊息。會員可能到場才發現場地不能用，也沒有自動退款與通知。

**Approach:** 改為「先列出、確認後同交易取消」：後端依 member → venue 順序上鎖後重讀受影響預約，帶 `confirm=true` 與管理員看過的預約 id 清單時，逐筆取消（`venue_closed`）、已確認者全額退款、發 `reservation_venue_closed` 通知；清單與實際不符回 409 並附新清單。前端以「受影響清單對話」取代通用確認。停用（非開放）場地底下的票種擋下購票與櫃台售票。

## Boundaries & Constraints

**Always:**
- **受影響預約**：該場地 `start_at > now` 且為 `confirmed`，或 `pending_payment` 且 `payment_deadline > now`（沿用 `booking/repository.list_future_reservations` 既有定義；已逾期的待繳費由排程取消，不納入）。`in_use`、`completed`、`cancelled`、`no_show`、已開始者不受影響（AC4）；進行中（`start_at ≤ now < end_at`）依 AC4 不納入，deferred-work 第 383 行註明。
- **鎖順序（全 Story 最重要）**：status 改為 `maintenance`／`disabled` 時，順序固定為 ① 不上鎖讀出受影響預約 → ② 依 `member_id` 由小到大 `identity.lock_member` → ③ `get_venue(for_update=True)` → ④ 鎖住後重讀受影響預約（`FOR UPDATE OF r`）→ ⑤ 重讀結果含第 ② 步未鎖的會員 → 回 409 `VENUE_HAS_FUTURE_RESERVATIONS`＋最新清單，**不在持有 venue 鎖時再鎖會員** → ⑥ 逐筆取消、退款、通知。`refund` 內 `lock_for_refund` 重鎖同樣的 member、venue、reservation（可重入，無妨）。不得出現 venue → member。
  - 改 `venue_type` 時原有的 `pg_advisory_xact_lock(hashtext('venue_type'))` 仍最先取得：順序 ＝ 類型 advisory 鎖 → member → venue。其他路徑只有 `create_venue` 取該鎖且不再取 member／venue 鎖，沒有反向等待，不會死結。
  - 其他狀態變更（改回開放、改名稱等）維持原寫法：先鎖 venue、不碰 member。
- **確認與清單比對**：未帶 `confirm=true` 且有受影響預約 → 409，details 列出清單，不改任何資料。帶 `confirm=true` 時，請求可同時帶 `seen_reservations`（管理員看到的每筆預約 `{id, status}`）；第 ④ 步重讀的結果只要有任何一筆 id 或狀態不同（含待繳費被付款變成已確認）→ 409＋新清單、不取消任何預約，使管理員看到的退款總額即實際退款金額。`seen_reservations` 省略時略過比對（前端一律會帶）。帶 `confirm=true` 但無受影響預約 → 直接成功（AC6）。`confirm`、`seen_reservations` 不是場地欄位，不得寫入 `venue`，也不算「至少一欄」。
- **409 `details`**：`reservations[]`（`id`、`status`、`start_at`、`end_at`、`use_date`、`member{id,name,member_no}`、`refundable_amount`）與 `refund_total`。`confirmed` 的 `refundable_amount` ＝ `amount_payable`；`pending_payment` 為 0。舊欄位（`id`、`status`、`start_at`、`end_at`）保留。
- **取消與退款**：每筆 `repo.cancel_by_request(…, "venue_closed")`；`confirmed` 者以 `amount_payable` **全額**呼叫 `payments.refund`（不經 `reservation_refund`／`cancel_refund`，不受當天不退限制）；`pending_payment` 不退款；`amount_payable` 為 0 不呼叫 refund。退款列 `staff_id` 為執行的系統管理員（NFR-9）。不呼叫 compliance、不記違規。W-b 結案理由：`confirmed` 只由付款產生、預約只會取消一次，`refund` 也以帳本上限把關（`NO_PAYMENT_TO_REFUND`／`REFUND_EXCEEDS_PAYMENT` 會使整筆回滾，不會多退）。
- **通知**：每筆受影響預約各一則 `uow.notifier.notify(uow, member_id, "reservation_venue_closed", {venue_name, reservation_start(aware datetime), reason: "maintenance"|"disabled"})`；同一會員兩筆收兩則。`notify` 丟錯不吞，整筆回滾（AC5）。`venue_name` 取更新後的名稱。
- **權限**：沿用 `PATCH /venues/{id}` 的 `manage_venue`（只有系統管理員），不新增權限鍵（AC7）。router 需把 `Principal` 傳進 service。
- **停用場地的票種**：場地 `status != 'open'` 時，線上購票（`prepare`／`apply_paid`）與櫃台售票、櫃台報價皆回 422 `TICKET_VENUE_UNAVAILABLE`（登記於 `access/errors.py`，文案「此場地目前不開放，無法購買票券」）。檢查放 `access/payable._lock_and_load`，讀場地不上鎖，購票鎖順序維持 member → ticket_type。不自動下架票種；恢復開放後可直接再賣。
- **前端**：維護頁改為維修中／停用時，先送一般 PATCH；回 409 `VENUE_HAS_FUTURE_RESERVATIONS` 則對話切為「受影響清單」：列預約（會員姓名與編號、日期時段、狀態、可退金額）與退款總額，說明「已確認者全額退款、待繳費者不退款、將通知每位會員」；執行鈕「確認改為維修中」／「確認停用」，放棄鈕「返回」；確認時送 `confirm=true` 與看到的 `seen_reservations`（id＋狀態）；再收到 409 就地換新清單並提示「受影響的預約有變動，請重新確認」；送出中鈕停用、文字「處理中…」；其他錯誤對話保持開啟、就地 `role="alert"`；成功顯示 Toast。成功後使場地清單、空檔、可預約場地、票種場地、我的預約、付款等快取失效。`shared/errors.ts` 補 `TICKET_VENUE_UNAVAILABLE` 中文訊息；`VENUE_HAS_FUTURE_RESERVATIONS` 文案改為不再暗示「無法處理」。
- 時間只經 `uow.now`；錯誤只拋 `DomainError`；Router／Repository 不得 `commit(`；被呼叫的跨模組函式第一參數收 `uow`；規則數字不寫死。

**Never:**
- 不做場地改非入場制時的既有票種（deferred-work 第 431～432 行續延，原因：本張只處理「停用／維修」，改模式屬另一個決策）、停權檢查（Epic 7）、課程（Epic 8）。
- 不新增 migration（`ck_reservation_cancel_reason` 已含 `venue_closed`）、權限鍵、npm／Python 套件、shadcn 元件；不改 Epic 1 程式；不 commit。
- 不在持有 venue 鎖時鎖 member；不自動下架票種；不呼叫 `reservation_refund`。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 未確認 | 2 筆 pending＋3 筆 confirmed，`status=maintenance` | 409，details 列 5 筆與 `refund_total`；場地、預約不變 | `VENUE_HAS_FUTURE_RESERVATIONS` |
| 確認 | 同上＋`confirm=true`＋5 個 id | 5 筆 cancelled/`venue_closed`；3 筆全額退款、2 筆無退款；5 位會員各 1 則通知；無違規 | 場地回 200 |
| 同會員兩筆 | 一位會員 2 筆 | 收 2 則通知（各自預約時間） | — |
| 當天預約 | 今天、不足 1 天的 confirmed | 仍全額退款 | — |
| 不受影響 | completed／cancelled／in_use／已開始／逾期 pending | 不變，無通知、無退款 | — |
| 清單不一致 | `confirm=true` 但 id 或狀態與重讀有任何不同（多、少、待繳費已被付款變已確認） | 409＋新清單，不取消任何預約 | 同上 |
| 新預約鑽進來 | 步驟 ④ 出現未鎖的會員 | 409＋新清單，不持有 venue 鎖再鎖會員 | 同上 |
| 退款或通知失敗 | refund／notify 拋錯 | 整筆回滾，場地與預約維持原狀 | 原錯誤向上拋 |
| 無受影響 | `confirm=true` 或未帶，無預約 | 200 | — |
| 停用場地的票種 | 場地 maintenance／disabled，購票／櫃台售票／報價 | 422，無票券、無付款 | `TICKET_VENUE_UNAVAILABLE` |
| 恢復開放 | 場地改回 open | 票種可再購買 | — |

</frozen-after-approval>

## Code Map

- `backend/app/modules/venues/service.py` -- `update_venue`：改為多步驟鎖順序與取消流程；受影響清單組 details；`seen_reservations`（id＋狀態）比對。
- `backend/app/modules/venues/schemas.py` -- `VenueUpdate` 加 `confirm: bool = False`、`seen_reservations: list[{id, status}] | None`；`_not_empty` 與 service 的 `changes` 排除這兩欄。
- `backend/app/modules/venues/router.py` -- 傳入 `Principal`；409 說明更新。
- `backend/app/modules/booking/repository.py` -- 新 `list_affected_reservations(session, venue_id, now, *, for_update)`（含 `amount_payable`、`member_id`、`use_date`；沿用 `list_future_reservations` 條件，`for_update` 用 `FOR UPDATE OF r`，依 `member_id, start_at, id` 排序）；既有 `cancel_by_request` 重用。
- `backend/app/modules/booking/public.py` -- 新 `list_affected_reservations(uow, venue_id, *, for_update)`、`cancel_for_venue_closed(uow, reservation_id)`；`list_future_reservations` 不再被 venues 使用，保留（`test_reservations` 以 API 行為測）。
- `backend/app/modules/identity/public.py` -- 新 `list_member_briefs(uow, ids)`（`id`、`name`、`member_no`），避免 venues 直接查 member 表。
- `backend/app/modules/payments/service.py` -- 重用 `refund`（不改）。
- `backend/app/modules/access/payable.py` -- `_lock_and_load` 加場地狀態檢查；`backend/app/modules/access/errors.py` 登記 `TICKET_VENUE_UNAVAILABLE`。
- `frontend/src/features/venues/ConfirmStatusDialog.tsx`、`VenuesPage.tsx`、`venueApi.ts` -- 清單對話、Toast、快取失效；`frontend/src/shared/errors.ts` 補文案；`frontend/src/api/schema.d.ts` 重新產生。
- 測試：`backend/tests/integration/test_venue_closure.py`（新）、`backend/tests/concurrency/test_venue_closure_race.py`（新）、`tests/integration/test_reservations.py`（既有 409 測試補欄位斷言）、`test_member_ticket_purchase.py`／`test_counter_ticket_sale.py`（補票種案例）、前端 `VenuesPage.test.tsx`、`TicketShopPage.test.tsx`、`CounterSalePage.test.tsx`。
- `_bmad-output/implementation-artifacts/deferred-work.md`、`sprint-status.yaml` -- 結案註記與狀態。

## Tasks & Acceptance

**Execution:**
- [x] `booking/repository.py`、`booking/public.py`、`identity/public.py` -- 新增受影響預約查詢、取消與會員簡表函式 -- 供 venues 跨模組呼叫（收 `uow`）；確認 venues 新引用 `identity.public` 不造成循環引用（identity 不得 import venues）
- [x] `venues/schemas.py`、`venues/router.py`、`venues/service.py` -- 依上列鎖順序重寫 `update_venue` 的 closing 分支；其他分支不動 -- 避免 venue → member 死結
- [x] `access/payable.py`、`access/errors.py` -- 場地非開放擋購票／售票／報價 -- 決定 5
- [x] `backend/tests/integration/test_venue_closure.py` -- 8 組 AC＋清單不一致（含待繳費在確認前被付款 → 409）、新預約鑽進來（直接 patch `list_affected` 模擬）、同會員兩則、退款失敗與通知失敗兩種回滾、停用場地票種與恢復開放 -- 補齊 I/O 矩陣
- [x] `backend/tests/concurrency/test_venue_closure_race.py` -- (a) 停用 vs 多位會員同時預約同場地；(b) 停用 vs 會員同時付款同一筆待繳費預約；各重複多回合 -- 並行正確性
- [x] 並行測試變異驗證 -- 把鎖順序改為先 venue 後 member，各重複 20 回確認死結或失敗；再暫時移除第 ⑤ 步檢查確認失敗；每次還原後確認通過 -- 證明測試有效
- [x] 前端對話、頁面、`errors.ts`、測試 -- 含 409 換清單、送出中、錯誤就地、Toast、快取失效（逐行拿掉 invalidate 的變異驗證）
- [x] `npm run gen:api`、`git add schema.d.ts`、`npm run check:api` -- 結束碼須為 0
- [x] `deferred-work.md` -- 第 383 行（依 AC4 不納入）、第 476 行（6.4 已處理）、第 431～432 行（續延與原因）、第 613 行 W-b（結案）、6.1 W4、第 226／241／315／374／384／389 行（已處理）；`sprint-status.yaml` 6-4 設 `review`
- [x] 完整 `docker compose exec api pytest -q` 與 `docker compose exec web npm test` -- 回報通過與失敗數

**Acceptance Criteria（與 epics.md Story 6.4 的 8 組 Given/When/Then 一一對應；後 5 條為本張決定）:**
- AC1 Given 場地有 2 筆未來 pending、3 筆未來 confirmed，when 管理員改 `maintenance` 未確認，then 409 `VENUE_HAS_FUTURE_RESERVATIONS`，details 列 5 筆，場地與預約不變
- AC2 Given 同上（5 筆分屬 5 位會員），when 帶 `confirm=true`，then 5 筆 cancelled/`venue_closed`；3 筆 confirmed 各一筆全額退款、2 筆 pending 無退款；每位會員各收 1 則載明原因的通知；無違規紀錄
- AC3 Given 使用日為今天、距開始不足 1 天的 confirmed，when 停用，then 仍全額退款
- AC4 Given completed／cancelled／in_use／開始時間已過的預約，when 停用，then 不受影響
- AC5 Given 退款或通知任一步失敗，when 停用執行中，then 整筆回滾，場地狀態與預約維持原狀（退款失敗、通知失敗各一測）
- AC6 Given 場地沒有未來預約，when 改 `disabled`，then 直接成功，不需確認
- AC7 Given 工作人員、營運主管、會員、教練、訪客，when 呼叫 `PATCH /venues/{id}`，then 一律 401／403
- AC8 Given 已改為 `maintenance` 的場地，when 會員查空檔或建立預約，then 時段為 closed、預約被拒
- AC9（決定 2）Given `confirm=true` 的（id＋狀態）清單與重讀結果有任何不同（含待繳費在確認前被付款變 confirmed），then 409＋新清單，不取消任何預約、不退款
- AC10（決定 3）Given 同一會員 2 筆受影響預約，then 收 2 則通知
- AC11（決定 5）Given 場地非開放，then 線上購票、櫃台售票、櫃台報價回 422 `TICKET_VENUE_UNAVAILABLE`；改回開放後可購買
- AC12（並行 a）停用 vs 多會員同時預約：不死結；結束後該場地無未來 pending／confirmed，或停用回 409 要求重新確認，兩者必居其一
- AC13（並行 b）停用 vs 同時付款同一待繳費預約：不死結；最終 cancelled，付款合計 − 退款合計 ＝ 0

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

- 為什麼要先鎖會員：`create_reservation`／付款／取消都是 member → venue → reservation；原本 `update_venue` 一開始就鎖 venue，若直接取消並退款，`lock_for_refund` 會在持有 venue 時鎖 member，形成 venue → member 反向等待。先「不上鎖看一眼」決定要鎖誰，鎖完 venue 再重讀，補上看一眼到鎖住之間的空窗；空窗內新出現的會員以 409 請管理員重新確認，不在持有 venue 時追鎖。
- 通知一律每筆預約一則（payload 只能放一個 `reservation_start`）。
- `seen_reservations` 比對 id＋狀態：待繳費在確認前被付款成為 confirmed 時狀態不同 → 409，管理員重新確認後才取消並退款，故畫面上的退款總額即實際退款金額。
- 管理員改的是 `status` 同時改其他欄位（例如名稱）時，同一交易內一併處理。
- 409 序列：`details.reservations[i]` 例：`{"id":7,"status":"confirmed","start_at":"2026-11-20T19:00:00+08:00","end_at":"…","use_date":"2026-11-20","member":{"id":3,"name":"王小明","member_no":"M000003"},"refundable_amount":300}`。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過，新增測試含 `unit`／`integration`／`concurrency` marker
- `docker compose exec web npm test` -- expected: 全數通過
- `cd frontend && npm run check:api`（schema.d.ts 已 `git add`） -- expected: 結束碼 0
- 變異驗證（鎖順序、第 ⑤ 步、快取失效）-- expected: 變異版失敗、還原版通過，結果寫入回報

### Review Findings

（2026-11-16 程式碼審查；基準 027f358；Blind／Edge Case／Verification Gap／Acceptance 四層。鎖順序與 seen_reservations 邊界審過，無死結、無 AC 違反。）

- [x] [Review][Patch] AC5 通知失敗測試改為前 3 則委派真實 NotificationService 再丟錯，並斷言寫入 3 則後整筆回滾 [backend/tests/integration/test_venue_closure.py]
- [x] [Review][Patch] 補「通知內容用更新後場地名稱」測試（status＋name 同送）[backend/tests/integration/test_venue_closure.py]（「無違規」已由 event_type 集合斷言涵蓋，無需另補）
- [x] [Review][Patch] VENUE_RELATED_KEYS 補 `["ticket-types"]`；補「沒有受影響預約」分支的快取失效測試 [frontend/src/features/venues/venueApi.ts、VenuesPage.test.tsx]
- [x] [Review][Patch] 補 apply_paid 鎖後重驗場地狀態測試（prepare 後場地被停用）[backend/tests/integration/test_counter_ticket_sale.py]
- [x] [Review][Patch] 刪除無人引用的 `list_future_reservations`（booking/public.py 與 repository.py；grep 確認 app/、tests/ 皆無引用，6.4 的 `list_affected_reservations` 已取代）
- [x] [Review][Defer] 受影響預約超過 1000 筆時 seen_reservations 超過上限而無法停用 — deferred: 此規模對運動中心不實際，見 deferred-work.md
- [x] [Review][Defer] 購票與停用的並行測試 — deferred: 檢查讀場地不上鎖是既定設計，見 deferred-work.md

**變異驗證**（變異版失敗、還原版通過）：
- 通知寫入後在 `NotificationService.notify` 內 commit → 通知失敗測試失敗（註：此變異同時使其他回滾斷言失敗，未單獨證明「通知列」那一項；新增 `Boom.written == 3` 確保回滾前確有 3 則寫入）。
- 通知用 `current["name"]` 取代 `after["name"]` → 新增名稱測試失敗。
- apply_paid 不做場地檢查 → 新增 apply_paid 測試失敗（第一版用「第二次讀取」模擬，被 prepare 的重複讀取吃掉而未失敗，已改為在 apply_paid 前另開連線停用場地）。
- 移除 `["ticket-types"]` → 兩個前端快取測試失敗；移除「無受影響預約」分支的失效迴圈 → 新增測試失敗。

**Rejected**（一行一項）：
- 通知時區（`_dt` 已轉台北）；`["member-reservations"]` 是死鍵（實際為 `["member-reservations", no]`，前綴有效）；`seen_reservations: null` 被拒（刻意，與其他欄位一致）；缺場地回 None 被放行（票種有 FK）；`RESERVATION_NOT_CANCELLABLE` 分支不可達（鎖住後防禦）。
- 已同意或屬 AC4：進行中預約不處理、通知不含退款額、入場與既有票券、已知的並行測試 (b) 組機率性。
- seen 非空但重讀為空時直接停用（結果無害，回 409 附空清單反而卡住前端）；seen 內完全重複的 (id,狀態)（id 唯一，前端不會送）；`list_member_briefs` N+1 與會員不存在顯示空白（FK 使其不會發生）；新會員鑽進來的 409 看似清單未變（spec 設計）；Toast 筆數取自前端；前端重複迴圈、setTimeout 未清除、手寫 `VenueUpdate` 型別；spec 行號與欄位記帳（改 spec 不採）。
