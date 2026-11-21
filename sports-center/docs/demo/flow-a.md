# 流程 A 示範腳本：長者預約羽球場（註冊 → 身分別 → 預約 → 付款 → 點交）

對應 Story 10.1。自動化版本是 `backend/tests/e2e/test_flow_a.py`（證明這條流程在後端可行）；本檔是給組員在 **Chrome 與 Edge** 照著操作的畫面腳本，最後附人工檢核表。

固定示範時間 **2026-11-05（週四）10:00**；使用日 **2026-11-06（週五）**；羽球場A 平日 NT$ 200，長者 5 折（0.50）→ **NT$ 100**。

---

## 0. 開始前的準備

### 0-1. 需要的前提

- 已安裝 Docker Desktop，且在 `sports-center/` 資料夾（有 `docker-compose.yml` 的那層）操作。
- Chrome、Edge 皆為最新穩定版；記下版本號（檢核表要填）。
- 示範用 PDF 在 `backend/tests/e2e/fixtures/sample-certificate.pdf`（e2e 測試上傳的也是這份，並有測試檢查它的結構；請勿拿殘缺檔上傳）。

### 0-2. 為什麼要乾淨資料

流程會**註冊新帳號**（`shufen@example.com`），Email 不可重複；上一輪展示留下的帳號、預約、身分別申請，會讓這一輪撞名或看到舊資料。另外「另一位會員逾期」那段使用 `demo.member@example.com`，它若有違規點數或被停權會被擋下（見 0-5）。所以展示前必須用乾淨資料庫，或換一個全新的資料庫。

### 0-3. 方式一：清空整個開發資料庫（最乾淨）

> ## ⚠️ 警告：這會刪除整個開發資料庫的所有資料
> `docker compose down -v` 會**連同 `pgdata` volume 一起刪除**：`sports_dev`（你平常手動測試的所有會員、預約、付款、課程…）與 `sports_test` 都會**永久消失**，無法復原。
> 只有在確定這個資料庫裡沒有要保留的東西時才執行。不確定就改用 0-4。
> （上傳的證明文件在 `storage/certificates/`，不在 volume 內，不會被刪除，也不影響展示。）

```powershell
# 在 sports-center/ 資料夾，PowerShell
docker compose down -v                       # ⚠️ 刪除資料庫 volume
$env:APP_ENV = "demo"; $env:ENABLE_DEV_TOOLS = "true"
docker compose up -d --build                 # api 啟動時會自動 alembic upgrade head；db 全新時會一併建立 sports_test
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
```

```cmd
:: 在 sports-center\ 資料夾，cmd（命令提示字元）
docker compose down -v
set APP_ENV=demo
set ENABLE_DEV_TOOLS=true
docker compose up -d --build
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
```

（cmd 的 `set` 不要加引號與等號兩側空白：`set APP_ENV=demo`。bash／Git Bash 把設定環境變數那行換成 `export APP_ENV=demo ENABLE_DEV_TOOLS=true`。）

兩個 CLI 指令成功會印出「已建立管理員：admin」與「示範資料已就緒」。`seed-demo` 可重複執行，再跑一次不會重複新增。

**展示完還原**：上面把 api 切成 `APP_ENV=demo`、開了 dev 工具；不還原的話，api 容器會一直是 demo 模式，在容器內跑後端測試會有 12 個失敗（見交接說明第五節「其他」）。展示完請清掉環境變數並重建 api，回到一般模式：

```powershell
Remove-Item Env:APP_ENV, Env:ENABLE_DEV_TOOLS -ErrorAction SilentlyContinue
docker compose up -d api
```

```cmd
set APP_ENV=
set ENABLE_DEV_TOOLS=
docker compose up -d api
```

（bash／Git Bash：`unset APP_ENV ENABLE_DEV_TOOLS`，再執行 `docker compose up -d api`。）資料庫仍是剛才展示用的那個 volume，要保留或再次清空都由你決定。

### 0-4. 方式二：不刪資料，改用另一個資料庫 `sports_demo`

有。同一個 PostgreSQL 容器裡另建一個資料庫，`sports_dev` 完全不動。

```powershell
# 1) 建立 demo 專用資料庫（只新增；若回「already exists」代表以前建過，見下方「重跑」）
docker compose exec db psql -U sports -d postgres -c "CREATE DATABASE sports_demo;"

# 2) 讓 api 改連 sports_demo，並啟用 dev 工具（時間控制面板）
$env:DATABASE_URL = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_demo"
$env:APP_ENV = "demo"; $env:ENABLE_DEV_TOOLS = "true"
docker compose up -d api                     # 重建 api 容器；啟動時自動 alembic upgrade head 到 sports_demo
docker compose up -d web

# 3) 灌入示範資料
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
```

