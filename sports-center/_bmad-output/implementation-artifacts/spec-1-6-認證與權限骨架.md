---
title: 'Story 1.6：認證與權限骨架'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: '1a547591d3f11bbc76d41cb927b8208b6fb77a52'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 還沒有帳號資料表、密碼雜湊、登入 token、`Principal` 與權限檢查；後續 Story 無法只宣告權限鍵就獲得伺服器端保護，前端也沒有登入狀態與路由守衛。

**Approach:** 建 `member`／`staff` 基本表（Alembic）、`platform/auth.py`（argon2、簽章 token 放 HttpOnly＋SameSite=Lax cookie、每請求重查 DB 的 `current_principal`）、`platform/permissions.py`（完整 FR 1.7 權限表＋`require(permission)`）、Service 層本人檢查輔助；最小登入／登出／`me` 端點供骨架使用；前端 `AuthProvider`、路由守衛、API client 帶 cookie。

## Boundaries & Constraints

**Always:** 會員與員工分表、登入端點分開；`Principal = {kind: member|staff, id, role}`，角色 `front_desk|coach|ops_manager|sys_admin`（會員無角色）；每請求重查 DB（帳號不存在或員工 `status != active` → 401）；權限表只存在 `permissions.py` 一處；未授權 401（訪客）／403（已登入但無權），皆不帶資料；本人檢查在 Service 層，查他人資源回 404；登入失敗一律「帳號或密碼錯誤」（錯誤碼 `INVALID_CREDENTIALS`，401）且不分辨哪一項；日誌與回應不含密碼、token；token 時效與簽章以 `Clock` 計；錯誤沿用 Story 1.3 格式；檔案文字與註解用繁體中文。

**Never:** 不做註冊、改密碼、個人資料、員工管理、停權檢查（Story 2.x、7.x）；不做 CLI（Story 1.8）；不建立 `category_application` 等其他表；不新增 Router／Repository 內的 `commit`；前端守衛不當安全邊界；不開 CORS；production 不得以內建預設金鑰簽 token。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 權限矩陣 | 只掛 `require("manage_venue")` 的測試路由，訪客／會員／工作人員／營運主管／系統管理員各一次 | 401／403／403／403／200 | 401、403 回應無資料 |
| 停用即時失效 | 員工已登入，DB 改 `status='disabled'` 後再請求 | 401 | `UNAUTHENTICATED` |
| 本人檢查 | 會員 A token 呼叫 `member_id` 路徑端點帶 B 的 id | 404 | `NOT_FOUND`，不洩漏存在性 |
| 密碼雜湊 | `Abc12345` | `password_hash` 以 `$argon2` 開頭、不等於明文；正確為真、錯誤為假 | N/A |
| 登入成功 | 正確帳密（員工用 `username`、會員用 `email`） | 200，`Set-Cookie` 含 `HttpOnly` 與 `SameSite=Lax` | N/A |
| 登入失敗 | 帳號不存在／密碼錯／員工已停用 | 401 `INVALID_CREDENTIALS`，三者回應完全相同 | 不計入日誌的明文 |
| token 異常 | 竄改簽章、過期、對應帳號已刪除 | 401 | `UNAUTHENTICATED` |

</frozen-after-approval>

## Code Map

