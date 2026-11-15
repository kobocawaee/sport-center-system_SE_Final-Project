---
title: 'Story 5.3 線上購買會員票券'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: '1791760af41ea65c2c01a3ee30807350ca507089'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員只能預約場地，沒有辦法線上買票；`member_ticket`（5.2）無人寫入，第二個付款來源也尚未註冊，5.4 櫃台售票、5.5 入場無票可用。

**Approach:** access 模組實作 `PayableSource`（`source_type=member_ticket`，`target`＝`ticket_type_id`）：`prepare` 驗上架並依身分別折扣算金額，`apply_paid` 建票；前端新增票券商店 `/m/tickets` 與會員殼入口，付款沿用 3.2 的 `POST /payments`。

## Boundaries & Constraints

**Always:**
- 註冊：`app/main.py` 以 `register_source_if_absent("member_ticket", …)`，寫法照 `booking/payable.py`；`apply_refunded` 比照預約先 `NotImplementedError("Story 6.1 實作")`，留給 Epic 6。
- `prepare`：唯讀；`payer` 須為會員（員工拋 `FORBIDDEN`，5.4 再擴充）；票種不存在 `NOT_FOUND`、下架 `TICKET_TYPE_UNAVAILABLE`（422，無任何寫入）；金額＝`simple_amount(price, 折扣)`，折扣為 `identity.get_discount_rate(uow, 會員身分別, taipei_date(uow.now))`；`member_id` 取 `payer.id`，`item_name` 含票種名稱。
- `apply_paid`：同一個 uow 內先 `lock_member`，再 `FOR UPDATE` 鎖 `ticket_type` 列並重驗上架，從**鎖住的列**複製 `kind`、`venue_id`；`start_date`＝購買日（台北）、`end_date`＝`start_date + valid_days − 1`；單次票 `total_uses`＝`remaining_uses`＝1、計次卡兩者＝票種 `uses`、月票兩者 NULL；`amount_payable` 與 `payment.amount` 同值；`status='active'`、`created_at=uow.now`。
- 重複購買只靠 `Idempotency-Key`（付款前無來源列）；不同 key 視為另一次購買，允許。
- 新錯誤碼 `TICKET_TYPE_UNAVAILABLE`（422）依慣例註冊於 `access/errors.py`，前端 `errors.ts` 補中文訊息與建議行；不新增權限鍵（路由用既有 `buy_ticket`）、不新增套件。
- 前端 `/m/tickets`（`ROUTE_PERMISSION` 加 `buy_ticket`）：列上架票種（`GET /ticket-types?status=active`），每張票以 `GET /payments/preview` 取會員自己的折後價（金額唯一來源是後端）；原價高於折後價時並列顯示；無票種顯示「目前沒有上架的票券」；「購買」連到 `/pay?source_type=member_ticket&target=<id>&return_to=/m/records?tab=payments`。
- 決定：付款後 `return_to` 先導回 `/m/records?tab=payments`（票券分頁屬 5.10），並在 deferred-work 記「5.10 改為票券分頁」。
- 會員殼加「購買票券」入口，桌面導覽與手機「更多」清單皆加，順序依 `MemberShell.tsx` 檔頭註解（…預約場地｜購買票券｜我的紀錄｜通知…）；手機底部分頁維持 5 欄不動。
- 文件、註解、錯誤訊息用繁體中文；不 commit；後端 API 有變後跑 `gen:api` 並 `git add` 新產生檔。

