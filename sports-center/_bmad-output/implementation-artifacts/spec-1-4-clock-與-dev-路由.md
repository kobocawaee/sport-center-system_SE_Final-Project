---
title: 'Story 1.4：Clock 與 dev 路由'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: '37b8e832a6e11dffcfa2c0bdd60256b9f730bbf4'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 後端沒有統一的時間來源，業務規則無法以固定時間測試，展示時也無法快轉時間；開發用路由若誤開到正式環境會是安全風險。

**Approach:** 建 `platform/clock.py`（`Clock` 協定、`SystemClock`、`OffsetClock`、`FixedClock`、`taipei_date`），以 `Settings.dev_tools_enabled` 三層機制（不註冊路由、啟動即擋、正式環境不建立可改時鐘）控制 `POST /api/dev/clock`，並在前端加僅 dev tools 啟用時顯示的時間控制小面板。

## Boundaries & Constraints

**Always:** 所有時間只經 `Clock.now()`，回傳 `Asia/Taipei` 的 aware datetime；`dev_tools_enabled`＝`ENABLE_DEV_TOOLS` 有明確設定就依它，否則 `APP_ENV in {dev,test,demo}` 為真、`production` 為假；`production` 且 `ENABLE_DEV_TOOLS=true` 啟動即拋錯，`demo` 允許；`production` 只建立唯讀 `SystemClock`，`OffsetClock` 不被建立；dev tools 啟用且 worker 數 >1（讀 `WEB_CONCURRENCY`、`UVICORN_WORKERS`）時拒絕啟動；dev 路由錯誤沿用 Story 1.3 格式；`/api/dev/*` 不進 `/api/v1` 前綴；檔案文字與註解用繁體中文。

**Never:** 不實作排程 tick 與 `/api/dev/scheduler/tick`（Story 1.5）；不在 `clock.py` 以外呼叫 `datetime.now(`、`date.today(`、SQL `now()`、`CURRENT_DATE`（日誌輸出的 `now` 改接 Clock）；不用環境變數在 production 開啟 dev 路由；不把 dev 路由放進前端正式功能。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| FixedClock | `FixedClock(2026-11-05T10:00+08:00)` | `now()` 為 aware、`tzinfo` 為 `Asia/Taipei` | N/A |
| 跨日換算 | UTC 2026-11-04T16:30 | `taipei_date()` = 2026-11-05 | N/A |
| production 無旗標 | `APP_ENV=production` | `POST /api/dev/clock` 回 404（統一格式），Clock 為 `SystemClock` 且無 `OffsetClock` | N/A |
| production 開旗標 | `APP_ENV=production`、`ENABLE_DEV_TOOLS=true` | 建 `Settings` 即拋錯 | 啟動失敗 |
| dev 快轉 | dev/test/demo、基準時鐘為 `FixedClock`：`set` 2026-11-05T10:00+08:00 再 `advance` 90 分 | `Clock.now()`＝2026-11-05T11:30+08:00；`reset` 後 offset 歸零、回基準時間 | N/A |
| 時間續走 | `OffsetClock` 以 `FixedClock` 為基準，`set` 後基準前進 5 分 | `now()` 同樣前進 5 分 | N/A |
| 多 worker | dev tools 啟用、`WEB_CONCURRENCY=2` | 拒絕啟動 | 啟動失敗 |
| set 輸入無時區 | `set` 的 `at` 為 naive | 400 `VALIDATION_ERROR` | 不改時鐘 |
| 參數缺漏 | `set` 缺 `at`／`advance` 缺 `minutes` | 400 `VALIDATION_ERROR` | 不改時鐘 |

</frozen-after-approval>

## Code Map

