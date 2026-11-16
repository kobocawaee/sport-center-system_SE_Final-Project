---
title: '6-1 退款核心與退款紀錄'
type: 'feature'
created: '2026-11-16'
baseline_commit: 'b13842c9293d7917d6406a45409e5a7b85a20958'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-6-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `payments.refund` 與兩個來源的 `apply_refunded` 仍是 `NotImplementedError`（Story 3.1 留下的空殼），無法退款。

**Approach:** 實作 `refund`：先經 `PayableSource.lock_for_refund` 依鎖順序鎖來源，再加總付款／退款、檢查上限、在同一 savepoint 內 INSERT `type='refund'` 列並呼叫 `apply_refunded`。僅後端，無 API、無前端、無 migration。

## Boundaries & Constraints

**Always:**
- `refund` 第一參數 `uow`，不開交易、不 commit；`created_at` 用 `uow.now`；回傳退款列 id。
- 順序：`amount <= 0` 回 422（先於任何 DB 存取）→ `get_source(source_type).lock_for_refund(uow, source_id)`（回 `member_id`；找不到拋 `DomainError("NOT_FOUND")`）→ 加總該來源 payment／refund → 無 `type='payment'` 列回 `NO_PAYMENT_TO_REFUND` → 已退＋本次 > 付款合計回 `REFUND_EXCEEDS_PAYMENT`（不新增列）→ savepoint 內 INSERT ＋ `apply_refunded`。
- 退款列：`member_id`、`source_type`、`source_id`、`method` 取自原付款列；`idempotency_key` NULL；`actor.kind=='staff'` 記 `staff_id`，否則 NULL。
- 鎖順序 member → 來源列 → payment。`ReservationSource.lock_for_refund`：member → venue → reservation（比照 `_lock_and_load`，不做 payer 本人檢查，權限由 6.2、6.3 呼叫端負責）；`MemberTicketSource.lock_for_refund`：member → member_ticket。
- `ReservationSource.apply_refunded` 不改預約狀態，只確認預約存在（取消由 6.2、6.4 在 `refund` 前完成），docstring 寫明分工。`MemberTicketSource.apply_refunded` 把 `member_ticket.status` 改為 `refunded`；已是 `refunded` 時不丟錯、維持原狀（資格檢查與試算屬 6.3）。人已核准：`INVALID_REFUND_AMOUNT`（422）。
- 錯誤碼登記在 `payments/errors.py`，HTTP 422、繁體中文訊息：`NO_PAYMENT_TO_REFUND`、`REFUND_EXCEEDS_PAYMENT`、`INVALID_REFUND_AMOUNT`（見 Design Notes）。
- 修改 Story 3.1 的 `PayableSource` 協定（新增 `lock_for_refund`），並於 `spec-3-1` 的 Spec Change Log 記錄改了什麼、為什麼；測試用 FakeSource 一併補上。

**Never:**
- 不新增 API 端點、前端、migration、套件、權限鍵；不改 Epic 1 程式；不寫 `domain/refund.py`；不實作預約取消、票券資格檢查（6.2、6.3）。
- `payments` 不 import booking／access／courses。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 部分退款 | 付款 500 `online_sim`，退 200 | 新增 refund 列 200，來源欄位與 method 同原付款，key NULL；原付款列不變 | N/A |
| 退到上限／超過 | 已退 200：再退 300／再退 301 | 300 成功（合計 500）；301 失敗不新增列 | 422 `REFUND_EXCEEDS_PAYMENT` |
| 無付款 | 來源存在但無 payment 列 | 不新增列 | 422 `NO_PAYMENT_TO_REFUND` |
| 員工代辦 | staff actor／member actor | `staff_id`＝員工／NULL | N/A |
| 來源拒絕 | `apply_refunded` 拋 DomainError | 例外原樣拋出，refund 列與來源變更一併回滾 | 同來源錯誤碼 |
| 票券已是 refunded | 票券 `status` 已為 `refunded`，再退（例如退 200 後再退 300） | `apply_refunded` 不丟錯、維持 `refunded`；refund 列照常新增（資格檢查屬 6.3） | N/A |
| 金額非法 | 0、負數 | 不新增列、不鎖 | 422 `INVALID_REFUND_AMOUNT` |
| 來源不存在 | `lock_for_refund` 找不到／未註冊 source_type | 不新增列 | 404 `NOT_FOUND` |
| 並行 | 多執行緒同時對同來源各退剩餘全額 | 恰一個成功，退款合計 ≤ 付款合計 | 其餘 `REFUND_EXCEEDS_PAYMENT` |

</frozen-after-approval>

## Code Map

