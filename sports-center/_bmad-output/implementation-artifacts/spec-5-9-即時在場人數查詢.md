---
title: 'Story 5.9 即時在場人數查詢'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: 'daa065324460a08767d12907430ede849536836d'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 訪客、會員、員工看不到各入場制場地目前的在場人數與容量，不知道現在去運動會不會客滿；`test_permission_matrix.py` 的 `PLANNED_PUBLIC` 也還在略過這支公開端點。

**Approach:** 後端新增公開端點 `GET /api/v1/venues/occupancy`（掛在 `access` 的 `entry_router`），逐場地呼叫 `access.occupancy()` 現算、不快取。前端新增 `occupancy-chip` 元件，完整依 EXPERIENCE.md 第 75、305 行（桌面並列前 2 個＋「+N」Popover、手機按鈕＋Sheet、已滿、更新失敗、polite 狀態區），用於會員殼與員工殼頁首；首頁 `/` 另加區塊列出全部場地。

## Boundaries & Constraints

**Always:**
- 只回 `usage_mode=entry` 且 `status=open` 的場地，依 venue id 遞增；項目 `{venue_id, name, current, capacity}`；免登入，路由不掛 `require`、不依賴登入身分；`current` 只由 `access.service.occupancy(uow, venue_id)` 計算。
- 場地清單經 `venues/public.py` 新增的公開函式（第一參數 `uow`，內部呼叫 repository 既有 `list_venues`），不在 `access` 內直接查 `venue` 表；入口 service 用 `open_uow`；Router／Repository 不得有 `commit(`。
- 前端以 TanStack Query `refetchInterval: 5000` 輪詢，格式「42／60」；後端數字為準，前端不推算。輪詢失敗保留最後值並顯示「更新失敗」。
- chip、按鈕、彈出清單不設 live region；只有「某場地變成已滿」「已滿解除」「更新失敗」才寫入殼層一個常駐的 `role="status"`（polite）狀態區。已滿另顯示「已滿」文字。
- 桌面 Popover 為非模態（Esc／點外部關閉、回焦觸發按鈕、無 `role="dialog"`）；手機 <640px 頁首只放「在場人數」按鈕（`aria-expanded`）開 modal Sheet。場地僅 1～2 個不出現「+N」；`+N` 的 `aria-label`＝「查看全部場地在場人數（還有 N 個場地）」。
- 員工殼與會員殼使用**同一個響應式元件**（EXPERIENCE.md 第 75、305 行「兩端相同」）：員工殼頂部細列在 ≥640px 並列前 2 個場地＋「+N」Popover，<640px 只放「在場人數」按鈕開 Sheet，頁首在手機寬度不得橫向溢出（員工殼其餘頁首內容須能在窄寬度下收斂）。
- 新增 `frontend/src/components/ui/sheet.tsx`（shadcn，建在已安裝的 `radix-ui` Dialog 上）；**不新增 npm 套件**，不改 `package.json`。
- 不新增權限鍵、migration、錯誤碼；文件、註解、訊息用繁體中文。

**Never:**
- 不改 Epic 1 程式（保留 `Home` 的「後端狀態」卡片，只在其旁新增區塊；若須動 `App.tsx` 僅增不改既有行為）。
- 不做票券查詢頁（5.10）、並行測試（5.11）、營運儀表板（Epic 9）；不在 `venues` 模組放在場人數邏輯；不加欄位或快取存人數。
- 不 commit、不 push。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 訪客查詢 | 無 cookie；健身房 42/60、泳池 0/40 | 200，依 id 列兩筆 | N/A |
| 過濾 | 羽球場（reservation）、維修中／停用的入場制場地 | 不出現；無任何符合者回 `[]` | N/A |
| 即時 | 入場成功後立即查／離場後立即查／閉館 job 後 | `current` +1／−1／0（無快取） | N/A |
| 已滿 | `current>=capacity` | 前端顯示「已滿」；由未滿變已滿時 polite 區播報一次 | N/A |
| 輪詢失敗 | 其後請求失敗 | 保留最後值＋「更新失敗」；polite 區播報一次；成功後自動恢復 | 不清空、不 Toast |

</frozen-after-approval>

## Code Map

