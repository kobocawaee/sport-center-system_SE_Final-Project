# Sprint Change Proposal — 新增 Story 2.10「會員端版型與既有頁面改用 shadcn」

日期：2026-11-13｜模式：Batch｜狀態：**已核准並套用（2026-11-13）**（epics.md、sprint-status.yaml、deferred-work.md、epic-2-context.md；D1～D5 皆採用建議）

## 1. 問題摘要

Epic 2 全部 done 後檢查會員端畫面，與 UX 定稿差距大，且沒有任何 Story 負責：

- `DESIGN.md` 規定前端以 shadcn/ui＋Tailwind 為基礎，並定義 member 主題（colors 第 41～48 行）。Story 2.4 導入 Tailwind 4＋shadcn，但只用於員工端；`src/index.css` 只有 staff 主題 token，沒有 member 主題。
- 會員端頁面（註冊、登入、個人頁含 QR 與身分別申請、改密碼、通知）仍用 `src/shared/layout.css`（295 行，放在最低優先的 `legacy` layer），且 `index.css` 刻意不載入 preflight。
- `EXPERIENCE.md` 第 74 行的會員殼（桌面頂部導覽列、手機底部分頁、帳號選單）未實作；`App.tsx` 的 `AccountBar` 只有四個文字連結與一個登出鈕。
- `deferred-work.md` 第 95 行（會員殼）、第 109 行（既有頁面改 shadcn、移除 layout.css）已記錄，但沒有負責的 Story，只會一直被延後。
- Epic 3 起（`/pay`、`/m/venues`、`/m/courses`、`/m/tickets`、`/m/records`）會持續新增會員頁面；不先處理，舊樣式頁面與「沒有殼可放入口」的問題會一起累積。

## 2. 影響分析

| 項目 | 影響 |
|---|---|
| Epic 2 | 由 done 改回 in-progress，Story 由 9 張變 10 張（新增 2.10）。其餘 Story 2.1～2.9 的規格與驗收不變 |
| Epic 1（已 done） | `AGENTS.md` 規定不得修改，除非 Story 明確要求。**Story 2.10 會碰到兩處 Epic 1 的前端程式**：`/` 首頁（`App.tsx` 的 `Home`，用 `.page`／`.card`）與 `features/devtools/ClockPanel.tsx`（Story 1.4，用 layout.css 類別）。因移除 layout.css 與載入 preflight，這兩處需要小幅 className 調整，故 Story 內明列授權（只限 className／樣式，不改行為與測試斷言） |
| Epic 3～10（backlog） | 無返工成本；Story 在新增會員頁面時須把入口加進會員殼（寫入 2.10 說明）。**建議排序**：2.10 先於 Story 3.2（Epic 3 第一張會員頁），避免新頁一開始就用舊樣式 |
| PRD／架構 | 無變動（兩者已過時，不採用） |
| UX（DESIGN／EXPERIENCE） | 無變動：它們是本 Story 的實作依據。EXPERIENCE 要求的完整導覽項目（首頁、預約、課程、購票、我的紀錄、在場人數）只放「目前存在」的入口，其餘由後續 Story 補 |
| 後端／OpenAPI | 無：不新增端點、錯誤碼、權限鍵、migration；不需 `npm run gen:api` |
| 前端 | 新增 member 主題 token、會員殼、改寫 5 頁、`layout.css` 清除、評估 preflight |

範圍分類：**Moderate**（backlog 新增一張 Story、重開 Epic 狀態；無 PRD 範圍變動）。

## 3. 建議做法

**Direct Adjustment：新增 Story 2.10，不回滾任何已完成的程式。**

理由：問題完全在前端呈現層，且 Epic 3 尚未開始，現在做的成本最低；若延到 Epic 3 之後，每新增一個會員頁就多一份要遷移的舊樣式。工作量約一張中型前端 Story（無後端）；風險主要在 preflight 造成員工端與 Epic 1 頁面的外觀回歸，下面「評估」處理。

### 評估：是否載入 Tailwind preflight

**建議：載入，且在本 Story 內、所有頁面遷移完成後最後一步才載入，同時移除 `legacy` layer 與 `layout.css`。**