- `backend/app/modules/payments/service.py` -- `refund` 空殼（約第 85 行），改為實作；保留 `pay` 的 `begin_nested` 寫法。
- `backend/app/modules/payments/source.py` -- `PayableSource` 協定加 `lock_for_refund(uow, source_id) -> int`。
- `backend/app/modules/payments/repository.py` -- 新增 `refund_totals(session, source_type, source_id)`（付款合計、退款合計、付款列的 member_id／method）；INSERT 沿用 `insert_payment`。
- `backend/app/modules/payments/errors.py` -- 加三個 422 錯誤碼。
- `backend/app/modules/booking/payable.py` -- `lock_for_refund`（member → venue → reservation）、`apply_refunded`；沿用 `_lock_and_load` 的鎖法（該函式含 payer 檢查，另抽共用或寫小函式，不改既有行為）。
- `backend/app/modules/access/payable.py`、`access/repository.py` -- `lock_for_refund`（member → member_ticket）、`apply_refunded`；repository 加取票主人與改 `refunded` 的函式（`status IN ('active','refunded')` CHECK 已存在）。
- `backend/tests/integration/test_payment_ledger.py` -- 換掉 `test_refund_未實作`；`FakeSource` 補 `lock_for_refund`。`tests/integration/test_payment_api.py`、`tests/concurrency/test_payment_race.py` 的 FakeSource 同補。
- `backend/tests/concurrency/test_entry_race.py` -- 並行測試寫法範本；`pyproject.toml` markers 登記新 marker。
- `backend/tests/unit/test_payment_guard.py` -- 守門（payment INSERT 只在 payments），不需改。
- `_bmad-output/implementation-artifacts/spec-3-1-付款帳本與-payablesource-協定.md` -- Spec Change Log 補記協定變更。

## Tasks & Acceptance

**Execution:**
- [x] `payments/source.py`、`payments/errors.py`、`payments/repository.py`、`payments/service.py` -- 協定加方法、三個錯誤碼、加總查詢、實作 `refund` -- AD-6、NFR-7
- [x] `booking/payable.py` -- `lock_for_refund`、`apply_refunded`（只確認存在，docstring 寫分工）-- 決定 1、2
- [x] `access/payable.py`、`access/repository.py` -- `lock_for_refund`、`apply_refunded`（改 `refunded`）-- 決定 1、2
- [x] `spec-3-1-…md` -- Spec Change Log 記錄協定新增 `lock_for_refund` 與原因 -- 使用者要求
- [x] `tests/integration/test_payment_ledger.py` -- 7 條 AC 整合測試：AC1、AC2 用真實 `ReservationSource`（confirmed 預約＋payment）與 `MemberTicketSource`（active 票券＋payment）；AC3、AC5、AC6、AC7 以 FakeSource 或真實來源；補「他人／不存在來源 NOT_FOUND」「apply_refunded 失敗時 refund 列與來源改動皆回滾（用會寫 DB 的來源）」「票券退款後 status=refunded」「預約退款後狀態不變」
- [x] `tests/concurrency/test_payment_refund_race.py`、`pyproject.toml` -- 並行測試（Barrier、FixedClock、加大連線池、報告表、登記 marker）：真實預約與真實票券各一情境，多執行緒各以 `open_uow` 呼叫 `refund` 退剩餘全額，恰一成功、退款合計 ≤ 付款合計、無死結 -- AC4
- [x] 變異驗證 -- 暫時拿掉 `lock_for_refund` 的鎖，確認並行測試失敗後還原，結果寫入回報

**Acceptance Criteria:**
- Given 付款 500 `online_sim`，when 退 200，then 新增 refund 列（來源與 method 同原付款、key NULL）且原付款列不變
- Given 已退 200，when 再退 300／301，then 300 成功、301 回 `REFUND_EXCEEDS_PAYMENT` 且無新增列
- Given 來源無 payment 列，when `refund`，then `NO_PAYMENT_TO_REFUND`
- Given 兩個以上執行緒同時退剩餘全額，when 並行，then 恰一個成功、合計 ≤ 付款合計
- Given 員工／會員本人退款，then `staff_id` 為員工／NULL
- Given `apply_refunded` 拋 DomainError，then 整筆回滾、payment 無新增
- Given 金額 0 或負數，then 422、不新增列
- 完整 `docker compose exec api pytest -q` 全數通過；`test_payment_guard`、權限矩陣、migration 往返不受影響

## Implementation Notes

