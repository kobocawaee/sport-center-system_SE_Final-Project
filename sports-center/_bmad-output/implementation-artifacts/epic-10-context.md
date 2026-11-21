# Epic 10 Context: 整體驗收與規則覆蓋

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

讓團隊能在畫面上走完主要 Demo 流程（A、B、C），並有 R1～R16 每條規則的自動化測試對照表，以及瀏覽器相容性與效能驗收。Epic 10 不新增 FR，只驗收 Epic 1～9 已完成的功能。

## Stories

- Story 10.1: 流程 A 驗收（註冊 → 身分別 → 預約 → 付款 → 點交）
- Story 10.2: 流程 B 驗收（購買計次卡 → 刷卡入場 → 刷卡離場）
- Story 10.3: 流程 C 驗收（報名 → 候補 → 取消遞補 → 缺席停權 → 退費）
- Story 10.4: R 規則覆蓋對照表、跨瀏覽器與效能驗收

## Requirements & Constraints

- 端到端測試只經 HTTP 與 dev 時鐘操作，不直接寫 SQL；前置僅 `create-admin` 與 `seed-demo`。
- 示範腳本放 `docs/demo/`，逐步寫明帳號、畫面、預期金額與時間快轉時機；Chrome、Edge 各由人實跑並記錄於檢核表。
- 不改業務邏輯；走流程發現 bug 時先回報。

## Technical Decisions

- 時間只經 Clock；測試用 dev 時鐘設定時間並觸發 tick，結束後須重設。
- 測試連真 PostgreSQL，測試以 marker 分類。
- seed-demo 只能新增且可重複執行，不改既有示範資料的值。
