---
title: 'Story 2.2 登入、登出與修改密碼'
type: 'feature'
created: '2026-11-12'
status: 'done'
baseline_commit: 'ced37223c77fd82efdcce32dbd871757e90fe6b9'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 登入／登出／`/auth/me` 骨架已有，但缺修改密碼、前端分頁籤登入頁與改密碼頁；停用員工目前回 401 而非規格的 403 `ACCOUNT_DISABLED`；會員登入 Email 大小寫敏感；改密碼後舊 token 仍有效。

**Approach:** 登入加限速（已核可方案 A）；新增 `POST /auth/change-password`（identity）；會員與員工加 `password_changed_at`，token 帶簽發時間，早於它即無效；會員登入對 Email 做 `strip().lower()`；前端 `/login` 改為會員／員工分頁籤並新增改密碼頁。

## Boundaries & Constraints

**Always:** 入口 Service 用 `open_uow`；錯誤用 `DomainError`，新碼 `ACCOUNT_DISABLED`（403）、`WRONG_OLD_PASSWORD`（422）、`TOO_MANY_ATTEMPTS`（429）註冊於 identity；時間只經 Clock；先驗舊密碼再驗新密碼並雜湊；密碼與 token 不入日誌；改密碼成功後重發本次 session 的新 token（使用者不被登出）；`/auth/me` 回應不變（不加 `member_no`；**epics 2.2 AC 寫 `member_no` 的那條以 G-12 為準**，epics.md 不改，更正記入 deferred-work）；登入成功後先導到 `/`；停用員工僅在密碼正確時回 403；登入與改密碼欄位可貼上且帶 `autocomplete`；`INVALID_CREDENTIALS` 不導頁。

**限速（已核可）：** 新表 `login_throttle`（PK `(kind, account)`，`failures`、`last_failure_at`、`locked_until`）。計數單位：會員為 `(member, strip().lower() 後 Email)`、員工為 `(staff, username)`；帳號不存在也計。門檻 5 次、鎖 15 分鐘，以 Clock 判斷；距上次失敗逾 15 分鐘則計數重新開始；成功登入刪除該列。鎖定中直接回 429、不驗密碼、不累計。失敗紀錄用獨立短交易（`open_uow`）寫入，確保回 401 時仍 commit；以 `INSERT … ON CONFLICT DO UPDATE` 保證並行安全。停用員工輸入正確密碼（403）不算失敗。`TOO_MANY_ATTEMPTS` 的 `details` 帶 `retry_after_minutes`（剩餘分鐘，無條件進位），前端依 code＋details 顯示「嘗試次數過多，請 {N} 分鐘後再試」，不把 15 寫死在前端；`Retry-After` 標頭（秒）照樣保留。

**已知限制（核可時已接受）：**
1. 帳號鎖定可被濫用：攻擊者故意連續輸錯，即可把他人帳號鎖 15 分鐘（DoS）。不做 IP 限制，因 docker 反向代理後取不到可靠來源 IP。
2. demo 時輸錯 5 次會被鎖 15 分鐘；dev tools 啟用時可用 ClockPanel 快轉時鐘解除，或直接清空 `login_throttle`。
3. 公開註冊端點的防濫用仍未處理（見 deferred-work 2.1 條目）。

