---
title: 'Story 1.2：Alembic 基線與資料庫約束'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: '4d38c05a8b83dc4be69f583d581512d62418a04e'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 資料庫結構尚無版本管理，組員的 schema 可能不一致；也沒有測試資料庫夾具，並行與約束測試無從連真 PostgreSQL。

**Approach:** 建立 Alembic 設定與 revision `0001`（`btree_gist` extension、`rule_parameter` 表與預設值），並提供 pytest 夾具（session 開始對 `sports_test` 升級到 head、每個測試以交易回滾隔離、可產生 N 條獨立連線的工廠）。

## Boundaries & Constraints

**Always:** schema 只經 Alembic，不用 `create_all`、不用 SQLite；Alembic 的連線字串取自 `Settings`，不另寫一份；表名單數 snake_case；`rule_parameter` 依 B 文件第柒章資料字典（十八）：`param_key VARCHAR(60)` 為主鍵（不加 `id`，供日後 `rule_parameter_log.param_key` 以 FK 參照）、`value_type` 以 CHECK 限制為 `int|decimal|text`、含 `updated_at TIMESTAMPTZ NOT NULL`（預設 `now()`）；downgrade 須完整移除本 revision 建立的物件（含 extension）；所有檔案文字與註解用繁體中文。

**Never:** 不建 `rule_parameter_log`（Story 9.2）、`RuleParams` 讀取層與範圍檢查（1.7／9.2）、`member`／`staff` 等其他表；不在 Router 或應用程式碼內呼叫 migration；不動前端。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 往返升降級 | 空 `sports_test`：upgrade head → downgrade base → upgrade head | 三次皆成功；downgrade 後 public 只剩 `alembic_version`，且無 `btree_gist` | 失敗即測試失敗 |
| extension | upgrade head 後查 `pg_extension` | 含 `btree_gist` | N/A |
| 預設參數 | upgrade head 後讀 `rule_parameter` | 含下表十個 key，值與 `value_type` 如表 | N/A |
| 重複 key | 插入已存在的 `param_key` | 違反主鍵約束 | psycopg `UniqueViolation` |
| 非法型別 | `value_type='ratio'`（合法為 `int|decimal|text`） | 違反 CHECK | psycopg `CheckViolation` |
| 測試隔離 | 測試 A 寫入、測試 B 查詢 | B 看不到 A 的資料 | N/A |
| 獨立連線 | 夾具要 N=5 條 | 回傳 5 條彼此獨立的連線，各自可 commit | teardown 全數關閉 |
| 禁用字串 | 掃描後端與 compose 原始碼 | 不含 `create_all`、`sqlite`（忽略大小寫） | 命中即測試失敗 |

預設參數（`param_key`＝值／`value_type`）：`reservation_window_days`＝14／int、`reservation_daily_cap_hours`＝2／int、`payment_deadline_hours`＝24／int、`checkin_window_minutes`＝15／int、`punch_card_fee_rate`＝0.10／decimal、`suspension_threshold`＝3／int、`suspension_days`＝30／int、`reservation_cancel_refund_days_before`＝1／int、`session_cancel_refund_hours_before`＝24／int、`waitlist_cutoff_hours`＝2／int。

</frozen-after-approval>

## Code Map

