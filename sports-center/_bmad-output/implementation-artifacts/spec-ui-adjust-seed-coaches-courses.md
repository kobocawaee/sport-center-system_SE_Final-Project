---
title: 'seed-demo 新增教練與示範課程，首頁課程宣傳與登入頁示範帳號對齊'
type: 'feature'
created: '2026-11-23'
status: 'in-progress'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** seed-demo 只有一位示範教練、沒有課程；首頁課程卡是寫死的示意內容（價格、名額、時段與資料庫不符）；登入頁示範帳號清單缺新教練與長者會員。

**Approach:** seed-demo 追加 3 位教練與 4 門課程（每門一堂，取執行當下隔天起第一個符合每週時段的日子，符合教室開放時間、同教室同教練不重疊、不與流程 C 衝突，以課程名稱冪等）；首頁課程卡改為同 4 門（NT$ 200／堂、名額 N 人、可單堂報名，桌面 4 欄或 2×2，手機單欄）；登入頁示範帳號依「員工」「會員」分組並涵蓋 seed-demo 全部帳號。

## Boundaries & Constraints

**Always:** 時間只經 `uow.now`、以台北時區計算；不 commit；不改資料表結構；後端 test_cli 驗證登入頁帳號與 seed 一致；登入頁行為不變（只帶帳號、不帶密碼、僅 dev tools 顯示），每列觸控高度 ≥ 44px；完整 `pytest -q` 含 e2e；新測試做變異驗證。

**Never:** 不新增 migration、權限鍵；不改 DESIGN.md、EXPERIENCE.md、epics.md、docs/*.docx、docs/demo/*.md；不改 e2e 預期流程（失敗先回報）；登入頁不放 flow-c、gym 的帳號。

</frozen-after-approval>

## Implementation Notes