- 不載入的原因（Story 2.4）只是「保持既有會員頁外觀不變」。本 Story 就是要重做這些頁面，原因消失。
- 不載入的代價持續存在：shadcn 元件需自己補重置（按鈕邊框、表格 collapse），新元件（Tabs、DropdownMenu、Sheet 等）要逐一補，且 `deferred-work.md` 第 110 行已指出「遷移完成後可改載入 preflight」。
- 風險：preflight 會重置 `h1`～`h6` 字級、`button`／`input` 預設樣式、列表圓點、圖片 `display:block`。受影響的是（a）員工端三頁（已用 Tailwind，風險低）、（b）`/` 首頁與 ClockPanel（Epic 1，需調整）、（c）`MemberLookupPage`／`CategoryReviewPage` 內可能殘留的原生元素。
- 做法：preflight 放進 `base` layer（Tailwind 4 預設的 `@import "tailwindcss/preflight.css" layer(base)`），先遷移完全部頁面、再載入，並以 390px／1280px 對員工端三頁與 `/` 做外觀檢查；`components/ui/*` 內為沒有 preflight 而補的重置一併檢視、確認無衝突後保留或刪除。
- 若發現回歸無法在本 Story 內收斂，退路：維持不載入、保留 `legacy` layer，但 layout.css 只剩 `/`、ClockPanel 所需的少數規則，並把剩餘項目再記回 `deferred-work.md`。

## 4. 需要你決定的項目

| 編號 | 問題 | 建議 |
|---|---|---|
| D1 | member 主題與 staff 主題如何並存、Portal（Dialog／Select／DropdownMenu 掛在 `body`）如何吃到主題 | staff token 維持在 `:root`（預設，不動 Story 2.4）；member token 定義在 `[data-theme="member"]`，由會員殼與登入／註冊／訪客頁在掛載時把 `data-theme="member"` 設在 `<html>`（卸載時移除），Portal 才吃得到。不另寫權限表、不複製 token 值（值取自 DESIGN.md） |
| D2 | 手機底部分頁在只有 2 個現有入口時怎麼排 | 依 EXPERIENCE 只放存在的：「QR（置中凸顯）」「更多」兩項；「更多」清單放：通知、個人頁、改密碼、登出。首頁／預約／我的紀錄等分頁由後續 Story 補進（寫入 2.10 說明）。若你覺得兩個分頁太空，備案是加一個「通知」分頁，但那偏離 EXPERIENCE 的固定清單 |
| D3 | 訪客（未登入）的 `/` 與頁首 | 訪客頁首改為 member 主題的 Logo＋「登入」「註冊」按鈕（取代現有純文字連結）；`/` 內容（後端狀態）暫不動，待首頁 Story 重做 |
| D4 | 是否在 epics.md 的「Story 撰寫約定」加一行全域約定 | 建議加（一行）：「Epic 3 起新增會員頁面的 Story，前端分工須把入口加進會員殼（`MemberShell.tsx`）；員工頁加進 `StaffShell.tsx`」。這能讓每張新 Story 都被提醒，而不只寫在 2.10。這是額外項目，你不同意就只寫在 2.10 |
| D5 | 橫向捲動如何驗收 | 專案沒有 Playwright／瀏覽器 E2E，vitest（jsdom）量不到版面。建議：以瀏覽器 devtools 在 390px、1280px 逐頁檢查 `document.documentElement.scrollWidth <= clientWidth`，結果記在 Story 的 Dev Agent Record；另加一個單元測試守住「QR 元件有 `max-width:100%` 且不用固定像素寬」。若你想引入 Playwright，屬另案 |

## 5. 變更提案

### 5.1 epics.md

**(a) Epic List 的 Epic 2 摘要（L195～197）**

OLD：
```
### Epic 2: 會員與身分管理（identity）
訪客能註冊、登入、取得 QR code 並申請身分別；工作人員能審核身分別與維護會員；系統管理員能管理員工帳號與角色。
**FRs covered:** FR 1.1～1.9　**NFR:** 3、5、9（身分別審核）
```
NEW：
```
### Epic 2: 會員與身分管理（identity）
訪客能註冊、登入、取得 QR code 並申請身分別；工作人員能審核身分別與維護會員；系統管理員能管理員工帳號與角色；會員端有符合 UX 定稿的版型（member 主題與會員殼），既有會員頁面統一改用 shadcn（Story 2.10）。
**FRs covered:** FR 1.1～1.9　**NFR:** 3、4（會員端版型）、5、9（身分別審核）
```
理由：Story 2.10 屬於 NFR-4（前端／畫面）的落實，Epic 1 只做了骨架。

**(b) Epic 2 內文第一段（L528）**：同步加上「會員端版型與既有頁面改用 shadcn」半句（與 (a) 同義）。

**(c) 在 Story 2.9 結尾（L887 之後）新增 Story 2.10（全文見 5.2）。**

**(d)（依 D4）「Story 撰寫約定」（L231 起）新增一行：**
```
> - 前端新增會員頁面的 Story（Epic 3 起），須把入口加進會員殼（`frontend/src/features/member/MemberShell.tsx`）；新增員工頁面則加進 `StaffShell.tsx`。
```

