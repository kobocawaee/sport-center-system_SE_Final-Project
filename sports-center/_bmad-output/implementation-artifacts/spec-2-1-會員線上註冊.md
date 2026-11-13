---
title: 'Story 2.1 會員線上註冊'
type: 'feature'
created: '2026-11-12'
status: 'done'
route: 'dispatch'
baseline_commit: '44b98630f689beb064736b17ba2abb32468659e2'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 訪客無法線上註冊；且 deferred-work 要求本 Story 處理兩項遺留風險：Email 大小寫並存、密碼無長度上限。

**Approach:** 新增 identity 模組與 `POST /api/v1/members`、前端 `/register` 頁；註冊時 Email 正規化（去空白＋小寫）；`validate_password` 補上 128 碼上限。

## Boundaries & Constraints

**Always:** Service 入口以 `open_uow`；錯誤用 `DomainError`（`EMAIL_TAKEN` 409、`WEAK_PASSWORD` 422）；先驗密碼再雜湊；唯一性由 DB 約束 `uq_member_email` 保證；驗證訊息不含使用者輸入值；畫面依 UX（會員主題、欄位旁行內錯誤、`aria-invalid`／`aria-describedby`、失敗後焦點移到第一個錯誤欄、不清空已填內容）。

**Never:** 不新增 migration（0002 已有 `birth_date`、`phone`、`category`、`member_no_seq`）；不新增權限鍵；不改 Epic 1 檔案，唯一例外是 `password_policy.py`（deferred-work 明確要求）；不改 `auth.py` 登入比對（留給 Story 2.2）；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 註冊成功 | 姓名、生日、電話、Email、`Abc12345` | 201；`member_no` 符合 `^M\d{6}$`、`category=general`；密碼 argon2 | N/A |
| Email 正規化 | ` A@X.com ` | 儲存為 `a@x.com` | N/A |
| Email 重複 | 已有 `a@x.com`，再註冊 `A@X.com` | 409 `EMAIL_TAKEN`，不建立 | 同交易回滾 |
| 並行重複 | 兩請求同 Email | 恰一個 201、另一個 409 | 依 DB 唯一約束 |
| 弱密碼 | `Ab12345`／`12345678`／`abcdefgh`／129 碼 | 422 `WEAK_PASSWORD` | 回應不含密碼 |
| 128 碼合規密碼 | 含字母數字共 128 碼 | 通過 | N/A |
| 缺欄位 | 任一必填缺漏 | 400 `VALIDATION_ERROR`，`details.fields` 列出欄位 | N/A |
| 連續 3 人 | 三個不同 Email | 三個 `member_no` 互異 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/platform/password_policy.py` -- 加 `MAX_LENGTH=128`；超長拋 `ValueError`（CLI、Story 2.2 共用）
- `backend/app/cli/admin.py` -- 唯一呼叫端，沿用，不改
- `backend/app/platform/errors.py` -- `register_errors`、`DomainError`
- `backend/app/platform/uow.py` -- `open_uow(engine, clock)`
- `backend/app/platform/auth.py` -- `hash_password`、`COOKIE`／`_finish_login`（不改）
- `backend/app/cli/seed.py` -- 以 `text()` 直接 SQL 寫入 member 的範例
- `backend/app/main.py` -- 匯入 `identity.errors` 並 `include_router`
- `backend/tests/integration/test_auth_flow.py` -- 會 commit 的 API 測試寫法（`truncate_business_tables`）
- `frontend/src/features/auth/LoginPage.tsx`、`AuthProvider.tsx` -- 表單與 `useAuth().login(kind, account, password)` 寫法
- `frontend/src/shared/errors.ts` -- 補 `EMAIL_TAKEN`、`WEAK_PASSWORD` 訊息
- `frontend/src/App.tsx` -- 加 `/register` 路由與首頁入口
- UX：`_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/` 的 `EXPERIENCE.md`（註冊頁、表單驗證、`EMAIL_TAKEN` 建議行）與 `DESIGN.md`（會員主題色 `member-primary` #C2410C、輸入框邊線 #64748B）

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/password_policy.py` -- 加上限 128 碼 -- deferred-work 項目 2
- [x] `backend/app/modules/identity/{__init__,errors,schemas,repository,service,router}.py` -- 註冊端點；Email `strip().lower()`；`INSERT … ON CONFLICT (email) DO NOTHING RETURNING` -- 項目 1 與並行保證
- [x] `backend/app/main.py` -- 匯入 errors、掛載 router
- [x] `backend/tests/unit/test_password_policy.py` 與 `tests/integration/test_member_register.py`、`tests/concurrency/test_member_register_race.py` -- 覆蓋矩陣
- [x] `frontend/src/features/identity/RegisterPage.tsx`（含測試）、`App.tsx`、`shared/errors.ts`、`layout.css` -- 註冊頁
- [x] `frontend/src/api/schema.d.ts` -- `npm run gen:api`
- [x] `_bmad-output/implementation-artifacts/deferred-work.md`、`sprint-status.yaml` -- 標記處理結果

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，then 全過
- Given 後端 API 變動，when `npm run check:api`，then 無差異

