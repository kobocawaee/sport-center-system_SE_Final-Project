# 運動中心整合管理系統（軟體工程期末專案）

中央大學碩一「軟體工程」期末分組專案。程式碼在 [`sports-center/`](sports-center/)，以 FastAPI、PostgreSQL 與 React（TypeScript）開發，用 Docker Compose 啟動。

## 系統簡介

本系統把運動中心的日常營運整合在同一個網站上。會員可以線上註冊、申請身分別折扣、預約場地、購買票券、報名團體課程，並用自己的 QR code 入場。櫃檯工作人員處理身分審核、售票、場地點交與入場離場；教練查看課表、名單並點名；營運主管透過儀表板掌握在場人數、使用率與營收，也能調整各項營運規則的參數。

付款為模擬付款，不會實際扣款。逾時未繳費自動取消、閉館自動離場、候補自動遞補、違規累積停權等規則由系統排程與後端判斷，不靠人工處理。

## 主要功能

| 功能 | 內容 |
| --- | --- |
| 會員與身分管理 | 註冊、登入、修改密碼、個人 QR code、身分別申請與審核、員工帳號與角色權限、站內通知 |
| 場地預約 | 場地與價格維護、空檔查詢、身分別折扣計價、每日預約上限、場地點交、逾時未繳費自動釋出 |
| 票券與入場 | 票種維護、線上購票與櫃檯售票、刷卡入場與離場、在場人數上限、閉館自動離場、即時在場人數 |
| 模擬付款 | 預約、票券、課程共用同一套付款流程，防止重複付款，可查詢付款紀錄 |
| 取消與退費 | 取消預約、票券退費、場地停用時自動取消並全額退款，保存退款紀錄 |
| 違規與停權 | 未到場與缺席自動記點、累積達門檻自動停權、申訴成立時撤銷 |
| 團體課程與候補 | 課程與場次維護、報名、額滿候補與自動遞補、教練名單與點名 |
| 營運管理 | 場地使用率、滿班率、營收儀表板，以及規則參數調整 |

## 使用技術

| 層次 | 技術 |
| --- | --- |
| 前端 | React 19、TypeScript、Vite |
| 後端 | FastAPI、SQLAlchemy、Alembic、APScheduler |
| 資料庫 | PostgreSQL 18 |
| 測試 | pytest（單元、整合、並行）、Vitest |
| 執行環境 | Docker Compose |

## 設計重點

- **模組化單體**：後端依會員、預約、入場、付款、退費、違規、課程、報表等領域分模組。
- **並行控制**：多人同時搶同一時段或最後名額時不超賣，並有對應的並行測試。
- **可控制的時間**：系統時間統一由一個時鐘元件提供，展示與測試時可以快轉。
- **權限控管**：依角色決定可用功能，由後端檢查。

## 相關專案

以下兩個專案放在獨立的 repository，安裝與使用方式見各自的 README。

| 專案 | 說明 |
| --- | --- |
| [sports-center-scanner](https://github.com/kobocawaee/sports-center-scanner) | 會員 QR code 掃碼機。用 webcam 掃會員條碼，呼叫本系統 API 處理入場、出場、場地點交與課程點名；另附管理多台掃碼機的網頁。 |
| [ai-usage-log-skill](https://github.com/kobocawaee/ai-usage-log-skill) | 記錄 AI 使用情形的 Claude Code skill。把對話紀錄整理成紀錄表、關鍵畫面與文字紀錄，供 AI 應用文件使用。 |

## 啟動方式

只需要安裝並開啟 [Docker Desktop](https://www.docker.com/products/docker-desktop/)。以下指令為 Windows PowerShell。

1. 下載專案並進入 `sports-center` 資料夾：

   ```powershell
   git clone https://github.com/kobocawaee/sport-center-system_SE_Final-Project.git
   cd sport-center-system_SE_Final-Project/sports-center
   ```

2. 建立環境設定檔（macOS／Linux 用 `cp .env.example .env`）：

   ```powershell
   Copy-Item .env.example .env
   ```

3. 啟動服務：

   ```powershell
   docker compose up --build
   ```

4. 另開一個終端機，同樣在 `sports-center` 資料夾，植入展示資料：

   ```powershell
   docker compose exec api python -m app.cli seed-demo
   ```

5. 打開 http://localhost:5173

| 服務 | 網址 |
| --- | --- |
| 網頁前端 | http://localhost:5173 |
| 後端 API | http://localhost:8000（健康檢查：`/api/v1/health`） |
| PostgreSQL | localhost:5432 |

若本機的 5432 埠已被占用，在 `.env` 加上 `DB_HOST_PORT=5433`。

## 示範帳號

植入展示資料後可使用，密碼皆為 `Demo1234`。這些帳號只供本機展示。

| 身分 | 登入帳號 |
| --- | --- |
| 會員 | `demo.member@example.com` |
| 長者會員（身分別折扣） | `demo.senior@example.com` |
| 櫃檯工作人員 | `demo_front_desk` |
| 教練 | `demo_coach`、`demo_coach_wang`、`demo_coach_chen`、`demo_coach_lin` |
| 營運主管 | `demo_ops` |
| 系統管理員 | `demo_admin` |

## 展示模式（快轉時間）

要示範待繳費逾時取消、閉館自動離場等與時間有關的功能時，改用以下指令啟動。首頁會出現時間控制面板。

```powershell
$env:APP_ENV="demo"; $env:ENABLE_DEV_TOOLS="true"; docker compose up
```

## 執行測試

服務啟動中，在 `sports-center` 資料夾執行：

```powershell
docker compose exec api pytest -q
```

```powershell
docker compose exec web npm test
```

更多技術說明（時間控制、排程、資料庫 migration、認證與權限）見 [`sports-center/README.md`](sports-center/README.md)。

## 資料夾結構

| 路徑 | 內容 |
| --- | --- |
| [`sports-center/backend/`](sports-center/backend/) | 後端程式與測試 |
| [`sports-center/frontend/`](sports-center/frontend/) | 前端程式與測試 |
| [`sports-center/docs/`](sports-center/docs/) | 專案文件與參考資料 |
| [`sports-center/_bmad-output/`](sports-center/_bmad-output/) | BMAD 產出的規劃與實作紀錄 |
| [`demo-video/`](demo-video/) | Demo 影片的製作腳本 |
| [`SE期末作業參考/`](SE期末作業參考/) | 學長姐的作業，僅供參考，**不是本組作品** |
| 根目錄的 PDF | 題目介紹與 BMAD 課程簡報 |

本專案使用 [BMAD](https://github.com/bmad-code-org/BMAD-METHOD) 搭配 Claude Code 開發。組員的協作方式見 [`組內協作說明.md`](組內協作說明.md)。