**Never:** 不呼叫也不建立 `GET /members/me`；不新增權限鍵；不 commit；`auth.py` 只改本張需要處；migration 手寫。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Email 大小寫 | 註冊 `a@x.com`，以 ` A@X.com ` 登入 | 200 | N/A |
| 帳密錯誤 | Email 不存在／密碼錯／會員與員工端點互用 | 401 `INVALID_CREDENTIALS`，訊息相同 | 無 cookie |
| 停用員工 | 正確密碼 | 403 `ACCOUNT_DISABLED`，無 cookie | 錯密碼仍 401 |
| 改密碼成功 | 舊密碼正確、新密碼合格 | 204；新密碼可登入、舊密碼不可；本 session 仍有效 | N/A |
| 舊 token | 改密碼前簽發的另一個 token | 401（`/auth/me`） | N/A |
| 改密碼失敗 | 舊密碼錯 | 422 `WRONG_OLD_PASSWORD`，密碼不變 | 回滾 |
| 新密碼不合格 | 弱或 >128 碼 | 422 `WEAK_PASSWORD`，密碼不變 | 回滾 |
| 未登入改密碼 | 無 cookie | 401 `UNAUTHENTICATED` | N/A |
| 限速 | 同一「端點＋正規化帳號」連續失敗第 5 次 | 該次仍回 401；之後 15 分鐘內任何嘗試（含正確密碼）回 429 `TOO_MANY_ATTEMPTS` 加 `Retry-After`，不驗密碼 | 無 cookie |
| 限速解除／重置 | 鎖定滿 15 分鐘（Clock）；或鎖定前登入成功 | 恢復正常；成功登入清除失敗計數 | N/A |
| 限速不洩漏 | 不存在的帳號同樣累計 | 同樣第 5 次後回 429 | N/A |
| 日誌 | 登入／改密碼請求 | stdout 不含密碼與 token | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/platform/auth.py` -- `issue_token`／`parse_token`（加簽發時間）、`current_principal`（比對 `password_changed_at`）、`member_login`（lower）、`staff_login`（403）、`_finish_login`；Epic 1 檔案，只改這些
- `backend/migrations/versions/0003_password_changed_at.py` -- 手寫，`member`、`staff` 加 `password_changed_at timestamptz NULL`
- `backend/app/modules/identity/{router,service,repository,schemas,errors}.py` -- `POST /auth/change-password`、錯誤碼
- `backend/app/platform/password_policy.py` -- 重用 `validate_password`，不改
- `backend/tests/integration/test_auth_flow.py` -- `test_login_failures_identical` 的停用員工案例與新 AC 衝突，須調整（Epic 1 測試）
- `backend/tests/integration/test_logging.py` -- 日誌驗證參考
- `frontend/src/features/auth/{LoginPage,AuthProvider}.tsx`、`frontend/src/App.tsx`、`frontend/src/shared/errors.ts`
- `frontend/src/features/devtools/ClockPanel.tsx` -- 以 `/api/dev/clock` 404 探測 dev tools 的寫法，示範帳號清單沿用
- `backend/app/cli/seed.py` -- 示範帳號：demo_front_desk／demo_coach／demo_ops／demo_admin、demo.member@example.com
- UX：`ux-designs/…/EXPERIENCE.md`（登入與入口、錯誤碼對照、示範帳號提示）、`DESIGN.md`（登入頁用會員主題）

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0003_password_changed_at.py` -- 兩表加 `password_changed_at`，並建 `login_throttle` 表 -- 項目 2、3
- [x] `backend/app/platform/auth.py` -- token 加簽發時間、比對、Email lower、停用 403 -- 項目 1、2
- [x] `backend/app/modules/identity/*` -- change-password 端點、`ACCOUNT_DISABLED`、`WRONG_OLD_PASSWORD`、`TOO_MANY_ATTEMPTS`；限速檢查與失敗紀錄（identity 的 service／repository，`auth.py` 兩個登入端點呼叫之）
- [x] `backend/app/main.py` -- 無需改動則不動
- [x] 後端測試：登入／token 失效／改密碼／限速（第 5 次、鎖定、Clock 解除、成功重置、不存在帳號、並行）／日誌／token 簽發比對單元測試；調整 `test_auth_flow.py`
- [x] `frontend/src/features/auth/LoginPage.tsx`（分頁籤、示範帳號）、改密碼頁、`App.tsx`、`shared/errors.ts`（補 `ACCOUNT_DISABLED`、`WRONG_OLD_PASSWORD`、`TOO_MANY_ATTEMPTS` 訊息）、測試
- [x] `frontend/src/api/schema.d.ts` -- `npm run gen:api`
- [x] `deferred-work.md`、`sprint-status.yaml` -- 記三項處理結果、「Story 2.3 接上頁首會員資訊」、「epics 2.2 AC 的 member_no 待更正（以 G-12 為準）」

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，then 全過
- Given 後端 API 變動，when `npm run check:api`，then 無差異

## Implementation Notes

- 直接實作，未派子代理（無明確授權）；審查為自行檢視。Checkpoint 依使用者「核可並繼續實作」。
- `login_throttle` 放 `backend/app/platform/login_throttle.py`（平台層，供 `auth.py` 兩個登入端點呼叫，避免 platform 反向依賴 identity 模組）；錯誤碼仍註冊於 identity。
- 為讓 `DomainError` 能帶 `Retry-After`，`platform/errors.py` 加了可選的 `headers` 參數（Epic 1 檔案，規格外的必要小改，約 3 行）。
- token 簽發時間存微秒整數；`password_changed_at` 以同一函式換算後比較；舊格式（無 `a`）token 在帳號改過密碼後失效。
- 動到的 Epic 1 檔案：`platform/auth.py`、`platform/errors.py`、`tests/integration/test_auth_flow.py`（停用員工案例改為 403）、`tests/unit/test_auth.py`（補測試）、`frontend/src/features/auth/LoginPage.tsx`、`frontend/src/App.tsx`、`frontend/src/shared/errors.ts`（及 `errors.test.ts`）、`frontend/src/shared/layout.css`、`frontend/src/api/schema.d.ts`（重新產生）。`AuthProvider.tsx` 未改。
- 測試：後端 224 項、前端 44 項全過；`npm run typecheck` 通過；重新產生的 `schema.d.ts` 與目前 API 一致（`check:api` 在檔案未 `git add` 時本來就會顯示差異）。

## Spec Change Log