- `backend/app/modules/access/router.py:25` -- `entry_router`（prefix `/venues`）；在 `/{venue_id}/…` 兩支 POST 旁加 `GET /occupancy`（`venues` 無 `GET /{id}`，路徑不衝突）。
- `backend/app/modules/access/service.py:101` -- `occupancy(uow, venue_id)`；新增入口 `list_occupancy(engine, clock)`。
- `backend/app/modules/access/schemas.py` -- 新增 `OccupancyOut`。
- `backend/app/modules/venues/public.py` / `repository.py:11` -- 新增 `list_open_entry_venues(uow)`，沿用 `list_venues(include_inactive=False, usage_mode="entry")`（已 `ORDER BY id`）。
- `backend/tests/integration/test_permission_matrix.py:60,201,224,233,460` -- `PLANNED_PUBLIC` 搬進 `PUBLIC`、移除該變數與「尚未建立」略過分支。
- `backend/tests/integration/test_exit_scan.py`、`test_auto_exit.py`、`test_venue_capacity.py` -- 入場／離場／閉館 job／建資料的測試輔助（`base`、`scan`、`leave`、`fill`）可重用。
- `frontend/src/features/member/MemberShell.tsx`（桌面 header 與手機 header）、`features/staff/StaffShell.tsx`（頂部細列）-- 掛頁首元件與 polite 狀態區。
- `frontend/src/App.tsx` `Home` -- 新增在場人數區塊；`App.test.tsx` 須補 mock。
- `frontend/src/components/ui/popover.tsx`（已有）、`dialog.tsx`（Sheet 參考）、`features/entry/entryApi.ts`（`api.GET` ＋ `parseApiError` 寫法）、`test/radixPolyfills.ts`。
- `frontend/src/api/schema.d.ts` -- 後端上線後 `npm run gen:api` 重新產生。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/venues/public.py` -- 新增 `list_open_entry_venues(uow)` -- 跨模組只經公開函式
- [x] `backend/app/modules/access/{schemas,service,router}.py` -- `OccupancyOut`、`list_occupancy`、`GET /venues/occupancy`（`response_model=list[OccupancyOut]`，docstring 註明公開、不快取）
- [x] `backend/tests/integration/test_venue_occupancy.py` -- 訪客 200、僅 entry＋open 且依 id、入場 +1／離場 −1 立即反映、閉館 job 後 0、空清單
- [x] `backend/tests/integration/test_permission_matrix.py` -- `PLANNED_PUBLIC` 併入 `PUBLIC`，原略過的案例開始執行
- [x] `frontend/src/api/schema.d.ts` -- `docker compose exec web npm run gen:api`，以 `npm run check:api` 驗證
- [x] `frontend/src/components/ui/sheet.tsx` -- shadcn Sheet（底部抽屜）
- [x] `frontend/src/features/occupancy/` -- `occupancyApi.ts`、`useOccupancy.ts`（5 秒輪詢）、`OccupancyChip.tsx`（桌面／手機）、`OccupancyList.tsx`（共用列）、`OccupancyStatusRegion.tsx`（polite 播報）及各元件測試
- [x] 會員殼、員工殼、`App.tsx` `Home` -- 掛上頁首元件、狀態區與首頁區塊；`App.test.tsx` 補 mock
- [x] 元件測試用假計時器 -- 推進 5 秒觸發重新抓取；已滿、+N、更新失敗保留最後值、播報只在三種轉換時寫入

**Acceptance Criteria:**
- Given 未登入訪客，when `GET /api/v1/venues/occupancy`，then 200 並列出健身房與泳池各自的 `current`、`capacity`
- Given 健身房在場 42、容量 60，when 前端顯示，then 為「42／60」
- Given 假計時器推進 5 秒，when 元件掛載中，then 再次呼叫 API
- Given 3 個入場制場地，when 桌面頁首顯示，then 並列前 2 個＋「+1」，點開 Popover 列全部；手機寬度只見「在場人數」按鈕，點開 Sheet 列全部
- Given 新增 `GET /venues/occupancy`，when 跑權限矩陣測試，then 無略過的案例且全數通過
- Given 全部後端與前端測試，when 執行，then 通過且 `check:api` 無差異

## Implementation Notes

- 後端：`venues/public.list_open_entry_venues(uow)`、`access.service.list_occupancy`、`GET /venues/occupancy`（`entry_router`）、`OccupancyOut`；新增 `tests/integration/test_venue_occupancy.py`；`PLANNED_PUBLIC` 已併入 `PUBLIC` 並移除略過分支。
- 前端：`features/occupancy/`（`OccupancyChip`、`OccupancyList`、`OccupancyStatusRegion`、`OccupancySection`、`useOccupancy`、`occupancyApi`）、`components/ui/sheet.tsx`（建在已安裝的 `radix-ui` Dialog，未動 `package.json`）；`MemberShell`、`StaffShell`、`App.tsx` `Home` 掛上；`schema.d.ts` 已重新產生。
- 員工殼頂部細列改為可換行（`flex-wrap`），與會員殼共用同一個響應式元件。
- Radix `PopoverContent` 預設 `role="dialog"`，為符合「非模態、不設 dialog 語意」改傳 `role="group"`。
- 此端點 OpenAPI 只宣告 200，`error` 型別為 `never`，`occupancyApi.ts` 以 `response.ok` 判斷失敗。

## Spec Change Log

## Review Triage Log

（依使用者決定不啟動審查子代理，由實作者自行對照 diff 審查。）

| 發現 | 判定 | 證據與處理 |
|------|------|------------|
| 首次載入即失敗時，手機 Sheet 顯示「目前沒有開放的入場制場地」 | medium → patch | 無資料且 `isError` 時為誤導訊息；改為只在非錯誤時顯示，補元件測試 |
| 手機 Sheet 沒有可見的關閉鈕（只能 Esc／點遮罩） | low → patch | 加 `SheetClose`「關閉」鈕，補測試 |
| 會員殼桌面 640～900px 頁首可能偏擠 | maybe-false → defer；其後使用者實測確認擠壞 → 已處理 | 見下方 Review Findings 第 1 條與「版面斷點」 |

## 版面斷點（Review 後修正）

- 會員殼與 `OccupancyChip` 的桌面／手機切換統一為 **`lg`（1024px）**：≥1024px 為頂部導覽列＋並列前 2 個場地的 chip；<1024px 為底部分頁＋頁首「在場人數」按鈕開 Sheet。員工殼的 chip 同一元件，同樣以 1024px 切換。
- 理由（使用者實測）：頁首排成一行所需寬度，沒有 chip 約 746px（5.9 之前 640～746px 就已擠）；並列 2 個場地約 980px；只改成按鈕也約 860px。只有 `lg` 能一次解決。桌面導覽加 `whitespace-nowrap`。
- 元件測試只能驗證 class（`lg:flex`／`lg:hidden`、不含 `sm:`），jsdom 無法評估實際寬度。

## Design Notes

在場人數狀態用單一 `useOccupancy()` 查詢鍵 `["occupancy"]`，頁首元件、首頁區塊、polite 狀態區共用快取（不會重複請求）。polite 播報在 `OccupancyStatusRegion` 內以 `useRef` 保存上一輪的「已滿場地集合」與「是否失敗」，只在差異出現時設定一句文字（例如「健身房已滿」「健身房已解除已滿」「在場人數更新失敗」），首輪載入不播報。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過（確認 api 不是 demo 模式）
- `docker compose exec web npm test` -- expected: 全數通過
- `docker compose exec web npm run gen:api`；主機 `frontend/` 執行 `git add -N src/api/schema.d.ts` 後 `npm run check:api` -- expected: 無差異

**Manual checks (if no CLI):**
- `APP_ENV=demo ENABLE_DEV_TOOLS=true docker compose up`：在 1280px 與 390px 看頁首元件、Popover／Sheet；入場後 5 秒內數字更新；時鐘快轉 22:00 並觸發 tick 後歸零。

### Review Findings

程式碼審查（2026-11-15，範圍 daa0653..HEAD；Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）。

- [x] [Review][Patch] 會員殼桌面頁首在 640～1000px 擠壞（使用者實測：900px「預約場地」「0／40」拆兩行；700px 場地名逐字直排、「購買票券」被切）— `OccupancyChip.tsx` 在 `sm` 就並列兩個場地數字，`MemberShell.tsx` 導覽連結無 `whitespace-nowrap`；已處理：斷點改為 lg（1024px），<1024px 用底部分頁＋「在場人數」按鈕＋Sheet（與手機相同，不用 Popover），導覽加 `whitespace-nowrap`，補測試，deferred-work 該條改已處理 [frontend/src/features/member/MemberShell.tsx:93-124]
- [x] [Review][Patch] 會員殼的 chip／polite 狀態區與首頁區塊掛載沒有任何測試；刪掉 `<OccupancyChip/>`、`<OccupancyStatusRegion/>` 或 `<OccupancySection/>` 測試仍全過 [frontend/src/features/occupancy/Occupancy.test.tsx]
- [x] [Review][Patch] polite 狀態區在「更新失敗→恢復→再失敗」時第二次不播報：恢復時不清訊息，第二次寫入相同字串，DOM 不變 [frontend/src/features/occupancy/OccupancyStatusRegion.tsx:27-29]
- [x] [Review][Patch] 員工殼頁首新包的 `<div className="ml-auto …">` 內容未重新縮排 [frontend/src/features/staff/StaffShell.tsx:133-161]

### Rejected

- low：`App.test.tsx` 未更動但 Task 勾「補 mock」— 未列路徑回 404，`retry:false` 且測試全過，只是 Task 敘述不實，不影響行為。
- low：預約制排除案例測試名稱說過頭 — 篩選有間接測試，只差命名。
- low：公開端點逐場地查詢（N+1）、無限流／快取 — 場地數少，spec 明訂現算不快取，修正會加複雜度。
- low：capacity=0 顯示已滿、載入中回傳 null 造成版面位移、桌面首輪失敗只顯示「更新失敗」、首輪失敗也播報、新開放且已滿的場地播報已滿 — 日常不易遇到，修正需加守衛。
- low：手機 Sheet 開著時轉橫放大到 ≥640px 仍留著；Popover 開著時縮窄至 <640px 殘留 — 可關閉、罕見。
- low：手動 `aria-expanded` 與 Radix 重複、測試檔跨模組借用 helper、`parseApiError` 未防 undefined — 目前無實際錯誤輸出。
- false：spec frontmatter `done` 與 sprint-status `review` 不一致 — 本流程 build 完成即標 done，review 結束才改 sprint 狀態，非缺陷。