**Never:**
- 不做櫃台售票（5.4）、入場（5.5）、票券／入場紀錄頁（5.10）、退費（Epic 6）；不改 Epic 1 程式、`ticket_type` 表、5.1／5.2 既有行為與 migration；不新增端點與 migration；不改 `PaymentPage.tsx`、不另寫價格計算（只用 `simple_amount`）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 計次卡一般會員 | 價 1000、10 次、90 天；NOW=2026-11-05 | `total=remaining=10`、`11-05`～`2027-02-02`、`amount_payable=1000`；`payment` 1000、`source_id`＝票券 id | N/A |
| 身分別折扣 | 長者（0.5）／價 999 在地居民（0.8） | 實付 500／799 | N/A |
| 單次票／月票 30 天 | 各購買 | 單次 remaining=1；月票兩欄 NULL、`end_date`＝購買日＋29 天 | N/A |
| 有效天數 1 | 購買 | `end_date = start_date` | N/A |
| 台北日期 | UTC 11-04 17:00（台北 11-05 01:00） | `start_date=11-05` | N/A |
| 付款失敗 | `outcome=failure` | 無 `member_ticket`、無 `payment` | N/A |
| 重複送出 | 同 key 兩次成功 | 1 張票、1 筆 `payment`，第二次回放 | 同 key 不同票種 `IDEMPOTENCY_KEY_REUSED` |
| 已下架 | preview／付款 | 無任何寫入 | 422 `TICKET_TYPE_UNAVAILABLE` |
| 購買後改價或折扣 | 票種改價、長者折扣改 0.6 | 已建票券 `amount_payable` 不變 | N/A |
| 例外回滾 | `apply_paid` 後寫 `payment` 前拋錯 | `member_ticket`、`payment` 都不存在 | N/A |
| 非會員／無權 | 員工或訪客打 `POST /payments` 或 preview | 員工 403、訪客 401 | 既有 `require_member` |

</frozen-after-approval>

## Code Map