- 2026-11-12 code review（使用者核可，frozen 區塊不改，以此為準）：
  - 限速改為「先預占、再驗密碼」：`login_throttle.begin_attempt` 以 `SELECT … FOR UPDATE` 序列化同帳號請求，驗密碼前先原子地計數 +1（第 5 次起設 `locked_until`），鎖定中直接 429、不驗密碼、不累計；成功登入（或停用員工以正確密碼登入）刪除該列。取代原本的 `ensure_not_locked`＋`record_failure`，避免並行請求繞過 5 次上限。外部行為（第 5 次失敗回 401、之後 429、15 分鐘後解除）不變。
  - 登入失敗後清空密碼欄、帳號保留，焦點移到密碼欄；這是 `epic-2-context.md`「不清空已填內容」通則的例外，理由是登入失敗本來就要重輸密碼。

## Review Triage Log

### Review Findings（code review，2026-11-12）

- [x] [Review][Decision] 限速檢查與失敗計數非原子，並行猜測可超過 5 次（medium）— `ensure_not_locked`、驗密碼、`record_failure` 是三段獨立交易，同時送出的 N 個請求都能通過鎖定檢查，各自跑 argon2 後才記失敗；需決定是接受（補進已知限制）還是改成先 upsert 計數、再依結果驗密碼。[backend/app/platform/login_throttle.py:22-62、backend/app/platform/auth.py:216-248]
- [x] [Review][Decision] 登入失敗後清空密碼欄且未移動焦點（low）— `epic-2-context.md` 寫「失敗後焦點移到第一個錯誤欄、不清空已填內容」，LoginPage 在失敗時 `setPassword("")`；需決定依文件保留密碼，還是維持清空（常見安全慣例）。[frontend/src/features/auth/LoginPage.tsx:79]
- [x] [Review][Patch] 改密碼頁收到 `UNAUTHENTICATED` 只顯示行內錯誤，未導回 `/login`（low）— `epic-2-context.md` 規定僅 `UNAUTHENTICATED` 導回 `/login`；session 過期或被撤銷時使用者卡在表單。[frontend/src/features/auth/ChangePasswordPage.tsx:39-46]
- [x] [Review][Patch] dev tools 偵測用 `status !== 404`（low）— `/api/dev/clock` 無需驗證，改用 `response.ok`，避免 502／5xx 時在非 demo 環境顯示示範帳號清單。[frontend/src/features/auth/LoginPage.tsx:42]
- [x] [Review][Defer] `login_throttle` 可被刻意以隨機帳號字串灌入大量列（medium，未驗證規模）— deferred: 現有 deferred-work 只記「過期列未清理」；需決定清理機制（排程或寫入時順便清除過期列）。
- [x] [Review][Defer] 測試缺口（low）— deferred: ① `App` 層 `/change-password` 的 `RequireAuth` 與「改密碼」連結無測試；② 舊格式（無 `a`）token 在改密碼後的整合測試；③ `ChangePasswordPage` 伺服器端 `WEAK_PASSWORD`／`TOO_MANY_ATTEMPTS`／一般錯誤分支；④ 員工鎖定到期。伺服器端已有 401／規則測試，影響限於 UX 與回歸。

#### Rejected

- 帳號欄位長度無上限導致 500（false）：`MemberLogin.email` 上限 254、`StaffLogin.username` 上限 50，皆小於欄位 `String(254)`。
- 員工 `username` 未 strip 讓計數可被繞過（false）：查詢本身是精確比對，`"sa "` 找不到帳號，換寫法也登不進去。
- 停用員工 403 可當密碼正確的 oracle（已知）：規格明定「僅密碼正確時回 403、不算失敗」，使用者已同意。
- 登入後導向用 `from ?? "/"`（已知）：使用者已同意先導到 `/`，deferred-work 已記。
- 改密碼未限速、`login_throttle` 過期列未清理（已知）：已在 deferred-work。
- 時鐘倒轉後 `password_changed_at` 比較失準（low）：只在 demo ClockPanel 往回撥時發生，修法要改為版本計數，不值得。
- 兩次改密碼並行、改密碼未限制新舊密碼不同、無確認欄（low）：非規格要求，修法需增加規則。
- 每次登入多開連線與一次 DELETE、`setTimeout` 未清理、`DEMO_ACCOUNTS` 寫死（low）：影響可忽略。
- 舊密碼超過 128 碼回通用驗證錯誤而非 `WRONG_OLD_PASSWORD`（low）：實際使用不會遇到。
- 規格 migration 檔名／status／錯誤碼註冊位置與 Code Map 不一致：修法是改規格，依規則不採。

## Design Notes

token 加 `a`（簽發時間，微秒整數）；`current_principal` 在 `password_changed_at` 非空時，要求 token 有 `a` 且 `a >= password_changed_at` 的微秒值，否則視為未登入。改密碼時 `password_changed_at = uow.now`，並以同一個 `now` 簽發新 token，故新 token 必然通過。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全過
- `docker compose exec web npm test` -- expected: 全過
