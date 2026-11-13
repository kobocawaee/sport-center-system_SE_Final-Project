---
title: '2-10 會員端版型與既有頁面改用 shadcn'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: 'a812c6282790b60decd6d3531ea47c551a25ea1b'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/planning-artifacts/epics.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/DESIGN.md'
  - '{project-root}/_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員端只有 `AccountBar` 文字連結，既有會員頁面（註冊、登入、個人頁、改密碼、通知）用手寫 `layout.css` 的 `legacy` layer，沒有 UX 定稿的 member 主題與會員殼。

**Approach:** 在 `index.css` 建 member 主題 token，新增 `MemberShell`（桌面頂部導覽列、手機底部分頁）取代 `AccountBar`，五個會員頁改用 shadcn＋Tailwind，最後載入 preflight 並清除 `layout.css`。規格全文以 `epics.md` Story 2.10 為準（分工 4 項、10 條 AC）。

## Boundaries & Constraints

**Always:**
- 工作順序固定：①member token → ②MemberShell＋訪客頁首 → **③停下回報，等人確認** → ④逐頁改寫（註冊→登入→個人頁→改密碼→通知，每頁後跑 `npm test`）→ ⑤載入 preflight、刪 legacy layer 與 `layout.css`、調整 `Home`／`ClockPanel` className，並檢查員工端三頁。
- 純樣式改寫：不改 API 呼叫、驗證規則、錯誤碼處理、路由、文案；`autocomplete`、行內錯誤、失敗後焦點移到第一個錯誤欄維持。既有測試只可因 className／元件替換調整選取方式，不得改動或刪除功能斷言；必須改行為時先問人。
- token 值取自 DESIGN.md，不自行調色；`[data-theme="member"]` 設在 `<html>`（殼層與登入／註冊／訪客頁掛載時設、卸載時還原）。
- 會員殼只放現存入口：桌面 Logo｜通知｜QR｜帳號選單（個人頁、改密碼、登出）；手機頂部只放 Logo，底部分頁「QR（置中凸顯）」「更多」（通知、個人頁、改密碼、登出）。含「跳到主要內容」、`nav[aria-label="主選單"]`、`main`，內容最大寬 1120px，gutter 16／24px。通知入口無未讀徽章。員工仍走 `StaffShell`。
- 不新增 npm 套件（radix-ui 已涵蓋）；若需要先列出請示。
- 瀏覽器實測 390px／1280px 無橫向捲動（`scrollWidth <= clientWidth`），記錄於 Dev Agent Record；每次檢查前 `docker compose restart web`。
- 說明中須明確寫「後續 Epic 新增會員頁面時，須把入口加進會員殼」（寫在 `MemberShell.tsx` 註解）。

**Never:** 改後端、`schema.d.ts`、`permissions.py`、Alembic；Epic 1 程式（僅授權 `Home`、`ClockPanel` 的 className）；改 .docx；commit；layout.css 未逐條說明就整檔保留。

</frozen-after-approval>

## Code Map

- `frontend/src/index.css` -- staff 主題在 `:root`；加 `[data-theme="member"]` 覆寫 shadcn 變數＋member 專用 token；最後移除 legacy layer、載入 preflight。
- `frontend/src/components/ui/button.tsx` -- 依主題取色；會員主按鈕膠囊、44px；補的重置在 preflight 後再評估。
- `frontend/src/App.tsx` -- `AccountBar`／`AppShell`／`Home`；`AccountBar` 由 `MemberShell` 取代。
- `frontend/src/features/staff/StaffShell.tsx` -- 殼層寫法範本（skip link、nav 地標）。
- `frontend/src/features/identity/{RegisterPage,ProfilePage,MemberQr,CategoryApplication}.tsx`、`features/auth/{LoginPage,ChangePasswordPage}.tsx`、`features/notifications/NotificationsPage.tsx` -- 待改寫頁面；對應 `*.test.tsx` 為行為基準。
- `frontend/src/features/devtools/ClockPanel.tsx` -- Epic 1，只改 className。
- `frontend/src/shared/layout.css` -- 目標刪除；`.page/.card/.row`、`.field*`、`.btn-member-primary`、`.login-tab*`、`.qr-*`、`.notification-list` 等。