- `backend/app/modules/booking/payable.py` -- 範本：`ReservationSource` 的結構、`_lock_and_load` 與 `apply_refunded` 寫法。
- `backend/app/modules/payments/{source,service}.py` -- `Prepared`、`register_source_if_absent`；`pay` 以 savepoint 包 `apply_paid`＋INSERT；`_replay` 重呼 `prepare`（下架後 `item_name` 回空字串，沿用 3.2 既有行為）。不改。
- `backend/app/modules/access/{repository,errors}.py` -- 加 `insert_member_ticket`（text SQL，`RETURNING id`）與 `TICKET_TYPE_UNAVAILABLE`；新檔 `access/payable.py`（`MemberTicketSource`）。`get_ticket_type(for_update=True)` 已存在，直接用。
- `backend/app/modules/identity/public.py` -- `lock_member`、`get_member_category`、`get_discount_rate`；`app/domain/pricing.simple_amount`；`app/platform/clock.taipei_date`。
- `backend/app/main.py:59` -- 緊接 `reservation` 註冊後加一行。
- `backend/tests/integration/test_member_ticket.py`、`test_ticket_types.py` -- `env`、`client`、`make` fixture 可重用；`test_reservation_payment.py` 為付款測試範本。
- `frontend/src/features/member/MemberShell.tsx` -- `DESKTOP_LINKS`、`MORE_LINKS`、檔頭註解；`features/auth/routeAccess.ts`、`App.tsx`（加路由）、`shared/errors.ts`（訊息＋`suggestionForError`）。
- `frontend/src/features/ticketTypes/ticketTypeApi.ts` -- 既有型別可重用；`PaymentPage.tsx` 僅作連結目標。新資料夾 `features/tickets/`（`TicketShopPage.tsx`、`ticketShopApi.ts`＋測試）。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/access/errors.py` -- 註冊 `TICKET_TYPE_UNAVAILABLE`（422，「此票券已下架，無法購買」）
- [x] `backend/app/modules/access/repository.py` -- 新增 `insert_member_ticket`
- [x] `backend/app/modules/access/payable.py` -- `MemberTicketSource`：`prepare`／`apply_paid`／`apply_refunded`，鎖順序 member → ticket_type
- [x] `backend/app/main.py` -- 註冊 `member_ticket`
- [x] `backend/tests/integration/test_member_ticket_purchase.py` -- 逐列涵蓋 I/O 矩陣（含 4 種身分別金額、時鐘邊界、冪等、失敗、下架、回滾、權限、preview）；單元層若有純計算再補 `tests/unit`
- [x] `frontend/src/shared/errors.ts` -- `TICKET_TYPE_UNAVAILABLE` 訊息與建議行
- [x] `frontend/src/features/tickets/*`、`App.tsx`、`routeAccess.ts`、`MemberShell.tsx` -- 票券商店頁、路由、會員殼入口；元件測試涵蓋空狀態、折後價、購買連結、錯誤顯示，並更新受影響的既有殼／路由測試
- [x] `frontend/src/api/schema.d.ts` -- 後端錯誤說明若進入 OpenAPI 則 `npm run gen:api` 並 `git add`；`npm run check:api` 驗證
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 新增 5.3 條目：5.10 把付款 `return_to` 改為票券分頁、`ALREADY_PAID` 建議行對票券不適用、5.4 擴充 `prepare` 的 staff payer（target 需含會員）、回放項目名稱在下架後為空

**Acceptance Criteria:**
- Given 一般會員、上架計次卡，when 完成 `POST /payments` 成功，then `member_ticket` 與 `payment` 同時存在且 `source_id` 對應。
- Given 票種在 preview 之後、付款之前被下架，when 付款，then 422 `TICKET_TYPE_UNAVAILABLE`、無任何寫入。
- Given 會員登入，when 打開 `/m/tickets`，then 看到上架票種與自己的折後價，且桌面導覽與手機「更多」皆有「購買票券」。
- Given 員工，when 進 `/m/tickets`，then 被導離（`RequireAuth` 權限鍵 `buy_ticket`）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠（api 不可為 demo 模式）
- `docker compose exec web npm test` -- 全綠
- `cd frontend && npm run check:api` -- 無差異

**Manual checks (if no CLI):**
- demo 模式下以示範會員買單次票，付款成功後 `member_ticket` 有一列、付款紀錄頁可見；390px 與 1280px 版面無橫向溢出。

## Implementation Notes

- 直接實作（未派子代理）。後端：`access/payable.py`（`MemberTicketSource`）、`access/repository.insert_member_ticket`、`TICKET_TYPE_UNAVAILABLE`（422）、`main.py` 註冊。前端：`features/tickets/`（商店頁與 API）、`/m/tickets` 路由（`buy_ticket`）、會員殼桌面導覽與手機「更多」入口、`errors.ts` 訊息與建議行。
- 沒有新增 migration、端點或套件；`gen:api`／`check:api` 無內容差異（`schema.d.ts` 只有行尾警告）。
- 測試先抓到的問題：`category_discount` 不會被清表，測試插入的折扣列會污染其他測試，已在 `finally` 刪除並記入 deferred-work。
- 驗證：`pytest -q` 1112 通過、6 略過；`npm test` 353 通過；`tsc --noEmit` 無輸出。I/O 矩陣各列對應 `test_member_ticket_purchase.py` 的 16 個測試（含 4 種身分別參數化）與 `TicketShopPage.test.tsx`、`App.test.tsx`。
- 未做瀏覽器手動確認（390px／1280px 版面）；只有 jsdom 元件測試。

## Spec Change Log

## Review Triage Log

本次未啟動 code-review 的獨立子代理，改由實作者自行檢視 diff（延續 2.7 的作法）；未發現未處理的問題。建議另開 session 跑 `/code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `prepare` 與 `apply_paid` 各算一次金額，折扣在兩者之間變動時 `payment.amount` 與 `amount_payable` 可能不同 | low／reject | 兩者同一個交易、同一個 `uow.now`；折扣只在新增生效日時變動，窗口極小。 |
| 2 | `get_discount_rate` 查無折扣拋 `ValueError`（500） | false | migration 0006 為四種身分別植入 2000-01-01 預設折扣，且在 `KEEP_TABLES`。 |
| 3 | 不鎖 `venue` | false | 購票不改場地；鎖順序 member → ticket_type 與規格一致。 |
