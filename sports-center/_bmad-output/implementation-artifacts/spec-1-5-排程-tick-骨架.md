---
title: 'Story 1.5：排程 tick 骨架'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: 'ce83749d627494cce637bdd43d8f0213875df930'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 逾時取消、閉館離場等排程還沒有共同入口；沒有統一的 job 註冊、逐項交易、防重複處理機制，測試也只能真的等時間。

**Approach:** 建 `platform/scheduler.py`：job registry、`run_due_jobs(now)`（每個待處理項目一個交易、PostgreSQL advisory lock、`SKIP LOCKED` 輔助函式）；APScheduler 每 30 秒以 `Clock.now()` 呼叫；`POST /api/dev/scheduler/tick` 沿用 Story 1.4 的三層 dev 開關；前端時間面板加「觸發 tick」按鈕。

## Boundaries & Constraints

**Always:** job 依「資料狀態與 `now`」判斷到期，不靠「某時刻觸發一次」，重複執行無副作用（AD-5）；單項例外只回滾該項、記錄日誌、tick 繼續；`run_due_jobs(now, …)` 不依賴 APScheduler，測試直接呼叫；APScheduler 自動計時不受 dev tools 開關影響（production 仍註冊）；tick 的日誌時間走 Clock（補 Story 1.4 已知限制）；錯誤格式沿用 Story 1.3；檔案文字與註解用繁體中文。

**Never:** 不實作任何真正的業務 job 內容（三個 job 只註冊空殼，由 Story 2.x／3.x／7.x 填入）；不新增資料表或 migration；不在 `scheduler.py` 以外直接呼叫 APScheduler；不在 `app` 內直接取系統時間（守門測試）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 逐項交易 | 測試 job 3 項，第 2 項丟例外 | 第 1、3 項已提交，第 2 項回滾 | 例外記錄、tick 不中斷、結果計 failed=1 |
| 冪等 | 同一到期項目連跑兩次 | 第二次 processed=0、無副作用 | N/A |
| advisory lock | 另一連線（執行緒）持有 lock | `run_due_jobs` 回 `skipped=True`，不處理任何項目 | N/A |
| SKIP LOCKED | 兩條連線同時取同一批到期列 | 每列只被其中一方處理一次 | N/A |
| production tick | `APP_ENV=production` | `POST /api/dev/scheduler/tick` 回 404；排程器 job 間隔為 30 秒 | N/A |
| dev tick | dev/test/demo、時鐘為 `FixedClock` | 回 200，內容含 `now`、`skipped`、各 job 的 processed／failed | N/A |
| 空殼 job | 三個預設 job | 名稱已註冊，tick 後 processed=0 | N/A |

</frozen-after-approval>

## Code Map