```cmd
:: cmd（命令提示字元）寫法；步驟 1 的 CREATE DATABASE 與上面完全相同，已建好就不用再跑
docker compose exec db psql -U sports -d postgres -c "CREATE DATABASE sports_demo;"
set DATABASE_URL=postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_demo
set APP_ENV=demo
set ENABLE_DEV_TOOLS=true
docker compose up -d api
docker compose up -d web
docker compose exec api python -m app.cli create-admin --username admin --name 管理員 --password Admin1234
docker compose exec api python -m app.cli seed-demo
```

> 每段 seed 指令（`create-admin`、`seed-demo`）跑完都要先看到成功訊息（「已建立管理員：admin」「示範資料已就緒」）再往下；沒跑成功時畫面會是空的。

- **重跑下一輪**：`sports_demo` 裡有上一輪的資料。要乾淨就得把它刪掉重建：
  > ⚠️ `DROP DATABASE sports_demo;` 只會刪掉 demo 資料庫，不影響 `sports_dev`；但 demo 資料庫內的資料同樣無法復原。
  > ```powershell
  > docker compose stop api
  > docker compose exec db psql -U sports -d postgres -c "DROP DATABASE sports_demo;"
  > docker compose exec db psql -U sports -d postgres -c "CREATE DATABASE sports_demo;"
  > ```
  > 然後再從步驟 2 開始。
- **展示完還原**：清掉環境變數再重建 api，就回到 `sports_dev`：
  ```powershell
  Remove-Item Env:DATABASE_URL, Env:APP_ENV, Env:ENABLE_DEV_TOOLS
  docker compose up -d api
  ```
  cmd：
  ```cmd
  set DATABASE_URL=
  set APP_ENV=
  set ENABLE_DEV_TOOLS=
  docker compose up -d api
  ```

### 0-5. 展示前檢查：`demo.member` 沒有違規點數或停權

舊資料（尤其是手動測過未到場、停權）可能讓示範會員有違規點數或停權，逾期那段（步驟 B）預約就會被擋。

1. 用 **員工** 分頁登入「櫃台人員」`demo_front_desk`（密碼 `Demo1234`；登入頁也有示範帳號捷徑）。
2. 左側「會員查詢」搜尋 `示範會員` 或 `demo.member@example.com`，看會員卡片的「違規點數」列。
3. 預期：**0 點、沒有停權**。
4. 如果有點數：到「違規撤銷」（`/s/violations`）撤銷到 0 點；如果已經停權或撤銷後仍異常 → **不要硬展示**，改用 0-3 或 0-4 的乾淨資料庫。
5. 全新資料庫（0-3、0-4 剛灌完 seed）一定是 0 點，可略過此檢查。

### 0-6. 開啟網站與時間控制

1. 瀏覽器開 <http://localhost:5173>。
2. 首頁（及各頁）右下角應有「時間控制（開發用）」面板；沒看到代表 dev 工具沒啟用（檢查 `APP_ENV=demo`、`ENABLE_DEV_TOOLS=true` 後重建 api）。
3. 展開面板，在「設定時間」填 **2026-11-05 10:00** 並套用；面板顯示的現在時間應為 11/05 10:00。
4. **同一個瀏覽器同時只有一組登入**（cookie）。換角色前先登出，或用無痕視窗／另一個瀏覽器設定檔。

### 0-7. 帳號一覽

| 角色 | 登入分頁 | 帳號 | 密碼 |
| --- | --- | --- | --- |
| 新會員（淑芬，步驟 1 自己註冊） | 會員 | `shufen@example.com` | `Abc12345` |
| 櫃台人員 | 員工 | `demo_front_desk` | `Demo1234` |
| 另一位會員（加分展示） | 會員 | `demo.member@example.com` | `Demo1234` |

會員編號（`M` 加 6 碼）由資料庫產生，**不一定是 `M000311`**；以個人頁顯示的編號為準，步驟 8 要輸入。

---

## 1. 逐步腳本

> 「預期」欄是判定是否通過的依據；金額必須完全相符。

### 步驟 A：主線（淑芬）

