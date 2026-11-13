---
title: 'Story 1.7：規則參數讀取層與交易骨架'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: '4983bc1f7706ce656af6d5543b6334de1cc603c1'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 後續 Story 的 Service 還沒有共用的交易物件（`uow`）、規則參數讀取層與通知協定；各自實作會造成交易邊界不一致、規則數字寫死在程式裡。

**Approach:** 在 `platform/` 新增 `uow.py`（一個交易的上下文：commit／rollback 只在此處）、`rule_params.py`（`RuleParams.get(key)` 依 `value_type` 轉型，每次讀 DB 不快取）、`notify.py`（`Notifier` 協定、no-op 實作與註冊點），並加「Router／Repository 不得 commit」守門測試。純後端，無前端、無 migration。

## Boundaries & Constraints

**Always:** `uow` 由「直接被 Router 或排程呼叫的入口 Service」以 `open_uow(engine, clock)` 開啟，正常離開 commit、任何例外 rollback 並原樣重拋；被跨模組呼叫的函式第一參數收 `uow`、不自行開交易（AD-2）；`uow` 暴露 `session`、`now`（取自 `Clock`）、`rules`（`RuleParams`）、`notifier`；`RuleParams.get` 依 `rule_parameter.value_type` 回 `int`／`Decimal`／`str`，每次讀 DB（參數改了同一呼叫即回新值）；key 不存在拋明確錯誤（`RuleParameterNotFound`，非 `DomainError`，屬程式錯誤）；`Notifier.notify(uow, member_id, event_type, payload)` 為 `Protocol`，預設 `NoopNotifier`，以 `register_notifier` 在啟動時替換、可重置；檔案文字與註解用繁體中文。

