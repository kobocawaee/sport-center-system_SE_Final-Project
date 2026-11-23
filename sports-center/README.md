# 運動中心整合管理系統（sports-center）

## 啟動

只需要 Docker Desktop。

```bash
cp .env.example .env     # Windows PowerShell：Copy-Item .env.example .env
docker compose up --build
```

| 服務 | 網址 | 說明 |
| --- | --- | --- |
| web | http://localhost:5173 | React 前端（Vite dev server，`/api` 經 proxy 轉給 api，同源、不開 CORS） |
| api | http://localhost:8000 | FastAPI；`GET /api/v1/health` 回 `{"status":"ok","db":"ok"}` |
| db | localhost:5432 | PostgreSQL 18，含 `sports_dev`、`sports_test` 兩個資料庫 |

資料庫只在 volume 全新時才會建立 `sports_test`；若曾啟動過舊版，需 `docker compose down -v` 重建。

## 環境變數

見 `.env.example`。`APP_ENV` 只接受 `dev|test|demo|production`，**未設定時後端視為 `production`**，其他值啟動失敗。

## 時間（Clock）與 dev 路由

時間只經 `app/platform/clock.py` 的 `Clock.now()`（台北時區 aware）；Service／Domain／排程不得直接取系統時間（有守門測試）。

- `FixedClock`：固定時間，自動測試用。
- `OffsetClock`：真實時間 ＋ 偏移量，只在 dev tools 啟用時建立，給 demo／手動測試快轉用。
- `SystemClock`：唯讀真實時間，production 只用它。

`POST /api/dev/clock`（`{"action":"set","at":"2026-11-05T10:00:00+08:00"}`、`{"action":"advance","minutes":90}`、`{"action":"reset"}`）與 `GET /api/dev/clock` 只在 dev tools 啟用時存在，三層關閉機制：

1. **不註冊**：`ENABLE_DEV_TOOLS` 有設就依它，否則 `dev|test|demo` 開、`production` 關；關閉時路由不存在（404）。
2. **啟動即擋**：`production` 且 `ENABLE_DEV_TOOLS=true` 啟動失敗；啟用 dev tools 時 `WEB_CONCURRENCY`／`UVICORN_WORKERS` 大於 1 也會失敗（時鐘狀態在記憶體，只能單 worker）。
3. **時鐘不可被改**：production 只建立唯讀 `SystemClock`。

展示（demo）：`APP_ENV=demo ENABLE_DEV_TOOLS=true docker compose up`，首頁會出現時間控制面板，時間會隨現實流動。

## 排程

排程採 tick 模型（`app/platform/scheduler.py`）：單一入口 `run_due_jobs(now, engine)`，job 依資料狀態與 `now` 判斷到期、重複執行無副作用。每個待處理項目各一個交易（單項失敗只回滾該項）；以 PostgreSQL advisory lock 確保同時只有一個實例執行；取列時用 `lock_due_rows`（`FOR UPDATE SKIP LOCKED`）。APScheduler 每 30 秒以 `Clock.now()` 呼叫一次，不受 dev tools 開關影響。

新增 job：建立 `Job(name, find_due, handle)` 並 `registry.register(...)`（三個預設空殼 job 由後續 Story 以同名 job 取代）。測試直接呼叫 `run_due_jobs(fixed_now, engine, registry)`，不需 APScheduler。dev tools 啟用時可用 `POST /api/dev/scheduler/tick`（或首頁面板「觸發 tick」）手動觸發一次，production 回 404。

## 測試

```bash
docker compose exec api pytest -q
```

測試連 `sports_test`（真 PostgreSQL，不使用 SQLite）。

integration 測試需要 `db` 主機名，請在容器內執行；在主機直接跑 pytest 會因無法解析 `db` 而失敗。

compose 的 5432、8000、5173 都只綁定 `127.0.0.1`（僅本機可連，避免同網段他人以預設密碼連入）。若本機已有 PostgreSQL 佔用 5432，在 `.env` 設 `DB_HOST_PORT=5433`。

## 資料庫 migration（Alembic）

schema 只經 Alembic 產生，不使用 `create_all`。api 容器啟動時會先自動執行 `alembic upgrade head`（升級 `sports_dev`）。

```bash
docker compose exec api alembic upgrade head                 # 升級到最新
docker compose exec api alembic downgrade base               # 全部降級
docker compose exec api alembic revision -m "說明"           # 新增 revision（手寫，不用 autogenerate）
```

連線字串取自 `DATABASE_URL`（`migrations/env.py` 經 `Settings` 讀取）。revision `0001` 建立 `btree_gist` extension 與 `rule_parameter`（含預設規則參數）。

### 測試夾具（`backend/tests/conftest.py`）

- `migrated_engine`：測試 session 開始時對 `sports_test` 執行 `alembic upgrade head`。
- `db_session`：每個測試包在外層交易，結束時 rollback，測試之間互不可見。
- `independent_connections(n)`：產生 n 條獨立連線供多執行緒並行測試；teardown 會關閉連線並清空業務表（保留 `rule_parameter`）。PostgreSQL 預設 `max_connections=100`，100 執行緒情境需先調高。

## 目錄