| # | 帳號 | 畫面／操作 | 預期 |
| --- | --- | --- | --- |
| 1 | 訪客 | 首頁按「註冊」，填姓名「王淑芬」、生日 `1957-03-15`、電話 `0912345678`、Email `shufen@example.com`、密碼 `Abc12345`，送出 | 註冊成功 |
| 2 | 淑芬 | 登入頁「會員」分頁登入 | 進入會員首頁 |
| 3 | 淑芬 | 「預約場地」→ 羽球場A → 使用日選 **11/06** | 平日 18:00 格顯示 **NT$ 200**（身分別尚未核准，仍是一般價） |
| 4 | 淑芬 | 「個人頁」→「身分別與申請」：選「長者」，上傳 `backend/tests/e2e/fixtures/sample-certificate.pdf`，按「送出申請」 | 狀態顯示「審核中」，計價仍用一般價；記下個人頁的會員編號 |
| 5 | 淑芬 | 登出 | — |
| 6 | 櫃台人員 | 員工分頁以 `demo_front_desk` 登入 →「身分別審核」：找到淑芬那列，可點開證明文件（PDF 於新分頁能開），按「通過」→ 對話按「確認通過」 | 顯示已通過；淑芬身分別為「長者」 |
| 7 | 櫃台人員 | 登出 | — |
| 8 | 淑芬 | 會員登入 →「預約場地」→ 羽球場A → 11/06 | 18:00 格顯示 **NT$ 100**（原價 200 × 0.5） |
| 9 | 淑芬 | 選 18:00 一格，按「確認預約」 | 確認步驟顯示實付 **NT$ 100**、「11/06 羽球場已預約 0 小時／上限 2 小時」；成功後顯示「待繳費」與「請於 11/06 10:00 前完成繳費」，兩個按鈕「立即付款」「繼續預約同一天」 |
| 10 | 淑芬 | 按「立即付款」進入模擬付款頁；先按 **「付款失敗」** | 留在原頁，顯示「付款未完成，沒有扣款」；「我的紀錄」該筆仍為「待繳費」，付款紀錄沒有新增 |
| 11 | 淑芬 | 再按 **「付款成功」** | 顯示「付款成功」「預約已確認」，金額 **NT$ 100**；「我的紀錄」該筆為綠色「已確認」，並有點交說明；付款紀錄恰一筆 NT$ 100 |

### 步驟 B：加分展示——另一位會員逾期未繳（可選）

> **加分展示**：不屬於主線驗收，時間不足可略過，但略過也不影響流程 A 的通過與否。需先確認 0-5（`demo.member` 無違規／停權）。

| # | 帳號 | 畫面／操作 | 預期 |
| --- | --- | --- | --- |
| 12 | 淑芬 | 登出；時間仍為 **11/05 10:00**（若不是，面板「設定時間」改回） | — |
| 13 | 示範會員 | 會員分頁以 `demo.member@example.com`／`Demo1234` 登入 →「預約場地」→ 羽球場A → 11/06 **19:00** → 「確認預約」，**不要付款** | 顯示「待繳費」，請於 11/06 10:00 前繳費 |
| 14 | — | 在「快轉分鐘數」輸入 **1500**（25 小時）按快轉；或「設定時間」直接設為 **2026-11-06 17:50**（兩者皆可，**會越過繳費期限 11/06 10:00**） | 面板顯示的時間晚於 11/06 10:00 |
| 15 | — | 按面板的 **「觸發 tick」** | 面板顯示 tick 已執行 |
| 16 | 示範會員 | （登入已過期的話重新登入）「我的紀錄」 | 19:00 那筆為「已取消（逾時未繳費）」 |

### 步驟 C：點交（回到主線）

| # | 帳號 | 畫面／操作 | 預期 |
| --- | --- | --- | --- |
| 17 | — | 面板「設定時間」設為 **2026-11-06 17:50**（若步驟 14 已是，確認即可） | 面板顯示 11/06 17:50 |
| 18 | 櫃台人員 | **重新登入**（快轉超過 8 小時，原登入已過期）`demo_front_desk` →「場地點交」，輸入淑芬的會員編號後查詢 | 顯示淑芬 18:00–19:00 羽球場A，「可點交時間」包含 17:50（開始前 15 分鐘起），無「目前不在可點交時間內」警示 |
| 19 | 櫃台人員 | 按該筆的「點交」 | 顯示「點交完成」 |
| 20 | 淑芬 | 登出櫃台、重新登入淑芬 →「我的紀錄」 | 該筆為藍色「使用中」 |