**Never:** 不做規則參數的寫入、範圍檢查、`RULE_PARAMETER_OUT_OF_RANGE`、`rule_parameter_log`（Story 9.2）；不建 `notification` 表或 identity 的 `NotificationService`（Story 2.9）；不在 `router.py`／`repository.py` 內 `commit(`；不改 `scheduler.py`、`auth.py` 既有行為；不加快取；不新增 Alembic revision。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 回滾 | Service 在 `open_uow` 內先 INSERT 再丟 `DomainError` | 例外原樣傳出；該筆資料不存在 | N/A |
| 提交 | 同上但不丟例外 | 離開後另一連線可見該筆資料 | N/A |
| 讀整數 | `get("reservation_daily_cap_hours")` | `int` 2；測試把值 UPDATE 為 3 後同一呼叫回 3 | N/A |
| 讀小數／文字 | `get("punch_card_fee_rate")`；`value_type='text'` 的列 | `Decimal("0.10")`；`str` | N/A |
| 不存在的 key | `get("no_such_key")` | 不回 `None` | 拋 `RuleParameterNotFound`（訊息含 key） |
| 通知預設 | 未註冊 Notifier 時 `uow.notifier.notify(...)` | 無動作、不報錯 | N/A |
| 註冊通知 | `register_notifier(fake)` | `uow.notifier` 為 fake，且在 `reset_notifier()` 後復原 | N/A |
| 守門 | 掃描 `app/**/router.py`、`app/**/repository.py` | 無 `commit(`；掃描函式對含 `commit(` 的暫存檔確實回報 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/platform/uow.py` -- 新增：`UnitOfWork`（`session`、`now`、`rules`、`notifier`）與 `open_uow(engine, clock)` contextmanager（`Session(engine)`；成功 commit、例外 rollback 重拋、最後 close）；`commit` 只出現在本檔。`now` 在開啟時取一次 `clock.now()`，同交易內一致
- `backend/app/platform/rule_params.py` -- 新增：`RuleParams(session)`、`get(key)`（`SELECT param_value, value_type FROM rule_parameter WHERE param_key=:k`；`int`／`decimal`→`Decimal`／`text`）、`RuleParameterNotFound`
- `backend/app/platform/notify.py` -- 新增：`Notifier` Protocol、`NoopNotifier`、`register_notifier`／`get_notifier`／`reset_notifier`（模組層單一註冊點）
- `backend/app/platform/clock.py` -- 只讀：沿用 `Clock.now()`，不動；`backend/app/platform/db.py`、`scheduler.py`、`auth.py` -- 不動
- `backend/migrations/versions/0001_baseline.py` -- 只讀：`rule_parameter` 欄位與預設值（`reservation_daily_cap_hours`＝2 int、`punch_card_fee_rate`＝0.10 decimal）
- `backend/tests/unit/test_no_commit_in_router_repository.py` -- 新增：以 `Path.rglob` 掃 `app/` 下檔名為 `router.py`、`repository.py` 者；另以 `tmp_path` 暫存檔驗證掃描函式能抓到 `commit(`（避免目前無此類檔案而空轉）
- `backend/tests/integration/test_uow.py` -- 新增：回滾、提交（用 `migrated_engine` 真 commit；以 `rule_parameter` 的探針列 `x_uow_probe` 當寫入對象，`finally` 清除）、`uow.now` 取自 Clock
- `backend/tests/integration/test_rule_params.py` -- 新增：讀 int／Decimal／text（text 列由測試 INSERT，隨 `db_session` 回滾）、改值後即時反映、不存在的 key
- `backend/tests/unit/test_notify.py` -- 新增：預設 no-op、註冊／重置
- `README.md` -- 補一小節：`open_uow`／`RuleParams`／`Notifier` 用法與「Router／Repository 不得 commit」

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/rule_params.py`、`notify.py`、`uow.py` -- 三個平台元件 -- AC 1–3
- [x] `backend/tests/integration/test_uow.py`、`test_rule_params.py`、`backend/tests/unit/test_notify.py` -- 覆蓋 I/O 矩陣前七列 -- AC 1、2
- [x] `backend/tests/unit/test_no_commit_in_router_repository.py` -- 守門測試 -- AC 3
- [x] `README.md` -- 用法說明

**Acceptance Criteria:**
- Given 一個 Service 函式在 `open_uow` 內先寫入資料再丟 `DomainError`，when 呼叫，then 交易回滾後該筆資料不存在
- Given `RuleParams.get("reservation_daily_cap_hours")`，when 讀取，then 回傳整數 2，且測試把參數改為 3 後同一呼叫回 3、無需改程式
- Given 原始碼，when 掃描 `router.py` 與 `repository.py` 內的 `commit(`，then 無出現

## Implementation Notes

## Spec Change Log

## Review Triage Log

| 來源 | 發現 | 判定 | 處置／證據 |
|---|---|---|---|
| Gap | `uow.notifier` 於存取時讀註冊點未被測試 | medium → patch | `test_uow.py` 新增註冊／重置測試 |
| Blind／Gap | `uow.now`「只取一次」用 FixedClock 看不出來 | low → patch | 新增 advance 後 `now` 不變的測試 |
| Blind／Edge | 只測 `DomainError` 回滾 | low → patch | 新增 `RuntimeError` 回滾測試 |
| Blind／Edge | 守門比對 `commit(` 抓不到 `commit ()` | low → patch | 改 `commit\s*\(` 並補測試 |
| Blind／Edge | 未知 `value_type` 被當文字 | patch（人工審查時決定） | `RuleParams.get` 改為未知型別拋 `ValueError`（訊息含 key）；`test_rule_params.py` 新增替身 session 測試 |
| Edge | `notify` 失敗使整個交易回滾 | false | AD-11 要求通知與交易同生共死 |
| Blind／Edge | rollback 本身失敗遮蔽原例外、KeyboardInterrupt 路徑、`register_notifier` 驗證、探針 key 碰撞、其他檔名、掃描 service 內 commit、損壞資料訊息缺 key、巢狀 `open_uow` | low → reject | 不太會遇到且修法需加防護分支；檔名與範圍規格已限定 |
| Blind | 規格狀態與任務勾選不一致 | false | 流程中暫態 |

## Design Notes

- `open_uow` 自己開 `Session` 而不重用 `get_session`：後者是給 Router 依賴用的唯讀工作階段；寫入交易只能由 Service 入口以 `open_uow` 開。
- `uow.notifier` 於存取時讀取註冊點（非建構時快取），讓啟動後註冊的實作立即生效。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過（含新增測試）