```text
backend/    FastAPI（app/main.py、app/platform/、tests/{unit,integration,concurrency}）
frontend/   Vite + React + TypeScript（src/{api,features,shared}）
storage/    證明文件（不提交內容）
docker/     資料庫初始化 SQL
```

## 手機版面確認（NFR-4 骨架）

用 Chrome／Edge 開首頁，DevTools 切到手機寬度，版面不應破版。

## API 錯誤格式與型別產生（Story 1.3）

- 錯誤一律為 `{"error":{"code","message","details"}}`；Service 丟 `DomainError(code, details)`，狀態碼與繁中訊息由註冊表決定。
  各模組在 `backend/app/modules/<name>/errors.py` 以 `register_errors({"CODE": ErrorSpec(409, "訊息")})` 註冊，並於 `app/main.py` 匯入；前端依 `code` 分支，不比對 `message`，並在 `frontend/src/shared/errors.ts` 補中文訊息。
- 自訂 validator 的錯誤訊息不可包含使用者輸入值（驗證錯誤回應的 `reason` 會原樣帶出該訊息，輸入可能含密碼等敏感資料）。
- 時間輸出用 `app.platform.schemas.TaipeiDatetime`（`+08:00`）；純日期用 `date`（`YYYY-MM-DD`）。
- 後端 API 有變時，在 api 容器啟動的狀態下執行 `docker compose exec web npm run gen:api` 重新產生 `frontend/src/api/schema.d.ts` 並提交。
- 檢查型別是否過期：在主機的 `frontend/` 執行 `npm run check:api`（重新產生後 `git diff --exit-code`；web 容器內沒有 git，也需先 `git add` 新檔才會被偵測）。
- 前端測試：`docker compose exec web npm test`。

## 認證與權限（Story 1.6）

- 會員與員工分表；登入端點 `POST /api/v1/auth/member/login`（Email）、`/auth/staff/login`（員工帳號）、`/auth/logout`、`GET /auth/me`。
- token 以簽章放 HttpOnly＋SameSite=Lax cookie（`session`），每個請求重查資料庫；員工停用立即失效。
- production 必須設定環境變數 `SECRET_KEY`（未設定則無法簽發 token）；dev／test／demo 未設時用固定開發金鑰。
- 權限表只存在 `backend/app/platform/permissions.py`；路由以 `Depends(require("權限鍵"))` 套用；本人檢查用 `platform/ownership.ensure_self`（Service 層）。
- 前端以 `/auth/me` 回傳的權限鍵決定顯示（`features/auth`），不複製權限表，也不是安全邊界。

## 交易、規則參數與通知（Story 1.7）

- 直接被 Router 或排程呼叫的入口 Service 以 `with open_uow(engine, clock) as uow:` 開交易（`app/platform/uow.py`）：正常離開 commit，任何例外 rollback 並原樣重拋。`uow` 提供 `session`、`now`（開啟時取一次 Clock）、`rules`、`notifier`。
- 被跨模組呼叫的函式第一參數收 `uow`，不得自行開交易或 commit。Router 與 Repository 內不得出現 `commit(`（`tests/unit/test_no_commit_in_router_repository.py` 守門）。
- 規則參數：`uow.rules.get("reservation_daily_cap_hours")` 依 `value_type` 回 `int`／`Decimal`／`str`，每次讀資料庫、不快取；key 不存在拋 `RuleParameterNotFound`（程式錯誤）。本層只讀，寫入與範圍檢查屬 Story 9.2。
- 通知：`uow.notifier.notify(uow, member_id, event_type, payload)`，預設 no-op；啟動時以 `register_notifier(impl)` 替換，測試以 `reset_notifier()` 復原。

## CLI：create-admin 與 seed-demo（Story 1.8）

非 HTTP 端點，在 api 容器內執行：

```bash
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
```

- `create-admin`：建立 `sys_admin`；密碼須 ≥8 碼且含英文與數字（`platform/password_policy.py`），帳號已存在或密碼不合規時退出碼 1、不建立帳號。
- `seed-demo`：冪等，以員工 `username`、會員 `email` 判斷是否已存在，重複執行筆數不變；已存在的帳號只略過、不重設其密碼或角色（若先以 `create-admin` 建了同名帳號，其密碼以建立時為準）。後續 Epic 以 `app/cli/seed.py` 的 `@register_seed("名稱")` 註冊 `fn(uow)` 追加示範資料（依註冊順序執行，自行冪等、不 commit）。
- `APP_ENV=production` 時 `seed-demo` 拒絕執行（退出碼 1）。

示範帳密（僅供 dev／demo，密碼皆為 `Demo1234`）：

| 身分 | 登入帳號 |
| --- | --- |
| 工作人員（front_desk） | `demo_front_desk` |
| 教練（coach） | `demo_coach` |
| 教練（coach，示範課程授課：王、陳、林） | `demo_coach_wang`、`demo_coach_chen`、`demo_coach_lin` |
| 營運主管（ops_manager） | `demo_ops` |
| 系統管理員（sys_admin） | `demo_admin` |
| 會員 | `demo.member@example.com` |
| 長者會員（身分別折扣） | `demo.senior@example.com` |
