---
title: 'Story 1.8：CLI create-admin 與 seed-demo'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: '456530704b590a2cbb4eb000c96d0baa5331857a'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 系統剛架好沒有任何帳號可登入，展示時也只能手動改資料庫；後續各 Epic 沒有共同的地方追加自己的示範資料。

**Approach:** 新增命令列 `python -m app.cli`，含 `create-admin`（旗標指定帳號、姓名、密碼，建立 `sys_admin`）與 `seed-demo`（冪等；以 seed registry 讓後續 Epic 追加示範資料，本 Story 只植入四種角色各一個員工與一個示範會員）。兩者皆非 HTTP 端點；純後端，無前端、無 migration。

## Boundaries & Constraints

**Always:** 寫入一律經 `open_uow(engine, clock)`（commit 只在 `uow.py`）；時間經 `Clock`；密碼以 `hash_password`（argon2）雜湊，不得明文儲存或印出；密碼規則 NFR-3：≥8 碼、含英文與數字，抽成 `platform/password_policy.py` 的純函式供 Story 2.1 重用；`create-admin` 失敗（密碼不合規、帳號已存在）退出碼非 0、不建立帳號、訊息不含密碼；`seed-demo` 以固定自然鍵（員工 `username`、會員 `email`）判斷是否已存在，已存在就略過，連續執行兩次筆數不變；`APP_ENV=production` 時 `seed-demo` 拒絕執行（退出碼非 0）；seed registry 為 `register_seed(name)(fn)` 形式，`fn(uow)` 自行冪等，依註冊順序執行；示範帳密記載於 README；檔案文字與註解用繁體中文。

**Never:** 不新增 HTTP 路由（`create-admin`、`seed-demo` 不得出現在路由表）；不寫登入端點驗證（Story 2.2）；不植入會員以外的示範資料（場地、課程等由後續 Epic 註冊）；不改 `auth.py`、`uow.py`、`scheduler.py` 既有行為；不新增 Alembic revision；不在 router／repository 內 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 建立管理員 | 空庫，`create-admin --username admin --name 管理員 --password Admin1234` | `staff` 一筆 `sys_admin`、`status=active`、`password_hash` 以 `$argon2` 開頭 | N/A |
| 弱密碼 | 密碼 `admin` | 退出碼非 0、`staff` 無新列 | 訊息說明密碼規則 |
| 帳號重複 | 已有 `admin` 再執行 | 退出碼非 0、提示帳號已存在、筆數不變 | 不洩漏既有雜湊 |
| 植入兩次 | 空庫連續 `seed-demo` ×2 | 皆退出碼 0；`staff` 4 筆（四種角色各一）、`member` 1 筆，兩次後不變 | N/A |
| 已有部分資料 | 先 `create-admin`（username 與 seed 的 sys_admin 同名） | `seed-demo` 略過該筆、補齊其餘，不報錯 | N/A |
| production | `APP_ENV=production` 執行 `seed-demo` | 退出碼非 0、提示拒絕、無資料寫入 | 訊息提示改用 dev／demo |
| 路由表 | 掃描 `app.routes` | 無含 `create-admin`、`seed-demo` 的路徑 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/cli/__init__.py`、`__main__.py` -- 新增：以 `argparse` 提供 `create-admin`、`seed-demo` 子命令；`main(argv)` 回退出碼；`Settings()` 取 `database_url`、`app_env`；用 `make_engine` ＋ `SystemClock`（`build_clock` 於 production 即為 SystemClock）
- `backend/app/cli/admin.py` -- 新增：`create_admin(uow, username, name, password, phone)`；先驗密碼、再查 `username` 是否存在，拋 `CliError`（非 `DomainError`）；以 `staff` 表 INSERT
- `backend/app/cli/seed.py` -- 新增：seed registry（`register_seed`、`run_seeds(uow)`）與本 Story 的 `staff-and-member` seed（四角色員工 `demo_front_desk`／`demo_coach`／`demo_ops`／`demo_admin`、會員 `demo.member@example.com`；`member` 必填 `birth_date`、`phone`、`email`、`password_hash`，`member_no`、`category` 有預設）
- `backend/app/platform/password_policy.py` -- 新增：`validate_password(plain)`（≥8、含英文字母與數字），不合規拋 `ValueError`；純函式，供 2.1 重用
- `backend/app/platform/auth.py` -- 只讀：沿用 `hash_password`、`staff_t`、`member_t` 的欄位定義；不改。必要的額外欄位（`name`、`phone` 等）於 CLI 內以 `text()` 或自有 Table 寫入
- `backend/migrations/versions/0002_member_staff.py` -- 只讀：`staff`（`username` unique、`role`／`status` CHECK、`phone` NOT NULL）、`member` 欄位
- `backend/tests/unit/test_password_policy.py`、`backend/tests/integration/test_cli.py` -- 新增：覆蓋 I/O 矩陣；以 `migrated_engine` 真 commit 的測試於 `finally` 清除（參考 `truncate_business_tables`）；路由表測試用 `create_app` 掃 `app.routes`
- `README.md` -- 補一節：兩個指令用法、示範帳密表、production 限制

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/password_policy.py`、`backend/tests/unit/test_password_policy.py` -- 密碼規則與單元測試 -- AC 2
- [x] `backend/app/cli/` -- `__main__`、`admin`、`seed` 與子命令 -- AC 1–5
- [x] `backend/tests/integration/test_cli.py` -- I/O 矩陣七列（含路由表） -- AC 1–6
- [x] `README.md` -- 用法與示範帳密 -- AC 4

