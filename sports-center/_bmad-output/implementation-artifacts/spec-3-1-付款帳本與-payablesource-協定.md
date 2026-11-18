---
title: '3-1 付款帳本與 PayableSource 協定'
type: 'feature'
created: '2026-11-13'
baseline_commit: '11775d14f0b923492dfda12a460626cce4be59fa'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 場地預約、會員票券、課程報名都要付款，但目前沒有唯一的付款寫入點，也沒有不可竄改的付款紀錄。

**Approach:** 新增 `payments` 模組：Alembic 建 `payment` 帳本（約束與 trigger 見下）、`PayableSource` 協定與 registry、`pay(uow, …)` 核心；`refund(...)` 只保留簽章並拋 `NotImplementedError`（Story 6.1 實作）。僅後端，無 API、無前端（Story 3.2）。

## Boundaries & Constraints

**Always:**
- 欄位：`member_id`、`source_type`、`source_id`、`amount`、`type`、`method`、`staff_id`、`idempotency_key`（可空）、`created_at`。`source_type ∈ {reservation, member_ticket, enrollment}`、`type ∈ {payment, refund}`、`method ∈ {online_sim, counter}`（列舉 CHECK）。
- 約束：`amount > 0`；`(type='payment') = (idempotency_key IS NOT NULL)`；`type<>'payment' OR method<>'counter' OR staff_id IS NOT NULL`；partial unique `(source_type, source_id) WHERE type='payment'`；partial unique `(member_id, idempotency_key) WHERE idempotency_key IS NOT NULL`；trigger 拒絕 UPDATE／DELETE；索引 `(member_id, created_at)`、`(source_type, source_id)`。
- `PayableSource` 三方法收 `uow`：`prepare`（唯讀，回會員、金額、項目名稱）、`apply_paid`（回 `source_id`）、`apply_refunded`。registry 以 `source_type` 註冊；未註冊的 `source_type` 拋 `DomainError("NOT_FOUND")`。
- `pay(uow, payer, source_type, target, method, idempotency_key)`：不開交易、不 commit；同一交易內先 `apply_paid` 再 INSERT；`created_at` 取 `uow.now`。`apply_paid` 丟 `DomainError` 則整筆回滾。`online_sim` 時 `staff_id` 為空且做本人檢查（他人 404）；`counter` 時 `staff_id`＝員工 id。
- `payment` 的 INSERT 只出現在 `payments` 模組；`payments` 不得 import `booking`／`access`／`courses`（守門測試）。
- 錯誤碼 `ALREADY_PAID`（409）於 `payments/errors.py` 註冊並在 `app/main.py` 匯入；`pay` 遇 `(source_type, source_id)` 唯一衝突時轉成此碼。

