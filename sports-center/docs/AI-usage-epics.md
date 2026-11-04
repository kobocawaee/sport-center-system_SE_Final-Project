# AI 使用紀錄：期中 Epic 與 Story 拆解

本文件記錄 2026-11-04 用 Claude Code 搭配 BMAD 切出期中工作票的過程，作為 (g) AI 應用文件的素材。對話截圖請另存進 `sports-center/ai-log/`（檔名建議 `日期_活動_姓名.png`）。

## 一、環境與輸入

| 項目 | 內容 |
| --- | --- |
| 工具 | Claude Code（VS Code 擴充套件），模型 Claude Sonnet 5.5 |
| 使用的 skill | `bmad-create-epics-and-stories`（四個步驟）、`bmad-help` |
| 主要輸入 | 定稿 PRD、架構脊柱（`…2026-11-01/ARCHITECTURE-SPINE.md`）、`docs/C-軟體設計文件.md` 的資料庫約束章節、`docs/D-物件設計文件.md` 的錯誤碼與端點約定 |
| 主要輸出 | `_bmad-output/planning-artifacts/epics.md`（6 個 Epic、44 張 Story、期末功能清單、待確認事項） |
| 指令 | 交接說明第五節的提示詞，要求用 Fast path |

## 二、流程與每一步做了什麼

| 步驟 | AI 做了什麼 | 人做了什麼 |
| --- | --- | --- |
| 啟動 | 依 skill 要執行 `uv run …` 解析設定，但這台電腦沒有 `uv`；AI 改為直接讀 `_bmad/` 的設定檔，沒有跑腳本 | 無 |
| Step 1 萃取需求 | 讀 PRD 並萃取 25 項期中 FR、12 條期中規則、7 條適用的 NFR，加上 16 條來自架構的技術需求，寫入 `epics.md` | 輸入 `C` 確認 |
| Step 2 設計 Epic | 提出 6 個 Epic，並說明與指定結構的 4 項差異（見下節） | 輸入 `C` 核准 |
| Step 3 撰寫 Story | 一次寫完 44 張 Story，每張有對應 FR／規則／AD／NFR、前後端分工、Given/When/Then 驗收條件 | 輸入 `C` 繼續 |
| Step 4 最終驗證 | 逐項檢查 FR 覆蓋、資料表建立時機、前後依賴；發現兩處前向依賴並修正 | 輸入 `C` 完成 |

「Fast path」這個詞 skill 本身沒有定義。AI 的解讀是「減少來回確認」：Step 1 到 4 各只停在 skill 要求的確認點一次，並沒有逐張 Story 讓使用者審閱。

## 三、AI 自行做的設計決策（需要組員確認）

| 決策 | 原因 | 與使用者指定的差異 |
| --- | --- | --- |
| payments 排在 booking 和 access 之前（Epic 3），而不是最後 | 預約與購票的「付款成功才確認／才建票」要呼叫付款核心，放後面這兩個 Epic 就無法完成 | 使用者列「identity、booking、access、payments」的順序，實際順序為 identity → payments → booking → access |
| 新增 Epic 6（SM-2 兩條流程的端到端測試與規則覆蓋表） | SM-1、SM-2 跨 Epic，需要有人負責 | 使用者未要求；若不要可併入 Epic 5 最後一張 |
| R9 併發拆成兩張 Story（4.11 預約、5.11 入場），各放在自己的模組 | 保持垂直切分 | 使用者說「獨立的 story」，可解讀為一張；AI 選兩張 |
| 在 Story 4.5 補上「場地有未來預約則拒絕停用」，在 Story 2.5 定義 `MemberDeactivationGuard` 讓 Story 4.5 註冊 | 避免 Story 2.x、4.1 依賴尚未存在的預約表 | 無 |
| 資料表分散到各 Story 建立（例如 `reservation` 在 4.4） | skill 規定「用到才建」 | 與架構 AD-15「欄位一次到位」不衝突：欄位一次到位，但表在第一個需要的 Story 建 |

## 四、需要人決定、AI 只給預設的事項

完整清單在 `epics.md` 附錄 B，這裡列最重要的：

1. R11 每日預約上限是否計入「已使用」狀態（PRD 只寫待繳費與已確認，AI 依 PRD 實作，但這會讓點交後可再多訂）。
2. 點交時間窗與繳費期限的端點是否含邊界（AI 標 `[ASSUMPTION]`：開始前 15 分鐘與結束時間皆含；`now == payment_deadline` 視為逾期）。
3. 入場時多項規則同時失敗的錯誤優先序。

## 五、AI 的錯誤與限制

- **沒有讀完所有輸入：** AI 讀了 PRD 第 1–717 行與第 1385–1499 行，以及 PRD 的章節索引；PRD §5 的 Use Case 規格（約 650 行）沒有逐段讀，Story 裡的 UC 編號只來自 PRD 的功能說明與 §9。`docs/C`、`docs/D` 也只讀了章節標題、C 的資料庫約束表、D 的錯誤碼與端點約定；兩份設計文件的類別圖與循序圖沒有逐段比對。因此 Story 的欄位名稱、端點路徑是依 PRD 與脊柱推出的建議，可能與 (c)(d) 的細節有出入，開工前要核對。
- **沒有執行任何東西：** 沒有跑任何程式或測試，也沒有檢查 `epics.md` 的格式是否能被 `bmad-sprint-planning` 正確解析。驗證只是文字層面的檢查。
- **自我驗證的盲點：** 寫 Story 與驗證 Story 都是同一個模型。Step 4 找到的兩處前向依賴是它自己寫的；其他沒被找到的問題，要靠組員審閱。
- **操作失誤：**
  - 用 shell 的 heredoc 一次寫入大段文字時失敗（引號衝突），改為先寫暫存檔再合併。
  - Step 4 在使用者尚未選 `C` 前，AI 先把 `status` 設成 `final`，隨即發現並改回 `draft`，使用者選 `C` 後才改成 `final`。
  - 第一版 Story 4.4 的一條驗收條件的時段列舉語意混亂，第一版 Story 4.2 的國定假日例子寫得不清楚，都在合併前修正。
- **Story 大小風險：** Story 4.5（預約規則檢查鏈）和 5.5（刷卡入場）各有約 12–14 條驗收條件，可能超過一個開發 session，必要時再拆。

## 六、截圖建議

存進 `ai-log/` 的畫面：

1. 輸入指令與 Step 1 需求萃取結果。
2. Step 2 的 Epic 結構與與指定結構的差異說明。
3. 某一張 Story（建議 4.11 或 5.11 併發 Story）的完整驗收條件。
4. Step 4 驗證結果與發現的兩處前向依賴修正。
5. 組員審閱 `epics.md` 附錄 B 後的修改記錄（待補）。
