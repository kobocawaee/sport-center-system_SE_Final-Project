---
title: 'Story 1.1：docker compose 三容器與前後端空殼'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: 'df34257e307fd2a408608726c6c51afb82046bda'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 專案尚無任何程式碼，組員無法以一致的環境啟動後端、前端與資料庫。

**Approach:** 建立 FastAPI 後端空殼（settings、db、health、JSON 日誌）、Vite＋React＋TS 前端空殼（dev proxy 同源轉 `/api`），以及 `docker-compose.yml`（postgres 18 含 `sports_dev`／`sports_test`＋api＋web）、`.env.example`、README 啟動說明。

## Boundaries & Constraints

**Always:** 目錄依架構（`backend/app/{main.py,platform/settings.py,platform/db.py}`、`frontend/src`）；設定只經單一 pydantic-settings `Settings`；`APP_ENV` 缺省 `production`、只接受 `dev|test|demo|production`；schema 不用 `create_all`、不用 SQLite；前端同源、不開 CORS；日誌每行 JSON 含 `request_id`、`principal`、`now`（`now` 此 Story 暫以台北時區 aware 時間產生，Story 1.4 再改接 Clock），且不記錄密碼與 token；所有檔案文字與註解用繁體中文。

**Never:** 不建立 Alembic、Clock、auth、dev 路由、任何資料表（屬 1.2～1.6）；不引入 UI 元件庫；不把 `.env` 提交。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 健康檢查 | `GET /api/v1/health`，DB 可連 | 200 `{"status":"ok","db":"ok"}` | N/A |
| DB 不通 | DB 連線失敗 | 503 `{"status":"error","db":"unavailable"}` | 記錄錯誤，不洩漏連線字串 |
| APP_ENV 未設 | 無環境變數 | `Settings.app_env == "production"` | N/A |
| APP_ENV 非法 | `APP_ENV=staging` | 啟動失敗（驗證錯誤） | pydantic ValidationError |
| 日誌 | 任一請求 | stdout 每行 JSON，含 `request_id`、`now`；回應帶 `X-Request-ID` | N/A |

</frozen-after-approval>

## Code Map

- `docker-compose.yml` -- 新增：`db`（postgres:18，healthcheck，init script 建兩庫）、`api`（uvicorn 單 worker，依賴 db healthy）、`web`（Vite dev server）
- `docker/postgres/init/01-create-databases.sql` -- 新增：建立 `sports_test`（`sports_dev` 由 `POSTGRES_DB` 建立）
- `.env.example` -- 新增：`APP_ENV`、`DATABASE_URL`、`TEST_DATABASE_URL` 等
- `backend/Dockerfile`、`backend/pyproject.toml` -- 新增：Python 3.12，依賴 fastapi、uvicorn、pydantic-settings、sqlalchemy、psycopg[binary]、pytest、httpx
- `backend/app/main.py` -- 新增：組裝 app、`/api/v1` router、request-id middleware、日誌初始化
- `backend/app/platform/settings.py`、`db.py`、`logging.py` -- 新增：Settings、engine/session 工廠、JSON formatter
- `backend/app/api_health.py`（或 `modules` 外的 `health` router） -- 新增：health 端點
- `backend/tests/unit/`、`backend/tests/integration/` -- 新增：settings 與 health／日誌測試（integration 連 `sports_test`）
- `frontend/`（`Dockerfile`、`package.json`、`vite.config.ts`、`src/main.tsx`、`src/App.tsx`、`src/shared/`、`src/features/`、`src/api/`） -- 新增：React 19＋TS＋React Router＋TanStack Query；首頁以 TanStack Query 呼叫 `/api/v1/health` 並顯示；`vite.config.ts` 的 proxy 目標由環境變數指向 `http://api:8000`；CSS 以 viewport meta＋響應式佈局
- `README.md`（專案根） -- 新增：啟動、環境變數、目錄說明
- `.gitignore` -- 新增：`.env`、`venv/`、`node_modules/`、`__pycache__/`、`storage/` 內容
- 不要動：`_bmad/`、`docs/`、`venv/`（既有）

## Tasks & Acceptance

**Execution:**
- [x] `docker-compose.yml`、`docker/postgres/init/01-create-databases.sql`、`.env.example`、`.gitignore` -- 建立三容器環境與兩個資料庫 -- AC 1、2
- [x] `backend/pyproject.toml`、`Dockerfile`、`app/platform/settings.py` -- Settings 與 APP_ENV 驗證 -- AC 3
- [x] `backend/app/platform/db.py`、`logging.py`、`main.py`、health router -- DB 連線、JSON 日誌、request-id、health -- AC 1、4
- [x] `backend/tests/unit/test_settings.py`、`tests/integration/test_health.py`、`test_logging.py` -- 覆蓋 I/O 矩陣 -- 可測試
- [x] `frontend/**` -- 前端空殼、proxy、手機寬度版面 -- AC 1、5
- [x] `README.md` -- 啟動說明（`docker compose up`、測試指令、登入前置） -- 交接

