# Epic 1 Context: 專案骨架與共用基礎

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

讓開發團隊以 `docker compose up` 啟動 postgres、api、web 三個容器，並提供 migration、Clock、排程 tick、認證／權限、規則參數、API 錯誤格式、OpenAPI 型別產生與 CLI 等共用基礎，讓其餘 Epic 在其上平行開發。專案沒有 starter template，骨架由本 Epic 自行建立。

## Stories

- Story 1.1: docker compose 三容器與前後端空殼
- Story 1.2: Alembic 基線與資料庫約束
- Story 1.3: API 錯誤格式與 OpenAPI 型別產生
- Story 1.4: Clock 與 dev 路由
- Story 1.5: 排程 tick 骨架
- Story 1.6: 認證與權限骨架
- Story 1.7: 規則參數讀取層與交易骨架
- Story 1.8: CLI create-admin 與 seed-demo

## Requirements & Constraints

- 所有權限檢查在伺服器端；會員只能存取自己的資料（NFR-5）。
- 所有日期時間以台北時間（Asia/Taipei, UTC+8）為準；測試環境可模擬系統時間；規則參數集中管理（NFR-8、NFR-10）。
- 密碼 ≥8 碼、含英文與數字，以 argon2 雜湊，不得明文儲存或寫入日誌（NFR-3）。
- 瀏覽器支援最新 Chrome／Edge 桌面版；首頁在手機寬度版面不破（NFR-4 骨架）。
- 測試分 `unit`／`integration`／`concurrency`，以 `R<n>` 標記對應規則；測試連真 PostgreSQL（`sports_test`），不用 SQLite。

## Technical Decisions

- 模組化單體：Router → Service → Repository，Domain 為無 I/O 純函式；模組各自擁有自己的資料表，跨模組只走公開 Service；Router 與 Repository 不得 commit，一個請求一個交易。
- 技術棧：PostgreSQL 18、Python ≥3.12、FastAPI、SQLAlchemy 2.1＋Alembic、psycopg 3、pydantic-settings、APScheduler 3.x、argon2-cffi、pytest；React 19＋Vite＋TypeScript＋React Router＋TanStack Query、Node 24 LTS。
- 目錄：`backend/app/{main.py,cli.py,platform/,domain/,modules/}`、`backend/migrations/`、`backend/tests/{unit,integration,concurrency}`、`frontend/src/{api,features,shared}`、`storage/certificates/`、根目錄 `docker-compose.yml`。
- 設定只經單一 `Settings`；`APP_ENV` ∈ `dev|test|demo|production`，缺省 `production`；前端以 Vite dev proxy 同源轉發 `/api`，不開 CORS。
- schema 只經 Alembic（不用 `create_all`）；postgres 容器含 `sports_dev` 與 `sports_test` 兩庫。
- 日誌為 JSON 結構化輸出到 stdout，含 `request_id`、`principal`、`now`，不記錄密碼與 token。
- Clock：時間只經 `platform/clock.py`；dev 路由 `/api/dev/*` 僅在 dev tools 啟用時註冊（三層關閉機制），production 為 404，啟用 dev tools 時只能單 worker。
- 排程為 tick 模型 `run_due_jobs(now)`，job 冪等，`FOR UPDATE SKIP LOCKED`＋advisory lock，APScheduler 每 30 秒呼叫。
- REST `/api/v1`，OpenAPI 為契約唯一來源；錯誤格式 `{"error":{"code","message","details"}}`；列舉值英文 snake_case；時間帶 `+08:00`。
- 認證：會員／員工分表，HttpOnly＋SameSite=Lax cookie，每請求重查帳號狀態；權限表只存在 `platform/permissions.py`。
- 慣例：主鍵 `BIGINT IDENTITY`，欄位 `*_at`／`*_date`／`amount_*`，表名單數 snake_case。

## Cross-Story Dependencies

- Story 1.1 的骨架（settings、db、compose）是 1.2～1.8 的前提。
- Story 1.4 的三層 dev 開關被 1.5 的 `/api/dev/scheduler/tick` 沿用。
- Story 1.2 建 `rule_parameter`，1.7 提供讀取層；`rule_parameter_log` 延到 Story 9.2。
- Story 1.1 的「日誌不含密碼與 token」驗證由 Story 2.2 補測試。
- Story 1.6 建 `member`、`staff` 基本表，1.8 的 CLI 依賴之。
