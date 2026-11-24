---
title: '會員課程與購買票券頁桌面多欄版面'
type: 'feature'
created: '2026-11-24'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員「課程場次」與「購買票券」頁在桌面仍是 max-w-xl 單欄，卡片堆很長、樓層圖在最底部，看不到對應位置。

**Approach:** 純前端。≥1024px 改雙欄（左卡片網格、右側欄樓層圖），<1024px 維持單欄。票券頁側欄單張圖＋2F／B1 分頁；被標示的卡片加萊姆綠外框；只在單欄時才捲動。

## Boundaries & Constraints

**Always:** 斷點 lg（1024px），雙欄 `grid-cols-[minmax(0,1fr)] lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start`（同 VenueBookingPage）；頁寬 `max-w-content-member`；課程卡每列 2 張、等高、按鈕貼卡片底；票券卡每列 2 張、≥1200px 3 張；MapPickButton 文字／aria／按下樣式不變；捲動仍尊重 reduced-motion。

**Never:** 不改後端、API、權限鍵、預約場地頁；不改金額、購買連結、報名流程、價格折扣顯示與載入／錯誤／空狀態文字；不改 DESIGN.md、EXPERIENCE.md、epics.md、docs .docx；不 commit／push。

**已知文件偏離（使用者已同意）：** DESIGN.md 第 521 行、EXPERIENCE.md 第 406 行規定「會員頁除主內容＋摘要型外維持單欄」。本次兩頁刻意在 ≥1024px 改多欄；文件不修改，由人另行決定是否回補。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 票券雙欄 | ≥1024px | 側欄一張圖＋「2F 健身房／B1 泳池」tablist，預設 2F，方向鍵可切 | N/A |
| 標示 B1 票 | 雙欄按泳池票 | 自動切 B1、高亮泳池、該卡萊姆外框、不捲動 | N/A |
| 對不到樓層的票 | 按下 | 只切按下狀態與卡片外框，樓層不變、不捲動 | 不報錯 |
| 單欄 | <1024px | 兩張圖上下排、無分頁；按下捲到對應那張 | 對不到不捲 |
| 課程雙欄 | ≥1024px | 4F 圖 sticky 在側欄；按標示不捲動 | 教室對不到不高亮 |

</frozen-after-approval>

## Code Map

- `frontend/src/features/floorMaps/useWideLayout.ts` -- 新增：`useSyncExternalStore` 讀 `(min-width: 1024px)`；無 matchMedia（jsdom）視為單欄，故既有測試沿用單欄行為
- `frontend/src/features/courses/MemberCoursesPage.tsx` -- 雙欄 grid、卡片 `h-full`＋動作區 `mt-auto`、`data-map-marked`＋`ring-member-accent`、雙欄不捲
- `frontend/src/features/tickets/TicketShopPage.tsx` -- 同上；雙欄用 `Tabs`（`ui/tabs.tsx`）受控 `floor`，單欄維持兩張圖與 ref 捲動；3 欄用 `min-[1200px]:grid-cols-3`
- 沿用不動：`FloorMap.tsx`、`MapPickButton.tsx`（含 `scrollMapIntoView`）、`floorMapData.ts`（`matchZone`）
- 測試：`courses/MemberCoursesPage.test.tsx`、`tickets/TicketShopPage.test.tsx`

## Tasks & Acceptance

**Execution:**
- [x] `useWideLayout.ts` -- 新增斷點 hook
- [x] `MemberCoursesPage.tsx` -- 雙欄、等高卡、sticky 側欄、外框、雙欄不捲
- [x] `TicketShopPage.tsx` -- 雙欄、3 欄票券網格、Tabs、自動切樓層、外框、雙欄不捲
- [x] 兩頁測試與變異驗證

**Acceptance Criteria:**
- Given ≥1024px 票券頁，when 按 B1 票的標示，then 切到 B1 分頁並高亮泳池、不呼叫 scrollIntoView
- Given <1024px，when 按標示，then 兩張圖仍上下排並捲到對應那張
- Given 任一標示中的卡片，then 該卡有 `ring-member-accent` 外框，取消後消失

## Verification

