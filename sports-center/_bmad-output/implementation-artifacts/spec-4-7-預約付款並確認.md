---
title: 'Story 4.7 預約付款並確認'
type: 'feature'
created: '2026-11-14'
status: 'in-review'
baseline_commit: '287ee432c285d7b6b5fbe48d078e4ea9c18bfae9'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 預約建立後停在 `pending_payment`，沒有任何路徑能付款並確認；場地預約也還不是 `PayableSource`。

**Approach:** booking 實作 `PayableSource(source_type=reservation)`，在 `create_app` 註冊；沿用 Story 3.2 的 `POST /payments`／`PaymentPage`，不新增 API 路由。預約成功卡加「立即付款」。依 `epics.md` Story 4.7。

## Boundaries & Constraints

**Always:**
- `prepare`（唯讀語意）：取預約→會員本人才可（他人 404，且不鎖他人的列）→依序鎖 member → venue → reservation（FOR UPDATE，**鎖順序不可顛倒**，見 deferred-work 與 4.6）→重驗狀態。金額取列上 `amount_payable`，`item_name`＝「場地名 MM/DD HH:MM–HH:MM」（台北時間）。
- 狀態判定：`confirmed`／`in_use`／`completed`／`no_show`→`ALREADY_PAID`（409，符合 3.2 待辦：已付款來源的 prepare 拋 ALREADY_PAID）；`cancelled`→`RESERVATION_NOT_PAYABLE`（422）；`pending_payment` 且 `now >= payment_deadline`→`PAYMENT_DEADLINE_PASSED`（422，剛好等於期限即逾期）。查無→404。
- `apply_paid`：鎖內以 `UPDATE … WHERE status='pending_payment' AND payment_deadline > now` 改 `confirmed`，回傳預約 id；0 列則重驗後拋對應錯誤。付款失敗（outcome=failure）不改任何資料。
- 錯誤碼於 `booking/errors.py` 註冊；前端 `shared/errors.ts` 補中文：`PAYMENT_DEADLINE_PASSED`＝「已超過繳費期限，無法付款」（不聲稱已取消）、`RESERVATION_NOT_PAYABLE`。
- 時間只用 `uow.now`；`payments` 不得 import `booking`（守門測試）。
- 前端：成功卡加「立即付款」連結 → `/pay?source_type=reservation&target={id}&return_to=…`；已逾期（以 server_now 校正的剩餘時間）改顯示「已超過繳費期限，無法付款」並隱藏鈕。`PaymentPage` 對預約付款成功多顯示「預約已確認」。

**Never:**
- 不新增權限鍵、路由、migration；不改 Epic 1 程式、`payments` 的 `pay`／`pay_online` 邏輯；不做 4.8 排程取消、4.10 預約紀錄頁、櫃台代付路由；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 期限前付款 | 本人 pending，NOW 09:59 < 期限 10:00 | `confirmed`；`payment` 一列（金額＝`amount_payable`、`source_type=reservation`、`source_id`＝預約 id） | N/A |
| 剛好到期 | NOW＝期限 | 422 `PAYMENT_DEADLINE_PASSED`；無 `payment`；維持 pending | 回滾 |
| 付款失敗 | outcome=failure | 無 `payment`，維持 pending，可再付 | N/A |
| 已確認再付 | confirmed | 409 `ALREADY_PAID` | 無新列 |
| 已取消 | cancelled | 422 `RESERVATION_NOT_PAYABLE` | 無新列 |
| 他人預約 | 會員 B 付 A 的 | 404 | N/A |
| 折扣事後調整 | 建立後改折扣 | 仍收建立時 `amount_payable` | N/A |

## Open Questions

（無）

</frozen-after-approval>

## Code Map