**Acceptance Criteria:**
- Given 全新 clone 且只有 Docker，when `docker compose up`，then 三容器運行，web 首頁經 proxy 取得 `{"status":"ok"}` 與 DB 連線成功
- Given postgres 首次啟動，when 查資料庫清單，then `sports_dev` 與 `sports_test` 皆存在
- Given 未設 `APP_ENV`，when 載入 Settings，then 為 `production`；非法值啟動失敗
- Given 任一 API 請求，when 看 stdout，then 每行 JSON 含 `request_id`、`now`
- Given 手機寬度，when 開首頁，then 版面不破（DevTools 手動確認）

## Implementation Notes

- 直接實作（未派 subagent）。health 路由放在 `backend/app/health.py`（Code Map 原寫 `api_health.py`）。
- 加 `@types/node`（vite.config.ts 用 `process.env`）與 `frontend/package-lock.json`。
- 日誌另提供 `backend/log_config.json`，讓 uvicorn 自身日誌也是 JSON；compose 以 `--no-access-log` 關閉 uvicorn 原生存取日誌，改由 middleware 輸出。
- 驗證：compose 三容器 running、`sports_dev`／`sports_test` 存在、經 web proxy `GET /api/v1/health` 為 `{"status":"ok","db":"ok"}`、pytest 10 passed、`tsc --noEmit` 通過。
- AC 5 已由人工在 DevTools 手機寬度手動確認，版面正常（2026-11-11）。

## Spec Change Log

## Review Triage Log

審查由本 session 自行逐項檢視（未啟動獨立審查 subagent）。

| 發現 | 判定 | 證據 |
|---|---|---|
| 未處理例外（500）時 middleware 不寫存取日誌 | low | `call_next` 拋錯會跳過 `access_log.info`；錯誤處理屬 Story 1.3，不在本 Story，且修正需新增分支 → 不修 |
| 客戶端自帶 `X-Request-ID` 未限制長度／字元 | low | 日誌經 `json.dumps` 輸出，無法注入換行；僅可能產生很長的欄位 → 不修 |
| db 的 5432 對主機公開、預設密碼 | low | 僅限本機開發，`.env` 不提交；README 已說明為開發環境 → 不修 |
| `app = create_app()` 於 import 時建立 engine | false | `create_engine` 為延遲連線，import 不會連 DB；測試與 compose 啟動皆驗證可行 |
| I/O 矩陣五列是否都有測試 | false | 健康檢查、DB 不通、APP_ENV 缺省、APP_ENV 非法、日誌各有測試，皆在 10 passed 內執行 |

### 走查後修正（2026-11-11，人工走查後追加）

- 已修：compose 的 5432／8000／5173 改綁 `127.0.0.1`；middleware 補 `except Exception` 記錄 500 存取日誌（含 `request_id`）後再 raise，並新增測試；README 補 integration 測試須在容器內執行的說明。上表前兩項與第三項的「不修」判定因此被取代。

### Deferred（後續追蹤）

- **→ Story 1.3**：`X-Request-ID` 未限制長度與字元。對外上線前改為 `^[A-Za-z0-9-]{1,64}$`，不符則由伺服器自行產生；Story 1.3 實作時須納入。
- **→ Story 1.3**：未處理例外目前僅記錄日誌並往外拋，統一錯誤回應格式與 `X-Request-ID` 回帶於 500 回應由 1.3 處理。

- **後續追蹤（人工驗證觀察到）**：DB 停止時，每次 `/api/v1/health` 約 4 秒才回 503，加上 TanStack Query 預設重試 3 次，前端約 20 秒才顯示「無法連線後端」。建議：後端為 DB 連線設定逾時（`connect_timeout`）；前端 health 查詢設 `retry: false`。不影響本 Story 驗收。

## Design Notes

health 的 DB 檢查以 `SELECT 1` 實作，不建立任何資料表。`now` 欄位暫由日誌模組內的台北時區時間產生；AD-4 守門測試（Story 1.4）屆時需改接 Clock，並以 `logging.py` 為例外或一併改寫。

## Verification

**Commands:**
- `docker compose up -d --build` -- expected: db、api、web 皆 running／healthy
- `docker compose exec db psql -U $POSTGRES_USER -l` -- expected: 列出 `sports_dev`、`sports_test`
- `curl http://localhost:5173/api/v1/health` -- expected: `{"status":"ok","db":"ok"}`（經 web proxy）
- `docker compose exec api pytest -q` -- expected: 全數通過

**Manual checks (if no CLI):**
- Chrome 開 `http://localhost:5173`，DevTools 縮至手機寬度，版面不破