### 結束：務必重設時間

按面板的 **「重設為真實時間」**，確認面板時間回到現實時間。**不重設的話，下一個人（或下一次展示）看到的時間會是錯的**，預約窗口、繳費期限都會異常。

展示完也要還原環境變數與 api 容器（方式一見 0-3、方式二見 0-4，各自的「展示完還原」），否則 api 會一直停在 demo 模式。

---

## 2. 人工檢核表

> **以下兩份表由組員在實跑後填寫。** 每一步是否通過填「通過」或「未通過」，未通過請在備註寫現象與畫面。
> 這是 Story 10.1 最後一條驗收（Chrome、Edge 依腳本實跑）的記錄處；沒有填寫就代表尚未驗收。
> 若實跑時發現系統行為與腳本「預期」不符，先記在備註，**回報給負責人，不要直接修改程式**。

### 2-1. Chrome

| 欄位 | 內容 |
| --- | --- |
| 瀏覽器版本 | Chrome 157.0.8103.51 |
| 作業系統 | Windows 11 家用版 |
| 日期 | 2026-11-21 |
| 執行者 | shibobo24 |
| 資料庫來源（0-3 乾淨 volume／0-4 sports_demo） | 0-4 sports_demo |
| 0-5 `demo.member` 違規點數／停權已確認 | 全新資料庫，免檢查（0 點、無停權） |

| 步驟 | 內容 | 通過／未通過 | 備註 |
| --- | --- | --- | --- |
| 1 | 訪客註冊 | 通過 |  |
| 2 | 會員登入 | 通過 |  |
| 3 | 核准前 18:00 顯示 NT$ 200 | 通過 | 首次進預約頁時場地為空：seed-demo 當時未成功執行，補跑後重新整理即正常（環境準備問題，非系統問題） |
| 4 | 申請長者（上傳 PDF）→ 審核中 | 通過 |  |
| 6 | 員工核准（PDF 新分頁可開啟） | 通過 |  |
| 8 | 核准後 18:00 顯示 NT$ 100 | 通過 |  |
| 9 | 預約成功、待繳費、期限 11/06 10:00 | 通過 |  |
| 10 | 付款失敗：沒有扣款、仍待繳費 | 通過 |  |
| 11 | 付款成功：已確認、NT$ 100、付款紀錄一筆 | 通過 |  |
| 13–16 | （加分）另一位會員逾期，tick 後被取消 | 通過 |  |
| 17–19 | 快轉 17:50、點交完成 | 通過 |  |
| 20 | 預約為「使用中」 | 通過 |  |
| 結束 | 已按「重設為真實時間」 | 通過 |  |

### 2-2. Edge

| 欄位 | 內容 |
| --- | --- |
| 瀏覽器版本 | Edge 158.0.4370.33 |
| 作業系統 | Windows 11 家用版 |
| 日期 | 2026-11-21 |
| 執行者 | shibobo24 |
| 資料庫來源（0-3 乾淨 volume／0-4 sports_demo） | 0-4 sports_demo |
| 0-5 `demo.member` 違規點數／停權已確認 | 全新資料庫，免檢查（0 點、無停權） |

| 步驟 | 內容 | 通過／未通過 | 備註 |
| --- | --- | --- | --- |
| 1 | 訪客註冊 | 通過 |  |
| 2 | 會員登入 | 通過 |  |
| 3 | 核准前 18:00 顯示 NT$ 200 | 通過 |  |
| 4 | 申請長者（上傳 PDF）→ 審核中 | 通過 |  |
| 6 | 員工核准（PDF 新分頁可開啟） | 通過 |  |
| 8 | 核准後 18:00 顯示 NT$ 100 | 通過 |  |
| 9 | 預約成功、待繳費、期限 11/06 10:00 | 通過 |  |
| 10 | 付款失敗：沒有扣款、仍待繳費 | 通過 |  |
| 11 | 付款成功：已確認、NT$ 100、付款紀錄一筆 | 通過 |  |
| 13–16 | （加分）另一位會員逾期，tick 後被取消 | 通過 |  |
| 17–19 | 快轉 17:50、點交完成 | 通過 |  |
| 20 | 預約為「使用中」 | 通過 |  |
| 結束 | 已按「重設為真實時間」 | 通過 |  |

> Chrome、Edge 各跑一輪之間，請依 0-3 或 0-4 重新取得乾淨資料（否則步驟 1 的 Email 會撞名）。
