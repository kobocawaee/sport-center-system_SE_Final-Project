---
title: 'Story 2.3 個人資料與會員 QR code'
type: 'feature'
created: '2026-11-12'
status: 'done'
baseline_commit: '5791bda5d179b1d4cc477e49456c7fc338b0ca1f'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員無法查看或修改自己的資料，也沒有 QR code 供工作人員掃描；頁首只顯示「已登入：會員」，沒有會員名稱。

**Approach:** 新增 `GET`／`PATCH /api/v1/members/me`（identity）；前端新增個人頁 `/m/profile`（QR 置頂、資料表單、改密碼連結），並以 TanStack Query 快取 `GET /members/me`，頁首與個人頁共用（G-12）；頁首只放已存在的功能。

## Boundaries & Constraints

**Always:** 兩端點用 `require("edit_profile")`（只有會員），本人以 principal.id 取得、不帶他人 id；`GET` 回 `id, member_no, name, birth_date, phone, email, category`（不含 `password_hash`）；`PATCH` 只收電話與 Email，Email 沿用 `Email` 型別（`strip().lower()`），電話沿用 `Phone`；本文含 `name`、`birth_date` 或 `birthday` 任一鍵 → 422 `FIELD_NOT_EDITABLE`（先於其他驗證，姓名與生日不變）；新 Email 被他人使用 → 409 `EMAIL_TAKEN`（用 `uq_member_email` 判定，並行安全，原值不變）；Service 以 `open_uow`；`FIELD_NOT_EDITABLE` 註冊於 identity 的 `errors.py`，並補前端 `shared/errors.ts` 訊息；QR 內容恰為 `member_no`；QR 在 390px 寬完整顯示（邊長 264px、四周靜區 ≥16px，同草圖）；頁首依 `/auth/me` 判斷會員，名稱取自 `GET /members/me` 快取（載入前顯示 member 字樣、不閃爍錯誤）；換人登入或登出時該快取須清除（沿用 `resetOtherQueries`）。