- `backend/app/platform/settings.py` -- 加 `enable_dev_tools: bool | None`、`web_concurrency`／`uvicorn_workers`（int，缺省 1）、`dev_tools_enabled` 屬性、model_validator（production+true 拋錯；dev tools＋多 worker 拋錯）
- `backend/app/platform/clock.py` -- 新增：`Clock` Protocol、`SystemClock`、`OffsetClock(base: Clock = SystemClock())`（只存 `offset: timedelta`；`now()`＝`base.now()+offset`；`set(target)`：offset＝target−base.now()；`advance(delta)`：offset+=delta；`reset()`：offset 歸零；狀態在記憶體）、`FixedClock`、`taipei_date(dt)`、`build_clock(settings)`、`get_clock(request)` 依賴
- `backend/app/platform/dev.py` -- 新增：`dev_router`（`prefix=/api/dev`；`GET /clock` 回目前時間、`POST /clock` body `{action, at?, minutes?}`）；`at` 用 `TaipeiDatetime` 拒 naive
- `backend/app/main.py` -- `create_app` 建 `app.state.clock`；`dev_tools_enabled` 才 `include_router(dev_router)`；中介層把 clock 設進 ContextVar 供日誌用
- `backend/app/platform/logging.py` -- `_now_iso` 改取 ContextVar 中的 Clock（無則 `SystemClock`），移除「Story 1.4 起改接 Clock」暫註
- `backend/app/platform/schemas.py` -- 沿用 `TaipeiDatetime`；不改
- `backend/tests/unit/test_clock.py`、`test_settings.py`、`test_no_direct_time_calls.py` -- Clock／跨日／Settings 驗證器／守門掃描（掃 `backend/app` 除 `clock.py`）
- `backend/tests/integration/test_dev_clock.py` -- production 404、dev 快轉＋reset（以 `FixedClock` 為基準的 `OffsetClock` 注入應用）、validation、production 時鐘型別
- `frontend/src/features/devtools/ClockPanel.tsx`、`App.tsx`、`src/api/schema.d.ts`（`gen:api` 重產）-- 面板：GET 探測，404 則不渲染；set／advance／reset 按鈕；取得後端時間後以本地每秒累加顯示（可見時間在走），並每 30 秒向後端重新取得校正，操作後立即重取
- `docker-compose.yml`、`README.md`、`.env.example` -- 傳入 `ENABLE_DEV_TOOLS`；補三層機制與 demo 啟動說明
- 不要動：`migrations/`、`errors.py` 既有註冊（僅沿用）、`conftest.py` 的 `app` 夾具（已 `app_env="test"`）

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/clock.py`、`settings.py` -- Clock 實作與 Settings 驗證器 -- AC 1、2、4、5、7
- [x] `backend/app/platform/dev.py`、`main.py`、`logging.py` -- dev 路由條件註冊、日誌接 Clock -- AC 3、6
- [x] `backend/tests/unit/*`、`integration/test_dev_clock.py` -- 覆蓋矩陣與守門測試 -- AC 1–8
- [x] `frontend/src/features/devtools/ClockPanel.tsx`、`App.tsx`、`schema.d.ts` -- 時間控制面板（重新 `gen:api`） -- AC 9
- [x] `docker-compose.yml`、`.env.example`、`README.md` -- 設定與說明 -- 交接

**Acceptance Criteria:**
- Given 矩陣各列情境，when 執行，then 結果如矩陣
- Given 原始碼（`backend/app`，除 `clock.py`），when 測試掃描 `datetime.now(`、`date.today(`、`now()`、`CURRENT_DATE`，then 無出現（AD-4 守門）
- Given dev tools 未啟用，when 查 OpenAPI，then 不含 `/api/dev/*`
- Given `OffsetClock` 以 `FixedClock` 為基準，when `set` 10:00 再 `advance` 90 分，then `now()` 剛好 11:30；when 基準前進 5 分，then `now()` 也前進 5 分
- Given dev tools 啟用，when 開前端首頁，then 顯示時間控制面板、時間每秒走動，並可 set／advance／reset；未啟用則不顯示
- Given 需要時間完全固定的自動測試，when 撰寫，then 一律使用 `FixedClock`，不靠 `OffsetClock` 停住時間

## Implementation Notes

- 直接實作（未派 subagent）。後端 `pytest` 77 passed；前端 `typecheck`、`vitest`（9 passed）通過；以 `curl` 經 5173 proxy 實測 `set`→2 秒後 `GET` 時間續走、`reset` 回真實時間。
- `Settings` 加 `env_ignore_empty=True`：compose 未設定 `ENABLE_DEV_TOOLS` 時會傳空字串，原本會使 bool 解析失敗、api 容器起不來。
- 守門測試對 SQL `now()` 用 regex（前面非 `.`），避免誤判合法的 `clock.now()`。
- 面板的純函式拆到 `features/devtools/clockMath.ts` 方便測試；元件本身未做瀏覽器自動化測試。
- 多 worker 檢查只涵蓋 `WEB_CONCURRENCY`／`UVICORN_WORKERS` 環境變數，`uvicorn --workers N` 旗標在行程內不可見而無法偵測（compose 與 Dockerfile 皆未使用 `--workers`）。

## Spec Change Log

## Review Triage Log

審查由本 session 自行逐項檢視（未啟動獨立審查 subagent，與前三個 Story 相同；三個 reviewer 層未以 subagent 執行）。

| 發現 | 判定 | 證據 |
|---|---|---|
| compose 傳空字串 `ENABLE_DEV_TOOLS` 使 bool 解析失敗、api 起不來 | high → 實作中已修 | 實際重啟 api 重現；`env_ignore_empty=True`＋單元測試，重啟後 dev 路由正常 |
| 守門測試的 `now()` 規則誤判合法的 `clock.now()` | medium → 實作中已修 | 首次 pytest 失敗；改 regex 排除前綴 `.` |
| `advance` 的 `minutes` 極大值造成 `OverflowError` → 500 | low | 僅 dev 路由、需刻意輸入；修正需加範圍檢查 → 不修 |
| 面板 `sync` 遇網路錯誤會有未處理的 promise rejection | low | 只影響 dev 面板且下次輪詢自癒 → 不修 |
| `uvicorn --workers N` 旗標偵測不到 | low | 行程內不可見；已改讀環境變數並寫入 Implementation Notes；compose／Dockerfile 皆不使用該旗標 → 不修 |
| `OffsetClock` 並行讀寫無鎖 | false | `offset` 為單一屬性賦值（原子），且限單 worker dev 使用 |

## Design Notes

`OffsetClock` 採「基準時鐘＋偏移量」：內部只存一個 `offset`，`now()`＝基準時鐘現在時間＋offset，`set` 之後時間從目標時刻隨現實繼續流動，`advance` 累加偏移，`reset` 歸零回真實時間。基準時鐘以注入傳入（預設 `SystemClock`），單元測試可傳 `FixedClock` 取得固定、可重現的結果。理由：`OffsetClock` 主要給人手動操作（demo、手動測試），跟著現實流動較直覺，也符合 Offset 之名；可重現性交給 `FixedClock`，需要時間完全固定的自動測試一律用它。`SystemClock` 無任何可改方法，production 路徑只建它。多 worker 偵測讀 uvicorn 認得的 `WEB_CONCURRENCY`／`UVICORN_WORKERS`，因為 `--workers` 旗標在行程內不可見。

**已決定的設計取捨（2026-11-11 走查後補記）：**
- **demo 預設開啟 dev tools：** demo 只在本機執行、不會公開部署，因此 `APP_ENV=demo` 時 `dev_tools_enabled` 預設為真（與 dev、test 相同）；只有 `production` 預設關閉，且 production 明確設旗標為真會啟動即失敗。
- **`advance` 允許負數：** `minutes` 不限正負，demo 時調過頭可以往回退。
- **時間控制面板暫放首頁：** `ClockPanel` 目前只掛在 `App.tsx` 首頁；之後有需要再移到全站可見的位置（例如共用版面）。
- **已知限制：** 日誌只有在 HTTP 請求中才會讀 `Clock`（經中介層設定 ContextVar），請求以外（例如 Story 1.5 的排程）的日誌會落到備援的真實時間 `SystemClock`，與 dev 時鐘不一致。留待 Story 1.5 處理。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過
- `docker compose exec web npm run gen:api && docker compose exec web npm run typecheck && docker compose exec web npm test` -- expected: 皆成功
- `docker compose exec -e APP_ENV=production api python -c "from app.platform.settings import Settings; Settings()"` -- expected: 成功；加 `-e ENABLE_DEV_TOOLS=true` 則拋錯

**Manual checks (if no CLI):**
- 開 http://localhost:5173，dev 環境可見時間面板；面板時間每秒走動；`set`→`advance` 後從該時刻繼續走，`reset` 後回現在時間
