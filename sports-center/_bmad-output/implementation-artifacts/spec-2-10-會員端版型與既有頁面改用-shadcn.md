---
title: '2-10 會員端版型與既有頁面改用 shadcn'
type: 'feature'
created: '2026-11-13'
status: 'in-review'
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
- [ ] `index.css` -- member token（含圓角、字型、focus-ring）-- 步驟 1
- [ ] `features/member/MemberShell.tsx`、訪客頁首、`App.tsx` -- 步驟 2，之後**停下回報**
- [ ] 五個會員頁＋必要的 `components/ui/{tabs,dropdown-menu,card,badge}.tsx` -- 步驟 4
- [ ] `index.css`、`layout.css`、`App.tsx Home`、`ClockPanel.tsx` -- 步驟 5
- [ ] `deferred-work.md`、本 spec Dev Agent Record -- 記錄保留規則與檢查結果

**Acceptance Criteria:**
- 見 `epics.md` Story 2.10 的 10 條 AC（測試全過、token 與 DESIGN.md 一致、桌面導覽列、手機底部分頁、QR 完整顯示、各頁無橫向捲動、Portal 吃會員主題、layout.css 刪除或登記、範圍僅限前端、殼內須加入口說明）。

## Implementation Notes

### Dev Agent Record
- 步驟 1–2（member token、MemberShell／GuestShell）→ 使用者確認後，步驟 4（註冊、登入、個人頁含 CategoryApplication／MemberQr、改密碼、通知；每頁後 npm test 皆過）→ 步驟 5（Home／ClockPanel className、preflight、刪除 layout.css 與 legacy layer）。
- 新增 shadcn 元件：dropdown-menu、card、tabs、badge（皆用既有 radix-ui；package.json／lock 無差異）。Input 加 member: 變體（44px、圓角 lg、無效欄 2px 邊框）。
- 既有測試只調整殼層選取方式（App.test.tsx、menuByRole.test.tsx）：nav「會員功能」→「主選單」；登出等改為先以鍵盤開啟帳號選單。
- 橫向捲動實測（headless Chrome，scrollWidth <= clientWidth；1280px 有垂直捲軸者為 1265/1265）：390px 與 1280px 的 /login、/register、訪客 /、會員 /、/m/profile、/m/notifications、/change-password，員工 /s/members、/s/category-review、/s/staff、/change-password，皆通過。
- 驗證：pytest 563 passed／6 skipped；npm test 175 passed；typecheck、build 通過。

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `docker compose exec web npm test`、`docker compose exec api pytest -q`、`npm run typecheck`、`npm run build` -- 全數通過
- `git diff -- frontend/package.json` -- 無差異