- `backend/pyproject.toml` -- 加 `argon2-cffi>=25.1`；需重建 api 映像
- `backend/migrations/versions/0002_member_staff.py` -- 新增（接 `0001`，手寫）：`member`（`id BIGINT IDENTITY`、`member_no` 唯一且 CHECK `^M[0-9]{6}$`、以序列 `member_no_seq` 產生預設值、`name`、`birth_date`、`phone`、`email` 唯一、`password_hash`、`category` 預設 `general` CHECK 四值、`created_at`；**無帳號狀態欄位**）、`staff`（`name`、`role` CHECK 四值、`phone`、`username` 唯一、`password_hash`、`status` CHECK `active|disabled` 預設 `active`、`created_at`）；downgrade 刪表與序列
- `backend/app/platform/settings.py` -- 加 `secret_key: str | None`、`auth_token_hours`（預設 8）；非 production 無金鑰時用固定開發金鑰，production 無金鑰則簽發 token 時拋錯（不在 Settings 驗證，以免影響既有 production 測試）
- `backend/app/platform/auth.py` -- 新增：`hash_password`／`verify_password`（argon2）、`Principal`、`issue_token`／`parse_token`（HMAC-SHA256 簽章，payload 含 kind、id、exp，時間取自 Clock）、`set_session_cookie`／`clear_session_cookie`（`HttpOnly`、`SameSite=Lax`、production 加 `Secure`）、`current_principal`（可選）與 `require_principal` 依賴：解析 cookie → 查 DB（會員存在；員工存在且 `active`）→ 設 `principal_var`；`auth_router`（`/api/v1/auth`：`POST /member/login`、`POST /staff/login`、`POST /logout`、`GET /me`）；以單一 module 內的簡易 SQLAlchemy 查詢（核心表以 `sa.table`／`Table` 宣告），不建 identity 模組
- `backend/app/platform/permissions.py` -- 新增：`Permission` 常數＋`PERMISSIONS: dict[perm, frozenset[role]]`（FR 1.7 全表；角色含 `member` 與四個員工角色；訪客不在表內）、`allows(principal, perm)`、`require(permission)` 依賴（無 principal→401、不允許→403）。鍵：`view_occupancy`、`edit_profile`、`reserve`、`buy_ticket`、`enroll`、`request_refund`、`view_own_payments`、`register_member`、`maintain_member`、`review_category`、`sell_ticket`、`entry_scan`、`venue_checkin`、`cancel_reservation_for_member`、`refund_ticket_for_member`、`revoke_violation`（工作人員、營運主管）、`view_own_schedule`、`view_roster`、`take_attendance`、`manage_price`、`manage_ticket_type`、`manage_course`、`manage_rule_params`、`view_dashboard`、`manage_venue`、`manage_staff`、`view_all_payments`（工作人員、營運主管）
- `backend/app/platform/ownership.py` -- 新增：`ensure_self(principal, member_id)`，非會員本人（含員工）→ `DomainError("NOT_FOUND")`
- `backend/app/platform/errors.py` -- 註冊 `INVALID_CREDENTIALS`（401，「帳號或密碼錯誤」）；不動其他
- `backend/app/main.py` -- 掛 `auth_router`；中介層已有 `principal_var`，由 `current_principal` 設定；不動中介層
- `backend/app/platform/dev.py` -- 不動（測試路由在測試內以 `app.include_router` 掛）
- `backend/tests/unit/test_auth.py`、`test_permissions.py` -- 雜湊、token 竄改／過期、權限表逐格比對 FR 1.7（矩陣在測試內以獨立文字表重寫一次，不 import `PERMISSIONS`）、grep 斷言權限表只出現在 `permissions.py`
- `backend/tests/integration/test_auth_flow.py` -- 新增：權限矩陣、停用失效、本人檢查、登入／Set-Cookie、登入失敗一致、無資料外洩；`test_migrations.py` 不改（downgrade base 仍須乾淨）
- `backend/tests/conftest.py` -- `KEEP_TABLES` 不變（新表會被清，符合預期）
- `frontend/src/features/auth/`（`AuthProvider.tsx`、`useAuth`、`RequireAuth.tsx`、`permissions.ts`、`LoginPage.tsx`）、`frontend/src/api/client.ts`（`credentials: "include"`）、`src/App.tsx`、`src/api/schema.d.ts`（`gen:api`）-- 登入狀態以 `GET /auth/me` 為準；守衛依權限導向 `/login` 或隱藏；前端權限鍵集合由 `/auth/me` 回傳的 `permissions` 清單提供（不複製權限表）
- `README.md` -- 補認證／權限說明與 `SECRET_KEY`
- 不要動：`scheduler.py`、`clock.py`、`migrations/versions/0001_baseline.py`

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`、`migrations/versions/0002_member_staff.py` -- 依賴與兩張基本表 -- AC 3、migration 往返
- [x] `platform/settings.py`、`auth.py`、`errors.py`、`main.py` -- 雜湊、token、cookie、`current_principal`、登入／登出／me -- AC 2、3、6
- [x] `platform/permissions.py`、`ownership.py` -- 權限表、`require`、本人檢查 -- AC 1、4、5
- [x] `backend/tests/unit/*`、`backend/tests/integration/test_auth_flow.py` -- 覆蓋矩陣 -- AC 1–6
- [x] `frontend/src/features/auth/*`、`client.ts`、`App.tsx`、`schema.d.ts` -- `AuthProvider`、守衛、登入頁 -- 前端

**Acceptance Criteria:**
- Given 只掛 `require("manage_venue")` 的測試路由，when 以五種身分各呼叫，then 訪客 401、會員／工作人員／營運主管 403、系統管理員 200，且 401／403 無資料
- Given 已登入員工被改為停用，when 再發請求，then 回 401
- Given 密碼 `Abc12345`，when 雜湊儲存，then `password_hash` 以 `$argon2` 開頭且驗證正確／錯誤分別為真／假
- Given 會員 A 的 token 呼叫路徑 `member_id` 為 B 的端點，then 回 404
- Given `permissions.py`，when 逐格比對 FR 1.7，then 每格相符且權限表只出現在該檔
- Given 登入回應，when 檢查 Set-Cookie，then 含 `HttpOnly` 與 `SameSite=Lax`
- Given `alembic downgrade base` 再 `upgrade head`，then 兩張表與序列建立／移除乾淨

## Implementation Notes

## Spec Change Log

## Review Triage Log

| 來源 | 發現 | 判定 | 處置／證據 |
|---|---|---|---|
| Blind／Edge | production 無 SECRET_KEY 時帶 cookie 請求變 500 | medium → patch | `current_principal` 捕捉 RuntimeError 視為未登入；新增測試 |
| Edge | token `e=1e999` 等造成 OverflowError | low → patch | `parse_token` 補捕捉 |
| Blind／Edge | 登入欄位無長度上限（argon2 DoS） | medium → patch | pydantic `max_length`；新增測試 |
| Blind | `principal_var` 在同步依賴中設定傳不回中介層 | medium → patch | 改存 `request.state`，中介層記日誌前設定 |
| Blind／Edge | 前端換人登入／登出殘留快取、登出失敗未處理、登入重複送出 | medium → patch | `qc.clear()`、try/finally、`submitting` |
| Gap | Secure 旗標、登出清 cookie、member `/me` 形狀未驗證 | medium → patch | 補整合測試 |
| Blind／Edge | email 大小寫 | medium → defer | 註冊正規化屬 Story 2.1 |
| Blind／Edge | demo 環境使用公開開發金鑰 | medium → defer | 見 deferred-work |
| Blind／Edge | 登入無限速／token 無法撤銷／member_no 超過 999999／`/me` 5xx 被當未登入／RequireAuth 未使用與無元件測試 | low~medium → defer | 超出本 Story 骨架範圍，見 deferred-work |
| Blind | 權限表守門只比對字串 | low → false | 規格要求 grep 斷言，且逐格比對測試已獨立重寫矩陣 |
| Blind | 規格狀態與 sprint-status 不一致、段落未填 | low → false | 流程中暫態，step-05 同步 |

## Design Notes

- 會員無帳號狀態欄位；停權由後續 `suspension` 表處理，不在本 Story。
- `member_no` 由資料庫序列產生（`M`＋6 位補零），避免應用層競態；對外識別只用它。
- `/auth/me` 回 `{kind, id, role, permissions[]}`：前端據此隱藏選單，伺服器仍逐請求檢查。

## Verification

**Commands:**
- `docker compose build api && docker compose up -d api && docker compose exec api pytest -q` -- expected: 全數通過
- `docker compose exec web npm run typecheck && docker compose exec web npm test` -- expected: 無錯誤
