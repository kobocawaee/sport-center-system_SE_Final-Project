---
title: 'Story 2.5 工作人員代註冊與會員資料維護'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '239395808945f81d5cf01cdafb10875b330e8dc5'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 現場非會員無法由工作人員代為註冊；工作人員也無法查詢、更正會員資料或重設會員密碼，後續售票、刷卡（Epic 4、5）沒有可呼叫的會員查找函式。

**Approach:** 在 identity 讓 `POST /members` 依呼叫者分流（訪客自註冊／工作人員代註冊），新增 `GET /members?q=`、`PATCH /members/{id}`、`POST /members/{id}/reset-password` 與公開函式 `find_member_by_no_or_qr`；前端在員工殼加入「會員查詢」頁（`/s/members`）：查詢列、會員卡片（基本資料、身分別）、編輯、重設密碼、代註冊，並以「只顯示一次」的 AlertDialog 呈現初始密碼。

## Boundaries & Constraints

**Always:**
- `POST /members` 三種呼叫者：(1) 訪客（無有效 session）＝自行註冊，Story 2.1 行為不變，密碼必填、自填（沒送密碼 → 401 `UNAUTHENTICATED`：註冊頁一定會送密碼，只可能是登入已過期的工作人員，前端據此登出；審查後修訂）；(2) 具 `register_member` 的工作人員＝代註冊，**不收密碼**（body 含 `password` → 400 `VALIDATION_ERROR`），系統產生符合 NFR-3（`validate_password`）的隨機初始密碼（`secrets`，至少 10 碼、同時含英文字母與數字，避開易混淆字元），回 201：會員欄位＋`initial_password`，只在這次回應出現、資料庫只存 argon2 雜湊，回應加 `Cache-Control: no-store`；(3) 已登入的會員、或無 `register_member` 的員工（教練、營運主管、系統管理員）→ 403 `FORBIDDEN`，不建立帳號。訪客自註冊的回應不含 `initial_password` 欄位。
- 代註冊的 Email 同 2.1：去空白、轉小寫，重複 → 409 `EMAIL_TAKEN`（`uq_member_email`，並行安全）；姓名、生日、電話、Email 驗證沿用 2.1 的型別。
- `POST /members/{id}/reset-password`（`maintain_member`）：產生新初始密碼，經 `repository.set_password` **同時寫 `password_hash` 與 `password_changed_at`**，該會員重設前簽發的 cookie 立即失效、舊密碼失效；200 回 `{initial_password}`（僅此一次、`no-store`）；id 不存在 404 `NOT_FOUND`。
- `PATCH /members/{id}`（`maintain_member`）：只收 `name`、`birth_date`、`phone`（`extra="forbid"`）；含 `email`、`password`、`category` 等其他欄位、空本文或 null → 400 `VALIDATION_ERROR`；不存在 404。沒有任何刪除或停用會員的端點（FR 1.8）。
- `GET /members?q=`（`maintain_member`）：`q` 必填、去頭尾空白後不可為空（缺漏或全空白 → 400 `VALIDATION_ERROR`）、最長 50 碼；符合任一即回：`member_no` 完全比對（不分大小寫）、姓名部分比對（不分大小寫，`%`、`_`、`\` 當一般字元）、電話比對（`q` 僅含數字、`+`、`-` 時，去除 `-` 後與電話去除 `-` 後做部分比對）；依 id 排序，**最多 20 筆**；回 `MemberOut` 清單（含 `category`），無結果回 `[]`。
- 公開函式 `find_member_by_no_or_qr(uow, member_no) -> dict | None`（新檔 `identity/public.py`）：第一參數收 `uow`、不開交易；QR 內容即 `member_no`（2.3），去頭尾空白、轉大寫後完全比對，查無回 `None`。
- 權限鍵只用既有 `register_member`、`maintain_member`（僅 `front_desk`）；會員、教練、營運主管、系統管理員 → 403，訪客 → 401（`POST /members` 的訪客例外為自註冊）。Service 用 `open_uow`；argon2 雜湊不在持有連線的交易內做不必要的久佔（沿用 2.4 的作法）。新錯誤碼無；回應一律不含 `password_hash`。
- 前端：員工頁 `/s/members`（`RequireAuth permission="maintain_member"`）；員工側欄只為具 `maintain_member` 者顯示「會員查詢」（用 `Can`）；頁面「代註冊」鈕只為具 `register_member` 者顯示，卡片「編輯」「重設密碼」只為具 `maintain_member` 者顯示。畫面文案依 EXPERIENCE.md：查詢列標籤「查詢會員」、說明「以會員編號、姓名或電話查詢」、送出鈕「查詢」；結果區標題（視覺隱藏）「查詢結果」；卡片標題 `h3`（`tabindex=-1`）、小標 `h4`「基本資料」；欄位標籤姓名、會員編號、生日、電話、Email、身分別；身分別用中文字典（`statusLabel("member_category", …)`）。新畫面用 shadcn 元件（Button、Input、Label、AlertDialog，另新增 Dialog、Checkbox，用已安裝的 `radix-ui` 手寫於 `components/ui/`，不安裝新套件、不跑 shadcn CLI）。
- 初始密碼 AlertDialog（EXPERIENCE.md「初始密碼顯示」）：標題明確標示「初始密碼（只顯示一次）」；密碼為一般可選取文字；「複製」鈕（焦點預設落此，成功以常駐 `role="status"` 播報「已複製」）；警示「請交給會員，關閉後無法再查看」；核取方塊「我已將密碼交給會員」；勾選前「完成」鈕 `aria-disabled="true"` 並以 `aria-describedby` 指向「請先勾選確認」、不可關閉；Esc 與點外部都不關閉。代註冊對話成功後先關閉代註冊 Dialog 再開此 AlertDialog（不疊 Dialog）；密碼只存在 React state，「完成」後清除。
- 失敗處理：代註冊表單在 Dialog 內，失敗時對話保持開啟、已填內容保留、焦點移到第一個錯誤欄或對話內錯誤；`EMAIL_TAKEN` 欄位就地標示（建議行「請改用其他 Email。」）；重設密碼先經 AlertDialog 確認（焦點「返回」，失敗就地 `role="alert"`）。

**Never:**
- 不放「售票、代辦退費、撤銷違規、代取消預約」按鈕，不建任何相關端點（含 `GET /counter/members/{member_no}/reservations`）、不顯示有效票券與違規點數；改在 deferred-work 記一筆。
- 不新增權限鍵、不另寫權限表；不修改 `auth.py` 與 Epic 1 程式（除 `schema.d.ts` 重新產生）；不改 `.docx`；不 commit；不安裝套件。
- `PATCH` 不得改 Email 或密碼；不得有刪除／停用會員端點；日誌與回應除初始密碼那一次外不含密碼。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 訪客自註冊 | 無 cookie、body 含 `password:Abc12345` | 201，行為同 2.1，回應無 `initial_password`，密碼為自填 | 缺 `password` → 401 `UNAUTHENTICATED`（審查後由 400 改） |
| 代註冊 | front_desk、body 無密碼、Email `" New@X.com "` | 201，Email 存 `new@x.com`，回 `initial_password`（合格、僅此次）；該密碼可登入；DB 只有 argon2 | Email 重複 409 `EMAIL_TAKEN`；body 含 `password` 400 |
| 非工作人員呼叫 | 已登入會員／教練／營運主管／系統管理員 | 403 `FORBIDDEN`，不建立 | N/A |
| 查詢 | `M000001`、`王小`、`0912345678`（M000001＝王小明、0912345678） | 三者皆找到，含基本資料與 `category` | `q` 缺漏／空白 400；無結果 `[]`；超過 20 筆只回 20 |
| 修改 | `{name,birth_date,phone}` | 200，持久化 | 含 `email`／`password`／空本文 400；不存在 404 |
| 重設密碼 | 會員已登入（持舊 cookie），工作人員重設 | 200 回新 `initial_password`；舊密碼登入失敗、新密碼可登入；舊 cookie 下一請求 401 | 不存在 404 |
| 權限 | 訪客／會員／教練／營運主管／系統管理員打 GET、PATCH、reset-password | 訪客 401、其餘 403，不回資料、不變更 | N/A |
| 找函式 | `find_member_by_no_or_qr(uow,"M000001")`、小寫、含空白、不存在 | 回會員／同左／同左／`None` | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/identity/{router,service,repository,schemas}.py` -- `POST /members` 改為依 `current_principal` 分流（`Depends(current_principal)`，None＝訪客）；新增三端點掛在同一 router；`MemberRegister.password` 改可選；`set_password`（kind=member）供重設重用；新增 `search_members`、`get_member`（已有）、`update_member_staff`。`MemberOut` 沿用；新增 `MemberProvisioned`（`MemberOut`＋`initial_password`）、`MemberStaffUpdate`、`InitialPassword`。
- `backend/app/modules/identity/initial_password.py` -- 新增 `generate_initial_password()`（`secrets`，呼叫 `validate_password` 自檢）。
- `backend/app/modules/identity/public.py` -- 新增 `find_member_by_no_or_qr`。
- `backend/app/platform/{auth,permissions,password_policy}.py` -- 只呼叫（`current_principal`、`require`、`allows`、`validate_password`），不改。
- `backend/tests/integration/test_member_staff.py`、`tests/unit/test_initial_password.py`、`tests/integration/test_find_member.py`、`tests/concurrency/` 並行代註冊同 Email -- 新增；`test_member_register.py` 原有測試須仍全過。
- `frontend/src/features/members/{MemberLookupPage,MemberCard,MemberFormDialog,InitialPasswordDialog,ConfirmResetDialog,memberApi,memberRules}.tsx|ts` -- 新增；`frontend/src/components/ui/{dialog,checkbox}.tsx` -- 新增；`features/staff/StaffShell.tsx` -- 加「會員查詢」；`App.tsx` -- 路由 `/s/members`；`shared/errors.ts`（建議行）；`api/schema.d.ts` -- `npm run gen:api`；`features/auth/landing.ts` -- 不改。
- 規格參考：`mockups/mock-staff-member-lookup.html`、`EXPERIENCE.md` 的「初始密碼顯示」「會員卡片」。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/identity/{initial_password,public,schemas,repository,service,router}.py` -- 實作矩陣各列
- [x] `backend/tests/**` -- 矩陣各列、舊 cookie 重設後失效、三種 POST 呼叫者、各角色 401／403、`q` 驗證與 20 筆上限、`find_member_by_no_or_qr`、並行同 Email 代註冊、路由表無刪除／停用會員端點
- [x] `npm run gen:api` -- 重新產生 `schema.d.ts`
- [x] `frontend/src/components/ui/{dialog,checkbox}.tsx`、`features/members/*`、`StaffShell.tsx`、`App.tsx`、`shared/errors.ts` -- 前端與元件測試（側欄依權限、查詢三種輸入、代註冊成功→初始密碼對話、Esc／外部點擊不關閉、完成鈕勾選前停用、EMAIL_TAKEN 對話保持開啟、編輯、重設確認與一次性顯示）
- [x] `_bmad-output/implementation-artifacts/{deferred-work.md,sprint-status.yaml}` -- 記延後項（含「各 Story 實作時，在會員查詢卡片加入對應操作按鈕」）、更新狀態

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q`、`docker compose exec web npm test`、`npm run typecheck`、`npm run build`，then 全過
- Given 後端 API 變動，when `npm run check:api`（新檔已 `git add`），then 無差異

## Implementation Notes

- 直接實作，未派子代理（未獲明確授權）；審查為自行檢視。使用者的指示即核准規格（未另停在 Checkpoint 1）。
- 後端：`identity/{initial_password,public}.py` 新增；`router.py`（含 `{member_id}` 的路徑放在 `/members/me` 之後，否則 `me` 會被當成 id）、`service.py`、`repository.py`、`schemas.py` 擴充。`POST /members` 以 `Depends(current_principal)` 分流：無效或過期 cookie 視同訪客；`MemberRegister.password` 改為可選，訪客缺密碼回 401 `UNAUTHENTICATED`（審查後由 400 改）、代註冊帶密碼回 400。回應型別 `MemberProvisioned | MemberOut`；含初始密碼的兩個回應加 `Cache-Control: no-store`。重設密碼經 `repository.set_password` 同時寫 `password_hash` 與 `password_changed_at`。
- 前端：新增 `components/ui/{dialog,checkbox}.tsx`（用已安裝的 `radix-ui` 手寫，未跑 shadcn CLI、未裝新套件）、`features/members/*`；`StaffShell` 加「會員查詢」（`maintain_member`）、`App.tsx` 加 `/s/members`；`shared/errors.ts` 加 `EMAIL_TAKEN` 建議行；`schema.d.ts` 重新產生並 `git add`（`npm run check:api` 無差異）。
- 動到的先前 Story 檔案：Story 2.1～2.3 — `identity/{router,service,repository,schemas}.py`（`POST /members` 簽章與分流、`MemberRegister.password` 改可選）；Story 2.4 — `StaffShell.tsx`、`App.tsx`、`App.test.tsx`（新增案例）；Epic 1 — `shared/errors.ts`、`api/schema.d.ts`（重新產生）。`auth.py`、`permissions.py`、`landing.ts` 未改。
- 測試（審查修正後）：後端 340 項、前端 119 項全過；`npm run typecheck`、`npm run build`（web 容器內）通過；`npm run check:api` 無差異。未做瀏覽器手動確認（已記 deferred-work）。

## Spec Change Log

- 2026-11-13 審查（D1，選 A）：`POST /members` 訪客路徑沒送密碼，由 400 `VALIDATION_ERROR` 改為 401 `UNAUTHENTICATED`（只可能是登入過期的工作人員）；Story 2.1 對應測試（`test_member_register.py` 缺密碼案例）同步改，前端代註冊／編輯／重設對話遇 `UNAUTHENTICATED` 改為登出並導回登入頁。
- 2026-11-13 手動測試：管理員在 `/s/staff` 登出後換工作人員登入，`LoginPage` 依 `location.state.from` 導回 `/s/staff`，顯示「您沒有權限檢視此頁面」且沒有可離開的連結。已修正：`LoginPage` 只在新登入者能進入 `from` 時才導回，否則導到 `landingPath(me)`；`RequireAuth` 的無權限訊息加「回到首頁」連結（連到 `landingPath(me)`）；新增 `features/auth/routeAccess.ts`（`ROUTE_PERMISSION` 路徑對應權限鍵，`canEnter`：會員不進 `/s/`、員工不進 `/m/`、並檢查該頁權限鍵），`App.tsx` 的 `RequireAuth` 改讀同一份對應。動到 Story 2.2 的 `LoginPage.tsx`、`RequireAuth.tsx`；`App.test.tsx` 新增 6 項測試（前端共 125 項全過）。

## Review Triage Log

自行檢視（無子代理）：
- medium：`GET /members?q=` 的 `q` 含 NUL 字元時 PostgreSQL 拋 DataError → 500——已修（router 回 400 `VALIDATION_ERROR`），`find_member_by_no_or_qr` 對含 NUL 的 QR 內容回 `None`，並補測試。
- medium：`/members/{member_id}` 若排在 `/members/me` 之前，會員自己的 `GET／PATCH /members/me` 會被 id 驗證擋成 400——已把含 id 的路徑放最後，並補「me 路徑不被蓋過」測試。
- low：重設密碼不清除登入限速、前端驗證規則重複、查詢上限硬編碼、落地頁、未做瀏覽器手動確認——已記入 deferred-work。
- false：代註冊回應被快取或記入日誌——回應加 `no-store`；請求日誌只記方法、路徑、狀態，不含本文。

### Review Findings

Code review（bmad-code-review，4 個審查層：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor；2026-11-13）。

- [x] [Review][Decision] 登入過期的工作人員做代註冊，得到誤導的「password 必填」400——選 A：訪客路徑沒送密碼改拋 `UNAUTHENTICATED`，前端對話遇到即登出 [backend/app/modules/identity/service.py:23]
- [x] [Review][Patch] 初始密碼對話開啟後，先關閉的表單／確認對話的 `onCloseAutoFocus` 以 `setTimeout` 把焦點搶去背景卡片 h3——代註冊與重設兩處改把 `afterClose` 設為空函式，只有「完成」才回卡片標題；新增偵測 h3 被呼叫 `focus()` 的測試（還原修正時兩處皆轉紅） [frontend/src/features/members/MemberLookupPage.tsx:172,196]
- [x] [Review][Patch] LIKE 跳脫失效（`ESCAPE '\'` 在非原始字串被 Python 吃掉、`"\%"` 為無效跳脫序列）——改用原始字串；補「100%達標」「a_b／axb」「c\d」正向測試；確認無 SyntaxWarning [backend/app/modules/identity/repository.py:83,94,99]
- [x] [Review][Patch] 代註冊的 argon2 雜湊在交易內——移到 `open_uow` 之前 [backend/app/modules/identity/service.py:44]
- [x] [Review][Defer] 工作人員端點無稽核紀錄 — deferred：嚴重度暫標中（未驗證），已記 deferred-work
- [x] [Review][Defer] 工作人員端點無頻率限制／可撈會員清單 — deferred：已併入 deferred-work「公開註冊端點無節流」條目

**Rejected（約 13 項）：** `onReset` 在 try 內（只呼叫 setState，不會丟錯）；搜尋進行中註冊／編輯被晚到結果覆蓋（modal 下極少發生）；重設回應遺失（再重設即可）；`q` 前後空白超過 50 碼才 400；前端查詢框無 `maxLength`；剛好 20 筆的截斷提示（已同意行為）；無效請求體 400 先於 403；缺 `no-store` 測試（`test_member_staff.py` 已有斷言）；回應缺 `initial_password` 靜默（員工路徑必附）；密碼在 `AlertDialogDescription`／空 hint span 等 a11y 細節；缺 PATCH 並行與邊界、剪貼簿失敗測試；規格 status 與 sprint-status 不一致、Code Map 檔名與實作不同（修法為改規格）。

**限制：** 焦點問題只有 jsdom 測試（偵測 `focus()` 呼叫）與程式推導，沒有在真實瀏覽器確認；Radix 的焦點鎖在 jsdom 會把焦點拉回對話框，所以光看 `activeElement` 抓不到。

## Design Notes

POST 分流：`current_principal` 對無效／過期 cookie 回 None，視同訪客（自註冊；沒送密碼則 401，見 Spec Change Log）。`password` 在 schema 設為可選以維持單一 OpenAPI 請求型別；有無密碼的檢查在 Service（訪客必填、工作人員不得帶）。回應型別 `MemberProvisioned | MemberOut`，代註冊多一個 `initial_password`。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全過
- `docker compose exec web npm test` -- expected: 全過
- `npm run typecheck`、`npm run build`（在 `frontend/`）-- expected: 通過
