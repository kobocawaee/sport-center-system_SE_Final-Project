# Epic 6 Context: 取消與退費（refunds）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

會員或工作人員能取消場地預約、申請會員票券退費，系統依規則算出退款並以不可改寫的退款紀錄保存；場地停用時自動取消受影響預約並全額退款。本 Epic 依賴 Epic 2～5（會員、付款帳本、預約、票券）。

## Stories

- Story 6.1: 退款核心與退款紀錄
- Story 6.2: 取消場地預約與退費
- Story 6.3: 會員票券退費
- Story 6.4: 場地停用時取消既有場地預約

## Requirements & Constraints

- 退款一律以「新增 `type='refund'` 的 payment 列」完成，原付款列不可改；同一來源退款合計不得超過付款合計。
- 退款列的來源欄位與付款方式沿用原付款；工作人員代辦記 `staff_id`，會員本人為空（可追溯）。
- 退費規則數字（期限天數、手續費比例）從規則參數讀取，不寫死；退費試算為純函式（`domain/refund.py`），由 6.2、6.3 實作。
- 場地預約：使用日前一天結束前全額退、當天不退；場地停用取消不受此限。票券：計次卡依剩餘次數與手續費比例，單次票與月票未入場過全額退；只有「有效」票可退。

## Technical Decisions

- `payments.refund(uow, actor, source_type, source_id, amount)` 是唯一退款寫入點；退款後呼叫來源的 `apply_refunded`。取消預約的狀態變更由 6.2、6.4 在呼叫 `refund` 前完成。
- 鎖順序：member → 來源列 → payment（預約為 member → venue → reservation）。`payments` 不得 import booking／access／courses，故由來源協定提供 `lock_for_refund`。
- 被跨模組呼叫的函式收 `uow`，不開交易、不 commit；錯誤一律 `DomainError`。有效票券判定只用 `member_ticket_effective` / `effective_status`。
- 並行測試照 `test_entry_race.py` 寫法，完成後做變異驗證。

## Cross-Story Dependencies

- 6.2、6.3 呼叫 6.1 的 `refund`，並共用 `GET /payments/refund-preview`（6.2 新增）。
- 6.4 呼叫 6.1 全額退款，並依 Story 2.9 的 payload 表發站內通知。
- 退費後票券為 `refunded`；離場加扣不看狀態（deferred-work 已記，6.3 要決定）。
