# 運動中心整合管理系統（軟體工程期末專案）

中央大學碩一「軟體工程」期末分組專案。我們用 [BMAD](https://github.com/bmad-code-org/BMAD-METHOD) 搭配 Claude Code 產生需求、架構等文件，組員輪流接續使用。

> **目前進度與下一步要輸入的指令** 👉 [`sports-center/交接說明.md`](sports-center/交接說明.md)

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
3. 用 VS Code 打開裡面的 **`sports-center` 資料夾**（不是整個 repo 的根目錄）。
4. 安裝 Node.js（LTS 版）與 Claude Code 擴充套件，並建立 Python 虛擬環境：
   ```
   python -m venv venv
   .\venv\Scripts\activate
   ```
5. 在 Claude Code 輸入 `/bmad`，看到指令清單就代表可以用了。

## ⚠️ 注意事項

- **不要執行 `npx bmad-method install`**：BMAD 已經裝在 repo 裡，重裝會蓋掉現有設定（例如「用繁體中文」）。只有用 GitHub Copilot 的人才需要重裝，且裝完不要把 `_bmad/` 的變更推上來。
- **只打開 `sports-center` 資料夾**：打開整個 repo 時，AI 可能會去搜尋 `SE期末作業參考/` 裡大量的程式碼，浪費 token。
- **同一時間只讓一個人跑 BMAD 改同一份文件**，開始前先在群組說一聲，避免衝突。
- **省 token**：用 Sonnet 不要用 Opus、每個 BMAD 流程開一個新對話（詳見交接說明第四節）。
- **留 AI 使用紀錄**：截圖存進 `sports-center/ai-log/`，寫文件 g 要用（佔總分 30%）。

## 每次接手的流程

1. 開始前先抓最新版本，並看交接說明的進度表：
   ```
   git pull
   ```
2. 用 BMAD 做事。
3. 做完後**更新 [`交接說明.md`](sports-center/交接說明.md) 的進度表與「下一步」指令**。
4. 推上 GitHub：
   ```
   git add .
   git commit -m "完成 XXX（姓名）"
   git push
   ```
5. 如果 `git push` 被拒絕，代表別人先推了：先 `git pull` 再 `git push`。出現衝突（conflict）訊息時，先在群組討論再處理。
