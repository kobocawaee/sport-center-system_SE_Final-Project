# Epic 4 Context: 場地預約（booking）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

系統管理員與營運主管維護場地與價格；會員查空檔、依身分別折扣預約場地並付款，逾時自動釋出；工作人員完成場地點交；100 人搶同一時段只有 1 人成功。Story 4.1 完成後 Epic 5 即可開工（入場制場地也在 `venue` 表）。

## Stories

- Story 4.1: 維護場地（done）
- Story 4.2: 時段類型與計價（純函式）
- Story 4.3: 價格規則與身分別折扣維護
- Story 4.4: 查詢場地空檔
- Story 4.5: 預約場地（規則檢查鏈）
- Story 4.6: 每日預約上限（R10）
- Story 4.7: 預約付款並確認
- Story 4.8: 待繳費逾時自動取消
- Story 4.9: 場地點交
- Story 4.10: 查詢場地預約紀錄
- Story 4.11: 預約並行正確性（R8）

## Requirements & Constraints

- 計價：時段類型週六日＝假日、其餘＝平日，國定假日不特別處理；價格規則取「使用日已生效最晚」，折扣取「建立交易當天已生效最晚」。
- 實付金額＝各時段價格先加總，再乘折扣，四捨五入一次（half-up）；金額為整數，折扣不疊加（每位會員同時只有一個有效身分別）。
- 預約窗口、每日上限（依場地類型合計）、繳費期限等數字一律從規則參數讀取，不寫死。
- 場地類型比對須經 `venues` 模組的正規化（去空白、NFKC、不分大小寫），不可自行比對。
- 預約占用時段靠資料庫 EXCLUDE 約束，並行搶同一時段只有一人成功。

## Technical Decisions

- 計價唯一入口為純函式模組 `domain/pricing.py`：無 I/O、不 import DB 或 clock、不用 `float` 算金額（守門測試掃描）；金額寫入交易列的 `amount_payable`。
- 場地預約是第一個真實 `PayableSource`，須遵守 payments 的協定；已付款來源的 `prepare` 行為建議拋 `ALREADY_PAID`。
- 錯誤一律 `DomainError`，於模組 `errors.py` 註冊；時間只經 `Clock.now()`。

## Cross-Story Dependencies

- 4.2 的計價函式由 4.3（價格規則、折扣維護）、4.4（空檔顯示實付金額）、4.5（建立預約）、Epic 5（購票）、Epic 8（課程報名）共用。
- 4.5～4.8 與時間有關；開發用時間控制面板建議於 4.5 前處理（見 deferred-work）。
- 4.1 的場地狀態切換對既有預約的處理由 Story 6.4 完成。