**Never:** 不建 `category_application` 表、不查申請；不做違規點數與停權區塊（Epic 7）；頁首不放尚未存在的頁面連結；不新增權限鍵；不修改 `auth.py`、Story 2.1／2.2 的既有行為；不 commit；新增 npm 套件前須先告知使用者並獲同意。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 讀取 | 已登入會員 | 200，含姓名、生日、電話、Email、`member_no`、`category` | N/A |
| 修改成功 | `{phone, email:" New@X.com "}` | 200，回新資料；Email 存為小寫；持久化 | N/A |
| 只改電話 | `{phone}` | 200，Email 不變 | N/A |
| Email 重複 | 他人已用該 Email（大小寫不同亦算） | 409 `EMAIL_TAKEN`，原值不變 | 回滾 |
| 不可改欄位 | 本文含 `name`／`birth_date`／`birthday`（含與合法欄位並存） | 422 `FIELD_NOT_EDITABLE`，全部不變 | 回滾 |
| 空本文或格式錯 | `{}`、電話含字母、Email 格式錯 | 400 `VALIDATION_ERROR` | N/A |
| 未登入／員工 | 無 cookie／員工 session | 401 `UNAUTHENTICATED`／403 `FORBIDDEN` | N/A |
| 本人限定 | 會員 A 的 session | 只能讀寫自己的列（路徑不帶 id，無法指向 B） | N/A |
| QR | 個人頁渲染 | 解碼內容＝`member_no` | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/identity/{router,service,repository,schemas,errors}.py` -- 新增兩端點；repository 加 `get_member`、`update_member_contact`（`UPDATE … ON CONFLICT` 不適用，改以捕捉 `IntegrityError` 於 savepoint，或先 `UPDATE … WHERE NOT EXISTS`；沿用 `insert_member` 的 `uq_member_email` 約束名判定）；`MemberOut` 重用
- `backend/app/platform/permissions.py` -- `edit_profile` 已存在（只有 member），不改
- `backend/tests/integration/test_member_profile.py` -- 新檔，仿 `test_member_register.py` 的 fixture
- `frontend/src/features/identity/{ProfilePage.tsx,useMemberMe.ts,MemberQr.tsx}` -- 個人頁、共用 query hook（key `["members","me"]`）、QR 元件
- `frontend/src/App.tsx` -- `AccountBar` 改為會員頁首（名稱／member_no、我的 QR、個人頁、改密碼、登出）；路由 `/m/profile`（`RequireAuth permission="edit_profile"`）
- `frontend/src/features/auth/AuthProvider.tsx` -- 不改（`resetOtherQueries` 已會清掉 `["members","me"]`）
- `frontend/src/shared/errors.ts`（及 test）、`frontend/src/shared/layout.css` -- 補 `FIELD_NOT_EDITABLE`、QR 卡樣式
- `frontend/src/api/schema.d.ts` -- `npm run gen:api`
- UX：`EXPERIENCE.md`（個人頁 `/m/profile`、QR 卡）、`mockups/mock-member-qr-mobile.html`

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/identity/*` -- `GET`／`PATCH /members/me`、`FIELD_NOT_EDITABLE`
- [x] `backend/tests/integration/test_member_profile.py` -- 矩陣各列；並行同 Email 恰一成功
- [x] `frontend` 個人頁、QR 元件、共用 hook、頁首、路由、`errors.ts` -- 含 QR 解碼單元測試、頁首名稱、PATCH 錯誤分支測試
- [x] 安裝 QR 套件 -- 待使用者同意套件名稱
- [x] `schema.d.ts` -- `npm run gen:api`
- [x] `deferred-work.md`、`sprint-status.yaml` -- 記「Story 2.6 在 `GET /members/me` 與個人頁加入最近一筆申請狀態」、個人頁違規點數區塊留給 Epic 7，狀態更新

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q`、`docker compose exec web npm test`、`npm run typecheck`，then 全過
- Given 後端 API 變動，when `npm run check:api`（新檔已 `git add`），then 無差異

## Implementation Notes

- 直接實作，未派子代理（無明確授權）；審查為自行檢視。使用者已於 Checkpoint 同意新增套件並核可規格。
- 新增套件：`qrcode`（產生 QR 矩陣，前端渲染 SVG）、`@types/qrcode`、`jsqr`（開發用，測試解碼）。
- `FIELD_NOT_EDITABLE` 以 `MemberUpdate` 的 before 驗證器丟出，確保先於欄位格式驗證（含不可改欄位與錯誤格式並存時仍回 422）；Service 不再重複檢查（code review 後移除）。
- `update_member_contact` 在 savepoint 內執行，衝突時以約束名 `uq_member_email` 判定回 `None`；同一請求的電話一併回滾。
- 頁首 `AccountBar` 由 `App.tsx` 的 `AppShell`（layout route）掛在 `/login`、`/register` 以外的每一頁（code review 後由僅首頁改為全頁）；員工與訪客維持原本的帳號列。頁首只保留「我的 QR」連 `/m/profile`（「個人頁」連結已移除，因與前者同一頁）。
- 動到的 Epic 1／Story 2.1／2.2 檔案：`frontend/src/App.tsx`（2.2 改過）、`frontend/src/shared/{errors.ts,layout.css,statusLabels.ts}`、`frontend/src/api/schema.d.ts`（重新產生）、`backend/app/modules/identity/*`（2.1／2.2 的檔案，僅新增）。`auth.py`、`AuthProvider.tsx` 未改。
- 測試（code review 修正後）：後端 241 項、前端 64 項全過；`npm run typecheck` 通過；`gen:api` 已重新產生（`MemberUpdate` 拿掉 `extra="allow"` 後該型別不再有索引簽章）。容器內無 git，`check:api` 的 diff 步驟無法在容器內跑；在主機執行時 `schema.d.ts` 尚未 `git add`，會與 HEAD 比出差異，待人 stage 後再驗。

## Spec Change Log

## Review Triage Log

自行檢視（無子代理）：
- low：頁首「個人頁」連結與「我的 QR」同指 /m/profile——code review 後移除「個人頁」，只保留「我的 QR」。
- low：PATCH 忽略其他未知欄位——已記入 deferred-work。
- false：ProfileBody 以首次載入值初始化表單，背景重抓不覆蓋——是刻意設計，儲存成功後以回應值更新。

## Design Notes

PATCH 本文型別：`MemberUpdate`（`phone`、`email` 皆可選）；before 驗證器先檢查本文是否含 `name`／`birth_date`／`birthday`（→ `FIELD_NOT_EDITABLE`），其他未知鍵由 pydantic 預設忽略；`phone`、`email` 皆缺 → 400 `VALIDATION_ERROR`。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全過
- `docker compose exec web npm test` -- expected: 全過
- `npm run typecheck`（在 `frontend/`）-- expected: 通過

**Manual checks:** 手機寬度（約 390px）開 `/m/profile`，QR 完整顯示、不被截斷（Story 10.4 清單）。

### Review Findings

審查日期 2026-11-12（`bmad-code-review`，四個審查層：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）。0 decision-needed、7 patch（已全數修正）、2 defer、12 rejected。

- [x] [Review][Patch] **High** 會員頁首只掛在首頁，`/m/profile`、`/change-password` 沒有頁首 [frontend/src/App.tsx] — 改以 `AppShell`（layout route）包住 `/login`、`/register` 以外的路由，移除 `Home()` 內的 `AccountBar`
- [x] [Review][Patch] 頁首測試手動並排元件而漏掉缺頁首；「個人頁」連結 `#profile-form` 不會捲動 [frontend/src/App.test.tsx、App.tsx] — 新增 `App.test.tsx` 以 `MemoryRouter` 走真實路由（`/`、`/m/profile`、`/change-password`、`/login`、`/register`、員工、訪客）；「個人頁」改連 `/m/profile`
- [x] [Review][Patch] `GET /members/me` 回 `UNAUTHENTICATED` 時登出的分支無測試 [frontend/src/features/identity/ProfilePage.test.tsx]
- [x] [Review][Patch] 並行改 Email 測試放在 `integration`，慣例應放 `tests/concurrency/` [backend/tests/concurrency/test_member_profile_race.py] — 搬移並加 `Barrier` 讓兩請求同時出發
- [x] [Review][Patch] 儲存成功後再改欄位，「資料已更新」仍顯示 [frontend/src/features/identity/ProfilePage.tsx] — 改欄位時 `setDone(false)`，並補測試
- [x] [Review][Patch] 不可改欄位的 422 檢查在 schema 與 service 各寫一次，後者到不了 [backend/app/modules/identity/service.py] — 移除 service 內的檢查，並因此拿掉無作用的 `extra="allow"`
- [x] [Review][Patch] `EMAIL_TAKEN` 文案在 `profileForm.ts` 與 `errors.ts` 不一致 [frontend/src/features/identity/profileForm.ts] — 改用 `messageForError`，統一為「此 Email 已被註冊」
- [x] [Review][Defer] `/m/profile` 的 `RequireAuth` 守衛沒有 App 層測試 [frontend/src/App.tsx] — deferred: 與已記錄的 `/change-password` 守衛測試缺口同類，一併補
- [x] [Review][Defer] 修改 Email（登入帳號）不需重新輸入密碼 [backend/app/modules/identity/service.py] — deferred: 目前無以 Email 重設密碼的流程，風險低；需決定是否要求目前密碼

**Rejected（12）**
- false：登出或換人登入後頁首／個人頁殘留前一位資料（兩個審查層提出）——`AuthProvider.resetOtherQueries` 會移除 `["members","me"]`，登入與登出都會呼叫。
- false：`uq_member_email` 名稱不符會變 500——註冊流程已用 `ON CONFLICT ON CONSTRAINT uq_member_email`，約束存在。
- low：UPDATE 無列時誤報 `EMAIL_TAKEN`——僅會員列被刪且 token 仍有效時發生，修法需新增區分機制，不值得。
- low：`ProfileBody` 只在 mount 時取初始值、載入失敗的 `TypeError` 轉型、員工被授予 `edit_profile` 時未檢查 `principal.kind`、前端缺 Email／電話長度檢查、`layout.css` 寫死 `#fff`／`#e2e8f0`、`setTimeout` 聚焦未清理、`MemberQr` 缺 `member_no` 無測試——情境少見或屬推測，修法需增加防護。
- 已同意不報：`extra="allow"` 無上限與大小寫變體鍵（屬「PATCH 忽略未知欄位」）、新增套件的 license 與體積。