**Commands:**
- `docker compose exec web npm test` -- 58 檔 672 測試全過
- `docker compose exec web npx tsc --noEmit` -- 無錯誤

## Implementation Notes

- 雙欄／單欄用 JS 切換（`useWideLayout`）而非兩份 DOM，避免同頁重複 role="img"。
- 外框用 `ring-2`（box-shadow）而非 border-2，避免標示時卡片尺寸跳動。
- 變異驗證：拿掉自動切樓層、課程頁雙欄捲動、兩頁外框標記，對應新測試皆失敗。票券頁「雙欄也捲動」變異存活，屬等價變異：雙欄不渲染 2F／B1 的 ref（為 null），`scrollMapIntoView(null)` 本來就不動作；真正的保護是結構（雙欄無 ref），課程頁則有測試擋住。
- 未做瀏覽器實機目視（sticky 位置 `lg:top-24`、等高、3 欄 1200px 皆只靠 class 與 jsdom 測試）。

### Review Findings

- [x] [Review][Patch] 票券頁 ≥1200px 三欄無作用：`min-[1200px]`（px）在 Tailwind v4 輸出順序排在 `lg`（64rem）之前，被同特異性的 `lg:grid-cols-2` 蓋掉；改 `min-[75rem]:grid-cols-3` 並在瀏覽器確認 1440px 為 3 欄、卡片寬度不擠 [frontend/src/features/tickets/TicketShopPage.tsx:70]
- [x] [Review][Patch] 側欄 `lg:top-24`（96px）過大：會員頁首非 sticky，捲動後地圖停在離視窗頂 96px；改 `lg:top-6` [frontend/src/features/tickets/TicketShopPage.tsx:109][frontend/src/features/courses/MemberCoursesPage.tsx:120]
- [x] [Review][Patch] 票券頁單欄標示 B1 票後拉寬到 ≥1024px：`floor` 只在 `wide` 時才更新，側欄停在 2F，卡片有外框但可見那張圖沒有高亮 [frontend/src/features/tickets/TicketShopPage.tsx:55,91]
- [x] [Review][Patch] `useWideLayout` 的 change 訂閱沒有任何測試：頁面測試的 matchMedia 假物件無 addEventListener/addListener，`subscribe` 永遠走空分支，刪掉訂閱測試仍全過 [frontend/src/features/floorMaps/useWideLayout.ts:6-22]
- [x] [Review][Patch] 兩頁新測試把 `Element.prototype.scrollIntoView` 設成 spy 後未還原，可能影響同檔後續測試 [MemberCoursesPage.test.tsx:63,79,108][TicketShopPage.test.tsx]
- [x] [Review][Patch] 新增的 grid 包裝內，`<ul>`、`<aside>`、卡片內容未重新縮排，開關標籤難對 [MemberCoursesPage.tsx:66-123][TicketShopPage.tsx:68-126]
- [x] [Review][Defer] 側欄 sticky 無高度上限：矮視窗時票券頁「分頁＋圖」可能高過視窗，下半部捲不到 — deferred: 未驗證（medium）；在 1024×600 瀏覽器看側欄是否被截斷即可確認

#### Rejected
- 空狀態／載入中／錯誤時左欄空白、`lg:col-start-2`（3 層）：已知同意；`ul` 不存在時 aside 仍落在第 2 欄，版面正常（若拿掉 col-start-2 才會掉進第 1 欄）。
- 手動切分頁後卡片外框與高亮樓層不同：使用者主動換層瀏覽，屬預期。
- Tabs 測試用 `fireEvent.mouseDown` 脆弱：Radix 在 jsdom 本來就需要此寫法，改了反而更複雜。
- `getSnapshot` 每次新建 MediaQueryList：成本可忽略，只有部分 mock 才有問題。
- 草稿 html 不在 Code Map、與定稿文件矛盾、偏離未記入 deferred-work：已知同意，修法是改 spec／定稿文件；偏離請記進 PR 說明。
- 雙欄票券頁「也捲動」變異存活、3 欄／等高／按鈕貼底無斷言：前者已知同意；後兩者 jsdom 無法驗，改在瀏覽器確認（見下方回報）。