- `backend/pyproject.toml` -- 加 `apscheduler>=3.10,<4`；需重建 api 映像
- `backend/app/platform/scheduler.py` -- 新增：`Job(name, find_due(session, now)->list, handle(session, item, now))`、`JobRegistry`（`register` 名稱重複拋錯）、預設 `registry` 含三個空殼 job、`lock_due_rows(stmt)`（`with_for_update(skip_locked=True)`）、`run_due_jobs(now, engine, registry=…) -> TickResult`（以專用連線 `pg_try_advisory_lock` 取鎖，取不到回 skipped；每項 `Session.begin()` 一個交易，例外回滾＋`logger.exception`）、`build_scheduler(app)`（`BackgroundScheduler`，`interval` 30 秒，`max_instances=1`、`coalesce=True`，wrapper 設 `clock_var` 後呼叫 `run_due_jobs(app.state.clock.now(), app.state.engine)`）
- `backend/app/main.py` -- `create_app` 建 `app.state.scheduler`；lifespan 啟動／關閉 scheduler；不動既有中介層
- `backend/app/platform/dev.py` -- 加 `POST /api/dev/scheduler/tick`（沿用 `dev_router`，因此自動受三層開關）
- `backend/tests/unit/test_no_direct_time_calls.py` -- 不改（守門自動涵蓋 scheduler.py）
- `backend/tests/integration/test_scheduler.py` -- 新增：逐項交易、冪等、advisory lock（兩執行緒）、SKIP LOCKED（兩連線，用測試內建的暫存業務表，teardown 刪除）、空殼 job
- `backend/tests/integration/test_dev_scheduler.py` -- 新增：production 404＋`scheduler.get_jobs()` 間隔 30 秒、dev tick 200、OpenAPI 含／不含路由
- `frontend/src/features/devtools/ClockPanel.tsx`、`src/api/schema.d.ts`（`gen:api`）-- 加「觸發 tick」按鈕與結果摘要
- `README.md` -- 補排程與 tick 說明
- 不要動：`migrations/`、`clock.py`、`errors.py`、`settings.py`

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`、`backend/app/platform/scheduler.py` -- registry、`run_due_jobs`、SKIP LOCKED 輔助、`build_scheduler` -- AC 1–4、6
- [x] `backend/app/main.py`、`backend/app/platform/dev.py` -- 排程器掛載與 dev tick 路由 -- AC 5
- [x] `backend/tests/integration/test_scheduler.py`、`test_dev_scheduler.py` -- 覆蓋矩陣 -- AC 1–6
- [x] `frontend/src/features/devtools/ClockPanel.tsx`、`schema.d.ts` -- 「觸發 tick」按鈕（重新 `gen:api`） -- 前端
- [x] `README.md` -- 說明 -- 交接

**Acceptance Criteria:**
- Given 矩陣各列情境，when 執行，then 結果如矩陣
- Given 測試環境，when 直接呼叫 `run_due_jobs(fixed_now, engine, registry)`，then 不需啟動 APScheduler 即可驅動 job（NFR-10）
- Given dev tools 啟用，when 面板按「觸發 tick」，then 顯示該次結果；未啟用則面板不顯示
- Given `scheduler.py`，when 守門測試掃描，then 無直接取系統時間

## Implementation Notes

- 直接實作（未派 subagent）。後端 `pytest` 100 passed；前端 `gen:api`、`typecheck`、`vitest`（9 passed）通過；實測 `curl POST /api/dev/scheduler/tick` 回三個空殼 job，api 日誌每 30 秒出現「tick 完成」。
- 在執行中的容器以 `pip install` 臨時安裝 APScheduler 驗證；**映像需重建**才會永久包含（`docker compose build api && docker compose up -d api`）。
- 每次自動 tick 會寫一行 info 日誌「tick 完成」（約每 30 秒一行），方便確認排程在跑。
- **交接要求（後續 Story 必須遵守）：** 冪等與並發安全靠「`handle` 在鎖內重查」，引擎不會替 job 把關。凡填入 `expire_pending_reservations`、`complete_finished_reservations`、`auto_exit_at_closing` 等 job 實作的 Story（2.x／3.x／7.x），其驗收條件必須包含：(1) `handle` 以 `lock_due_rows` 重新鎖定並在鎖內重查狀態；(2) 並發測試（兩條連線同時處理同一到期項目，每項只處理一次）；(3) 冪等測試（連跑兩次，第二次 processed=0）。範例可參考 `tests/integration/test_scheduler.py` 的 SKIP LOCKED 與冪等測試。同樣的規範已寫入 `scheduler.py` 的 `Job` docstring。
- **待後續 Story 評估（失敗項目的重試／告警）：** 目前單項處理失敗只回滾該項並寫 `logger.exception`，同一項目若永遠失敗，每 30 秒 tick 會重試一次，沒有退避、失敗計數或告警。本 Story 刻意不處理（現階段沒有真實 job）；實作 `expire_pending_reservations` 等真實 job 的 Story 須評估是否需要：退避或最大重試次數、持續失敗的告警或標記、避免單一毒藥項目每次都佔用 tick 時間。
- 實作中發現測試檔初稿有多餘的 `if False else`／`__import__` 寫法，已改為 `table/column/select/update`。

## Spec Change Log

## Review Triage Log

審查由本 session 自行逐項檢視（未啟動獨立審查 subagent，與前幾個 Story 相同）。

| 發現 | 判定 | 證據 |
|---|---|---|
| 多 worker 的 production 各有一個 APScheduler，tick 會被多個行程輪流執行 | false | advisory lock 保證同時只有一個；job 冪等，輪流執行無副作用 |
| tick 進行中應用關閉，advisory lock 是否殘留 | false | session 層級鎖綁在連線，連線關閉時 PostgreSQL 自動釋放 |
| `find_due` 例外被計為 failed=1 而非逐項 | low | 查詢失敗沒有項目可計，已記錄日誌；不修 |
| `find_due` 回傳大量項目時逐項處理耗時，可能超過 30 秒 | low | `max_instances=1`＋`coalesce=True` 已避免堆疊；現階段無真實 job → 不修 |
| `logger.info(extra={"skipped"})` 不會出現在 JSON 日誌 | low | formatter 只輸出固定的 extra 欄位；訊息本身足夠 → 不修 |
| 測試的 `scheduler_probe` 表若測試中途被強制終止會殘留 | low | fixture 開頭先 `DROP TABLE IF EXISTS`，下次自癒 |

## Design Notes

- **逐項交易：** `find_due` 在短交易內只取待處理項目的識別（不持鎖）；每項各開交易，`handle` 內用 `lock_due_rows` 重新鎖定並在鎖內再檢查狀態，查不到（已被別人處理或鎖住）就直接返回，這是冪等與 SKIP LOCKED 的實際落點。
- **advisory lock：** session 層級 `pg_try_advisory_lock`，持有於專用連線、`finally` 解鎖；連線中斷時 PostgreSQL 自動釋放，不會卡死。多 worker 的 production 各自有 APScheduler，靠此鎖確保同時只有一個在執行。
- **空殼 job：** `find_due` 回空清單，由後續 Story 以同名 job 取代實作。

## Verification

**Commands:**
- `docker compose build api && docker compose up -d api` -- expected: 安裝 APScheduler 並啟動
- `docker compose exec api pytest -q` -- expected: 全數通過
- `docker compose exec web npm run gen:api && docker compose exec web npm run typecheck && docker compose exec web npm test` -- expected: 皆成功

**Manual checks (if no CLI):**
- 開 http://localhost:5173，按「觸發 tick」顯示三個 job 皆 processed=0；api 日誌每 30 秒出現一次排程 tick