## Tasks & Acceptance

**Execution:**
- [x] `index.css` -- member token（含圓角、字型、focus-ring）-- 步驟 1
- [x] `features/member/MemberShell.tsx`、訪客頁首、`App.tsx` -- 步驟 2，之後**停下回報**
- [x] 五個會員頁＋必要的 `components/ui/{tabs,dropdown-menu,card,badge}.tsx` -- 步驟 4
- [x] `index.css`、`layout.css`、`App.tsx Home`、`ClockPanel.tsx` -- 步驟 5
- [x] `deferred-work.md`、本 spec Dev Agent Record -- 記錄保留規則與檢查結果

**Acceptance Criteria:**
- 見 `epics.md` Story 2.10 的 10 條 AC（測試全過、token 與 DESIGN.md 一致、桌面導覽列、手機底部分頁、QR 完整顯示、各頁無橫向捲動、Portal 吃會員主題、layout.css 刪除或登記、範圍僅限前端、殼內須加入口說明）。

## Implementation Notes

### Dev Agent Record
- 步驟 1–2（member token、MemberShell／GuestShell）→ 使用者確認後，步驟 4（註冊、登入、個人頁含 CategoryApplication／MemberQr、改密碼、通知；每頁後 npm test 皆過）→ 步驟 5（Home／ClockPanel className、preflight、刪除 layout.css 與 legacy layer）。
- 新增 shadcn 元件：dropdown-menu、card、tabs、badge（皆用既有 radix-ui；package.json／lock 無差異）。Input 加 member: 變體（44px、圓角 lg、無效欄 2px 邊框）。
- 既有測試只調整殼層選取方式（App.test.tsx、menuByRole.test.tsx）：nav「會員功能」→「主選單」；登出等改為先以鍵盤開啟帳號選單。
- 橫向捲動實測（headless Chrome，scrollWidth <= clientWidth；1280px 有垂直捲軸者為 1265/1265）：390px 與 1280px 的 /login、/register、訪客 /、會員 /、/m/profile、/m/notifications、/change-password，員工 /s/members、/s/category-review、/s/staff、/change-password，皆通過。
- 驗證：pytest 563 passed／6 skipped；npm test 175 passed；typecheck、build 通過。

### Review Findings

審查日期 2026-11-13；範圍 `a812c62` 之後的全部改動；四層（Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）皆完成。

- [x] [Review][Patch] （medium）首頁 `Home` 外層 `<main>` 在三種殼的 `main#main` 內形成巢狀 main 地標；使用者已授權只改元素標籤為 `<div>`，並更新 deferred-work 中對應條目 [frontend/src/App.tsx:54,67]
- [x] [Review][Patch] （medium）會員殼選單動作沒有測試：桌面帳號選單與手機「更多」選單的登出、導覽從未被選取驗證（唯一點擊登出的測試用員工 fixture）；手機底部分頁與 QR 連結完全沒測。補測試；並把 menuByRole 刪掉的「會員看不到員工側欄」改為斷言名為「主選單」的 nav 只有一個 [frontend/src/App.test.tsx、frontend/src/features/auth/menuByRole.test.tsx]
- [x] [Review][Patch] （medium）`useMemberTheme`（設定／卸載還原 `<html data-theme>`，Portal 吃主題的依據）沒有任何測試；補 `useMemberTheme.test.tsx`，涵蓋設定、卸載還原、原本已有值 [frontend/src/features/member/useMemberTheme.ts]
- [x] [Review][Patch] （low）員工端的改密碼頁 h1 套了會員的 `text-display-member`（2rem／800），其他員工頁 h1 是 `text-xl font-bold`；員工殼下應維持原樣式，且員工 h1 有 `outline-none` [frontend/src/features/auth/ChangePasswordPage.tsx:65]
- [x] [Review][Patch] （low）`CategoryApplication` 檔案欄傳 `h-auto`，但 `Input` 的 `member:h-11` 在會員主題下勝出，`h-auto` 失效；加 `member:h-auto` [frontend/src/features/identity/CategoryApplication.tsx:130]
- [x] [Review][Patch] （low）`useMemberTheme` 用 `useEffect` 設屬性，首次繪製先以員工主題呈現再跳到會員主題；改 `useLayoutEffect` [frontend/src/features/member/useMemberTheme.ts:8]
- [x] [Review][Patch] （low）`NotificationsPage` 殘留 `notification-content` class（layout.css 已刪，無對應規則）；移除 [frontend/src/features/notifications/NotificationsPage.tsx:68]
- [x] [Review][Patch] （low，原列 defer，使用者指示本張一併修）重新整理時 `AppShell` 在 `/auth/me` 載入中先渲染訪客頁首，會員會看到登入／註冊再跳成會員殼；改為載入中只顯示只有 Logo 的中性頁首（`PendingShell`），確認身分後才渲染對應的殼，並補測試確認載入中沒有「登入」「註冊」 [frontend/src/App.tsx、frontend/src/features/member/MemberShell.tsx]

