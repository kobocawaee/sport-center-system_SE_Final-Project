---
title: 'Story 5.4 櫃台售票'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: '73644b66c0e770f1eedcfe48c2cd842ddd4e29e6'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 不使用線上系統的民眾無法買票；`MemberTicketSource` 遇員工付款一律拋 `FORBIDDEN`，櫃台無法代買，5.5 入場也就無票可用。

**Approach:** 擴充 `MemberTicketSource` 讓員工代買（target 同時帶會員與票種），新增 `POST /counter/tickets`（售票）與 `GET /counter/tickets/quote`（唯讀折後金額），皆須 `sell_ticket`；前端新增獨立的櫃台售票頁，並在會員卡片加「售票」按鈕。

## Boundaries & Constraints

**Always:**
- 金額只由 `MemberTicketSource.prepare` 算（`simple_amount`＋身分別折扣）；quote 與售票、線上購買三者同一套，前端不自行計算。
- target 型別：會員付款者為 `ticket_type_id`（int，5.3 行為不變）；員工付款者為含 `member_id`、`ticket_type_id` 的 frozen dataclass。型別與付款者不符（員工帶 int、會員帶 dataclass）拋 `FORBIDDEN`。`prepare` 的 `member_id` 取指定會員。鎖順序 member → ticket_type，`_lock_and_load` 沿用。
- `POST /counter/tickets`（body `member_no`、`ticket_type_id`；必帶 `Idempotency-Key`）與 `GET /counter/tickets/quote?member_no=&ticket_type_id=` 路由各自 `require("sell_ticket")`；用 `payments.pay(method="counter")`，`staff_id`＝該員工。會員以 `identity.find_member_by_no_or_qr` 找，查無回 404 `NOT_FOUND`、無任何寫入；下架票種 422 `TICKET_TYPE_UNAVAILABLE`。
- 冪等：同 key 同內容回放同一筆（1 張票、1 筆 `payment`），同 key 不同內容 `IDEMPOTENCY_KEY_REUSED`；比照 `pay_online` 寫一個 `pay_counter`（含並發 `ALREADY_PAID` 後重查回放），Idempotency-Key 驗證抽成 `payments/service.py` 共用函式。
- 前端：`/s/tickets`（`ROUTE_PERMISSION` 加 `sell_ticket`、`StaffShell` 側欄加「櫃台售票」、`Can sell_ticket`）；流程為輸入會員編號 → 會員姓名與身分別 → 選票種 → 折後金額 → 確認收款；結果面板與 `CheckinPage` 同模式（綠色已收款／紅色原因、兩個 live 容器、網路失敗顯示「連線失敗，尚未確認是否已完成」並手動重送，重送沿用同一 key；成功後或換會員／票種才換新 key）。會員資料取自 quote 回應（含姓名、身分別），不依賴 `maintain_member`。404 顯示「請先代為註冊」並連到 `/s/members`（代註冊所在頁）。`MemberCard` 加「售票」按鈕（僅 `sell_ticket`），連到 `/s/tickets?member_no=…` 並預填、自動查詢。
- 決定：代註冊完成後不自動帶回售票模式。
- 不新增權限鍵、套件、migration；API 有變後 `gen:api`（容器內）並 `git add schema.d.ts`；文件／註解／訊息用繁體中文；不 commit。

