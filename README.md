# 運動中心整合管理系統（軟體工程期末專案）

中央大學碩一「軟體工程」期末分組專案。我們用 [BMAD](https://github.com/bmad-code-org/BMAD-METHOD) 搭配 Claude Code 產生需求、架構等文件，組員輪流接續使用。

> **目前進度與下一步要輸入的指令** 👉 [`sports-center/交接說明.md`](sports-center/交接說明.md)
>
> **GitHub 通知**（PR、push、留言）會自動發到 Discord 的 `#github更新區` 頻道，發完 PR 不用另外通知審核者。

## 資料夾結構

| 路徑 | 內容 |
| --- | --- |
| [`sports-center/`](sports-center/) | **我們的專案**（BMAD 已安裝在這裡），用 AI 時打開這個資料夾 |
| [`sports-center/_bmad-output/`](sports-center/_bmad-output/) | BMAD 產出的文件（PRD 等） |
| [`sports-center/docs/`](sports-center/docs/) | project brief、教授要求、學長姐文件 A～G |
| [`SE期末作業參考/`](SE期末作業參考/) | 學長姐的完整程式碼，只供參考 |
| 根目錄的 PDF | 題目介紹與 BMAD 課程簡報 |

## 第一次使用

1. 接受 GitHub 的 collaborator 邀請（會寄到你的信箱）。
2. 下載專案：
   ```
   git clone https://github.com/kobocawaee/sport-center-system_SE_Final-Project.git
   ```
3. **設定自己的 git 身分**（每台電腦做一次就好）。email 請用自己 GitHub 帳號的 noreply 信箱，在 GitHub 的 Settings → Emails 可以找到（格式像 `12345678+帳號@users.noreply.github.com`）：
   ```
   git config --global user.name "自己的 GitHub 帳號"
   git config --global user.email "自己的 noreply 信箱"
   ```
   沒設定好的話，GitHub 上的 commit 不會連到你的帳號。**不要讓 AI 幫你設定 git 身分**，它可能會拿 BMAD 設定檔裡的名字（Meowwu）來用。
4. 用 VS Code 打開裡面的 **`sports-center` 資料夾**（不是整個 repo 的根目錄）。
5. 安裝 Node.js（LTS 版）與 Claude Code 擴充套件，並建立 Python 虛擬環境：
   ```
   python -m venv venv
   .\venv\Scripts\activate
   ```
6. 在 Claude Code 輸入 `/bmad`，看到指令清單就代表可以用了。

## ⚠️ 注意事項

- **不要執行 `npx bmad-method install`**：BMAD 已經裝在 repo 裡，重裝會蓋掉現有設定（例如「用繁體中文」）。只有用 GitHub Copilot 的人才需要重裝，且裝完不要把 `_bmad/` 的變更推上來。
- **只打開 `sports-center` 資料夾**：打開整個 repo 時，AI 可能會去搜尋 `SE期末作業參考/` 裡大量的程式碼，浪費 token。
- **不要直接 push 到 `main`**：一律開分支、發 PR，審核後才 merge（見下方「每次接手的流程」）。
- **同一時間只讓一個人跑 BMAD 改同一份文件**，開始前先在群組說一聲，避免衝突。
- **省 token**：用 Sonnet 不要用 Opus、每個 BMAD 流程開一個新對話（詳見交接說明第四節）。
- **留 AI 使用紀錄**：截圖存進 `sports-center/ai-log/`，寫文件 g 要用（佔總分 30%）。

## Demo 環境（期中／期末展示）

展示時需要快轉時間（例如示範待繳費逾時取消、閉館自動離場），所以 demo 環境會開啟開發用路由。系統程式碼尚在實作中，下列是已定案的啟動方式與規則（設計依據：[`sports-center/docs/C-軟體設計文件.md`](sports-center/docs/C-軟體設計文件.md) 的 AD-4、AD-5）：

1. 複製範本：`cp sports-center/.env.demo.example sports-center/.env.demo`。範本內含 `APP_ENV=demo`、`ENABLE_DEV_TOOLS=true`、`WEB_CONCURRENCY=1`。
2. 啟動（docker-compose.yml 於實作階段建立，會讀取 `.env.demo`）：
   ```
   docker compose --env-file sports-center/.env.demo up --build
   ```
3. 植入展示資料：`docker compose exec api python -m app.cli create-admin`，再執行 `python -m app.cli seed-demo`。
4. 快轉時間：
   - `POST /api/dev/clock`（`set`／`advance`／`reset`）調整系統時間。
   - `POST /api/dev/scheduler/tick` 立即執行一次排程，不必等 30 秒。

| `APP_ENV` | 開發用路由 | 說明 |
| --- | --- | --- |
| `dev`、`test`、`demo` | 開啟 | 日常開發、自動化測試、展示 |
| `production`（**缺省值**） | 關閉 | 不註冊路由；`ENABLE_DEV_TOOLS=true` 時應用拒絕啟動 |

忘了設定 `APP_ENV` 時會落到 `production`，這時開發用路由是關閉的，快轉時間的請求會得到 404。

## 每次接手的流程（開分支 → 發 PR → 審核後 merge）

**不要直接 push 到 `main`。** 每個人在自己的分支上做事，做完發 Pull Request（PR），由 kobocawaee 檢查後 merge 進 `main`。

1. **開始前**切回 `main` 抓最新版本，並看交接說明的進度表：
   ```
   git switch main
   git pull
   ```
2. 在群組說一聲「我現在在做 XXX」，**同一時間只讓一個人跑 BMAD 改同一份文件**。
3. **開一個自己的分支**，名稱用「帳號/在做什麼」，例如 `lipohana/architecture`：
   ```
   git switch -c 帳號/在做什麼
   ```
4. 用 BMAD 做事。做完後**更新 [`交接說明.md`](sports-center/交接說明.md) 的進度表與「下一步」指令**。
5. commit 並把分支推上 GitHub（commit 說明請用中文）：
   ```
   git add .
   git commit -m "完成 XXX（姓名）"
   git push -u origin 帳號/在做什麼
   ```
6. **發 PR**：打開 GitHub 的 repo 頁面，按上方黃色提示列的 **Compare & pull request**，寫一下做了什麼，按 **Create pull request**。Discord 的 `#github更新區` 會自動通知，不用另外說。
7. **等 kobocawaee 審核**：
   - 審核者在 PR 的 **Files changed** 分頁逐檔檢查，有問題會直接在那一行留言。
   - 要修改的話，在**同一個分支**上繼續改、commit、`git push`，PR 會自動更新，不用重開。
   - 確認沒問題後，審核者按 **Merge pull request**，再按 **Delete branch** 刪掉分支。
8. merge 之後，下一個人從第 1 步開始（會抓到剛 merge 的內容）。

PR 頁面會顯示每個 commit 的作者。如果看到不是自己的帳號（例如 Meowwu 或 claude），先照「第一次使用」第 3 步修正 git 身分，再發 PR。