**Never:**
- 不新增 API 路由、權限鍵、前端檔案；不改 `schema.d.ts`；不改 Epic 1／2 既有程式（`app/main.py` 僅加匯入一行）。
- 不實作 `refund`、不實作冪等回放（Story 3.2）、不實作真實來源（Epic 4、5、8）。
- 測試用 `FakeSource` 只放在 `tests/`，不進 `app/`。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 線上付款成功 | `FakeSource.prepare` 金額 500、`online_sim` | `apply_paid` 一次；新增一列 `type=payment`、`amount=500`、`source_id`＝回傳值、`staff_id` 空 | N/A |
| 櫃台代付 | 員工 `counter` | `staff_id`＝員工 id | 缺 `staff_id` 由 CHECK 拒絕 |
| 來源拒絕 | `apply_paid` 丟 `DomainError` | 例外原樣拋出；`payment` 無新增、來源狀態不變 | 整筆回滾 |
| 重複付款 | 同 `(source_type, source_id)` 已有 payment 列 | 拋 `ALREADY_PAID` | SQL 層唯一索引拒絕 |
| 篡改 | SQL UPDATE／DELETE | trigger 拒絕、列不變 | N/A |
| 非法資料 | `amount≤0`；payment 無 key；refund 有 key | CHECK 拒絕 | N/A |
| refund | 任意呼叫 | `NotImplementedError` | N/A |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0007_notification.py` -- 最新 revision（`0007`）；新 migration 為 `0008`，手寫、含 downgrade（連 trigger function 一併刪）。
- `backend/app/modules/identity/{errors,notification_repository}.py` -- 模組檔案配置與「raw SQL＋`text()`、不 commit」範式。
- `backend/app/platform/{uow,errors,ownership,auth}.py` -- `UnitOfWork`（`uow.session`、`uow.now`）、`DomainError`／`register_errors`、`ensure_self`（他人 404）、`Principal(kind,id,role)`。
- `backend/app/main.py` -- 加 `from app.modules.payments import errors as _payments_errors  # noqa: F401`。
- `backend/tests/unit/test_notification_guard.py` -- 守門測試寫法（regex 掃 `app/`，附能抓到違規的自我驗證）；`payment` INSERT 與 import 守門比照。
- `backend/tests/conftest.py` -- `db_session`／`migrated_engine`／`truncate_business_tables`；`KEEP_TABLES` 不需改（`payment` 應被清空）。
- `backend/tests/integration/test_migrations.py` -- 往返測試，新 migration 須通過。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0008_payment.py` -- 建 `payment` 表、CHECK、兩個 partial unique、索引、拒絕 UPDATE／DELETE 的 trigger；downgrade 全部移除 -- 帳本不可竄改（NFR-7）
- [x] `backend/app/modules/payments/{__init__,errors,source,repository,service}.py` -- `PayableSource` 協定＋registry（`source.py`）；INSERT（`repository.py`）；`pay`／`refund`（`service.py`）；`ALREADY_PAID`（`errors.py`）
- [x] `backend/app/main.py` -- 匯入 `payments.errors`
- [x] `backend/tests/integration/test_payment_ledger.py` -- 依 I/O 矩陣與下列 AC 測 DB 約束與 `pay`，內含 `FakeSource`
- [x] `backend/tests/unit/test_payment_guard.py` -- `payment` INSERT 只在 payments、payments 不 import booking／access／courses、掃描函式自我驗證

**Acceptance Criteria:**
- Given 註冊 `FakeSource`（金額 500），when 會員 `pay(online_sim)`，then 同交易內 `apply_paid` 一次、`payment` 新增一列
- Given `payment` 已有一列，when SQL UPDATE 或 DELETE，then trigger 拒絕、列不變
- Given 同來源已有 `type=payment`，when 再寫第二筆 payment，then 唯一索引拒絕；寫 `type=refund`（key 為 NULL）不被擋
- Given `payments` 原始碼，when 掃描 import，then 無 booking／access／courses
- Given `uv`/容器內執行 `alembic upgrade head`／`downgrade -1`，then 皆成功且無殘留物件

## Implementation Notes

## Spec Change Log

- 2026-11-16（Story 6.1 修改協定）：`PayableSource` 新增第四個方法 `lock_for_refund(uow, source_id) -> int`（回傳 member_id；找不到來源拋 `DomainError("NOT_FOUND")`）。原因：`payments` 不得 import booking／access，無法自行鎖來源列；而退款需先依鎖順序（member → 來源列 → payment）鎖定來源，再加總付款／退款，並行退款才會排隊而不超退。`refund` 簽章由 `-> None` 改為回傳退款列 id，並已實作（原為 `NotImplementedError`）。測試用 FakeSource 一併補上此方法。
- 2026-11-16（Story 6.2 修改協定）：`PayableSource` 新增第五個方法 `refund_preview(uow, payer, source_id) -> RefundPreview`（唯讀；`RefundPreview` 為新 dataclass：`member_id`、`item_name`、`paid_amount`、`refundable_amount`、`basis`、`refund_deadline`；來源不存在拋 `DomainError("NOT_FOUND")`，不寫入任何資料、不鎖列；會員身分的 `payer` 試算他人的來源也拋 `NOT_FOUND`，且須先於任何「不可取消／退費」的判斷，不洩漏他人狀態，比照 `prepare`；員工身分不做本人檢查，權限由呼叫端負責）。`payer` 參數是 6.2 code review（P1）補上的：原簽章 `refund_preview(uow, source_id)` 先判斷可否取消才檢查本人，會員查他人預約會得到 422 而非 404。原因：`GET /payments/refund-preview` 放在 payments，而 payments 不得 import booking／access，無法自行讀預約的使用日與金額，須由來源實作試算。`ReservationSource` 於 6.2 實作；`MemberTicketSource.refund_preview` 先 `raise NotImplementedError("Story 6.3 實作")`（端點目前只接受 `source_type=reservation`）。測試用 FakeSource 一併補上此方法。
- 2026-11-16（Story 6.3 修改協定）：`PayableSource` 新增第六個方法 `request_refund(uow, payer, source_id) -> RefundResult`（`RefundResult` 為新 dataclass：`refund_id`（金額為 0 時為 None）、`refund_amount`；順序：本人檢查（會員非本人拋 `NOT_FOUND`，先於任何資格判斷）→ 鎖來源（member → 來源列）→ 鎖後重讀資格 → 算金額 → 金額 > 0 才呼叫 `refund`，為 0 則直接 `apply_refunded`）。同時 `RefundPreview` 新增可為 None 的 `remaining_uses`、`total_uses`、`fee_rate`（計次卡的計算方式）。原因：`POST /payments/refund` 放在 payments，而 payments 不得 import access，無法自行鎖票、讀有效狀態與在場紀錄、算金額，須由來源實作。`MemberTicketSource` 於 6.3 實作 `refund_preview` 與 `request_refund`；`ReservationSource.request_refund` 拋 `VALIDATION_ERROR`（預約退款走 6.2 取消預約，service 層已先擋）。測試用 FakeSource 一併補上此方法。

## Review Triage Log

| 發現 | 判定 | 處置 |
|---|---|---|
| counter 可被會員呼叫而跳過本人檢查；未知 method 落到 counter 分支 | high（三位審查者皆提） | patch：非 staff 回 FORBIDDEN、未知 method 回 VALIDATION_ERROR，並加測試 |
| apply_paid 在 savepoint 外，ALREADY_PAID 後副作用靠呼叫端回滾 | medium | patch：apply_paid 與 INSERT 同一 savepoint；加「來源寫 DB」的回滾測試 |
| 以字串比對偵測唯一索引 | low | patch：改用 diag.constraint_name |
| refund 缺註解與回傳註記 | low | patch：加 docstring 與 -> None |
| uq_payment_member_key 衝突為裸 IntegrityError、key 未驗證 | medium | defer：冪等回放屬 Story 3.2，已寫入 deferred-work.md |
| 並發測試缺 | low | 拒絕：Story 3.2 AC 要求並發測試 |
| TRUNCATE 不被 trigger 擋 | false | 測試清表需要 TRUNCATE；屬資料庫權限層面，非本 Story 範圍 |
| 守門 regex 較窄、registry 可覆寫、amount 未預檢、索引重複、spec 帳務 | low | 拒絕：無具體傷害，或修法需編輯 spec |

## Design Notes

`apply_paid` 由來源決定 `source_id`（例如建立票券後回傳其 id），故 `ALREADY_PAID` 僅在來源自身沒擋下時由唯一索引兜底；`pay` 以 `begin_nested()` 包 INSERT 並捕捉 `IntegrityError`，避免污染外層交易後才轉碼。金額型別用整數（新台幣元）。

簽章草案：

```python
@dataclass(frozen=True)
class Prepared: member_id: int; amount: int; item_name: str
class PayableSource(Protocol):
    def prepare(self, uow, payer, target) -> Prepared: ...
    def apply_paid(self, uow, payer, target, method) -> int: ...
    def apply_refunded(self, uow, source_id: int, amount: int) -> None: ...
def refund(uow, actor, source_type, source_id, amount): raise NotImplementedError
```

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過
- `docker compose exec api alembic downgrade -1 && docker compose exec api alembic upgrade head` -- expected: 成功
