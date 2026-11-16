# Epic 7 Context: 違規與停權（compliance）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

場地預約未到場與課程缺席自動記點，累積達門檻自動停權；會員看得到自己的違規紀錄與停權結束日，員工能在申訴成立時撤銷。讓熱門資源被浪費時有一致、免人工判斷的約束。

## Stories

- Story 7.1: 未到場判定與記點
- Story 7.2: 自動停權與停權檢查
- Story 7.3: 違規紀錄查詢與撤銷
- Story 7.4: 個人頁與會員查詢顯示違規點數與停權

## Requirements & Constraints

- 每次未到場／缺席記 1 點；點數與停權狀態皆為派生值，不存於 member。
- 達門檻（`suspension_threshold`，預設 3）自動停權 `suspension_days`（預設 30）天，兩者讀規則參數，不寫死。
- 停權只限制預約場地與報名課程（含候補）；刷卡入場、取消既有預約或報名、讀通知皆照常。停權前已建立的預約與報名維持有效。
- 逾時未繳費取消與場地停用取消不記違規（R16）。
- 撤銷違規須填原因並記操作員（7.3）。

## Technical Decisions

- 模組 `backend/app/modules/compliance/`，依賴方向 booking → compliance → identity；跨模組只經 `public.py`。
- 被跨模組呼叫的函式第一參數收 `uow`，不開交易；鎖順序 member → venue → 其他列。
- 錯誤只拋 `DomainError`，登記於各模組 `errors.py`；前端依 `code` 分支。
- 通知的 `reason` 等列舉是封閉的，payload 依 spec-2-9 的欄位表。

## UX & Interaction Patterns

- 停權中預約／報名按鈕不停用，按下後依後端 `SUSPENDED` 顯示含結束日的訊息；停權結束日一律完整年份 `YYYY/MM/DD`。
- 個人頁常駐顯示「停權至 ‹日期›」與違規點數（7.4）；入場與取消既有預約不得被畫面誤導成停用。

## Cross-Story Dependencies

- 7.2 的停權判定掛在 7.1 的 `record_violation`；7.3 撤銷後是否取消停權、7.4 顯示點數與停權，皆沿用 7.2 的點數算法。
- Epic 8 的報名與候補須呼叫 compliance 的停權檢查，缺席記點呼叫 `record_violation`。
