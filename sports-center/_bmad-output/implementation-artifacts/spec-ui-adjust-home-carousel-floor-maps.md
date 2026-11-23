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

### Review Findings

- [x] [Review][Decision] （已決：viewBox 字級 16，名稱換縮寫，不加橫向捲動；360px 約 14px）地圖名稱字級在手機寬度實際渲染不到 14px — SVG viewBox 寬 340、`w-full max-w-sm`，`TEXT = 14` 是 viewBox 單位；容器約 296px（360px 手機）縮放 0.87 → 約 12.2px，320px 手機約 11px。測試只讀 `font-size` 屬性。規格「名稱字級 ≥14px」未達。選項：(a) 加大 viewBox 內字級並重排版面；(b) 窄螢幕改 `min-w` 加橫向捲動（與「不溢出」衝突）；(c) 名稱改用 HTML 疊在 SVG 上。 [FloorMap.tsx:12, 113]
- [x] [Review][Decision] （已決：可見文字固定、aria-label 以可見文字開頭、按下有萊姆底＋✓）「在地圖標示」按鈕可見文字不在可及名稱內（WCAG 2.5.3）— 可見「在地圖標示教室／場地」，aria-label 為「在地圖標示 瑜伽教室（課程）」，連續子字串不成立；按下後可見字變「取消標示…」更完全不在名稱內。建議可見文字固定、狀態只由 aria-pressed 表達，aria-label 以可見文字開頭；牽涉三頁文案與既有測試的名稱查詢，需人決定。 [MemberCoursesPage.tsx:78-82, TicketShopPage.tsx:70-74]
- [x] [Review][Patch] 輪播「上一個場館」在最左邊不會停用 — `p-2`＋`snap-start` 無 scroll-padding，靜止位置 scrollLeft=8，判斷 `<= 1` 為 false。修法：判斷起點改為 `scrollLeft <= paddingLeft + 1`（用 getComputedStyle 取內距），並加 `scroll-px-2` 讓 snap 起點對齊；「下一個」到底判斷（`scrollLeft + clientWidth >= scrollWidth - 1`）已確認正確（最大捲動量必可達）。測試補 scrollLeft=8、內距 8px 的案例並做變異驗證。 [HomeSections.tsx:55,89]
- [x] [Review][Patch] `scroll-smooth` class 讓 reduced-motion 分支無效 — `behavior: "auto"` 會沿用 CSS `scroll-behavior`，靜態 `scroll-smooth` 使其仍有動畫。移除該 class（JS 已明確傳 smooth）。 [HomeSections.tsx:68,89]
- [x] [Review][Patch] MemberCoursesPage 額滿案例的斷言放寬後留下缺口 — 由 `queryByRole("button")` 改 `{ name: /候補/ }`，日後多出無關按鈕或報名改成 button 不會被擋。改成斷言列表內唯一的按鈕是「在地圖標示…」。 [MemberCoursesPage.test.tsx:86]
- [x] [Review][Patch] 「目前選擇」徽章與 2F／B1 細分區重疊 3px — 徽章 y=z.y+5..27，細分區自 z.y+24 起。徽章上移至 y+2、高 20。 [FloorMap.tsx:88]
- [x] [Review][Patch] floorMapData.ts 檔頭註解過時 — 寫「畫布 340×360」，實際 `MAP_H = 436`。 [floorMapData.ts:2]
- [x] [Review][Patch] 手機上按「在地圖標示」後把對應地圖捲進畫面（reduced-motion 用 auto）— 已改列 patch 並完成
- [x] [Review][Defer] 營業資訊「營業時間」改為「各場館開放時間不同，詳見場館設施」，不再列時段 — deferred: 原「每日 06:00–22:00」與場館卡矛盾故移除；是否補「最早～最晚」區間由人決定

#### Rejected

- 名稱比對沒有對照 seed（Acceptance／Blind）— false：已查 `backend/app/cli/seed.py`，羽球場A／B、桌球室、健身房、泳池、瑜伽教室、飛輪教室與票種 venue 名稱皆與 `floorMapData.ts` 完全相同。
- 全形 Ａ／Ｂ、大小寫、珈／伽 不比對 — low 且 seed 無此寫法；規格明定對不到就不高亮，補正規化屬加分支。
- `useId` pattern id 同頁兩張圖衝突 — false：同一 React root 內 `useId` 保證唯一，票券頁兩張圖 id 不同；僅跨 root 才可能重複，本專案單一 root。
- 輪播只聽 window resize、漏更新 — low：捲動（含 smooth 動畫中途與 snap 結束）由 onScroll 持續更新；容器寬度只隨視窗變，resize 已涵蓋；加 ResizeObserver 屬新增 guard。
- 連點「下一個」於 smooth 動畫中可能跳卡 — low，瀏覽器行為差異，無具體可重現情境。
- 箭頭按鈕停用時焦點掉到 body — low：規格明定「邊界停用」，且按鈕在 md 以下隱藏。
- 訪客卡 `tabIndex=0` 無 role／名稱、箭頭手機隱藏 — 已列為同意事項。
- 票券頁永遠顯示兩張地圖 — 已列為同意事項。
- VenueBookingPage 外層 div 影響 sticky／grid — false：aside 原本無 sticky 類別，新 wrapper 是 grid 子元素且 `min-w-0`；縮排不一致為外觀。
- 預約頁地圖寫死 3F — false：seed 預約制場地（羽球場A／B、桌球室）全在 3F；對不到本來就不高亮。
- `fill-brand` 不是色票 — false：`index.css` 已定義 `--color-brand`。
- 選取 id 在 refetch 後殘留 — low：找不到即不高亮，無可見後果。
- 首頁 6 張卡與「羽球場（A／B）」名稱 — 已列為同意事項。
