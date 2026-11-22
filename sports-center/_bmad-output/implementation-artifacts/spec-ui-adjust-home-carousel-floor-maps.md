---
title: '首頁場館橫滑、名稱統一與樓層地圖'
type: 'feature'
created: '2026-11-22'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 首頁場館名稱與資料庫 seed 不一致（韻律教室、溫水游泳池、瑜珈），缺桌球室與飛輪教室，營業時間與場館卡矛盾；預約、課程、購票頁沒有樓層位置資訊。

**Approach:** 純前端。homeContent 以 seed 為準，場館卡改 scroll-snap 橫滑並補兩張卡；新增共用 SVG 樓層地圖元件（3F／4F／2F／B1），放進三個會員頁並依選擇高亮場地。

## Boundaries & Constraints

**Always:** 顏色只用色票類別；訪客不可點、會員依既有權限連結；高亮除顏色外要有粗外框與「目前選擇」標籤；每張圖 role="img"＋aria-label，另有文字清單；名稱字級 ≥14px；各樓層外框相同、垂直動線核心位置相同；名稱對不到不高亮、不報錯。

**Never:** 不動後端、API、schema.d.ts、DESIGN.md、EXPERIENCE.md、epics.md、docs；不新增權限鍵；不 commit／push；不擋住選時段、報名、購買等主要操作。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 首頁場館 | 訪客／會員 | 6 張卡（含桌球室、飛輪教室）；會員依權限連結 | N/A |
| 輪播 | 在最左／最右 | 上一個／下一個停用 | N/A |
| 預約高亮 | 選羽球場A 時段 | 3F 圖高亮羽球場A | N/A |
| 課程高亮 | 選某場次的教室 | 4F 圖高亮該教室 | 教室名無對應：不高亮不報錯 |
| 票券高亮 | 選某票種 | 2F 或 B1 對應場地高亮 | 同上 |

</frozen-after-approval>

## Code Map

- `frontend/src/features/home/homeContent.ts`、`HomeSections.tsx`、`illustrations/` -- 場館資料與卡片；新增桌球、飛輪插圖
- `frontend/src/features/floorMaps/` -- 新增：`floorMapData.ts`（集中樓層資料）、`FloorMap.tsx`
- `frontend/src/features/booking/VenueBookingPage.tsx`、`courses/MemberCoursesPage.tsx`、`tickets/TicketShopPage.tsx` -- 放入地圖並接高亮
- 測試：`home/GuestHome.test.tsx`、新增 `floorMaps/FloorMap.test.tsx`，三頁既有測試補高亮案例

## Tasks & Acceptance

**Execution:**
- [x] homeContent／HomeSections／illustrations -- 名稱資料統一、橫滑、按鈕
- [x] floorMaps -- 資料與元件
- [x] 三頁 -- 放入地圖並接選擇狀態
- [x] 測試與變異驗證

**Acceptance Criteria:**
- Given 首頁，when 渲染，then 6 張場館卡、名稱與 seed 一致，輪播按鈕邊界停用
- Given 三頁，when 選擇場地／教室／票種，then 對應區塊有粗外框與「目前選擇」標籤

## Verification

**Commands:**
- `docker compose exec web npm test`、`docker compose exec web npx tsc --noEmit` -- expected: 全數通過、無錯誤