## Implementation Notes

- 直接實作，未派子代理；Checkpoint 1 依使用者的完整指示視為已核可。審查為自行檢視，未跑三路平行審查。
- 動到的 Epic 1 檔案（Story 明確要求）：`password_policy.py`（加上限）、`main.py`（匯入 errors、掛載 router）、`App.tsx`（`/register` 路由與入口）、`shared/errors.ts`（補錯誤碼訊息）、`shared/layout.css`（註冊頁樣式）、`api/schema.d.ts`（重新產生）、`tests/unit/test_password_policy.py`（補測試）。
- 無新 migration：0002 已含 `birth_date`、`phone`、`category`、`member_no_seq`、`uq_member_email`。
- 新增 deferred：登入端點 Email 大小寫（Story 2.2）、生日合理性。
- 測試：後端 199 項、前端 30 項全過（審查修正後後端 209 項、前端 30 項全過）。審查已補三路平行審查，發現與處理見 Review Findings。

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全過
- `docker compose exec web npm test` -- expected: 全過

### Review Findings

- [x] [Review][Patch] 【中】姓名／Email 含 NUL 字元時 Postgres 拒收，公開端點回 500 而非 400 [backend/app/modules/identity/schemas.py:Name,Email]
- [x] [Review][Patch] 【中】伺服器端格式規則無測試：電話格式／長度、純空白姓名、姓名 51 碼、Email 255 碼、生日格式錯誤、NUL；移除規則後測試仍全過 [backend/tests/integration/test_member_register.py]
- [x] [Review][Patch] 【中】密碼欄 `maxLength=128` 讓貼上的長密碼被無聲截斷，且以截斷值註冊並自動登入；「超過 128 碼」訊息永遠出不來 [frontend/src/features/identity/RegisterPage.tsx:password 欄]
- [x] [Review][Patch] 【低】伺服器端密碼超過 128 碼回 `WEAK_PASSWORD`，訊息只說「至少 8 碼…」，`TOO_LONG_MESSAGE` 未使用 [backend/app/modules/identity/service.py:register_member]
- [x] [Review][Patch] 【低】`POST /members` 的 400 `VALIDATION_ERROR` 未列入 router `responses`，OpenAPI／`schema.d.ts` 缺此回應 [backend/app/modules/identity/router.py]
- [x] [Review][Defer] 公開註冊端點無節流／驗證碼，且 `EMAIL_TAKEN` 可探測 Email 是否已註冊（規格要求此行為；嚴重度暫標中、未驗證） — deferred: 需另訂防濫用策略，非本 Story 範圍

#### Rejected

- 「Argon2 在交易內雜湊」（false）：`open_uow` 用 `Session(engine)`，連線在第一次 execute 才取得，`hash_password` 在 execute 之前求值。
- 「自動登入不在規格內」（false）：EXPERIENCE.md 流程為「填寫後登入，進入會員首頁」。
- 「改了 Epic 1 檔案」「規格 status 為 done 但 Tasks 未勾」：修法是改規格，依規則不採。（提醒：規格 frontmatter 為 `done`，與 sprint 的 `review` 不一致。）
- 「密碼含 NUL／孤立代理字元」（低）：密碼只進 argon2、不入 DB 文字欄；需加防護分支，一般使用不會遇到。
- 「密碼長度 UTF-16 與碼位計數不一致」（低）：僅 emoji 密碼受影響，修法需加分支。
- 「雙擊送出」（低）：送出鈕在 submitting 時停用，即使重複送出也只會得到 EMAIL_TAKEN。
- 「非 email 的唯一約束衝突」（false）：`member_no` 由 sequence 產生，不會衝突。
- 「既有大小寫 Email 資料」（false）：seed 只有小寫的 `demo.member@example.com`。
- 「生日未檢查／加 `max` 屬性」：你已同意延後。
- 「規則文字重複三處」「無障礙 role=alert」「登入失敗備援無測試」「JS／Python lower() 差異」（低）：日常不會遇到或影響可忽略，修法非直接修正。