**Rejected**

- `useMemberTheme` 多實例重疊卸載會讓 `data-theme="member"` 卡住（Edge Case Hunter、Blind Hunter）：false。登入／註冊在 AppShell 之外，不與殼同時掛載；殼切換（訪客→會員）是同一次 commit，React 先跑舊元件 cleanup 再跑新元件 effect，`previous` 取到的是還原後的值；員工殼的 `data-theme="staff"` 在自己的 div，不碰 `<html>`。
- `Button` 的 `member:data-[size=default]:h-11` 依賴 `data-size`（Blind Hunter）：false。`button.tsx` 已輸出 `data-size={size}`。
- 「手機主選單」負向斷言不會失敗（Auditor、Blind Hunter、Edge Case Hunter）：false。`MemberShell` 恆渲染手機 nav（CSS 不影響 jsdom），會員殼外漏時仍會讓斷言失敗；已併入上列測試補強。
- `logout()` reject 無處理（Edge Case Hunter）：low 且為既有行為（舊 `onClick={logout}` 相同；deferred-work 2.9 已記）。
- 登入頁 `selectTab` 雙重呼叫／`aria-controls` 指向未掛載元素（Edge Case Hunter、Blind Hunter）：已列入已知且同意的 deferred 項。
- 手機底部分頁 iOS safe-area（Edge Case Hunter、Blind Hunter）：low；`index.html` 的 viewport 沒有 `viewport-fit=cover`，`env(safe-area-inset-*)` 為 0，加 padding 無效，要先改 viewport，不是直接修正。
- 帳號名稱過長溢出（Edge Case Hunter）：low；常見長度在 640px 內放得下，修正需加截斷與 min-w-0。
- 選單項目非連結、無 active 狀態、`Logo` 放在 MemberShell、`ClockPanel` class 重複、Card 內縮排、`--primary` 與 `--member-primary` 重複、`Badge` 對應沒測試（Blind Hunter）：low，無具體傷害或修正不止於直接修改；`ClockPanel` 僅授權改 className。
- 「我的 QR」改名「QR」、改密碼只剩帳號選單入口（Edge Case Hunter）：false。spec 與 EXPERIENCE.md 明定。
- 員工端字型／背景色變動、有資料狀態未目視（Auditor、Edge Case Hunter）：已列入已知且同意的 deferred 項。
- 原生 `<select>`、`h1` 加 `tabIndex={-1}`（Auditor）：前者為已知項；後者與同頁其他 h1 一致且無害，low。
- Spec checkbox 未勾、Triage／Change Log 空白、AC 4／5／7 證據未逐項記載、Esc／焦點歸位未測（Auditor、Blind Hunter）：修正方式是改 spec，依規則不採；390px QR 與選單鍵盤操作使用者已驗證，Esc／焦點由 Radix 負責。

## Spec Change Log

## Review Triage Log

2026-11-13 code review：0 decision-needed、8 patch（含原 defer 一項）已全數修正、0 defer、其餘 rejected（見 Review Findings）。修正後 npm test 180 passed、pytest 563 passed／6 skipped、typecheck、build 通過。

## Verification

**Commands:**
- `docker compose exec web npm test`、`docker compose exec api pytest -q`、`npm run typecheck`、`npm run build` -- 全數通過
- `git diff -- frontend/package.json` -- 無差異
