---
title: 'Story 2.4 員工帳號管理'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '6b4c934a3d140baf6d1520eda94ae083783458e7'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 系統管理員無法新增、查詢、修改或停用員工帳號；員工登入後沒有員工版型，登入頁與示範資料把 `front_desk` 稱為「櫃台」而非「工作人員」。

**Approach:** 在 identity 新增 `POST／GET／PATCH /api/v1/staff`（`manage_staff`）；前端導入 Tailwind 4 與 shadcn/ui（DESIGN.md 規定的基礎，staff 主題 token），在其上建立員工殼（左側欄＋頂部細列）、員工帳號頁 `/s/staff`（Table 清單、新增／編輯、停用確認），並建立共用角色中文字典。

## Boundaries & Constraints

**Always:** 三端點皆 `require("manage_staff")`，訪客 401、其餘角色（含會員）403；Service 用 `open_uow`；錯誤碼 `USERNAME_TAKEN`（409）、`LAST_ADMIN`（422）註冊於 identity `errors.py` 並補前端 `errors.ts`（文案見 EXPERIENCE 錯誤碼節）；新增帳號規則同 CLI create-admin：先 `validate_password`（失敗 422 `WEAK_PASSWORD`，不進 argon2）、先 SELECT 檢查帳號是否存在，另以 `uq_staff_username` 約束兜底並行重複；角色限 `front_desk|coach|ops_manager|sys_admin`（其餘 400）；帳號格式為「去頭尾空白、1～50 碼、不可含空白」，API 與 CLI `create-admin` 共用同一個驗證函式（新檔 `platform/username_policy.py` 的 `normalize_username`，違規拋 `ValueError`，訊息不含輸入值；API 轉 400 `VALIDATION_ERROR`、CLI 轉 `CliError`），不另寫第二套規則；`PATCH` 只接受 `name`、`phone`、`role`、`status`（`active|disabled`），含 `password` 或其他未知欄位、或空本文一律 400 `VALIDATION_ERROR`（`extra="forbid"`）；無刪除端點；回應不含 `password_hash`。
LAST_ADMIN：任何會讓「啟用中的 sys_admin」變少的修改（目標為啟用中 sys_admin 且改角色或停用），先依 id 順序 `SELECT … FOR UPDATE` 鎖定全部啟用中 sys_admin 列，再重讀目標列並檢查；若結果會歸零回 422 `LAST_ADMIN`、不變更。可停用／降級自己，只要仍有其他啟用中 sys_admin。
停用後立即失效只靠 `auth.py` 既有的每請求重查，用測試驗證（停用→舊 cookie 401、無法再登入 403 `ACCOUNT_DISABLED`；改角色→權限立即變）。
前端：員工頁路由前綴定為 **`/s/`**（員工頁一律 `/s/<頁名>`，本張 `/s/staff`；會員頁為 `/m/`），後續員工頁依此。員工殼（`kind==="staff"` 時由共用版型套用）：左側欄只列已存在功能「員工帳號」（`can(me,"manage_staff")` 才顯示）；頂部細列為角色名稱與帳號選單（「改密碼」→ `/change-password`、「登出」）；不放尚未存在頁面的連結。系統管理員登入且無來源頁時導向 `/s/staff`，其他角色維持導向 `/`。新的員工畫面一律用 shadcn 元件：停用確認用 `AlertDialog`（焦點落在「返回」，標題「停用員工」，執行鈕「確認停用」用 destructive 樣式）、員工清單用 `Table`、角色（新增／編輯表單）用 `Select`，其餘用 `Button`、`Input`、`Label`。品牌 token 依 DESIGN.md 的 staff 主題（`staff-primary`、`staff-sidebar` 等，值取自 DESIGN.md，不自行調色）；套件須經使用者確認後才安裝（清單見 Design Notes）。失敗時對話保持開啟、就地以 `role="alert"` 顯示錯誤並把焦點移到錯誤訊息、不關閉。角色中文名稱只出自共用字典（`front_desk`＝工作人員、`coach`＝教練、`ops_manager`＝營運主管、`sys_admin`＝系統管理員），員工清單、角色下拉、頁首帳號列、登入頁示範帳號清單皆用它。`seed.py` 示範姓名改「示範工作人員」，README 示範帳密表改「工作人員（front_desk）」。

