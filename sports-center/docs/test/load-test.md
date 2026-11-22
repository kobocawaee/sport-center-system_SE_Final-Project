# 負載測試做法（Story 10.4 AC6／NFR-2）

用 `backend/tools/load_test.py`（Python＋httpx；放在 `backend/` 底下是因為 api 容器只掛載 `./backend`，不改 docker-compose.yml）模擬 **300 位使用者同時操作**主要 API：查空檔 → 預約 → 購票 → 入場 → 報名，記錄 95% 回應時間（p95）與錯誤率。
結果寫在 [test-report.md](test-report.md)。

**與 epics 的差異：** epics 寫「以 `hey` 對主要 API 模擬 300 使用者」；本專案不安裝 `hey`，改用已有的 httpx 寫腳本（人決定）。差別：`hey` 對單一網址重複打；本腳本是 300 位真的登入會員各自走完一段流程，每個請求單獨計時。

## ⚠️ 一定不能打在開發資料庫

腳本會註冊 300 位會員、建立課程場次、預約、購票、扣款，**資料量大且不會自動清掉**。所以：

- 只能在**清空重建的 `sports_demo`** 上跑（做法同 [flow-a.md 0-4](../demo/flow-a.md#0-開始前的準備)）；`sports_dev` 完全不動。
- 腳本自己會擋：**不在 api 容器內執行**、`APP_ENV` 不是 `demo`、`DATABASE_URL` 的資料庫不是 `sports_demo`、目標不是本機，任一不符就**直接結束（結束碼 2）、不送任何請求**。
- **一定要用 `docker compose exec -T api python tools/load_test.py` 執行，不可在主機直接跑**：環境變數只描述執行腳本的程序，在主機上（例如 PowerShell 還留著步驟 1 設的 `APP_ENV`、`DATABASE_URL`）無法代表 api 實際連的資料庫，所以腳本偵測到不在容器內就拒絕。這道守門有單元測試（`backend/tests/unit/test_load_test_guard.py`）。
- 每次重跑都要重建 `sports_demo`（腳本會建立同名課程與時段，重跑會撞課表）。

## 1. 準備：清空重建 `sports_demo`

先確認沒有其他測試或展示正在用 api。在 `sports-center/` 資料夾。**設定環境變數與 `docker compose up -d api` 必須在同一個 shell 裡執行**（否則 api 會以原本的設定啟動）；啟動後先看 `printenv` 是 `demo` 與 `sports_demo` 才能跑腳本：

```powershell
# PowerShell
docker compose stop api
docker compose exec db psql -U sports -d postgres -c "DROP DATABASE IF EXISTS sports_demo;"   # 只刪 demo 資料庫
docker compose exec db psql -U sports -d postgres -c "CREATE DATABASE sports_demo;"
$env:DATABASE_URL = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_demo"
$env:APP_ENV = "demo"; $env:ENABLE_DEV_TOOLS = "true"
docker compose up -d api                      # 啟動時自動 alembic upgrade head 到 sports_demo
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
docker compose exec api printenv APP_ENV DATABASE_URL     # 必須看到 demo 與 …/sports_demo
```

```cmd
:: cmd（命令提示字元）
docker compose stop api
docker compose exec db psql -U sports -d postgres -c "DROP DATABASE IF EXISTS sports_demo;"
docker compose exec db psql -U sports -d postgres -c "CREATE DATABASE sports_demo;"
set DATABASE_URL=postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_demo
set APP_ENV=demo
set ENABLE_DEV_TOOLS=true
docker compose up -d api
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
docker compose exec api printenv APP_ENV DATABASE_URL
```

（`up -d api` 後等幾秒讓 migration 跑完；`create-admin`、`seed-demo` 要各自看到「已建立管理員：admin」「示範資料已就緒」再往下。bash／Git Bash 的 `docker compose exec` 路徑參數前要加 `MSYS_NO_PATHCONV=1`。）

## 2. 執行

```powershell
docker compose exec -T api python tools/load_test.py --users 30   # 先小量試跑，確認流程沒問題
docker compose exec -T api python tools/load_test.py              # 正式：300 位
```

（cmd 相同。`tools/load_test.py` 是相對於容器工作目錄 `/srv/backend`。每次正式跑之前都要重建 `sports_demo`；試跑 30 人建立的課程場次會與正式跑撞課表，所以試跑後也要重建一次。）

腳本流程：準備（不計入量測：dev 時鐘定在 2026-11-05 10:00、建立「負載測試課程」與場次、註冊並登入 300 位會員）→ 300 人同時開始、各自依序操作 → 結束時重設 dev 時鐘、印出報告。

**怎麼算錯誤率：** 2xx 是成功；`VENUE_FULL`（健身房 60 人）、`SESSION_FULL`、`RESERVATION_OVERLAP` 是**預期的業務拒絕**（容量本來就有限，300 位同時入場只有 60 位進得去），另列、不算錯誤；5xx、逾時（60 秒）、連線失敗、其他非預期狀態碼才算錯誤。

## 3. 還原

```powershell
Remove-Item Env:DATABASE_URL, Env:APP_ENV, Env:ENABLE_DEV_TOOLS
docker compose up -d api
docker compose exec api printenv APP_ENV DATABASE_URL     # 必須回到 dev 與 …/sports_dev
```

```cmd
set DATABASE_URL=
set APP_ENV=
set ENABLE_DEV_TOOLS=
docker compose up -d api
docker compose exec api printenv APP_ENV DATABASE_URL
```

不還原的話 api 會一直是 demo 模式、連著 `sports_demo`，之後在容器內跑後端測試會有 12 個失敗。`sports_demo` 可以留著，也可以用 `DROP DATABASE sports_demo;` 丟掉（不影響 `sports_dev`）。

## 4. 解讀時要知道的限制

- api 是**單一 worker**（dev 路由要求，見 docker-compose.yml）、`--reload` 開發模式、argon2 密碼雜湊吃 CPU；數字反映的是**開發環境**，不是正式部署的效能。
- 量測的是 api＋資料庫在同一台機器上、經本機迴路的回應時間，不含瀏覽器與網路。
- 同一台機器上 300 個並行用戶端的腳本本身也會佔 CPU，數字偏保守。
- 腳本不為了數字去改任何設定或業務程式；數字不好就照實記錄。