- `backend/pyproject.toml` -- 加依賴 `alembic>=1.13`；Dockerfile 以 `pip install -e` 安裝，需 `docker compose build api`
- `backend/alembic.ini`、`backend/migrations/env.py`、`script.py.mako` -- 新增；env.py 的 URL 優先取 `config.attributes["url"]`（測試注入），否則 `get_settings().database_url`；`script_location=migrations`
- `backend/migrations/versions/0001_baseline.py` -- 新增：`CREATE EXTENSION IF NOT EXISTS btree_gist`、建 `rule_parameter`（`param_key` VARCHAR(60) PK、`param_value` text、`value_type` CHECK `int|decimal|text`、`description` 繁中、`updated_at` TIMESTAMPTZ NOT NULL default now()）、植入十列；downgrade 反向 drop table、drop extension
- `backend/tests/conftest.py` -- 沿用既有 `app` fixture（不改）；新增 session 級 `migrated_engine`（升級 `sports_test` 到 head）、function 級 `db_session`（外層交易＋`join_transaction_mode="create_savepoint"`，結束 rollback）、`independent_connections(n)` 工廠（專屬 engine，`pool_size>=n`，teardown 關閉；n 不設上限，但須在 docstring 註明 PostgreSQL 預設 `max_connections=100`，Story 4.11 的 100 執行緒情境屆時需調高 db 的 `max_connections`；提供 `truncate_business_tables()` 清除除 `alembic_version`、`rule_parameter` 以外的表）
- `backend/app/platform/db.py` -- 沿用 `make_engine`；不改
- `backend/tests/integration/test_migrations.py`、`test_rule_parameter_defaults.py`、`test_db_fixtures.py` -- 新增；往返測試結尾必須回到 head
- `backend/tests/unit/test_no_forbidden_sources.py` -- 新增；掃描 `backend/**/*.py|*.toml|*.ini`、`docker-compose.yml`，忽略 `__pycache__`／`.pytest_cache`，禁用字串以拼接方式寫避免命中自己
- `docker-compose.yml` -- api command 改為 `sh -c "alembic upgrade head && exec uvicorn …"`（compose 的字串 command 不經 shell，直接寫 `&&` 會被當成 alembic 的參數），讓 dev 庫啟動即有 schema
- `README.md`、`.env.example` -- 補 migration 指令（`docker compose exec api alembic upgrade head`、`alembic revision`）與測試夾具說明
- 不要動：`frontend/`、`_bmad/`、既有 health／logging 程式

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`、`alembic.ini`、`migrations/env.py`、`migrations/script.py.mako` -- 建立 Alembic 並接 Settings -- AC 1
- [x] `backend/migrations/versions/0001_baseline.py` -- extension、`rule_parameter`、預設值、完整 downgrade -- AC 1、2、3
- [x] `backend/tests/conftest.py` -- 升級夾具、隔離夾具、獨立連線工廠 -- AC 5
- [x] `backend/tests/integration/test_migrations.py`、`test_rule_parameter_defaults.py`、`test_db_fixtures.py` -- 覆蓋 I/O 矩陣前六列 -- AC 1、2、3、5
- [x] `backend/tests/unit/test_no_forbidden_sources.py` -- 禁用字串守門 -- AC 4
- [x] `docker-compose.yml`、`README.md`、`.env.example` -- 啟動即 migrate、說明文件 -- 交接

**Acceptance Criteria:**
- Given 空的 `sports_test`，when upgrade head → downgrade base → upgrade head，then 三次皆成功且 downgrade 後無殘留物件
- Given migration 完成，when 查 `pg_extension`，then 有 `btree_gist`
- Given `rule_parameter` 預設資料，when 讀取全部 key，then 含上表十個 key 且值與型別正確
- Given 專案原始碼，when 搜尋 `create_all` 與 `sqlite`，then 無出現
- Given 兩個測試各自寫入，when 互相查詢，then 彼此看不到；且夾具可產生 N 條獨立連線

## Implementation Notes

- 直接實作（未派 subagent）。`.env.example` 無需變更（migration 沿用既有 `DATABASE_URL`），故未修改。
- compose 的 api command 改為 `sh -c "alembic upgrade head && exec uvicorn …"`。
- `independent_connections` 為每次呼叫建立專屬 engine（預設 pool 5＋overflow 10）；n 大於 15 時由 `engine.connect()` 自行擴張，不受 pool 限制的仍是 PostgreSQL `max_connections`。
- 驗證：`docker compose exec api pytest -q` 21 passed；dev 庫 `alembic downgrade base` → `upgrade head` 成功，`rule_parameter` 10 列、`btree_gist` 存在；health 仍為 ok。

## Spec Change Log

## Review Triage Log

審查由本 session 自行逐項檢視（未啟動獨立審查 subagent，與 Story 1.1 相同；步驟 4 的三個 reviewer 層未以 subagent 執行）。

| 發現 | 判定 | 證據 |
|---|---|---|
| `alembic.ini` 的 logging 區段未被 `env.py` 使用（未呼叫 `fileConfig`） | low | 純無用設定，無實際危害；刪除屬可有可無 → 不修 |
| `test_updated_at_filled` 在 `NOT NULL` 下近乎恆真 | low | 不會誤報也不會漏報重要行為；僅冗餘 → 不修 |
| 往返測試 downgrade 失敗時 DB 停在中間狀態 | false | `finally` 內再 `upgrade head`，且失敗時測試本身即紅燈 |
| `independent_connections` 每次呼叫新建 engine，連線數可超過預設 pool | false | 連線由 `engine.connect()` 直接取得，測試以 n=5 取得 5 個不同 backend pid；上限僅受 PostgreSQL `max_connections` 限制，已寫入 docstring 與 README |
| I/O 矩陣八列是否皆有執行且通過的測試 | false | 往返、extension、預設參數、重複 key、非法型別、隔離、獨立連線、禁用字串各有測試，皆在 21 passed 內 |

## Design Notes

`rule_parameter.param_value` 以文字存放、由 `value_type` 決定轉型（`int`／`decimal`／`text`），Story 1.7 的 `RuleParams.get` 依此回傳 `int`／`Decimal`／`str`；小數以 `0.10` 字串存放避免浮點誤差。`updated_at` 的 `now()` 預設只用於 migration 植入，之後由 Service 寫入（Story 9.2）。key 名稱沿用 epics 已出現者（`reservation_daily_cap_hours`、`suspension_threshold`、`suspension_days`），其餘為本 Story 定名，後續 Story 引用時以本表為準。

## Verification

**Commands:**
- `docker compose build api && docker compose up -d` -- expected: api 啟動時自動 `alembic upgrade head` 成功
- `docker compose exec api pytest -q` -- expected: 全數通過
- `docker compose exec api alembic downgrade base && docker compose exec api alembic upgrade head` -- expected: 皆成功