既有頁面（註冊、登入、個人頁、改密碼）不改寫、不移除 `layout.css`；導入 Tailwind 後這些頁面外觀不可壞掉，須在瀏覽器手動逐頁確認（Tailwind 的 preflight 重置會影響未寫樣式的元素，必要時以不改既有頁面結構的方式修正）。

**Never:** 不做重設員工密碼（若要做須先問人，且須同時寫 `password_changed_at`）；不新增權限鍵；不修改 `auth.py`；未經使用者確認不安裝套件、不安裝清單以外的套件；不放尚未存在頁面的連結；不把既有頁面改成 shadcn／Tailwind（記入 deferred-work）；不 commit；不改 Epic 1 程式（除 `seed.py` 一個字串、`cli/admin.py` 改呼叫共用帳號驗證，與下列已知前端檔）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 新增 | sys_admin：`{name, role:front_desk, phone, username:fd01, password:Abc12345}` | 201，回員工（無密碼）；`fd01` 可登入 | N/A |
| 帳號重複 | 已有 `fd01`（含並行同帳號） | 409 `USERNAME_TAKEN`，只新增一筆 | 回滾 |
| 角色／密碼／帳號不合 | role `waiter`／密碼弱或 >128 碼／帳號為空、含空白或 >50 碼 | 400 `VALIDATION_ERROR`／422 `WEAK_PASSWORD`／400 `VALIDATION_ERROR` | 不寫入 |
| 帳號首尾空白 | `username:" fd01 "` | 存為 `fd01`（CLI 同） | N/A |
| 查詢 | sys_admin | 200，全部員工（含停用者）依 id | N/A |
| 修改 | `{name, phone, role}` | 200，持久化 | N/A |
| PATCH 含 password／空本文／未知欄位 | `{password:"x"}` | 400 `VALIDATION_ERROR`，密碼與 `password_changed_at` 不變 | N/A |
| 不存在的 id | `PATCH /staff/999` | 404 `NOT_FOUND` | N/A |
| 停用 | 啟用中員工已登入 | 200；其舊 cookie 下一請求 401；登入回 403 `ACCOUNT_DISABLED`；列仍在 | N/A |
| 最後一位 admin | 只剩一位啟用 sys_admin，停用或改角色 | 422 `LAST_ADMIN`，狀態與角色不變 | 回滾 |
| 兩位 admin | 停用其一 | 200 | N/A |
| 並行互停／互降 | 兩位 admin 同時停用對方（或改對方角色） | 恰一個 200、另一個 422 `LAST_ADMIN`；最後恰一位啟用 sys_admin | 鎖定後重檢 |
| 權限 | 訪客／工作人員、教練、營運主管、會員 | 401／403，不回資料 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/identity/{staff_router,staff_service,staff_repository,staff_schemas}.py` -- 新增；`router.py` 以 `include_router` 掛入（不另改 `main.py`）；`Name`、`Phone` 取自 `schemas.py`；`staff_repository` 不含 commit（守門測試只掃 `router.py`／`repository.py` 檔名，新檔仍遵守規定）
- `backend/app/modules/identity/errors.py` -- 加 `USERNAME_TAKEN`、`LAST_ADMIN`
- `backend/app/platform/auth.py` -- 不改，只用測試驗證
- `backend/app/platform/username_policy.py` -- 新增 `normalize_username`＋單元測試；`backend/app/cli/admin.py` -- 改呼叫它（Epic 1 檔案，依使用者指示修改，既有 CLI 測試須仍全過）；`seed.py` -- 姓名字串
- `backend/tests/integration/test_staff_accounts.py`、`tests/concurrency/test_staff_last_admin_race.py` -- 新檔，仿 2.3 的 fixture 與 `Barrier`
- `frontend/package.json`、`vite.config.ts`、`tsconfig.json`、`components.json`、`src/index.css`（Tailwind 入口與 staff token，於 `main.tsx` 載入並置於 `layout.css` 之前）、`src/lib/utils.ts`、`src/components/ui/*`（shadcn 產生的元件）、測試 setup -- Tailwind 4＋shadcn 導入（官方 Vite 方式）；jsdom 測試 Radix Select／AlertDialog 需補 `ResizeObserver`、`hasPointerCapture`、`scrollIntoView` 的 polyfill
- `frontend/src/shared/roles.ts`（字典＋測試）、`statusLabels.ts`（加 `staff_status`）、`errors.ts`（＋測試）、`layout.css`
- `frontend/src/features/staff/{StaffShell,StaffAccountsPage,StaffForm,ConfirmDisableDialog}.tsx` -- 員工殼、員工帳號頁、對話
- `frontend/src/App.tsx` -- `AppShell` 對員工套 `StaffShell`、路由 `/s/staff`（`RequireAuth permission="manage_staff"`）；`AccountBar` 員工分支改用字典；`LoginPage.tsx` -- 示範帳號標籤改字典、sys_admin 預設導向；`App.test.tsx` 員工帳號列斷言隨之調整
- `frontend/src/api/schema.d.ts` -- `npm run gen:api`；`README.md` -- 示範帳密表
- UX：`EXPERIENCE.md`（員工殼、員工帳號、確認對話、錯誤碼）

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/username_policy.py`、`cli/admin.py` -- 共用帳號驗證函式，CLI 與 API 同用
- [x] `backend/app/modules/identity/staff_*.py`、`errors.py`、`router.py` -- 三端點、LAST_ADMIN 鎖定檢查 -- 並行安全
- [x] `backend/tests/integration/test_staff_accounts.py` -- 矩陣各列，含停用立即 401、改角色立即生效、PATCH 拒 password、各角色 401／403
- [x] `backend/tests/concurrency/test_staff_last_admin_race.py` -- 互停、互降、同帳號並行新增
- [x] `frontend/src/shared/roles.ts`、`LoginPage.tsx`、`App.tsx`、`seed.py`、`README.md` -- 角色字典與「工作人員」改名
- [x] 導入 Tailwind 4＋shadcn/ui（套件經確認後）-- 依官方 Vite 安裝，加入 AlertDialog、Table、Select、Button、Input、Label；staff 主題 token
- [x] `frontend/src/features/staff/*`、`App.tsx`、`errors.ts` -- 員工殼、員工帳號頁、停用對話（shadcn 元件）；元件測試（清單、新增錯誤、停用失敗對話保持開啟、焦點在「返回」、側欄僅有員工帳號、sys_admin 登入導向）
- [x] `schema.d.ts`、`deferred-work.md`、`sprint-status.yaml` -- 重新產生、狀態更新；deferred-work 記一筆「Story 2.1～2.3 既有頁面（註冊、登入、個人頁、改密碼）改用 shadcn 元件與 Tailwind，並移除 `layout.css` 手寫樣式」

**Acceptance Criteria:**
- Given 已導入 Tailwind，when 手動開 `/login`、`/register`、`/m/profile`、`/change-password`（會員與員工身分各看一次），then 版面、間距、按鈕、表單與 390px 寬 QR 與導入前一致、不破版
- Given 全部測試，when `docker compose exec api pytest -q`、`docker compose exec web npm test`、`npm run typecheck`，then 全過
- Given 後端 API 變動，when `npm run check:api`（新檔已 `git add`），then 無差異

## Implementation Notes

- 直接實作，未派子代理（無明確授權）；審查為自行檢視。套件清單經使用者確認後安裝；shadcn CLI 多裝了未核可的 `cn` 套件（元件曾 import 自 `"cn"`），已 `npm uninstall`，元件改 import `@/lib/utils`，`package.json` 與核可清單一致。
- 後端：新檔 `identity/staff_{router,service,repository,schemas}.py`（`router.py` 以 `include_router` 掛入，未改 `main.py`）、`platform/username_policy.py`（`normalize_username`，API 與 CLI 共用）。LAST_ADMIN 以 `lock_active_admins`（依 id 排序 `FOR UPDATE`）＋鎖定後重讀目標列檢查；並行測試在 `tests/concurrency/test_staff_last_admin_race.py`（互停、互降、三人互停、升級與停用同時發生、並行同帳號新增）。
- 審查後的修正：停用（啟用→停用）時一併寫 `password_changed_at`（沿用既有撤銷機制，不動 `password_hash`），避免重新啟用後停用前的舊 cookie 復活；`PATCH /staff/{id}` 的 id 限 1～2^63-1，超出回 400 而非 500。
- 額外做了一項規格未列的小功能：停用者列的「重新啟用」鈕（直接送 `status=active`，不確認；可逆）。否則 PATCH 的 `status=active` 沒有入口、停用即不可復原。
- 前端：Tailwind 4＋shadcn（`components.json`、`src/index.css`、`src/components/ui/{alert-dialog,button,input,label,select,table}.tsx`、`src/lib/utils.ts`）。**刻意不載入 Tailwind preflight**，並把 `layout.css` 放進最低優先的 `legacy` layer，既有頁面外觀不變；shadcn 元件內補了按鈕邊框、表格 collapse、焦點框（DESIGN.md 的 focus-ring）、停用 `dark:` 變體（`@custom-variant dark` 改為 `.dark` 類別，不跟隨系統深色）。員工頁在 `features/staff/`（檔名 `staffRules.ts` 避免與 `StaffForm.tsx` 只差大小寫）。`vite.config.ts`、`tsconfig.json` 加 `@/` 別名。
- 員工殼由 `App.tsx` 的 `AppShell` 在 `kind==="staff"` 時套用（員工在 `/`、`/change-password` 也看到員工殼）；窄螢幕（<768px）側欄收到頂部。系統管理員登入且無來源頁時導向 `/s/staff`（`features/auth/landing.ts`）。
- 手動確認（headless Chrome 截圖，修改前後各一組，1280px 與 390px）：`/login`、`/register`、`/m/profile`（含 390px QR）、`/change-password`（會員）修改前後 PNG **逐位元相同**；員工的 `/change-password`、`/` 因套用員工殼而不同（預期）；會員的 `/` 只差顯示的系統時間。員工帳號頁、新增表單、停用對話在 1280 與 390px 看過，無跑版。
- 動到的先前 Story 檔案：Epic 1 — `cli/admin.py`（改呼叫共用帳號驗證，依指示）、`cli/seed.py`（示範姓名字串）、`frontend/{vite.config.ts,tsconfig.json,package.json,package-lock.json}`、`src/main.tsx`（改載入 `index.css`）、`src/shared/{errors.ts,statusLabels.ts}`、`src/api/schema.d.ts`（重新產生）、`README.md`；Story 2.1／2.2／2.3 — `identity/{router,errors}.py`（僅新增）、`features/auth/LoginPage.tsx`（示範帳號標籤、sys_admin 導向）、`App.tsx`、`App.test.tsx`（員工帳號列斷言改為員工殼）、`LoginPage.test.tsx`（新增一案）、`test_cli.py`（新增一案）。`auth.py` 未改。
- 測試（code review 修正後）：後端 292 項、前端 93 項全過；`npm run typecheck`、`npm run build` 通過。`check:api` 的 diff 步驟在容器內無 git，需人在主機 stage 後執行。

## Spec Change Log

## Review Triage Log

自行檢視（無子代理）：
- medium：停用後重新啟用時，停用前簽發的 token 會復活（`auth.py` 只看 status 與 `password_changed_at`）——已修（停用時寫 `password_changed_at`），並補測試。
- medium：`PATCH /staff/{id}` 的 id 超過 bigint 會 500——已修（`Path(ge=1, le=2**63-1)`），並補測試。
- low：帳號選單 Esc 關閉後焦點未回按鈕、停用對話關閉動畫期間內文消失、App 層 `/s/staff` 守衛未測載入中——已記入 deferred-work。
- false：LAST_ADMIN 鎖定可能互鎖——所有交易統一先依 id 排序鎖定啟用中 sys_admin、再鎖目標，三人互停並行測試通過。
- false：新增帳號先 SELECT 再 INSERT 有並行空窗——`uq_staff_username` 以 savepoint 兜底，並行測試恰一筆成功。

## Design Notes

LAST_ADMIN 鎖定：`SELECT id FROM staff WHERE role='sys_admin' AND status='active' ORDER BY id FOR UPDATE`。READ COMMITTED 下，後到的交易等鎖，放行時 PostgreSQL 重驗 WHERE，已被前者改掉的列不再出現，故第二個請求看到 1 位而回 `LAST_ADMIN`；統一依 id 順序加鎖避免互鎖。只要本次改 role／status 就先鎖（不論目標目前是不是 sys_admin：等鎖期間目標可能被升格），只改姓名或電話不加鎖；判斷是否 LAST_ADMIN 時看「除了目標以外是否還有啟用中 sys_admin」，因為鎖定當下的快照可能不含剛被升格的目標。

套件（待使用者確認後才安裝，皆為目前 npm 最新版，進 `frontend/package.json`）：
- dependencies：`tailwindcss`、`@tailwindcss/vite`（4.3.5）、`radix-ui`（1.8.1，shadcn 新版統一的 Radix 套件）、`class-variance-authority`（0.7.1）、`clsx`（2.1.1）、`tailwind-merge`（3.7.0）、`lucide-react`（1.72.0，shadcn 元件用的圖示）、`tw-animate-css`（1.4.0，shadcn 的動畫樣式）。
- 一次性工具：`npx shadcn@latest`（4.23.0）只用來 `init`／`add`，把元件原始碼複製到 `src/components/ui/`，不寫入 `package.json`。
- 已有、不重複安裝：`@types/node`（路徑別名 `@/`）、vite、react。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全過
- `docker compose exec web npm test` -- expected: 全過
- `npm run typecheck`（在 `frontend/`）-- expected: 通過
- `npm run build`（在 `frontend/`）-- expected: 通過（確認 Tailwind 管線）

### Code review（子代理，2026-11-13）修正

四個審查層（Blind、Edge Case、Verification Gap、Acceptance）彙整後，使用者逐項決定如下，全部已修並補測試：
- medium：目標一開始不是 sys_admin、等鎖期間被升格時，`update_staff` 的 else 分支未鎖就改，可與另一個停用請求一起把啟用中 sys_admin 減到 0——改為動到 role／status 一律先鎖全部啟用中 sys_admin（`staff_service.update_staff`），補「升級與停用同時發生」並行測試。
- medium：destructive 按鈕焦點環被 `focus-visible:ring-destructive/20` 蓋成 20% 透明紅——已移除。
- 停用或降級自己：對話／角色欄加警告，成功後直接登出。
- 新增、編輯、停用、重新啟用成功或失敗後都重新抓清單；重新啟用防連點；補 401 登出、失敗路徑、登出點擊測試。
- 員工帳號一律轉小寫（`normalize_username`；API、CLI、員工登入共用）；migration `0004` 把既有帳號轉小寫（若轉小寫後重複，唯一約束使 migration 失敗，須人工處理）。
- 登入落地頁改依權限鍵 `manage_staff`；`StaffOut` 的 role／status 改用 Literal 並重新產生 `schema.d.ts`；建立帳號時 argon2 不在交易內；`repo.update_staff` 空更新擋下；`radixPolyfills` 改由 vitest `setupFiles` 載入；狀態色改 token（`success-tint`、`success-on-tint`）；`AccountBar` 移除到不了的 staff 分支。
- 無效欄位聚焦時，建置後的 CSS 中 `aria-invalid:ring-destructive/20` 排在 `focus-visible:ring-ring` 之後、優先序相同，焦點環會被蓋成 20% 紅——input 與 select 加 `aria-invalid:focus-visible:ring-ring`。
- 記入 deferred-work：前端驗證規則與後端的重複與差異。