- `backend/app/modules/payments/source.py` -- `PayableSource`／`Prepared`／`register_source`；不改。
- `backend/app/modules/payments/service.py` -- `pay`（先 `prepare` 再 `apply_paid`，同 savepoint）、`pay_online`（冪等、failure 只 `prepare`）；不改。`_replay` 對已付款來源的 `prepare` 拋錯會讓 item_name 為空字串（3.2 既知，轉記 deferred）。
- `backend/app/modules/booking/payable.py`（新）-- `ReservationSource`；依賴 `identity.public.lock_member`、`venues.public.get_venue(for_update=True)`；SQL 放 `repository.py`（新增 `get_reservation`、`lock_reservation`、`confirm_reservation`）。
- `backend/app/modules/booking/errors.py` -- 加兩個錯誤碼。
- `backend/app/main.py` -- `create_app` 內 `register_source("reservation", ReservationSource())`（測試會 `unregister` 再註冊 FakeSource，故不放 import 期）。
- `frontend/src/features/booking/VenueBookingPage.tsx` -- 成功卡（`done`）加連結；`features/payments/PaymentPage.tsx` -- 預約成功文案；`shared/errors.ts` -- 訊息與建議行。
- 測試參考：`tests/integration/test_reservations.py`（env fixture、FixedClock）、`test_payment_api.py`、`tests/concurrency/test_payment_race.py`、`tests/unit/test_payment_guard.py`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/booking/repository.py` -- 新增三個 SQL 函式 -- 無 commit
- [x] `backend/app/modules/booking/payable.py`、`errors.py`、`app/main.py` -- 來源實作、錯誤碼、啟動註冊
- [x] `backend/tests/integration/test_reservation_payment.py` -- 依 I/O 矩陣，經 `POST /payments`；含 DB 狀態、`payment` 列、他人 404、preview 唯讀
- [x] `backend/tests/concurrency/test_reservation_payment_race.py` -- 同預約並行付款（不同 key）恰一成功、另一 `ALREADY_PAID`；同會員並行「付款＋新預約」皆成功、無死結（鎖順序）
- [x] `frontend`：成功卡、`PaymentPage`、`errors.ts` 及對應測試（`VenueBookingPage.test.tsx`、`PaymentPage.test.tsx`、`errors.test.ts`）
- [x] `_bmad-output/implementation-artifacts/sprint-status.yaml` -- 4-7 改 `review`；`deferred-work.md` 補：4.10 完成後付款返回改指預約分頁；replay item_name

**Acceptance Criteria:**
- Given 預約付款成功，when 查 DB，then `payment` 與預約狀態在同一交易（失敗不留半套）
- Given API 型別未變，when `npm run check:api`，then 無差異
- Given 全套後端／前端測試，when 執行，then 全綠

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

- 付款返回位置：預約列表（4.10）尚不存在，暫以 `return_to=/m/records?tab=payments`，4.10 再改指預約分頁（已列 deferred）。
- 鎖 venue 的理由：與 `create_reservation` 的惰性取消（鎖 venue 後改 reservation）序列化，避免付款與惰性取消同列競爭；順序固定 member → venue → reservation。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠
- `npm run check:api`（在 `frontend/`） -- expected: 無差異

## Implementation Notes（補）

- 後端：`booking/payable.py`（`ReservationSource`）、`repository.py` 三個 SQL 函式、`errors.py` 兩個錯誤碼、`main.py` 於 `create_app` 註冊。`apply_paid` 在 savepoint 內重鎖並重驗，`UPDATE … AND payment_deadline > now` 為最後防線。
- 前端：成功卡「立即付款」（逾期改顯示「已超過繳費期限，無法付款」）、`PaymentPage` 顯示「預約已確認」、`errors.ts` 訊息與建議行。
- 測試：整合 8 項、並行 2 項、前端 3 組新增；前端 305 全綠。後端單元／整合測試需在無 `APP_ENV=demo` 的環境跑（容器預設 demo 會讓設定類測試失敗，與本 Story 無關）。
- 無 migration、API 型別未變。未 commit；獨立 `bmad-code-review` 尚待進行（同 4.5／4.6 慣例，本次未在 session 內啟動審查子代理）。