**Acceptance Criteria:**
- Given 空資料庫，when 執行 `create-admin --username admin --name 管理員 --password Admin1234`，then `staff` 有一筆 `sys_admin`、啟用、argon2 雜湊
- Given 密碼 `admin`，when 執行 `create-admin`，then 退出碼非 0 且不建立帳號
- Given 已有同名帳號，when 再執行 `create-admin`，then 失敗並提示帳號已存在
- Given 空資料庫，when 連續執行 `seed-demo` 兩次，then 皆成功且筆數不變；README 載明四角色員工與示範會員帳密
- Given `APP_ENV=production`，when 執行 `seed-demo`，then 拒絕執行
- Given 專案路由表，when 搜尋 create-admin、seed-demo，then 不存在

## Implementation Notes

## Spec Change Log

## Review Triage Log

| 來源 | 發現 | 判定 | 處置／證據 |
|---|---|---|---|
| Blind／Edge | 成功訊息在 commit 前印出 | low → patch | `main.py` 改於離開 `with` 後才印 |
| Gap／Blind | 示範帳密、狀態未驗證；與 README 可能不符 | medium → patch | 新增測試以 `verify_password` 驗四員工與會員 |
| Gap／Blind／Edge | seed registry 擴充點（順序、冪等）無測試 | medium → patch | 新增測試暫時註冊額外 seed，`finally` 還原 |
| Blind／Edge | 先以 create-admin 建 demo_admin 時密碼與 README 不符；README 錯字 | low → patch | README 補說明並修錯字 |
| Edge／Blind | production 守門只比對字面值 | false | `Settings.app_env` 為 Literal，非 dev／test／demo／production 啟動即失敗 |
| Edge／Blind | 並行 INSERT 唯一鍵競爭、DB 連線錯誤給 traceback | low → reject | 一次性營運指令不太會遇到；修法需加防護分支 |
| Edge／Blind | 空白／過長輸入、密碼上限、argparse 退出碼 2、重複 seed 名稱、registry reset | low → reject | 同上；規格未要求 |
| Blind | `--password` 旗標會留在 shell 歷史 | low → reject | 規格明定旗標指定密碼 |
| Gap／Blind | `--phone` 與 `python -m` 入口無測試、路由表測試空轉 | low → reject | 規格要求該路由表測試；其餘影響小 |
| Blind | 規格狀態、任務勾選、sprint-status 1.7 不一致 | false | 流程中暫態／與本 Story 無關 |

## Design Notes

- CLI 是「直接被呼叫的入口」，故各子命令各自 `open_uow`；`create_admin(uow, ...)`、各 seed 的 `fn(uow)` 只收 `uow`，不自行 commit，之後可被其他入口重用。
- 示範密碼固定寫在程式與 README（僅供 dev／demo，production 拒絕），如 `Demo1234`；`create-admin` 的密碼只從旗標取，不寫入日誌。
- 退出碼：成功 0；規則錯誤（`CliError`、弱密碼、production 拒絕）1，訊息印到 stderr。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過（含新增測試）
- `docker compose exec api python -m app.cli seed-demo` 連跑兩次 -- expected: 皆退出碼 0，第二次無新增