- 2026-11-16 實作完成（直接實作，未派子代理；審查由人另跑 `/bmad-code-review`）。完整 `docker compose exec api pytest -q`：1340 通過、0 失敗。
- 改動：`payments/{source,errors,repository,service}.py`（協定加 `lock_for_refund`、三個 422 錯誤碼、`refund_totals`、實作 `refund`，回傳退款列 id）；`booking/payable.py`、`access/{payable,repository}.py`（`lock_for_refund`、`apply_refunded`）；`pyproject.toml` 登記 `R6` marker；`spec-3-1` Spec Change Log 記錄協定變更。
- 人核准的決定：新增 `INVALID_REFUND_AMOUNT`（422，因既有 `VALIDATION_ERROR` 為 400）；票券已是 `refunded` 時 `apply_refunded` 不丟錯、維持 `refunded`（資格檢查屬 6.3）。
- 多加的並行情境（spec 未要求）：「20 個執行緒各退 100，恰 5 個成功、其餘 `REFUND_EXCEEDS_PAYMENT`、退款合計＝付款合計」，預約與票券各一；用來驗證部分退款的合計上限，而不只是「各退全額恰一成功」。
- 變異驗證：暫時拿掉 `ReservationSource.lock_for_refund`（member／venue／reservation 三道鎖）與 `MemberTicketSource.lock_for_refund`（member／member_ticket 兩道鎖）的 `FOR UPDATE`，`test_payment_refund_race.py` 4 個測試全部失敗（各退全額與各退 100 兩種情境，預約與票券皆然）；還原後 4 個全過，並以 grep 確認鎖已回復。
- 測試用 FakeSource（`test_payment_ledger.py`、`test_payment_api.py`、`test_payment_race.py`）已補 `lock_for_refund`。未新增 API、migration、套件、權限鍵，未改前端。

## Spec Change Log

## Review Triage Log

## Design Notes

- **第三個錯誤碼**：AC 要求金額 ≤ 0 回 422，但既有 `VALIDATION_ERROR` 是 400，不能沿用；故多登記 `INVALID_REFUND_AMOUNT`（422）。不依賴 DB CHECK 的 IntegrityError。
- **為何要 `lock_for_refund`**：讀committed 下，同來源並行退款若不先序列化，兩者會讀到相同的已退合計而一起通過；先鎖來源列（持有到交易結束）後，後者的加總查詢才看得到前者已提交的退款列。
- **預約不可退的邊界**：`ReservationSource.apply_refunded` 不檢查預約狀態；呼叫端（6.2、6.4）負責先取消並確認狀態。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過（約 6～7 分鐘；api 容器不可是 demo 模式）
- `docker compose exec api pytest -q tests/concurrency/test_payment_refund_race.py` -- expected: 通過並印出報告表

### Review Findings

（`/bmad-code-review`，2026-11-16，基準 b13842c；Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor 四層。）

- [x] [Review][Decision] `lock_for_refund` 回傳的 `member_id` 不與付款列比對 — 決定 (a)：維持現狀；目前每來源只能付款一次，付款人必等於來源擁有者。
- [x] [Review][Patch] AC7 測試沒有釘住「金額檢查先於 `lock_for_refund`」 [backend/tests/integration/test_payment_ledger.py] — 新增 `test_金額無效_先於任何來源存取_不鎖`；變異驗證：把金額檢查挪到 `lock_for_refund` 之後，新測試 2 個失敗，還原後通過。
- [x] [Review][Defer] 部分退款把整張票券標為 `refunded` [backend/app/modules/access/repository.py] — deferred：Story 6.3。
- [x] [Review][Defer] 退款列無重送防護（`idempotency_key` NULL） [backend/app/modules/payments/service.py] — deferred：Story 6.2、6.3 的退款 API。
- [x] [Review][Defer] `refund_totals` 的 `max(member_id)`／`max(method)` 在多筆付款列時取任意值 [backend/app/modules/payments/repository.py] — deferred：目前 `ALREADY_PAID` 擋住，到不了。
- [x] [Review][Defer] `refund` 呼叫前不得已持有 member 以外的鎖 [backend/app/modules/payments/service.py] — deferred：Story 6.2、6.4 的 spec 須註明。
- [x] [Review][Defer] 跨流程並行測試：取消預約退款 vs 付款 — deferred：Story 6.2。
- [x] [Review][Defer] 跨流程並行測試：票券退費 vs 入場／離場 — deferred：Story 6.3。

**Rejected：**
- 預約狀態不檢查 — 已同意，由 6.2、6.4 負責取消。
- `amount` 型別守衛（None／bool／float） — low，呼叫端由 pydantic 驗證，加守衛是多餘分支。
- fixture 清理不完整 — false：autouse `_cleanup` 清 `reservation`、`_cleanup_real` 清 `member_ticket`。
- 匯入私有 `_REGISTRY` — 既有 `test_pricing.py` 同樣做法，非本張新增。
- 並行測試 `record(...)` 數字寫死 — false：之前已有 `assert Counter(results) == {...}`。
- 報告標頭 R8 與新 marker R6 — low，呈現問題。
- 「各退 100」情境 — 已同意。
- AC3 測試 `LIMIT 1` 無 ORDER BY、多餘 INSERT — low，能跑，改動屬重構。
- AC2 的 301 只測預約 — low，1 元邊界兩種來源都有測，抓得到 `>` 與 `>=`。