### 5.2 新增 Story 2.10 全文（貼入 epics.md）

```markdown
### Story 2.10: 會員端版型與既有頁面改用 shadcn

As a 會員（含尚未登入的訪客）,
I want 註冊、登入、個人頁與通知等畫面套用 UX 定稿的會員端外觀與導覽,
So that 手機與桌面都能順手使用，而且後續 Epic 新增的會員頁面有一致的殼與樣式可接。

**對應：** 無新增 FR（落實 FR 1.1～1.9 既有畫面的 UX 規格）｜DESIGN.md（member 主題）、EXPERIENCE.md「版面框架」「會員端畫面清單」｜NFR-4
**依賴：** Story 2.1～2.9（改寫其前端頁面）、Story 2.4（Tailwind 4＋shadcn 與 staff 主題）。建議先於 Story 3.2。
**分工：** 後端：無（不新增端點、錯誤碼、權限鍵、migration；不跑 `gen:api`）。前端：
1. **member 主題 token**：在 `src/index.css` 依 DESIGN.md 建立 member 主題（`member-primary`、`member-primary-foreground`、`member-primary-strong`、`member-background`、`member-accent`、`member-accent-foreground`、`member-muted`，以及共用的 ink／border／border-input／focus-ring／狀態色；圓角 `lg` 16／`xl` 24／`full`；字型 `display-member`、`body` 16px、`number-xl`），值直接取自 DESIGN.md，不自行調色。定義在 `[data-theme="member"]`，與 Story 2.4 的 staff 主題（`:root`）並存；會員殼與登入／註冊／訪客頁掛載時把 `data-theme="member"` 設在 `<html>`，使 Dialog、Select 等掛在 `body` 的 Portal 也吃到主題。shadcn 元件（Button 等）依主題 token 取色與圓角，不為會員端另複製一份元件；會員主要按鈕為膠囊形、高 44px、hover／pressed 用 `member-primary-strong`、disabled／送出中用 `neutral-tint` 底（文字「處理中…」，不降低透明度）。
2. **會員殼**（`features/member/MemberShell.tsx`，取代 `AccountBar`）：桌面（≥640px）頂部導覽列：Logo｜通知｜QR｜帳號選單（顯示「姓名（member_no）」，內含個人頁、改密碼、登出）；手機（<640px）頂部只放 Logo，底部分頁「QR（置中凸顯）」「更多」，「更多」清單含：通知、個人頁、改密碼、登出。**只放目前已存在的頁面入口**；通知入口為純文字／圖示，不含未讀徽章。殼層含「跳到主要內容」連結、`nav`（`aria-label="主選單"`）與 `main` 地標，內容最大寬 `content-max-member`（1120px），gutter 手機 16px／桌面 24px。訪客頁首為 Logo＋「登入」「註冊」。員工仍走 `StaffShell`。
   **後續 Epic 新增會員頁面時，須把入口加進會員殼**（桌面頂部導覽列與手機底部分頁／「更多」清單；項目順序依 EXPERIENCE.md「版面框架」：首頁｜預約場地｜課程｜購買票券｜我的紀錄｜通知｜QR｜帳號；底部分頁為 首頁／預約／QR／我的紀錄／更多，QR 維持置中）。
3. **既有會員頁面改用 shadcn 元件與 Tailwind**：註冊（`RegisterPage`）、登入（`LoginPage`，含會員／員工分頁籤與示範帳號清單）、個人頁（`ProfilePage`：QR 置頂的 `MemberQr`、資料表單、身分別與申請 `CategoryApplication`）、改密碼（`ChangePasswordPage`）、通知（`NotificationsPage`）。重用 `components/ui/*`，缺的元件（如 `Tabs`、`DropdownMenu`、`Card`、`Badge`）以 shadcn 方式新增。**純樣式改寫：不改 API 呼叫、驗證規則、錯誤碼處理、路由與文案**；`autocomplete`、欄位旁行內錯誤、失敗後焦點移到第一個錯誤欄等既有行為維持。
4. **清除舊樣式與 preflight**：所有頁面遷移完成後，載入 Tailwind preflight（`base` layer），刪除 `legacy` layer 與 `src/shared/layout.css` 中不再使用的規則；`/` 首頁（`App.tsx` `Home`）與 `features/devtools/ClockPanel.tsx`（Epic 1 程式）仍引用 layout.css 的部分，本 Story **明確授權**僅調整其 className／樣式至 Tailwind，不改行為與測試斷言。檢視 `components/ui/*` 內為沒有 preflight 而補的重置（按鈕邊框、表格 collapse）是否仍需要。layout.css 若仍有被引用的規則，逐條確認後保留並在 `deferred-work.md` 記錄原因，不得整檔留著不管。

**Acceptance Criteria:**

**Given** 實作完成
**When** 在 `docker compose exec web npm test` 與 `docker compose exec api pytest -q` 執行既有測試
**Then** 前端與後端既有功能測試全數通過（只允許因 className／元件替換而調整選取方式，不得改動或刪除功能斷言）

**Given** `src/index.css`
**When** 檢查 member 與 staff 主題
**Then** member 主題各 token 的值與 DESIGN.md 一致；staff 主題的值與 Story 2.4 完成時相同；員工端三頁（會員查詢、身分別審核、員工帳號）外觀與行為無回歸

**Given** 會員登入後在桌面寬度（1280px）
**When** 開啟任一已存在的會員頁
**Then** 顯示頂部導覽列（Logo、通知、QR、帳號選單），帳號選單含個人頁、改密碼、登出，且鍵盤可操作（Esc 關閉、焦點可見）；導覽列只出現目前已存在的頁面入口

**Given** 會員登入後在手機寬度（390px）
**When** 開啟任一已存在的會員頁
**Then** 底部顯示分頁「QR（置中凸顯）」「更多」，「更多」清單含通知、個人頁、改密碼、登出；QR 在任何頁面一次點擊可達個人頁 QR 區

**Given** 手機寬度 390px
**When** 開啟個人頁
**Then** QR code 完整顯示（四邊都在視窗內、未被裁切、不需橫向捲動即可掃描），QR 卡內會員編號與姓名不溢出

**Given** 註冊、登入、個人頁、改密碼、通知、訪客 `/` 與員工端三頁
**When** 分別在 390px 與 1280px 寬度檢視
**Then** 每頁都沒有橫向捲動（`document.documentElement.scrollWidth <= clientWidth`）；檢查結果記錄於 Dev Agent Record

**Given** 個人頁、登入頁
**When** 檢查 Dialog、Select 等 Portal 元件
**Then** 取用會員主題（主要按鈕為 `member-primary`、圓角為會員端規格），且主要按鈕對比、焦點框（`focus-ring`）符合 DESIGN.md／EXPERIENCE.md 無障礙底線

**Given** 原始碼
**When** 掃描 `src/shared/layout.css` 與 `legacy` layer
**Then** 檔案已刪除，或僅剩逐條說明理由並登記於 `deferred-work.md` 的規則；Tailwind preflight 已載入（若評估後退回，須於 `deferred-work.md` 記錄原因與剩餘項目）

**Given** 原始碼
**When** 檢查本 Story 的修改範圍
**Then** 後端、`schema.d.ts`、`permissions.py`、Alembic 皆無異動；Epic 1 檔案僅有上述授權的 `Home` 與 `ClockPanel` 樣式調整

**Given** 後續 Epic 要新增會員頁面
**When** 閱讀本 Story 說明
**Then** 明確寫有「新增會員頁面時，須把入口加進會員殼」
```

### 5.3 sprint-status.yaml

OLD（L49）：`  epic-2: done`
NEW：`  epic-2: in-progress`

在 L58（`2-9-站內通知: done`）之後新增：
```
  2-10-會員端版型與既有頁面改用-shadcn: backlog
```
`epic-2-retrospective: optional` 維持不變（建議 2.10 完成後再做 retro）。

### 5.4 deferred-work.md

- **第 95～96 行**（Story 2.3 條目：會員頁首目前只有四個文字連結…）在 `summary` 行尾加：`**已排入 Story 2.10**。`
- **第 109～110 行**（Story 2.4 條目：既有頁面改用 shadcn、移除 layout.css）在 `summary` 行尾加：`**已排入 Story 2.10**（preflight 與 `legacy` layer 一併處理）。`

### 5.5 epic-2-context.md（同步項，僅 Story 清單）

在 `- Story 2.9: 站內通知` 後加 `- Story 2.10: 會員端版型與既有頁面改用 shadcn`。

## 6. 實作交接

- **分類：Moderate** → 路由 PO／Dev：核准後由我套用 5.1～5.5（只改文件，不 commit）；之後以 `bmad-create-story`（或你慣用流程）建立 `spec-2-10-*.md` 交 Dev agent 實作。
- **成功標準**：Story 2.10 全部 AC 通過；Epic 3 起每張新會員頁 Story 的前端分工都含「入口加進會員殼」；`layout.css` 與 `legacy` layer 消失（或剩餘項目有記錄）。
- **待你決定**：D1～D5（各項已附建議，不回覆視為採用建議；D4 為額外項目）。