**Never:**
- 不做入場（5.5）、票券查詢頁（5.10）、退費（Epic 6）、櫃台工作台整合；不改 Epic 1 程式；不開放 `GET /payments/preview` 給員工；不另寫價格計算；不改 5.3 會員線上購買行為。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 長者買計次卡 | 價 1000、10 次 | `member_ticket` 屬該會員（remaining=10）；`payment` 500、`method=counter`、`staff_id`＝員工、`created_at` 有值 | N/A |
| 與線上一致 | 4 種身分別、同票種 | quote、櫃台實付、線上實付三者相同 | N/A |
| quote | 會員編號＋上架票種 | 200：會員姓名、身分別、`item_name`、`amount`；零寫入 | N/A |
| 會員不存在 | 不存在編號 | 無寫入 | 404 `NOT_FOUND`（quote、售票皆同） |
| 票種下架／不存在 | 下架／不存在 id | 無寫入 | 422 `TICKET_TYPE_UNAVAILABLE`／404 |
| 重複送出 | 同 key 兩次 | 1 張票、1 筆 `payment`，第二次回放同 `payment_id` | 同 key 不同票種 `IDEMPOTENCY_KEY_REUSED` |
| 缺 key | 無 `Idempotency-Key` | 無寫入 | 400 `IDEMPOTENCY_KEY_REQUIRED` |
| 無權 | 會員、教練、營運主管、系統管理員、訪客 | 不回資料 | 403／訪客 401 |
| 例外回滾 | 建票後寫 `payment` 前拋錯 | `member_ticket`、`payment` 都不存在 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/access/payable.py` -- 擴充 `_check_payer`、`prepare`、`apply_paid`；`_lock_and_load` 改收 `member_id`；加 `CounterTarget`。
- `backend/app/modules/payments/service.py` -- 加 `pay_counter`、共用 `clean_idempotency_key`（原在 `router.py` `_clean_key`，改呼叫共用函式；`pay`、`_replay` 不改）。
- `backend/app/modules/access/{router,service,schemas}.py`、`backend/app/main.py` -- 新增 `counter_router`（prefix `/counter/tickets`）、`quote`／`sell` 入口 Service、回應型別、掛載。
- `backend/tests/integration/test_counter_ticket_sale.py`（新）、`test_permission_matrix.py` -- 重用 `test_ticket_types` 的 `env`、`client`、`make`；矩陣加兩列。
- `frontend/src/features/tickets/`（新 `CounterSalePage.tsx`、`counterSaleApi.ts`＋測試）、`StaffShell.tsx`、`App.tsx`、`routeAccess.ts`、`members/MemberCard.tsx`、`MemberLookupPage.tsx`、`shared/errors.ts`、`auth/menuByRole.test.tsx` -- 範本為 `features/checkin/CheckinPage.tsx`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/access/payable.py` -- 員工代買擴充
- [x] `backend/app/modules/payments/service.py`、`router.py` -- `pay_counter`、共用 key 驗證
- [x] `backend/app/modules/access/{schemas,service,router}.py`、`app/main.py` -- quote 與售票端點
- [x] `backend/tests/integration/test_counter_ticket_sale.py`、`test_permission_matrix.py` -- 逐列涵蓋 I/O 矩陣（含 4 種身分別參數化、回滾、`apply_paid` 鎖後下架）
- [x] `frontend` 售票頁、路由、側欄、會員卡片按鈕、錯誤訊息；元件與路由測試（含 404 連結、重送同 key、`MemberCard` 權限）
- [x] `npm run gen:api`（容器）、`deferred-work.md` 補 5.4 條目、`sprint-status.yaml`

**Acceptance Criteria:**
- Given 長者與 1000 元計次卡，when 售票成功，then `payment` 500、`method=counter`、`staff_id` 為該員工。
- Given 非 `sell_ticket` 角色，when 呼叫兩個端點，then 一律 401／403 不回資料。
- Given 櫃台人員在會員卡片按「售票」，when 進入售票頁，then 會員編號預填並顯示姓名、身分別與各票種折後金額。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠（api 不可為 demo 模式）
- `docker compose exec web npm test` -- 全綠
- `cd frontend && npm run check:api` -- 無差異

## Implementation Notes

- 直接實作（未派子代理）。後端：`MemberTicketSource` 以 `CounterTarget` 支援員工代買（`_resolve` 依付款者種類驗 target 型別）、`payments.pay_counter`（含回放與並發 `ALREADY_PAID` 重查）、`clean_idempotency_key` 抽共用、`access` 的 `counter_router`（quote、售票）。前端：`CounterSalePage`、`counterSaleApi`、`/s/tickets` 路由、側欄、`MemberCard`「售票」。
- 沒有新增 migration、權限鍵或套件；`gen:api` 已執行並 `git add schema.d.ts`，`check:api` 無差異。
- 驗證：`pytest -q` 1148 通過、6 略過；`npm test` 364 通過；`tsc --noEmit` 無輸出。I/O 矩陣各列對應 `test_counter_ticket_sale.py`（含 4 種身分別參數化）與 `CounterSalePage.test.tsx`。
- 未做瀏覽器手動確認（1280px／390px 版面）；沒有並行雙擊的 concurrency 測試（冪等靠既有唯一索引與 `pay_online` 同型處理）。

## Spec Change Log

## Review Triage Log

本次未啟動 code-review 的獨立子代理，改由實作者自行檢視 diff（延續 5.3 的作法）；建議另開 session 跑 `/code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `quote` 經 `prepare` 對會員與票種列 `FOR UPDATE`，唯讀報價會短暫阻擋同一會員／票種的並行付款 | low／reject | 交易極短；5.3 審查已決定 `prepare` 鎖列以保證讀價到建票金額一致。 |
| 2 | 前端售票時若票種在報價後被刪除，後端 404 `NOT_FOUND` 會顯示「請先代為註冊」 | low／reject | 票種不可刪除（只能下架，下架回 422）；實際不可達。 |
| 3 | 冪等鍵唯一性為（會員，key），不同員工撞同 key 視為重送 | low／defer | key 為 UUID；已記入 deferred-work。 |
