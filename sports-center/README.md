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

## 測試

```bash
docker compose exec api pytest -q
```

測試連 `sports_test`（真 PostgreSQL，不使用 SQLite）。

integration 測試需要 `db` 主機名，請在容器內執行；在主機直接跑 pytest 會因無法解析 `db` 而失敗。

compose 的 5432、8000、5173 都只綁定 `127.0.0.1`（僅本機可連，避免同網段他人以預設密碼連入）。若本機已有 PostgreSQL 佔用 5432，在 `.env` 設 `DB_HOST_PORT=5433`。

## 目錄

```text
backend/    FastAPI（app/main.py、app/platform/、tests/{unit,integration,concurrency}）
frontend/   Vite + React + TypeScript（src/{api,features,shared}）
storage/    證明文件（不提交內容）
docker/     資料庫初始化 SQL
```

## 手機版面確認（NFR-4 骨架）

用 Chrome／Edge 開首頁，DevTools 切到手機寬度，版面不應破版。
