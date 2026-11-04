---
status: final
stepsCompleted: ['step-01-validate-prerequisites', 'step-02-design-epics', 'step-03-create-stories']
scope: 期中（第 12 週）
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/prd.md
  - _bmad-output/planning-artifacts/architecture/architecture-sports-center_SE-2026-11-01/ARCHITECTURE-SPINE.md
  - docs/C-軟體設計文件.md
  - docs/D-物件設計文件.md
---

# 運動中心整合管理系統（sports-center_SE）— 期中範圍 Epic 與 Story 拆解

## Overview

本文件把定稿的 PRD 與架構脊柱，拆成期中（第 12 週）可實作的 Epic 與 Story。範圍只含 PRD 標 `[期中]` 的 25 項功能；期末功能不切 Story，僅在文末列清單。

- 無 UX 設計文件（PRD §1.4 與架構未要求獨立 UX 契約），故無 UX-DR 區段。
- 架構輸入採 `architecture-sports-center_SE-2026-11-01`（final）。較早的 `…2026-10-31` 版本已從 repo 移除（仍保留在 git 紀錄中），**不納入**。
- 命名：PRD 以「FR 1.1」「NFR-1」「R1」稱呼；本文件沿用，不另編 FR1、FR2 流水號。

## Requirements Inventory

### Functional Requirements（期中 25 項）

**1.0 會員與身分管理**
- FR 1.1 會員註冊：訪客自行註冊，櫃台可代註冊（初始密碼、首次登入須改密碼）；Email 不可重複；註冊後產生會員編號，身分別預設「一般」。
- FR 1.2 登入與登出：會員以 Email、員工以員工帳號登入；錯誤訊息不透露是哪一項錯；停用帳號不可登入；登入後只顯示可用功能。
- FR 1.3 個人資料與會員 QR code：會員可改電話、Email、密碼；QR code 內容為會員編號；顯示身分別與申請狀態。
- FR 1.4 身分別申請：選一種身分別、上傳證明（JPG／PNG／PDF，≤5 MB）；狀態「審核中」，審核前計價不變；同時只能有一筆審核中；可申請變更（R13）。
- FR 1.5 身分別審核：櫃台檢視申請與文件，通過（立即生效、已付款交易不重算）或駁回（須填原因）；記錄審核員工與時間（NFR-9）。
- FR 1.6 員工帳號管理：系統管理員新增、查詢、修改、停用員工；單一角色；不可刪除；停用立即失效；至少保留一個啟用中的系統管理員；異動稽核（NFR-9）。
- FR 1.7 角色權限控管：伺服器端依 FR 1.7 權限表檢查每次操作（NFR-5）；未授權拒絕且不回資料。
- FR 1.8 會員資料維護：櫃台依會員編號／姓名／電話查詢；可改姓名、生日、電話、重設密碼；可停用，但有未來待繳費／已確認預約時拒絕並列出。

**2.0 場地預約**
- FR 2.1 場地維護：系統管理員新增、查詢、修改、停用場地；非「開放」場地不可預約／入場；有未來待繳費／已確認預約時拒絕改為維修中或停用並列出。
- FR 2.2 價格規則與身分別折扣維護：營運主管設定場地×時段類型×每小時價格×生效日；折扣預設 長者 0.5／身障 0.5／在地居民 0.8／一般 1.0；時段類型（週六日＝假日、平日 18:00 起＝夜間）；實付金額先加總後四捨五入一次；折扣修改稽核（R3、R13）。
- FR 2.3 查詢場地空檔：依場地類型與使用日查時段狀態（可預約／已被預約／不開放；抽籤時段期末啟用）與該會員實付金額；窗口外不可選（R3、R10、R13）。
- FR 2.4 預約一般時段：依序檢查 場地開放 → 營業時間內 → （R8 期末）→ R10 窗口 → 時段未開始 → （R12 期末）→ R1 不重疊 → R11 每日上限；成功為「待繳費」並顯示實付金額與繳費期限（R18）；付款後「已確認」；併發只有一人成功（R9）。
- FR 2.5 待繳費逾時取消：排程取消逾期待繳費預約，原因 `payment_timeout`，立即釋出時段，不記違規點數（R18）。
- FR 2.6 場地點交：櫃台以 QR／會員編號找出當日已確認預約，開始前 15 分鐘至結束時間可點交，改為「已使用」；無可點交者顯示「查無可點交的場地預約」。
- FR 2.7 我的場地預約：列出場地、使用日、時段、實付金額、狀態；待繳費者顯示繳費期限與「前往付款」。

**3.0 票券與入場**
- FR 3.1 票種維護：營運主管新增、查詢、修改、下架票種（單次票／計次卡／月票）；下架不影響已售出；改價不影響已售出。
- FR 3.2 線上購買會員票券：實付金額＝票種價格×身分別折扣（R13）；付款成功才建立會員票券；到期日＝啟用日＋有效天數−1；剩餘次數依票種類型。
- FR 3.3 櫃台售票：櫃台找到會員後代購，櫃台現場付款，記錄經手員工；實付金額同 FR 3.2。
- FR 3.4 刷卡入場：只採用適用該場地、有效（含到期日當天）、有剩餘次數的票；多張依 月票 → 到期日最早計次卡 → 單次票；檢查開放時間、容量（R5、R16）、重複入場；計次卡／單次票扣 1 次，月票不扣（R14）；停用會員不可；明確拒絕原因；差 1 人容量併發不超額（R9）。
- FR 3.5 刷卡離場：填離場時間、人數減 1；無在場紀錄顯示「查無在場紀錄」；不退次數。
- FR 3.6 閉館自動離場：閉館時間到時補登離場時間（＝閉館時間）、標記自動離場，在場人數歸零（R17）。
- FR 3.7 即時在場人數查詢：訪客可看；「在場人數／容量」；10 秒內更新。
- FR 3.8 我的會員票券：列票種、剩餘次數（月票「不限」）、啟用日、到期日、狀態（讀取時判定失效）；最近入場紀錄。

**5.0 付款**
- FR 5.1 模擬付款：畫面顯示來源／項目／金額，選「付款成功」或「付款失敗」；成功建付款紀錄並更新來源，失敗不建立；同一來源不可重複付款成功。
- FR 5.2 付款紀錄查詢：會員看本人，櫃台／營運主管依會員、日期、來源類型查全部；紀錄不可修改刪除（NFR-7）。

### Business Rules（期中涵蓋範圍）

| 規則 | 期中範圍 |
| --- | --- |
| R1 | 場地時段衝突（頭尾相接不算；`used` 亦納入） |
| R3 | 身分別計價與時段類型費率 |
| R4 | 僅「扣次與到期」；計次卡退費屬期末 |
| R5 | 即時人數上限 |
| R9 | 僅「實作正確性」；壓力測試屬期末 |
| R10 | 預約窗口（今天～第 14 天，共 15 個使用日） |
| R11 | 每日預約上限（同會員、同使用日、同場地類型，待繳費＋已確認＋已使用合計 ≤ 2 小時） |
| R13 | 身分別折扣適用票券（報名部分期末） |
| R14 | 月票不扣次、到期日當天仍可入場 |
| R16 | 人數上限適用泳池，各場地各自容量 |
| R17 | 閉館自動離場 |
| R18 | 繳費期限（抽籤部分期末） |

### Non-Functional Requirements（期中適用）

- NFR-1 併發正確性：場地預約同時段、入場人數只差 1 人容量，100 個併發請求只有 1 個成功，失敗者不被扣款（期中：實作正確性）。
- NFR-3 密碼：≥8 碼、含英文與數字，不得明文儲存。
- NFR-5 權限：所有檢查在伺服器端；會員只能存取自己的資料。
- NFR-7 付款紀錄只能新增，不可修改或刪除（退款部分期末）。
- NFR-8 時間：所有日期時間以台北時間（UTC+8）為準。
- NFR-9 稽核：身分別審核、櫃台售票、身分別折扣修改、員工帳號異動等須記錄操作者與時間。
- NFR-10 可測試性：測試環境可模擬系統時間；規則參數集中管理。
- （NFR-4 相容性為手動驗證：Chrome／Edge 桌面版，QR 頁面須能在手機 Chrome 顯示；納入 Epic 1 的前端骨架驗收。）

### Additional Requirements（來自架構脊柱）

- AR-1（AD-1）模組擁有資料，跨模組只走公開 Service；依賴無環。
- AR-2（AD-2）一個請求一個交易，副作用同交易；跨模組呼叫的 Service 第一參數為 `uow`；Router 與 Repository 不得 commit。
- AR-3（AD-3）併發由 DB 保證：`reservation` EXCLUDE 約束（`btree_gist`，納入 `pending_payment`／`confirmed`／`used`）；鎖會員列後統計 R11；鎖 venue 列後計在場人數；鎖 `member_ticket` 列後扣次；`payment` partial unique index；固定鎖順序 member → venue → 來源列 → payment。
- AR-4（AD-4）時間只經 Clock（`Asia/Taipei`）；`/api/dev/clock`、`/api/dev/scheduler/tick` 三層關閉機制；`APP_ENV` 缺省 `production`；dev 路由開啟時單一 worker；必有測試以 production 啟動斷言 `/api/dev/*` 為 404、`ENABLE_DEV_TOOLS=true` 時啟動失敗。
- AR-5（AD-5）排程為 tick 模型 `run_due_jobs(now)`，job 冪等、`FOR UPDATE SKIP LOCKED`、advisory lock；APScheduler 每 30 秒呼叫；預約建立前惰性取消逾期待繳費。期中 job：`expire_pending_reservations`、`auto_exit_at_closing`（其餘 job 留骨架）。
- AR-6（AD-6）單一 Payment 帳本，來源以 `PayableSource` 協定註冊；`pay` 要求 `Idempotency-Key`；`payment` 以 trigger 拒絕 UPDATE／DELETE；付款失敗不寫任何列；會員票券在 `apply_paid` 才建立。
- AR-7（AD-7）唯一計價入口 `domain/pricing.py`；金額整數、折扣 `NUMERIC(3,2)`；價格規則取「使用日已生效最晚」，折扣取「建立交易當天已生效最晚」；`amount_payable` 寫入交易列。
- AR-8（AD-8）派生值不落欄位：在場人數 `access.occupancy`、票券失效 `member_ticket_effective` view。
- AR-9（AD-9）規則參數集中於 `rule_parameter`，經 `RuleParams.get` 讀取；期中建表與讀取層，預設值由 migration 植入。
- AR-10（AD-10）會員／員工分表、HttpOnly cookie token、每請求重查帳號狀態、argon2；權限表只在 `platform/permissions.py`；本人資料檢查在 Service；CLI `create-admin`、`seed-demo`；`must_change_password` 旗標。
- AR-11（AD-11）`audit.record` 與業務變更同交易；`Notifier` 協定（期中僅骨架）。
- AR-12（AD-12）REST `/api/v1`；OpenAPI 為契約唯一來源，前端型別由其產生；錯誤格式 `{"error":{"code","message","details"}}`；狀態碼 400／401／403／404／409／422；列舉值英文 snake_case，中文僅在前端字典；時間帶 `+08:00`。
- AR-13（AD-14）schema 只經 Alembic（含 extension、EXCLUDE、trigger、partial index、預設參數）；狀態以 CHECK 限制；測試連真 PostgreSQL（`sports_test`），不用 SQLite；併發測試用多執行緒、獨立連線。
- AR-14（AD-15）預約規則檢查為依 FR 2.4 順序的 check 清單（期中不含 R8、R12）；期中寫入的表欄位一次到位（含 `cancel_reason` 的期末值）。
- AR-15 技術棧：PostgreSQL 18.6、Python ≥3.12、FastAPI、SQLAlchemy 2.1＋Alembic、psycopg 3、APScheduler 3.x、argon2-cffi、pytest；React 19＋Vite＋React Router＋TanStack Query、Node 24 LTS；docker compose（postgres[dev,test]＋api＋web）。**無 starter template**；Epic 1 自行建骨架。
- AR-16 慣例：主鍵 `BIGINT IDENTITY`、對外識別碼 `member_no`（`M`＋6 位數字）；欄位 `*_at`／`*_date`／`amount_*`；`venue_type` 存入前正規化；證明文件存 `storage/certificates/`、UUID 檔名、只經需登入端點讀取；JSON 結構化日誌；測試分 `unit`／`integration`／`concurrency` 並以 `R<n>` 標記（SM-1）。

### UX Design Requirements

無（沒有 UX 設計文件）。

### FR Coverage Map

FR 1.1: Epic 2 - 會員註冊（含櫃台代註冊）
FR 1.2: Epic 2 - 登入／登出（會員、員工分端點）
FR 1.3: Epic 2 - 個人資料與會員 QR code
FR 1.4: Epic 2 - 身分別申請與證明文件上傳
FR 1.5: Epic 2 - 身分別審核
FR 1.6: Epic 2 - 員工帳號管理
FR 1.7: Epic 1（權限表與 `require()` 骨架）＋Epic 2（逐項驗證）
FR 1.8: Epic 2 - 會員資料維護
FR 2.1: Epic 4 - 場地維護（Epic 5 的入場制場地依賴）
FR 2.2: Epic 4 - 價格規則與身分別折扣
FR 2.3: Epic 4 - 查詢場地空檔
FR 2.4: Epic 4 - 預約一般時段
FR 2.5: Epic 4 - 待繳費逾時取消
FR 2.6: Epic 4 - 場地點交
FR 2.7: Epic 4 - 我的場地預約
FR 3.1: Epic 5 - 票種維護
FR 3.2: Epic 5 - 線上購買會員票券
FR 3.3: Epic 5 - 櫃台售票
FR 3.4: Epic 5 - 刷卡入場
FR 3.5: Epic 5 - 刷卡離場
FR 3.6: Epic 5 - 閉館自動離場
FR 3.7: Epic 5 - 即時在場人數查詢
FR 3.8: Epic 5 - 我的會員票券
FR 5.1: Epic 3 - 模擬付款（核心、冪等、PayableSource）
FR 5.2: Epic 3 - 付款紀錄查詢

橫切需求歸屬：NFR-1／R9 → Epic 4、5 各一張併發 story；NFR-3 → Epic 2；NFR-5 → Epic 1＋各 Epic 的權限 AC；NFR-7 → Epic 3（trigger 在 Epic 1 migration）；NFR-8、10 → Epic 1；NFR-9 → Epic 1（audit 骨架）＋使用它的各 story；NFR-4 → Epic 1（前端骨架）＋Epic 6（手動驗收）；SM-1、SM-2 → Epic 6。

## Epic List

### Epic 1: 專案骨架與共用基礎
開發團隊能以 `docker compose up` 啟動 postgres、api、web，並有 migration、Clock、排程 tick、認證／權限、稽核、規則參數、API 錯誤格式、OpenAPI 型別產生與 CLI，其餘 Epic 在此之上平行開發。
**FRs covered:** FR 1.7（骨架）；NFR-4（骨架）、5、8、9、10；AR-1～AR-16

### Epic 2: 會員與身分管理（identity）
訪客能註冊、登入、取得 QR code 並申請身分別；櫃台能審核身分別與維護會員；系統管理員能管理員工帳號與角色。
**FRs covered:** FR 1.1、1.2、1.3、1.4、1.5、1.6、1.7、1.8　**NFR:** 3、5、9

### Epic 3: 模擬付款與付款紀錄（payments）
任何服務（場地預約、會員票券）都能經同一個模擬付款流程完成付款、防止重複付款，並查詢不可竄改的付款紀錄。
**FRs covered:** FR 5.1、5.2　**NFR:** 7　**依賴：** Epic 1、2

### Epic 4: 場地預約（booking）
系統管理員與營運主管能維護場地與價格；會員能查空檔、依身分別折扣預約一般時段並付款，逾時自動釋出；櫃台能完成場地點交；100 人搶同一時段只有 1 人成功。
**FRs covered:** FR 2.1～2.7　**規則：** R1、R3、R9、R10、R11、R13、R18　**依賴：** Epic 1、2、3

### Epic 5: 票券與入場（access）
營運主管能維護票種；會員或櫃台能購買票券；櫃台能刷卡入場／離場並控管人數；閉館自動離場；任何人能看即時在場人數；容量只差 1 人時併發不超額。
**FRs covered:** FR 3.1～3.8　**規則：** R4（扣次與到期）、R5、R9、R13、R14、R16、R17　**依賴：** Epic 1、2、3，以及 Story 4.1（場地維護）

### Epic 6: 期中示範與規則覆蓋驗收
團隊能在第 12 週不改資料庫、在畫面上一次走完 SM-2 的兩條流程，並有 R1～R18 期中規則的自動化測試對照表（SM-1）。
**FRs covered:** 無新增 FR；驗收 SM-1、SM-2、NFR-4　**依賴：** Epic 1～5

> **Story 撰寫約定（全文適用）**
> - 每張 Story 標頭的「對應」列出 FR、規則（R）、架構決策（AD）、NFR；「分工」寫明後端／前端各做什麼，兩邊以 OpenAPI 契約（AD-12）為界，可平行開發。
> - 固定測試時間 `NOW = 2026-11-05（週四）10:00 +08:00`，除非另有說明。11-07 為週六、11-08 為週日。
> - 例示價格：羽球場A 平日 200／夜間 300／假日 400；折扣 一般 1.0／長者 0.5／身障 0.5／在地居民 0.8。
> - 資料表只在第一個需要它的 Story 建立（Alembic revision 隨 Story 增加）；期中寫入的表欄位依 PRD §7 一次到位（AD-15）。
> - 標 `[ASSUMPTION]` 者為 PRD 未明寫的推定，開工前請組員確認。
> - 所有「測試」皆指自動化測試，落在 `tests/unit`、`tests/integration` 或 `tests/concurrency`，並以 `R<n>` 標記對應規則（SM-1）。

## Epic 1: 專案骨架與共用基礎

開發團隊能以 `docker compose up` 啟動 postgres、api、web，並有 migration、Clock、排程 tick、認證／權限、稽核、規則參數、API 錯誤格式、OpenAPI 型別產生與 CLI，其餘 Epic 在此之上平行開發。

### Story 1.1: docker compose 三容器與前後端空殼

As a 開發組員,
I want 一行指令啟動 postgres、api、web 並能互相連線,
So that 四個人的本機環境一致，不會因環境差異耽誤開發。

**對應：** AR-15、AR-16｜AD-14｜NFR-4（骨架）
**分工：** 後端：FastAPI 專案（`backend/app/main.py`、`platform/settings.py`、`platform/db.py`）、`GET /api/v1/health`、JSON 結構化日誌（含 `request_id`、`principal`、`now`）。前端：Vite＋React＋TypeScript＋React Router＋TanStack Query 空殼，dev proxy 把 `/api` 轉給 api（同源，不開 CORS）。環境（誰有空誰做）：`docker-compose.yml`（postgres 18 含 `sports_dev`、`sports_test` 兩個資料庫＋api＋web）、`.env.example`、README 啟動說明。

**Acceptance Criteria:**

**Given** 全新 clone 且只有 Docker
**When** 執行 `docker compose up`
**Then** postgres、api、web 三個容器皆正常運行
**And** 瀏覽器開啟 web 首頁，經 proxy 呼叫 `GET /api/v1/health` 得到 `{"status":"ok"}` 與 DB 連線成功

**Given** postgres 容器首次啟動
**When** 檢查資料庫清單
**Then** `sports_dev` 與 `sports_test` 都存在

**Given** `Settings` 從環境變數載入
**When** 未設定 `APP_ENV`
**Then** `Settings.app_env == "production"`（安全預設）
**And** `APP_ENV` 只接受 `dev|test|demo|production`，其他值啟動失敗

**Given** 任一 API 請求
**When** 查看 stdout
**Then** 每行是 JSON，含 `request_id`、`now`
**And** 密碼與 token 不出現在日誌中（以登入請求驗證，測試於 Story 2.2 補）

**Given** 前端以 Chrome 或 Edge 桌面版開啟首頁
**When** 縮到手機寬度（DevTools 手機模擬）
**Then** 版面不破（NFR-4 骨架，正式驗收在 Story 6.3）

### Story 1.2: Alembic 基線與資料庫約束

As a 後端組員,
I want schema 只由 Alembic migration 產生並有測試資料庫夾具,
So that 每個人的資料庫結構一致，併發與約束測試打的是真 PostgreSQL。

**對應：** AR-3、AR-13｜AD-14、AD-9、AD-11｜NFR-7（trigger 模式）、NFR-9、NFR-10
**分工：** 後端：Alembic 設定；revision `0001`：`CREATE EXTENSION btree_gist`、`rule_parameter`、`rule_parameter_log`、`audit_log`（trigger 拒絕 UPDATE／DELETE）、期中規則參數預設值；pytest `conftest`（測試 session 開始時對 `sports_test` 跑 `alembic upgrade head`，每個測試隔離）；多執行緒測試用的「各自獨立連線」工廠。前端：無。

**Acceptance Criteria:**

**Given** 空的 `sports_test`
**When** 執行 `alembic upgrade head`，再 `downgrade base`，再 `upgrade head`
**Then** 三次皆成功，無殘留物件

**Given** migration 完成
**When** 查詢 `pg_extension`
**Then** 有 `btree_gist`

**Given** `rule_parameter` 預設資料
**When** 讀取所有 key
**Then** 至少包含：預約窗口 14 天、每日預約上限 2 小時、繳費期限 24 小時、點交提前 15 分鐘、手續費比例 10%、備取上限 5、停權門檻 3 點、停權天數 30、候補截止 2 小時
**And** 值與型別與 PRD §3 一致

**Given** `audit_log` 已有一列
**When** 對它執行 UPDATE 或 DELETE
**Then** 資料庫以 trigger 丟錯，列不變（NFR-9 不可改寫）

**Given** 專案程式碼
**When** 搜尋 `create_all` 與 `sqlite`
**Then** 無任何出現（AD-14；以一個測試 grep 原始碼斷言）

**Given** 測試夾具
**When** 兩個測試各自寫入資料
**Then** 彼此看不到對方資料（隔離）
**And** 夾具可產生 N 條獨立連線供併發測試使用

### Story 1.3: API 錯誤格式與 OpenAPI 型別產生

As a 前端組員,
I want 所有錯誤長得一樣、型別由 OpenAPI 自動產生,
So that 我不用手寫 API 型別，也能依錯誤碼而不是文字做分支。

**對應：** AR-12｜AD-12
**分工：** 後端：`platform/errors.py`（`DomainError(code, details)`）、全域 exception handler、各模組 `errors.py` 慣例、狀態碼對照（400／401／403／404／409／422）；FastAPI 驗證錯誤也轉成同格式（400）。前端：`npm run gen:api` 從 `/openapi.json` 產生 `frontend/src/api/` 型別與 client；`shared/` 的錯誤處理（依 `code` 分支）與狀態值→中文字典骨架。

**Acceptance Criteria:**

**Given** 一個測試路由丟出 `DomainError("RESERVATION_OVERLAP", {...})` 且對應 409
**When** 呼叫它
**Then** 回應為 `{"error":{"code":"RESERVATION_OVERLAP","message":"<繁中>","details":{...}}}`，HTTP 409

**Given** 請求缺必填欄位
**When** 呼叫
**Then** HTTP 400，格式同上，`code` 為 `VALIDATION_ERROR`，`details` 列出欄位

**Given** 未登入呼叫需登入路由、已登入但角色不符、查他人資源
**When** 呼叫
**Then** 分別回 401、403、404
**And** 回應不含任何資源資料

**Given** 後端回傳日期時間
**When** 檢查 JSON
**Then** 時間為 ISO 8601 帶 `+08:00`，純日期為 `YYYY-MM-DD`

**Given** 後端 API 有變
**When** 前端執行 `npm run gen:api`
**Then** `frontend/src/api/` 型別更新且 `tsc --noEmit` 通過
**And** 檢查腳本在型別過期時失敗（以重新產生後 `git diff --exit-code` 偵測）

**Given** 前端收到 `error.code`
**When** 以字典顯示
**Then** 未知 `code` 顯示通用訊息而不崩潰；程式中不比對 `message` 字串

### Story 1.4: Clock 與 dev 路由

As a 開發組員,
I want 時間只經一個 Clock、並能在非正式環境快轉時間,
So that 時間觸發的規則能以固定時間測試，展示時也能快轉。

**對應：** NFR-8、NFR-10｜AD-4｜R17、R18（可測試性基礎；R2／R6／R8／R12 期末沿用）
**分工：** 後端：`platform/clock.py`（`Clock` 協定、`SystemClock`、`OffsetClock`、`FixedClock` 供測試）、`taipei_date(dt)`；`dev_router`（`POST /api/dev/clock` 的 `set|advance|reset`）依三層機制條件註冊；`Settings` 驗證器；單 worker 啟動檢查。前端：demo 用時間控制小面板（僅 dev tools 啟用時顯示）。

**Acceptance Criteria:**

**Given** `FixedClock(2026-11-05T10:00+08:00)`
**When** 呼叫 `Clock.now()`
**Then** 回傳 aware datetime，時區為 `Asia/Taipei`

**Given** UTC 2026-11-04T16:30
**When** 以 `taipei_date()` 換算
**Then** 結果為 2026-11-05（NFR-8 單元測試：跨日邊界）

**Given** `APP_ENV=production` 且未設 `ENABLE_DEV_TOOLS`
**When** 啟動應用並呼叫 `POST /api/dev/clock`
**Then** 回 404（路由不存在）

**Given** `APP_ENV=production` 且 `ENABLE_DEV_TOOLS=true`
**When** 啟動應用
**Then** 啟動失敗並丟錯

**Given** `APP_ENV=production`
**When** 檢查應用內的 Clock 實例
**Then** 是唯讀 `SystemClock`，且 `OffsetClock` 未被建立

**Given** `APP_ENV` 為 `dev`、`test` 或 `demo`
**When** `POST /api/dev/clock` 以 `set` 設為 2026-11-05T10:00+08:00，再 `advance` 90 分鐘
**Then** `Clock.now()` 為 2026-11-05T11:30+08:00
**And** `reset` 後回到系統時間

**Given** `dev_tools_enabled` 為真且以多 worker 啟動
**When** 啟動檢查
**Then** 拒絕啟動

**Given** 原始碼（service、domain、scheduler）
**When** 以測試掃描 `datetime.now(`、`date.today(`、SQL `now()`、`CURRENT_DATE`
**Then** 除 `clock.py` 外無出現（AD-4 守門測試）

### Story 1.5: 排程 tick 骨架

As a 後端組員,
I want 單一排程入口 `run_due_jobs(now)` 與 job 註冊機制,
So that 之後的逾時取消、閉館離場等排程只要註冊 job，並可用固定時間測試而不必真等。

**對應：** NFR-10｜AD-5、AD-2｜R17、R18（承接）
**分工：** 後端：`platform/scheduler.py`：job registry、`run_due_jobs(now)`、每個待處理項目各開一個交易、`FOR UPDATE SKIP LOCKED` 輔助函式、PostgreSQL advisory lock、APScheduler 每 30 秒呼叫 `run_due_jobs(Clock.now())`、`POST /api/dev/scheduler/tick`（與 Story 1.4 同樣三層開關）；先註冊兩個空 job 名稱 `expire_pending_reservations`、`auto_exit_at_closing`。前端：dev 面板加「觸發 tick」按鈕。

**Acceptance Criteria:**

**Given** 註冊一個測試 job，處理 3 個項目，其中第 2 個丟例外
**When** `run_due_jobs(NOW)`
**Then** 第 1、3 個已提交，第 2 個回滾
**And** 例外被記錄而 tick 不中斷（AD-2 逐項交易）

**Given** 同一個到期項目
**When** 連續呼叫 `run_due_jobs(NOW)` 兩次
**Then** 第二次沒有任何副作用（冪等）

**Given** 兩個執行緒同時呼叫 `run_due_jobs(NOW)`
**When** 其中一個持有 advisory lock
**Then** 另一個直接略過，不重複處理

**Given** 兩條連線同時處理同一批到期項目
**When** 使用 `SKIP LOCKED`
**Then** 每個項目只被處理一次

**Given** `APP_ENV=production`
**When** 呼叫 `POST /api/dev/scheduler/tick`
**Then** 回 404
**And** APScheduler 的 30 秒自動計時仍已註冊（檢查排程器 job 間隔）

**Given** 測試環境
**When** 直接呼叫 `run_due_jobs(fixed_now)`
**Then** 不需 APScheduler 即可驅動 job（NFR-10）

### Story 1.6: 認證與權限骨架

As a 後端與前端組員,
I want 現成的 Principal、token、`require(permission)` 與前端路由守衛,
So that 後續每個 Story 只要宣告權限鍵，就自動獲得伺服器端檢查。

**對應：** FR 1.7（骨架）｜AR-10｜AD-10｜NFR-3（雜湊）、NFR-5
**分工：** 後端：Alembic revision 建 `member`、`staff` 基本表（email／username 唯一、帳號狀態 CHECK、`password_hash`、`must_change_password`、`member_no` 唯一）；`platform/auth.py`（argon2、簽章 token 放 HttpOnly＋SameSite=Lax cookie、`current_principal` 依賴，每請求重查 DB 帳號狀態）；`platform/permissions.py`（**完整的 FR 1.7 權限表**，權限鍵含 `reserve`、`entry_scan`、`sell_ticket`、`review_category`、`manage_staff`、`manage_venue`、`manage_price`、`manage_ticket_type`、`view_all_payments` 等；期末權限先登錄、標未啟用）；`require(permission)`；Service 層「本人檢查」輔助函式。前端：`AuthProvider`、路由守衛（依權限隱藏選單，但不當安全邊界）、API client 帶 cookie。

**Acceptance Criteria:**

**Given** 一個只掛 `require("manage_venue")` 的測試路由
**When** 以訪客、會員、櫃台人員、營運主管、系統管理員各呼叫一次
**Then** 訪客 401、會員／櫃台／營運主管 403、系統管理員 200
**And** 401／403 回應無資料

**Given** 已登入的員工 token
**When** 該員工在資料庫被改為停用後再發請求
**Then** 該請求回 401（每請求重查，立即失效）

**Given** 密碼 `Abc12345`
**When** 雜湊後儲存
**Then** `password_hash` 以 `$argon2` 開頭，不等於明文
**And** 驗證正確密碼為真、錯誤密碼為假

**Given** 會員 A 的 token
**When** 呼叫以 `member_id` 為路徑的測試端點並帶會員 B 的 id
**Then** 回 404（本人檢查在 Service 層，不洩漏存在性）

**Given** `permissions.py`
**When** 以測試逐格比對 FR 1.7 權限表（期中功能列）
**Then** 每個（權限鍵 × 角色）結果與 PRD 表一致
**And** 權限表只出現在這一個檔案（grep 斷言）

**Given** 會員的 `must_change_password` 為真
**When** 呼叫任一非「改密碼」端點
**Then** 回 403 `PASSWORD_CHANGE_REQUIRED`

**Given** 登入回應
**When** 檢查 Set-Cookie
**Then** 含 `HttpOnly` 與 `SameSite=Lax`

### Story 1.7: 稽核與規則參數讀寫層

As a 後端組員,
I want `audit.record` 與 `RuleParams.get` 現成可用,
So that 之後的功能能在同一交易記錄操作者，且規則數字不寫死在程式裡。

**對應：** NFR-9、NFR-10｜AD-9、AD-11、AD-2
**分工：** 後端：`platform/audit.py`（`record(uow, actor, action, target_type, target_id, detail)`，`actor=(member|staff|system, id)`）；`platform/rule_params.py`（`RuleParams.get(key)` 含型別轉換、`set` 同交易寫 `rule_parameter_log` 與 `audit_log`，期中不開 HTTP）；`platform/notify.py` 的 `Notifier` 協定與 no-op 實作（期末由 identity 實作）；`uow` 物件與「Router／Repository 不得 commit」守門測試。前端：無。

**Acceptance Criteria:**

**Given** 一個 Service 函式先 `audit.record` 再丟 `DomainError`
**When** 呼叫
**Then** 交易回滾後 `audit_log` 沒有該筆（稽核與業務同生共死）

**Given** `audit.record(("staff",7),"category.approve","category_application",3,{...})` 提交成功
**When** 以 `(target_type, target_id)` 查詢
**Then** 取得該列，含操作者、動作、時間（時間取自 Clock）

**Given** `RuleParams.get("reservation_daily_cap_hours")`
**When** 讀取
**Then** 回傳整數 2
**And** 將測試參數改為 3 後同一呼叫回 3，無需改程式

**Given** 呼叫 `RuleParams.set` 修改一個參數
**When** 查詢 `rule_parameter_log` 與 `audit_log`
**Then** 各多一列，含舊值、新值、操作者

**Given** 原始碼
**When** 掃描 `router.py` 與 `repository.py` 內的 `commit(`
**Then** 無出現（AD-2 守門測試）

### Story 1.8: CLI create-admin 與 seed-demo

As a 系統管理員,
I want 用指令建立第一個管理員並植入示範資料,
So that 系統剛架好就能登入，展示時也不用手動改資料庫。

**對應：** FR 1.6（前置）｜AD-10｜NFR-3
**分工：** 後端：`python -m app.cli create-admin`（旗標指定帳號、姓名、密碼；密碼須符合 NFR-3）；`python -m app.cli seed-demo`（冪等；以「seed registry」讓後續各 Epic 追加自己的示範資料）。本 Story 只植入四種角色各一個員工帳號與一個示範會員。前端：無。兩者都不是 HTTP 端點。

**Acceptance Criteria:**

**Given** 空資料庫
**When** 執行 `create-admin --username admin --name 管理員 --password Admin1234`
**Then** `staff` 有一筆角色 `sys_admin`、狀態啟用、`password_hash` 為 argon2

**Given** 密碼 `admin`（太短且無數字）
**When** 執行 `create-admin`
**Then** 指令失敗、退出碼非 0，不建立帳號

**Given** 已有同名帳號
**When** 再次執行 `create-admin`
**Then** 指令失敗並提示帳號已存在

**Given** 空資料庫
**When** 連續執行 `seed-demo` 兩次
**Then** 兩次都成功，資料筆數不變（冪等）
**And** 四種角色員工與示範會員的帳密記載於 README（登入端點於 Story 2.2 後驗證）

**Given** `APP_ENV=production`
**When** 執行 `seed-demo`
**Then** 拒絕執行並提示

**Given** 專案路由表
**When** 搜尋 create-admin、seed-demo 的 HTTP 端點
**Then** 不存在


## Epic 2: 會員與身分管理（identity）

訪客能註冊、登入、取得 QR code 並申請身分別；櫃台能代註冊、審核身分別與維護會員；系統管理員能管理員工帳號與角色。

### Story 2.1: 會員線上註冊

As a 訪客,
I want 在線上註冊成為會員,
So that 我能預約場地與購買票券。

**對應：** FR 1.1（線上）｜NFR-3｜AD-10、AD-12、AD-14
**分工：** 後端：`POST /api/v1/members`（identity：`router.py`／`service.py`／`repository.py`／`schemas.py`／`errors.py`）；`domain` 密碼規則純函式；`member_no` 產生（`M`＋6 位數字，由資料庫 sequence 產生，唯一）；`member` 表補欄位（生日、電話、身分別 `category` 預設 `general`、`status` 預設 `active`）。前端：`features/identity/` 註冊頁，欄位驗證，依 `error.code` 顯示 `EMAIL_TAKEN`、`WEAK_PASSWORD`。

**Acceptance Criteria:**

**Given** 訪客填入姓名、生日、電話、Email、密碼 `Abc12345`
**When** 送出註冊
**Then** 回 201，建立會員：`member_no` 符合 `^M\d{6}$`、`category=general`、`status=active`、`must_change_password=false`
**And** 密碼以 argon2 儲存

**Given** 密碼候選值 `Ab12345`（7 碼）、`12345678`（純數字）、`abcdefgh`（純英文）、`Abc12345`（合格）
**When** 以 NFR-3 規則驗證（單元測試）
**Then** 前三者拒絕（`WEAK_PASSWORD`，HTTP 422）、最後一個通過

**Given** 已存在 Email `a@x.com`
**When** 另一人以 `a@x.com` 註冊（含大小寫不同 `A@X.com`）
**Then** 回 409 `EMAIL_TAKEN`，不建立帳號

**Given** 兩個請求同時以相同 Email 註冊
**When** 同時送出
**Then** 恰有一個成功（資料庫唯一約束保證），另一個得 409

**Given** 任一必填欄位缺漏
**When** 送出
**Then** 回 400 `VALIDATION_ERROR`，`details` 列出缺漏欄位

**Given** 連續註冊 3 位會員
**When** 檢查 `member_no`
**Then** 三者互不相同

### Story 2.2: 登入、登出與首次改密碼

As a 會員或員工,
I want 用帳號密碼登入與登出,
So that 我只能看到並使用屬於我身分的功能。

**對應：** FR 1.2、1.7（登入後功能）｜AD-10｜NFR-3、NFR-5
**分工：** 後端：`POST /api/v1/auth/member/login`（Email）、`POST /api/v1/auth/staff/login`（員工帳號）、`POST /api/v1/auth/logout`、`GET /api/v1/auth/me`、`POST /api/v1/auth/change-password`；設定／清除 HttpOnly cookie。前端：會員登入頁、員工登入頁、登出、依 `me` 的 kind／role 顯示選單、`must_change_password` 時強制導向改密碼頁。

**Acceptance Criteria:**

**Given** 已註冊的會員與正確密碼
**When** 會員登入
**Then** 回 200、Set-Cookie 含 HttpOnly，`GET /auth/me` 回 `{kind:"member", id, member_no}`

**Given** Email 不存在，或 Email 存在但密碼錯誤
**When** 登入
**Then** 兩者都回 401 `INVALID_CREDENTIALS`，message 相同且為「帳號或密碼錯誤」，無法區分是哪一項錯

**Given** 狀態為停用的會員（或員工）使用正確密碼
**When** 登入
**Then** 回 403 `ACCOUNT_DISABLED`，且不發 cookie

**Given** 已登入的員工，角色為 `front_desk`
**When** 呼叫 `GET /auth/me`
**Then** 回 `{kind:"staff", role:"front_desk"}`
**And** 前端選單只出現該角色可用的項目

**Given** 會員用員工登入端點、或員工用會員登入端點
**When** 登入
**Then** 皆回 401 `INVALID_CREDENTIALS`（會員與員工分表）

**Given** 已登入
**When** 登出
**Then** cookie 被清除，之後呼叫 `/auth/me` 回 401

**Given** `must_change_password=true` 的會員登入成功
**When** 呼叫任一業務端點
**Then** 回 403 `PASSWORD_CHANGE_REQUIRED`
**And** 呼叫 `change-password`（新密碼合格、不同於舊密碼）成功後旗標變 false，業務端點恢復可用

**Given** 登入請求的日誌
**When** 檢查 stdout
**Then** 不含密碼與 token（補 Story 1.1 的日誌驗證）

### Story 2.3: 個人資料與會員 QR code

As a 會員,
I want 查看並修改自己的資料，並在手機上顯示我的 QR code,
So that 櫃台能掃描我的 QR code 完成入場或點交。

**對應：** FR 1.3、1.4（顯示申請狀態）｜AD-10｜NFR-4、NFR-5
**分工：** 後端：`GET /api/v1/members/me`、`PATCH /api/v1/members/me`（電話、Email）；改密碼沿用 Story 2.2 端點；回應含目前身分別與最近一筆身分別申請的狀態與駁回原因。前端：個人頁（資料表單、改密碼、身分別與申請狀態區塊）、QR code 元件（內容為 `member_no`，版面在手機寬度可用）。

**Acceptance Criteria:**

**Given** 已登入會員
**When** `GET /members/me`
**Then** 回自己的姓名、生日、電話、Email、`member_no`、`category`

**Given** 會員修改電話與 Email 為合法新值
**When** `PATCH /members/me`
**Then** 回 200 並持久化

**Given** 會員新 Email 已被他人使用
**When** `PATCH /members/me`
**Then** 回 409 `EMAIL_TAKEN`，原值不變

**Given** 請求本文含 `name` 或 `birthday`
**When** `PATCH /members/me`
**Then** 回 422 `FIELD_NOT_EDITABLE`，姓名與生日不變

**Given** 個人頁顯示的 QR code
**When** 以 QR 解碼（前端單元測試）
**Then** 解出的內容恰為該會員的 `member_no`

**Given** 會員 A 已登入
**When** 嘗試讀取或修改會員 B 的資料（任何帶他人 id 的端點）
**Then** 回 404（NFR-5）

**Given** 手機版 Chrome 寬度（約 390px）
**When** 開啟個人頁
**Then** QR code 完整顯示、不被截斷（手動驗收，納入 Story 6.3 清單）

### Story 2.4: 員工帳號管理

As a 系統管理員,
I want 新增、查詢、修改與停用員工帳號並指定角色,
So that 櫃台、教練、營運主管能以各自權限登入工作。

**對應：** FR 1.6、1.7｜AD-10、AD-11｜NFR-3、NFR-5、NFR-9
**分工：** 後端：`POST /api/v1/staff`、`GET /api/v1/staff`、`GET /api/v1/staff/{id}`、`PATCH /api/v1/staff/{id}`、`POST /api/v1/staff/{id}/deactivate`，權限鍵 `manage_staff`；每次異動 `audit.record`。前端：系統管理員的員工清單、新增／編輯表單（角色下拉）、停用按鈕與確認。

**Acceptance Criteria:**

**Given** 系統管理員已登入
**When** 新增員工（姓名、角色 `front_desk`、電話、帳號 `fd01`、初始密碼 `Abc12345`）
**Then** 回 201，員工可用該帳密登入
**And** `audit_log` 新增一筆，含操作者、動作、時間

**Given** 已有帳號 `fd01`
**When** 再新增帳號 `fd01`
**Then** 回 409 `USERNAME_TAKEN`

**Given** 角色值為 `waiter`（不在 `front_desk|coach|ops_manager|sys_admin`）
**When** 新增員工
**Then** 回 400 `VALIDATION_ERROR`

**Given** 一位啟用中的員工（已登入、持有有效 cookie）
**When** 系統管理員停用該員工
**Then** 該員工下一個請求立即回 401，且無法再登入
**And** 該員工列仍存在（不可刪除；沒有刪除端點）
**And** `audit_log` 新增一筆

**Given** 系統中只剩一個啟用中的系統管理員
**When** 嘗試停用他，或把他的角色改成非 `sys_admin`
**Then** 回 422 `LAST_ADMIN`，帳號與角色不變

**Given** 系統中有兩個啟用中的系統管理員
**When** 停用其中一個
**Then** 成功

**Given** 櫃台、教練、營運主管、會員、訪客
**When** 呼叫任一 `/staff` 端點
**Then** 訪客 401，其餘 403，且不回資料（NFR-5）

**Given** 修改員工姓名、電話或角色
**When** 提交
**Then** 持久化並寫入 `audit_log`，`detail` 含修改前後值

### Story 2.5: 櫃台代註冊與會員資料維護

As a 櫃台人員,
I want 替現場非會員註冊，並查詢、修改、停用會員,
So that 現場民眾能立即使用服務，會員資料有誤時我能更正。

**對應：** FR 1.1（代註冊）、1.8、1.7｜AD-1、AD-10｜NFR-5
**分工：** 後端：`POST /api/v1/staff/members`（代註冊，回傳**僅顯示一次**的初始密碼）、`GET /api/v1/staff/members?q=`（會員編號／姓名／電話）、`PATCH /api/v1/staff/members/{id}`（姓名、生日、電話）、`POST /api/v1/staff/members/{id}/reset-password`、`POST /api/v1/staff/members/{id}/deactivate`；identity 公開 `MemberDeactivationGuard` 協定（其他模組註冊「此會員仍有未結項目」的檢查，本 Story 無註冊者）；公開函式 `find_member_by_no_or_qr(member_no)` 供 Epic 4、5 的刷卡與櫃台售票使用。前端：櫃台的會員查詢頁、結果卡片、編輯／重設密碼／停用、代註冊表單與初始密碼提示。

**Acceptance Criteria:**

**Given** 櫃台人員已登入
**When** 代為註冊（姓名、生日、電話、Email）
**Then** 回 201，產生會員與合格的隨機初始密碼，`must_change_password=true`
**And** 該初始密碼只在這次回應出現，資料庫只存雜湊

**Given** 以初始密碼首次登入的會員
**When** 登入
**Then** 依 Story 2.2 被強制先改密碼

**Given** 資料庫有會員 M000001（王小明、0912345678）
**When** 櫃台分別以 `M000001`、`王小`、`0912345678` 查詢
**Then** 三種查詢都找到該會員，結果含基本資料與身分別

**Given** 找到會員
**When** 櫃台修改姓名、生日、電話，並重設密碼
**Then** 修改持久化
**And** 重設後產生新初始密碼、`must_change_password=true`、舊密碼失效

**Given** 一個測試用 Guard 回報該會員有 2 筆未來預約
**When** 櫃台停用該會員
**Then** 回 409 `MEMBER_HAS_ACTIVE_ITEMS`，`details.items` 列出這 2 筆
**And** 會員狀態不變

**Given** 沒有任何 Guard 回報未結項目
**When** 櫃台停用會員
**Then** 成功，該會員無法登入（Story 2.2）且資料列仍存在

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/staff/members` 任一端點
**Then** 一律被拒絕（401／403），不回資料
**And** 說明：Epic 4 Story 4.5 會註冊「未來待繳費／已確認預約」Guard；Epic 5 Story 5.10 會讓此查詢結果加上有效會員票券

### Story 2.6: 申請身分別與上傳證明文件

As a 會員,
I want 上傳證明文件申請長者、身障或在地居民身分別,
So that 通過後我能享有折扣。

**對應：** FR 1.4｜R13｜AD-10｜NFR-5（檔案存取）、AR-16
**分工：** 後端：Alembic 建 `category_application`（含 `member_id`、`category`、`file_path`、`status`、`reviewer_id`、`reviewed_at`、`reject_reason`；partial unique `(member_id) WHERE status='pending'`）；`POST /api/v1/category-applications`（multipart）、`GET /api/v1/category-applications/mine`、`GET /api/v1/category-applications/{id}/certificate`（需登入；會員僅限自己的、櫃台可讀全部）；檔案存 `storage/certificates/<uuid>.<ext>`，DB 存相對路徑，不以靜態目錄對外提供。前端：申請表單（選身分別、選檔、大小與格式預檢）、申請狀態顯示。

**Acceptance Criteria:**

**Given** 一般會員
**When** 選「長者」並上傳 2 MB 的 PDF
**Then** 回 201，申請狀態 `pending`，檔案存於 `storage/certificates/` 且檔名為 UUID
**And** 會員 `category` 仍為 `general`（審核前計價不變）

**Given** 檔案大小分別為 5 MB（5,242,880 位元組）與 5 MB＋1 位元組
**When** 上傳
**Then** 前者接受，後者回 422 `FILE_TOO_LARGE`

**Given** 副檔名 `.exe`，或副檔名 `.png` 但內容不是 PNG
**When** 上傳
**Then** 回 422 `FILE_TYPE_NOT_ALLOWED`，不寫入檔案

**Given** 會員已有一筆 `pending` 申請
**When** 再送出第二筆
**Then** 回 409 `APPLICATION_PENDING`
**And** 同時送出兩筆時恰有一筆成功（資料庫約束）

**Given** 會員目前身分別為 `senior`
**When** 申請 `disability`
**Then** 成功建立（變更申請，R13）；申請 `senior` 或 `general` 則回 422 `INVALID_TARGET_CATEGORY`

**Given** 會員 A 的證明文件
**When** 會員 B、教練、營運主管、訪客請求下載
**Then** 會員 B 得 404，教練與營運主管得 403，訪客得 401
**And** 會員 A 本人與櫃台人員得 200

**Given** 應用程式的靜態檔設定
**When** 直接以 URL 請求 `/storage/certificates/<uuid>.pdf`
**Then** 回 404（不對外提供靜態目錄）

### Story 2.7: 櫃台審核身分別

As a 櫃台人員,
I want 檢視身分別申請與證明文件並決定通過或駁回,
So that 符合資格的會員能享有折扣，不符者知道原因。

**對應：** FR 1.5、1.7｜R3、R13｜AD-7（折扣查詢）、AD-10、AD-11｜NFR-9
**分工：** 後端：`GET /api/v1/category-applications?status=pending`、`POST /api/v1/category-applications/{id}/approve`、`POST /api/v1/category-applications/{id}/reject`（需 `reason`），權限鍵 `review_category`；Alembic 建 `category_discount`（unique `(category, effective_date)`，預設 `general 1.0／senior 0.5／disability 0.5／local_resident 0.8`，生效日 `2000-01-01`）；identity 公開函式 `get_discount_rate(uow, category, on_date)`（取「`on_date` 已生效且生效日最晚」一筆）。前端：櫃台的待審清單、證明文件預覽、通過／駁回（駁回原因必填）；會員個人頁顯示駁回原因。

**Acceptance Criteria:**

**Given** 一筆 `pending` 的長者申請
**When** 櫃台核准
**Then** 申請狀態 `approved`，記錄審核員工與時間
**And** 會員 `category` 立即變為 `senior`
**And** `audit_log` 新增一筆（NFR-9）

**Given** 一筆 `pending` 申請
**When** 櫃台駁回但 `reason` 為空或全空白
**Then** 回 422 `REASON_REQUIRED`，申請狀態不變

**Given** 一筆 `pending` 申請
**When** 櫃台駁回並填 `reason="證件模糊"`
**Then** 狀態 `rejected`、會員 `category` 不變
**And** 會員的 `GET /category-applications/mine` 與個人頁可看到「證件模糊」
**And** 會員可再送新申請（舊的已非 pending）

**Given** 已核准的申請
**When** 再次核准或駁回
**Then** 回 409 `ALREADY_REVIEWED`

**Given** 會員原為 `senior`，改申請 `local_resident` 且被核准
**When** 查詢會員
**Then** `category` 為 `local_resident`，舊身分別被取代、折扣不疊加（R13）

**Given** `category_discount` 預設資料與另一筆 `senior` 0.6、生效日 2026-12-01
**When** `get_discount_rate("senior", 2026-11-30)` 與 `get_discount_rate("senior", 2026-12-01)`
**Then** 分別回 0.50 與 0.60（單元測試：生效日邊界；R13 等價類別各身分別一例）

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫審核端點
**Then** 一律被拒絕（401／403），不回資料

### Story 2.8: 角色權限矩陣整合測試

As a 專案組員,
I want 一個自動檢查「每個端點 × 每個角色」的測試,
So that 任何新端點漏掛權限都會在合併前被發現，滿足 NFR-5。

**對應：** FR 1.7｜AD-10｜NFR-5｜R（SM-1：權限測試）
**分工：** 後端：`tests/integration/test_permission_matrix.py`，從 `/openapi.json` 列舉所有路由；每個路由須宣告所需權限鍵（或明列為公開），否則測試失敗；參數化跑訪客／會員／櫃台／教練／營運主管／系統管理員，與 `permissions.py` 的預期比對。前端：路由守衛的元件測試（各角色看到的選單項目與 `permissions` 一致）。

**Acceptance Criteria:**

**Given** 目前所有已註冊路由
**When** 測試列舉
**Then** 每個路由都有宣告權限鍵或被列入公開白名單（`health`、會員註冊、兩個登入端點、即時在場人數）

**Given** 某受保護路由與一個不在其允許角色內的角色
**When** 以該角色呼叫
**Then** 回 403（訪客為 401）
**And** 回應本文不含該資源的任何欄位值（逐欄位斷言）

**Given** 某路由新增但未宣告權限
**When** 執行測試
**Then** 測試失敗並指出該路由（以暫時加入的假路由驗證守門有效）

**Given** FR 1.7 權限表中期中列的每個功能範圍
**When** 逐格比對
**Then** 與 `permissions.py` 一致（與 Story 1.6 相同來源，不另寫第二份表）

**Given** 前端以各角色登入
**When** 檢查選單
**Then** 只顯示該角色權限內的項目（元件測試）；且文件註明「隱藏按鈕不是安全邊界」

**Given** 後續 Epic 3、4、5 新增端點
**When** 執行本測試
**Then** 需同步補齊各端點的角色期望（各 Story 的權限 AC 即為此矩陣的資料列）


## Epic 3: 模擬付款與付款紀錄（payments）

任何服務（場地預約、會員票券）都能經同一個模擬付款流程完成付款、防止重複付款，並查詢不可竄改的付款紀錄。本 Epic 用測試用的假來源驗證，真實來源由 Epic 4、5 註冊。

### Story 3.1: 付款帳本與 PayableSource 協定

As a 後端組員,
I want 一個唯一寫入 `payment` 的付款核心與可註冊的來源協定,
So that 場地預約、會員票券（與期末的報名）都用同一套流程付款，且付款紀錄不可竄改。

**對應：** FR 5.1（核心）｜AR-6｜AD-6、AD-2、AD-3、AD-14｜NFR-7
**分工：** 後端：Alembic 建 `payment`（`member_id`、`source_type`、`source_id`、`amount`、`type`、`method`、`handled_by_staff_id`、`idempotency_key`、`created_at`；`CHECK (amount > 0)`；partial unique `(source_type, source_id) WHERE type='payment'`；unique `(member_id, idempotency_key)`；trigger 拒絕 UPDATE／DELETE；列舉 CHECK；索引 `(member_id, created_at)`、`(source_type, source_id)`）；`PayableSource` 協定（`prepare`／`apply_paid`／`apply_refunded`）與 registry；`payments.pay(uow, payer, source_type, target, method, idempotency_key)`；`payments.refund(...)` 只保留介面並拋 `NotImplementedError`（期末）。前端：無（畫面在 Story 3.2）。

**Acceptance Criteria:**

**Given** 註冊一個測試用 `FakeSource`，`prepare` 回傳金額 500
**When** 會員呼叫 `pay(... method="online_sim")` 且選擇成功
**Then** 同一交易內：`apply_paid` 被呼叫一次、`payment` 新增一列（`type=payment`、`amount=500`、`source_id` 為 `apply_paid` 回傳值）

**Given** `payment` 已有一列
**When** 直接對它執行 UPDATE 或 DELETE（SQL 層）
**Then** trigger 拒絕，列不變（NFR-7）

**Given** `amount` 為 0 或負數
**When** 嘗試 INSERT
**Then** CHECK 約束拒絕

**Given** 同一 `(source_type, source_id)` 已有 `type=payment` 的列
**When** 再寫入第二筆 `type=payment`
**Then** partial unique index 拒絕；但同來源寫入 `type=refund` 列不被此索引阻擋（為期末保留）

**Given** `apply_paid` 丟出 `DomainError`
**When** `pay` 執行
**Then** 整筆回滾：`payment` 無新增，來源狀態不變

**Given** 方法為 `counter`
**When** 櫃台人員代付
**Then** `handled_by_staff_id` 為該員工；`online_sim` 時為空

**Given** `payments` 模組原始碼
**When** 掃描 import
**Then** 不 import `booking`／`access`／`courses`（只依賴協定；守門測試）

**Given** `payments.refund(...)`
**When** 呼叫
**Then** 拋 `NotImplementedError`（期末再實作，介面簽章固定）

### Story 3.2: 模擬付款畫面、失敗與重複送出

As a 會員,
I want 在模擬付款畫面選擇「付款成功」或「付款失敗」,
So that 我能完成或放棄付款，而且不會因為連點被重複扣款。

**對應：** FR 5.1｜AR-6｜AD-6、AD-3、AD-12｜NFR-7
**分工：** 後端：`POST /api/v1/payments`（本文：`source_type`、`target`、`outcome: success|failure`；標頭 `Idempotency-Key` 必填）；`outcome=failure` 不寫任何列、不改來源；`GET /api/v1/payments/preview?source_type=&target=` 回來源類型、項目、金額（呼叫 `prepare` 不寫入）；錯誤碼 `ALREADY_PAID`（409）、`IDEMPOTENCY_KEY_REQUIRED`（400）。前端：共用 `features/payments/PaymentPage`（顯示來源類型、項目、實付金額；兩顆按鈕「付款成功」「付款失敗」；每次開啟畫面產生一個 UUID 作為 `Idempotency-Key`；送出中停用按鈕）。

**Acceptance Criteria:**

**Given** `FakeSource` 一個可付款的來源，金額 500
**When** `GET /payments/preview`
**Then** 回來源類型、項目名稱、金額 500，且資料庫沒有任何寫入

**Given** 使用者選擇「付款失敗」
**When** `POST /payments {outcome:"failure"}`
**Then** 回 200（結果為 failed）、`payment` 無新增、來源維持原狀態

**Given** 使用者選擇「付款成功」且帶 `Idempotency-Key=K1`
**When** 送出兩次相同請求
**Then** 第二次回傳第一次的結果（同一 `payment_id`），`payment` 只有 1 列

**Given** 來源已付款成功
**When** 以不同 `Idempotency-Key` 再付一次
**Then** 回 409 `ALREADY_PAID`，`payment` 仍只有 1 列

**Given** 未帶 `Idempotency-Key`
**When** 送出
**Then** 回 400 `IDEMPOTENCY_KEY_REQUIRED`

**Given** 同一來源兩個請求（不同 key）同時付款
**When** 多執行緒同時送出
**Then** 恰有 1 個成功，另一個 409 `ALREADY_PAID`（partial unique index 保證）

**Given** 會員 A 的來源
**When** 會員 B 對它付款或預覽
**Then** 回 404（本人檢查在 Service 層）

**Given** 前端付款畫面
**When** 使用者連點「付款成功」3 次
**Then** 實際只送出 1 個請求，或送出的皆帶同一 key（元件測試）

### Story 3.3: 付款紀錄查詢

As a 會員、櫃台人員或營運主管,
I want 查詢付款紀錄,
So that 會員能核對自己的付款，櫃台與營運主管能對帳。

**對應：** FR 5.2、1.7｜AD-10｜NFR-5、NFR-7
**分工：** 後端：`GET /api/v1/payments`（會員自動限定本人；`view_all_payments` 權限者可加 `member`、`date_from`、`date_to`、`source_type` 篩選，日期依台北日期）；回應含時間、會員、來源類型、來源編號、類型、金額、經手員工；不提供任何 PUT／PATCH／DELETE。前端：會員「我的付款紀錄」頁；櫃台與營運主管的付款查詢頁（篩選器、表格）。

**Acceptance Criteria:**

**Given** 會員 A 有 2 筆、會員 B 有 1 筆付款紀錄
**When** 會員 A 呼叫 `GET /payments`
**Then** 只回 A 的 2 筆
**And** A 帶 `member=B` 參數時仍只回 A 自己的（參數被忽略或回 403，擇一並固定）

**Given** 同樣資料
**When** 櫃台人員或營運主管不帶篩選查詢
**Then** 回全部 3 筆，每筆含時間、會員、來源類型、來源編號、類型、金額、經手員工（無則為空）

**Given** 櫃台依 `source_type=member_ticket`、`date_from=2026-11-05`、`date_to=2026-11-05` 篩選
**When** 資料中有 2026-11-04 23:59:59+08:00 與 2026-11-05 00:00:00+08:00 兩筆
**Then** 只回後者（NFR-8：日期邊界以台北時間）

**Given** 教練、訪客
**When** 呼叫 `GET /payments`
**Then** 教練 403、訪客 401，且不回資料

**Given** `/api/v1/payments` 路由表
**When** 檢查 HTTP 方法
**Then** 只有 `GET`（列表）與 `POST`（建立付款）；對任何付款紀錄沒有修改或刪除端點（NFR-7）

**Given** 前端會員付款頁
**When** 無資料
**Then** 顯示「尚無付款紀錄」空狀態


## Epic 4: 場地預約（booking）

系統管理員與營運主管能維護場地與價格；會員能查空檔、依身分別折扣預約一般時段並付款，逾時自動釋出；櫃台能完成場地點交；100 人搶同一時段只有 1 人成功。Story 4.1 完成後 Epic 5 即可開工（入場制場地也在 `venue` 表）。

### Story 4.1: 場地維護

As a 系統管理員,
I want 新增、查詢、修改與停用場地,
So that 預約制與入場制的場地資料可被其他功能使用。

**對應：** FR 2.1、1.7｜AD-1、AD-10、AD-12、AD-14｜AR-16（場地類型正規化）
**分工：** 後端：Alembic 建 `venue`（`name`、`venue_type`、`usage_mode`、`capacity`、`open_time`、`close_time`、`status`；CHECK 列舉值；`open_time < close_time`，閉館不跨午夜）；`POST/GET/PATCH /api/v1/venues`、`GET /api/v1/venue-types`；權限鍵 `manage_venue`；`venue_type` 存入前 trim＋NFKC 全形半形正規化。會員／員工用的 `GET /api/v1/venues?usage_mode=` 只回 `status=open` 的場地。前端：系統管理員的場地清單與新增／編輯表單（場地類型為「選既有或輸入新類型」的下拉），狀態切換。

**Acceptance Criteria:**

**Given** 系統管理員已登入
**When** 新增場地（名稱「羽球場A」、類型「羽球場」、使用方式 `reservation`、容量 4、開放 08:00–22:00、狀態 `open`）
**Then** 回 201，`GET /venues` 可查到

**Given** 任一必填欄位缺漏，或 `usage_mode` 不在 `reservation|entry|course`，或 `open_time >= close_time`，或容量 ≤ 0
**When** 新增
**Then** 回 400 `VALIDATION_ERROR`，不建立

**Given** 已有類型「羽球場」
**When** 新增場地時輸入「羽球場 」（尾端空白）或全形「羽球場」
**Then** 正規化後視為同一類型，`GET /venue-types` 不出現重複項（R11、R12 計算單位不分裂）

**Given** 一個 `maintenance` 或 `disabled` 的場地
**When** 會員呼叫 `GET /venues`
**Then** 該場地不在清單中

**Given** 場地修改容量與開放時間
**When** `PATCH /venues/{id}`
**Then** 持久化；回應時間格式為 `HH:MM`

**Given** 教練、櫃台、營運主管、會員、訪客
**When** 呼叫 `POST/PATCH /venues`
**Then** 訪客 401，其餘 403，且不回資料
**And** 備註：「有未來預約時拒絕改為維修中／停用」的檢查在 Story 4.5 完成（reservation 表於 Story 4.4 建立）

### Story 4.2: 時段類型與計價（純函式）

As a 營運主管,
I want 系統用單一規則計算每個時段的價格與身分別折扣,
So that 會員在預約、購票時看到的金額一致且不差 1 元。

**對應：** FR 2.2（計價部分）｜R3、R13｜AD-7、AD-4
**分工：** 後端：`domain/pricing.py`（`time_type(slot_start)`、`pick_price_rule(rules, venue, time_type, use_date)`、`reservation_amount(slots, rules, discount)`、`simple_amount(price, discount)`），無 I/O、不取時間；金額為整數，折扣用 `Decimal`，四捨五入採 half-up。前端：無。

**Acceptance Criteria:**

**Given** 時段開始時間
**When** 判定時段類型
**Then** 週四 17:00 → `weekday`；週四 18:00 → `night`；週四 21:00 → `night`；週六 10:00 → `holiday`；週六 19:00 → `holiday`（假日不分夜間）；週日 18:00 → `holiday`（單元測試：等價類別＋邊界）
**And** 國定假日不特別處理：2026-10-09（週五，國慶日前一個工作日）與 2026-12-25（週五，行憲紀念日）的 10:00 時段仍判為 `weekday`

**Given** 價格規則 平日 200 於 2026-01-01 生效、平日 250 於 2026-11-10 生效
**When** 使用日為 2026-11-09 與 2026-11-10
**Then** 分別取 200 與 250（使用日已生效、生效日最晚）

**Given** 17:00、18:00 兩個連續時段（平日 200、夜間 300）、折扣 1.0
**When** 計算
**Then** 500；折扣 0.5 時為 250

**Given** 3 個價格 101 元的時段、折扣 0.5
**When** 計算
**Then** 152（先加總 303×0.5=151.5 再四捨五入一次；不得得 153）

**Given** 單一時段 125 元、折扣 0.5（62.5）
**When** 計算
**Then** 63（half-up，不是銀行家捨入的 62）

**Given** 折扣率 0.8、價格 300
**When** `simple_amount`
**Then** 240；程式中不出現 `float` 運算金額（守門測試掃描 `domain/pricing.py`）

**Given** 計價函式
**When** 掃描 import
**Then** 不 import DB 或 clock

**Given** 價格規則集合中沒有對應場地×時段類型的規則
**When** 計價
**Then** 丟 `DomainError("NO_PRICE_RULE")`

### Story 4.3: 價格規則與身分別折扣維護

As a 營運主管,
I want 設定各場地各時段類型的價格與各身分別的折扣,
So that 會員看到的金額反映最新的定價。

**對應：** FR 2.2、1.7｜R3、R13｜AD-7、AD-10、AD-11｜NFR-9
**分工：** 後端：Alembic 建 `price_rule`（unique `(venue_id, time_type, effective_date)`）；`POST/GET /api/v1/price-rules`（權限鍵 `manage_price`）；`PUT /api/v1/category-discounts`（呼叫 identity 公開函式寫 `category_discount`，同交易 `audit.record`）、`GET /api/v1/category-discounts`；`seed-demo` 追加羽球場A／B、桌球室及其價格規則（平日 200、夜間 300、假日 400，生效日 2026-01-01）。前端：營運主管的價格規則表（場地×時段類型）、折扣設定表。

**Acceptance Criteria:**

**Given** 營運主管已登入
**When** 新增價格規則（羽球場A、`night`、300、生效日 2026-11-01）
**Then** 回 201

**Given** 已有同場地、同時段類型、同生效日的規則
**When** 再新增
**Then** 回 409 `PRICE_RULE_EXISTS`

**Given** 價格 ≤ 0 或時段類型不在 `weekday|holiday|night`
**When** 新增
**Then** 回 400 `VALIDATION_ERROR`

**Given** 營運主管把長者折扣改為 0.6、生效日為 NOW 當天
**When** `PUT /category-discounts`
**Then** 成功，`audit_log` 新增一筆含操作者、時間、舊值 0.5、新值 0.6（NFR-9）

**Given** 折扣率為 0、1.01、負數
**When** 設定
**Then** 回 400 `VALIDATION_ERROR`

**Given** 生效日早於今天（Clock）
**When** 設定折扣
**Then** 回 422 `PAST_EFFECTIVE_DATE`（修改只影響之後建立的交易）

**Given** 櫃台、系統管理員、教練、會員、訪客
**When** 呼叫價格規則或折扣的寫入端點
**Then** 訪客 401，其餘 403

### Story 4.4: 查詢場地空檔

As a 會員,
I want 依場地類型與使用日查看各場地每小時的狀態與我要付的金額,
So that 我知道哪裡有空位、要付多少。

**對應：** FR 2.3｜R3、R10、R13｜AD-4、AD-7、AD-12
**分工：** 後端：Alembic 建 `reservation`（`member_id`、`venue_id`、`use_date`、`start_at`、`end_at`、`status`、`amount_payable`、`payment_deadline`、`cancel_reason`、`created_at`；`EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at,end_at,'[)') WITH &&) WHERE status IN ('pending_payment','confirmed','used')`；CHECK `end_at > start_at`、`use_date` 與 `start_at` 台北日期一致、狀態與 `cancel_reason`（含期末值 `venue_closed`、`lottery_forfeit`）列舉；索引 `(member_id,use_date)`、`(venue_id,use_date)`、`(payment_deadline) WHERE status='pending_payment'`）；`GET /api/v1/venues/availability?venue_type=&use_date=`；窗口參數取自 `RuleParams`。前端：空檔頁（日期選擇器只允許窗口內日期、場地×小時格子、狀態與金額、點選格子進入預約流程）。

**Acceptance Criteria:**

**Given** NOW=2026-11-05 10:00，窗口 14 天
**When** 查詢使用日 2026-11-05（第 0 天）、2026-11-19（第 14 天）、2026-11-20（第 15 天）
**Then** 前兩者回 200，第三者回 422 `OUT_OF_WINDOW`（R10 邊界值）
**And** 前端日期選擇器不允許選第 15 天以後與昨天

**Given** 羽球場A 開放 08:00–22:00，2026-11-05 已有 confirmed 預約 19:00–20:00
**When** 查詢 2026-11-05
**Then** 19:00 格為 `booked`
**And** NOW=10:00，故 08:00、09:00、10:00 三格因「已開始或已過去」為 `closed`（開始時間須晚於現在），11:00–18:00 與 20:00–21:00 為 `available`
**And** 開放時間以外（08:00 前、22:00 後）的時段為 `closed`

**Given** 時段有 `pending_payment` 預約且 `payment_deadline` 已過（惰性逾期）
**When** 查詢
**Then** 該格顯示 `available`（與 AD-5 一致）

**Given** `used` 狀態的預約
**When** 查詢
**Then** 該格為 `booked`

**Given** 一般會員、長者會員查詢同一個平日 17:00 格（價格 200）
**When** 各自呼叫
**Then** 分別顯示金額 200 與 100；夜間 18:00 格（300）分別為 300 與 150；金額由 `reservation_amount` 計算（AD-7）

**Given** 場地狀態為 `maintenance`
**When** 查詢該場地類型
**Then** 該場地不出現在結果中

**Given** 場地沒有對應的價格規則
**When** 查詢
**Then** 該格 `closed`（不可預約），其他場地不受影響

**Given** 訪客
**When** 呼叫
**Then** 回 401

### Story 4.5: 預約一般時段（規則檢查鏈）

As a 會員,
I want 選擇場地、使用日與連續時段建立預約,
So that 我的時段被保留，並在繳費期限內付款。

**對應：** FR 2.4、2.1（停用檢查）、1.8（停用檢查）｜R1、R3、R10、R13、R18｜AD-2、AD-3、AD-5（惰性逾期）、AD-7、AD-15、AD-10
**分工：** 後端：`POST /api/v1/reservations`（`venue_id`、`start_at`、`hours`）；`BookingService.create`：規則檢查清單依序為 ①場地開放 ②營業時間內與整點同日 ③（R8 期末，不實作）④R10 窗口 ⑤時段尚未開始 ⑥（R12 期末，不實作）⑦R1 不重疊 ⑧R11（Story 4.6 補上）；建立前先惰性取消與目標時段重疊且已逾期的待繳費預約；寫入 `amount_payable`、`payment_deadline`（`domain` 純函式 `payment_deadline(created_at, start_at)`）；EXCLUDE 違反轉 `RESERVATION_OVERLAP`；`PATCH /venues` 在有未來待繳費／已確認預約時拒絕改為 `maintenance`／`disabled` 並列出；booking 註冊 identity 的 `MemberDeactivationGuard`。前端：預約確認步驟（顯示場地、時段、實付金額、繳費期限）、建立成功後顯示待繳費狀態，錯誤依 `code` 顯示原因。

**Acceptance Criteria:**

**Given** NOW=2026-11-05 10:00，一般會員，羽球場A 開放 08:00–22:00，平日價 200
**When** 預約 2026-11-05 14:00 起 2 小時
**Then** 回 201，狀態 `pending_payment`，`amount_payable=400`，`use_date=2026-11-05`
**And** `payment_deadline` 為 2026-11-05 14:00（24 小時後 11-06 10:00 晚於使用開始時間，取較早者）

**Given** 同上，預約 2026-11-07（週六）10:00 起 1 小時
**When** 建立
**Then** `payment_deadline` 為 2026-11-06 10:00（24 小時，早於使用開始時間）
**And** 金額為假日價 400

**Given** `payment_deadline(created_at, start_at)` 單元測試
**When** 建立後 24 小時剛好等於開始時間、早 1 分鐘、晚 1 分鐘
**Then** 期限分別為開始時間、建立後 24 小時、開始時間（R18：不晚於使用開始時間）

**Given** 長者會員預約同一時段
**When** 建立
**Then** `amount_payable` 為 200（折扣依 NOW 當天已生效的最晚一筆，R13）

**Given** 規則檢查清單的每一項各自違反，依序為：場地 `maintenance`；起點 14:30 或 21:00 起 2 小時（跨出閉館）或 23:00 後；使用日 2026-11-20；開始時間 2026-11-05 10:00（等於現在）
**When** 建立
**Then** 分別回 `VENUE_CLOSED`、`INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`、`OUT_OF_WINDOW`、`SLOT_IN_PAST`（皆 422），且資料庫無新列

**Given** 一次請求同時違反「窗口外」與「時段已過去」
**When** 建立
**Then** 回傳序位較前的 `OUT_OF_WINDOW`（第一個失敗者決定錯誤；單元測試驗證清單順序）

**Given** 同場地已有 pending_payment／confirmed／used 預約 19:00–20:00
**When** 預約 19:00–20:00、18:00–20:00、19:30 起（非整點）
**Then** 前兩者回 409 `RESERVATION_OVERLAP`，第三者回 `INVALID_SLOT`

**Given** 同場地已有 19:00–20:00 預約
**When** 預約 18:00–19:00 與 20:00–21:00（頭尾相接）
**Then** 兩者皆成功（R1 邊界：不算衝突）

**Given** 同場地有 `cancelled` 的預約 19:00–20:00
**When** 預約 19:00–20:00
**Then** 成功

**Given** 有一筆 `pending_payment` 預約其 `payment_deadline` ≤ NOW
**When** 另一會員預約同時段
**Then** 成功（惰性逾期：舊預約改為 `cancelled`、原因 `payment_timeout`，與新預約同一交易）

**Given** 場地有未來待繳費或已確認預約
**When** 系統管理員 `PATCH` 狀態為 `maintenance` 或 `disabled`
**Then** 回 409 `VENUE_HAS_FUTURE_RESERVATIONS`，`details` 列出這些預約，狀態不變
**And** 只有已過去、已取消預約時可成功改狀態

**Given** 會員有一筆未來 `confirmed` 預約
**When** 櫃台停用該會員（Story 2.5）
**Then** 回 409 `MEMBER_HAS_ACTIVE_ITEMS`，列出該預約

**Given** 使用方式為 `entry` 的場地（健身房）
**When** 嘗試預約
**Then** 回 422 `VENUE_NOT_RESERVABLE`

**Given** 訪客、櫃台人員等非會員
**When** 呼叫 `POST /reservations`
**Then** 訪客 401，員工 403

### Story 4.6: 每日預約上限（R11）

As a 營運主管,
I want 同一會員在同一使用日、同一場地類型最多預約 2 小時,
So that 熱門場地不被少數人包場。

**對應：** FR 2.4（條件 8）｜R11｜AD-3、AD-9、AD-15
**分工：** 後端：`BookingService.create` 的檢查 ⑧：INSERT 前先 `SELECT … FOR UPDATE` 鎖定該 `member` 列，再統計同 `use_date`、同 `venue_type`、狀態 `pending_payment`＋`confirmed`＋`used` 的時數；上限讀 `RuleParams`；錯誤 `DAILY_CAP_EXCEEDED`（422）。鎖順序固定 member → venue → reservation。前端：預約確認步驟顯示「今日此類場地已預約 N 小時／上限 2 小時」。

**Acceptance Criteria:**

**Given** 會員在 2026-11-06 羽球場類型已有 0 小時
**When** 一次預約 1、2、3 小時
**Then** 1、2 小時成功，3 小時回 422 `DAILY_CAP_EXCEEDED`（R11 單元＋整合測試）

**Given** 已有 1 小時
**When** 再預約 1 小時／再預約 2 小時
**Then** 前者成功（合計 2），後者失敗（合計 3）

**Given** 已有 2 小時（pending 與 confirmed 混合）
**When** 再預約 1 小時
**Then** 失敗 `DAILY_CAP_EXCEEDED`

**Given** 已點交（`used`）1 小時＋已確認 1 小時
**When** 再預約 1 小時
**Then** 失敗 `DAILY_CAP_EXCEEDED`（`used` 也計入 R11，2026-11-03 全組決定）

**Given** 已有 2 小時羽球場
**When** 預約同日的桌球室 1 小時／預約隔日羽球場 1 小時
**Then** 皆成功（不同場地類型、不同使用日分別計算）

**Given** 其中一筆為 `cancelled` 或已逾期的 `pending_payment`
**When** 統計
**Then** 不計入

**Given** 同一會員同時送出兩個請求，各預約不同羽球場 2 小時、同一使用日
**When** 多執行緒同時送出
**Then** 恰有一個成功（鎖定 member 列後統計），另一個 `DAILY_CAP_EXCEEDED`；DB 中該會員該日該類型合計 ≤ 2 小時（`tests/concurrency`，標記 R11）

**Given** `RuleParams` 將上限改為 3
**When** 預約第 3 小時
**Then** 成功（無需改程式）

**Given** 說明（開放問題）
**When** 評估 `used` 狀態是否納入統計
**Then** 本 Story 依 PRD 只計 `pending_payment`＋`confirmed`；是否納入 `used` 列入文末「待確認事項」

### Story 4.7: 預約付款並確認

As a 會員,
I want 對待繳費的預約進行模擬付款,
So that 預約變成已確認。

**對應：** FR 2.4（付款成功→已確認）、5.1｜R18｜AD-6、AD-2、AD-3（鎖順序）
**分工：** 後端：booking 實作 `PayableSource`（`source_type=reservation`）並於啟動時註冊：`prepare` 鎖定預約列、驗證本人與 `pending_payment` 且 `now < payment_deadline`，金額取 `amount_payable`；`apply_paid` 將狀態改 `confirmed`、回傳預約 id；錯誤 `PAYMENT_DEADLINE_PASSED`、`RESERVATION_NOT_PAYABLE`。前端：預約成功頁與「我的預約」的「前往付款」連到 Story 3.2 的 `PaymentPage`，付款成功後回到預約列表並顯示「已確認」。

**Acceptance Criteria:**

**Given** 會員的 `pending_payment` 預約，期限 2026-11-06 10:00
**When** NOW=2026-11-06 09:59 付款成功
**Then** 預約狀態 `confirmed`，`payment` 新增一列（金額＝`amount_payable`、`source_type=reservation`）

**Given** 同一預約
**When** NOW=2026-11-06 10:00（等於期限）付款
**Then** 回 422 `PAYMENT_DEADLINE_PASSED`，無 `payment`，預約維持 `pending_payment`（`[ASSUMPTION]` 期限當下即視為逾期，與 AD-5「deadline ≤ now 取消」一致）

**Given** 使用者選「付款失敗」
**When** 送出
**Then** 無 `payment`，預約維持 `pending_payment`，可再付款

**Given** 預約已 `confirmed`
**When** 再次付款
**Then** 回 409 `ALREADY_PAID`

**Given** 預約已 `cancelled`（逾時）
**When** 付款
**Then** 回 422 `RESERVATION_NOT_PAYABLE`，無 `payment`

**Given** 會員 A 的預約
**When** 會員 B 付款
**Then** 回 404

**Given** 預約金額於建立後折扣被調整（Story 4.3）
**When** 付款
**Then** 付款金額仍為建立時的 `amount_payable`

### Story 4.8: 待繳費逾時自動取消

As a 會員,
I want 沒付款的預約在期限到時自動釋出時段,
So that 別人能預約，我也不會因未付款而被記違規。

**對應：** FR 2.5｜R18｜AD-5、AD-4、AD-2｜NFR-10
**分工：** 後端：實作 job `expire_pending_reservations(now)`：選 `status='pending_payment' AND payment_deadline <= now`（`FOR UPDATE SKIP LOCKED`，鎖內重查狀態），逐筆交易改為 `cancelled`、`cancel_reason='payment_timeout'`。前端：「我的預約」顯示「已取消（逾時未繳費）」中文字典。

**Acceptance Criteria:**

**Given** 預約期限 2026-11-06 10:00
**When** `run_due_jobs(2026-11-06 09:59)`
**Then** 預約仍為 `pending_payment`

**Given** 同一預約
**When** `run_due_jobs(2026-11-06 10:00)` 與 `run_due_jobs(2026-11-06 10:01)`
**Then** 預約為 `cancelled`、`cancel_reason=payment_timeout`（邊界：期限前後 1 分鐘）
**And** 再跑一次無副作用（冪等）

**Given** 取消後
**When** 其他會員立即預約同一時段
**Then** 成功

**Given** `confirmed`、`used` 預約
**When** `run_due_jobs`
**Then** 不受影響

**Given** 3 筆到期預約，其中第 2 筆處理時丟例外
**When** `run_due_jobs`
**Then** 第 1、3 筆已取消，第 2 筆維持原狀（逐筆交易）

**Given** 逾時取消
**When** 查詢違規相關資料
**Then** 不產生任何違規紀錄（期末 `violation` 表尚不存在，亦無寫入；以不呼叫 compliance 斷言）

**Given** 會員剛好在 job 取消的同時按下付款
**When** 兩者併發（`tests/concurrency`）
**Then** 結果只有兩種：已付款且 `confirmed`，或已取消且無 `payment`；不會出現已取消卻有 `payment`

**Given** dev 環境
**When** 先 `POST /api/dev/clock advance` 再 `POST /api/dev/scheduler/tick`
**Then** 展示時可快轉到期限並看到預約被取消

### Story 4.9: 場地點交

As a 櫃台人員,
I want 掃描會員 QR code 或輸入會員編號，確認並點交當日已確認的預約,
So that 預約被標為已使用，現場流程不用人工記帳。

**對應：** FR 2.6、1.7｜AD-10、AD-4｜NFR-5｜R1（`used` 仍占時段）
**分工：** 後端：`GET /api/v1/staff/checkin-candidates?member_no=`（回該會員當日 `confirmed` 預約及是否在可點交時間內）、`POST /api/v1/reservations/{id}/check-in`；權限鍵 `venue_checkin`（櫃台）；點交提前分鐘數取 `RuleParams`；錯誤 `NO_CHECKIN_CANDIDATE`（404，message「查無可點交的場地預約」）、`CHECKIN_WINDOW_CLOSED`（422）、`RESERVATION_NOT_CONFIRMED`（422）。前端：櫃台點交頁（輸入會員編號或掃碼欄位，鏡頭掃描可選；候選預約清單；「點交」按鈕）。

**Acceptance Criteria:**

**Given** 會員有 2026-11-05 19:00–20:00 的 `confirmed` 預約
**When** NOW 分別為 18:44、18:45、19:30、20:00 時點交
**Then** 18:44 回 422 `CHECKIN_WINDOW_CLOSED`；18:45、19:30、20:00 成功，預約變 `used`（`[ASSUMPTION]` 兩端點皆含）

**Given** 預約為 2 小時 19:00–21:00
**When** NOW=20:30 點交
**Then** 成功（可點交至整筆預約結束時間）

**Given** 預約狀態為 `pending_payment`、`cancelled`、`used`
**When** 點交
**Then** 皆回 422 `RESERVATION_NOT_CONFIRMED`，狀態不變

**Given** 會員當日沒有 `confirmed` 預約（或只有其他日的）
**When** 以會員編號查詢候選
**Then** 回 404 `NO_CHECKIN_CANDIDATE`，message「查無可點交的場地預約」

**Given** 輸入不存在的會員編號 `M999999`
**When** 查詢候選
**Then** 回 404 `NOT_FOUND`

**Given** 預約已過結束時間仍為 `confirmed`（期中未到場判定屬期末）
**When** 點交
**Then** 回 422 `CHECKIN_WINDOW_CLOSED`，狀態維持 `confirmed`

**Given** 預約已 `used`
**When** 另一會員預約同一時段
**Then** 回 409 `RESERVATION_OVERLAP`（`used` 仍占用時段）

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫點交端點
**Then** 一律被拒絕（401／403），不回預約資料

### Story 4.10: 我的場地預約

As a 會員,
I want 查看自己的場地預約與狀態,
So that 我知道哪些要付款、哪些已確認。

**對應：** FR 2.7、1.7｜AD-10、AD-12｜NFR-5
**分工：** 後端：`GET /api/v1/reservations/mine`（依使用日排序，可 `status` 篩選）；回應含場地名稱、使用日、起訖時間、實付金額、狀態、`payment_deadline`（僅待繳費）、`cancel_reason`。前端：我的預約頁（狀態中文字典、待繳費顯示期限與「前往付款」、空狀態）。

**Acceptance Criteria:**

**Given** 會員 A 有 pending、confirmed、used、cancelled 各一筆，會員 B 有 1 筆
**When** A 呼叫 `GET /reservations/mine`
**Then** 只回 A 的 4 筆，每筆含場地、使用日、時段、實付金額、狀態

**Given** `pending_payment` 預約
**When** 列出
**Then** 含 `payment_deadline`；其他狀態不含此欄位
**And** 前端該列顯示「前往付款」按鈕，點擊進入 Story 3.2 的付款畫面

**Given** `cancelled` 且原因 `payment_timeout`
**When** 前端顯示
**Then** 顯示「已取消（逾時未繳費）」

**Given** 會員 A 以 B 的預約 id 呼叫詳情端點
**When** `GET /reservations/{id}`
**Then** 回 404

**Given** 會員沒有任何預約
**When** 查詢
**Then** 回空陣列；前端顯示空狀態

**Given** 訪客、員工
**When** 呼叫 `GET /reservations/mine`
**Then** 訪客 401，員工 403

### Story 4.11: 預約併發正確性（R9）

As a 專案組員,
I want 100 個請求同時搶同一個時段時只有 1 人成功,
So that 我們能證明「不重複預約」是由資料庫保證的，而不是碰運氣。

**對應：** FR 2.4｜R9、R1、R11｜NFR-1｜AD-3、AD-14｜SM-1、SM-3（期中先達成實作正確性）
**分工：** 後端：`tests/concurrency/test_reservation_race.py`（標記 `R9`），使用 Story 1.2 的獨立連線工廠，執行緒以 barrier 同步起跑；連線池大小須 ≥ 並發數（測試設定）。前端：無（錯誤碼 `RESERVATION_OVERLAP` 的提示已於 Story 4.5 完成）。

**Acceptance Criteria:**

**Given** 100 位不同會員、同一場地、同一個 19:00–20:00 時段
**When** 100 個執行緒同時 `POST /reservations`
**Then** 恰有 1 個回 201，99 個回 409 `RESERVATION_OVERLAP`
**And** 資料庫中該時段只有 1 筆有效預約；`payment` 表無任何新列（失敗者不被扣款）
**And** 沒有任何 5xx 回應或死結錯誤

**Given** 100 位會員，50 人搶 19:00–21:00、50 人搶 20:00–22:00（部分重疊）
**When** 同時送出
**Then** 恰有 1 人成功，其餘皆 409

**Given** 100 位會員搶不同但相鄰的時段（19:00、20:00、21:00 各 33 人左右）
**When** 同時送出
**Then** 恰有 3 人成功（每個時段 1 人，頭尾相接不衝突）

**Given** 上述第一個情境
**When** 重複執行 20 回
**Then** 每一回成功數皆為 1（排除偶發）

**Given** 一筆預約的期限已到，同時有「會員付款」與「`expire_pending_reservations`」與「他人預約同時段」三方競爭
**When** 同時執行
**Then** 最終 DB 狀態自洽：有 `payment` 若且唯若預約為 `confirmed`；同一時段不會有兩筆有效預約

**Given** 同一會員同時送出 100 個預約不同場地、同一使用日的請求（各 1 小時，同場地類型）
**When** 同時送出
**Then** 恰有 2 個成功（R11 上限 2 小時），其餘 `DAILY_CAP_EXCEEDED`

**Given** 測試報告
**When** 產出
**Then** 列出每個情境的成功數、失敗數、耗時，供期中報告 (g) 引用


## Epic 5: 票券與入場（access）

營運主管能維護票種；會員或櫃台能購買票券；櫃台能刷卡入場／離場並控管人數；閉館自動離場；任何人能看即時在場人數；容量只差 1 人時併發不超額。依賴 Story 4.1（`venue` 表）。

### Story 5.1: 票種維護

As a 營運主管,
I want 新增、查詢、修改與下架票種,
So that 會員有票可買，且改價不會影響已售出的票。

**對應：** FR 3.1、1.7｜AD-1、AD-10、AD-14
**分工：** 後端：Alembic 建 `ticket_type`（`name`、`venue_id`、`kind`、`uses`、`valid_days`、`price`、`status`；CHECK：`kind` 列舉、計次卡 `uses ≥ 1`、單次票 `uses = 1`、月票 `uses IS NULL`、`valid_days ≥ 1`、`price ≥ 1`）；`POST/GET/PATCH /api/v1/ticket-types`、`POST /api/v1/ticket-types/{id}/deactivate`（權限鍵 `manage_ticket_type`）；`GET /api/v1/ticket-types?status=on_sale` 供會員與櫃台；適用場地須為 `usage_mode=entry`；`seed-demo` 追加健身房（容量 60）、泳池（容量 40）與三種票種（單次票、10 次計次卡、30 天月票）。前端：營運主管的票種清單與表單（選票種類型後動態顯示次數欄）。

**Acceptance Criteria:**

**Given** 營運主管已登入
**When** 新增「健身房10次卡」（健身房、`punch_card`、次數 10、有效 90 天、價格 1000、`on_sale`）
**Then** 回 201

**Given** 計次卡但缺次數、月票卻帶次數 5、有效天數 0、價格 0
**When** 新增
**Then** 各自回 400 `VALIDATION_ERROR`

**Given** 適用場地為預約制場地（羽球場A）
**When** 新增票種
**Then** 回 422 `VENUE_NOT_ENTRY`

**Given** 一張已售出的會員票券，其票種原價 1000、10 次、90 天
**When** 營運主管把票種改為價格 1200、12 次、60 天
**Then** 已售出的會員票券之總次數、剩餘次數、到期日、實付金額皆不變（資料列層級斷言）

**Given** 票種已下架
**When** 會員 `GET /ticket-types?status=on_sale`
**Then** 該票種不在清單內
**And** 已售出的該票種票券仍可用於入場（於 Story 5.5 驗證）

**Given** 櫃台、教練、系統管理員、會員、訪客
**When** 呼叫票種寫入端點
**Then** 訪客 401，其餘 403

### Story 5.2: 會員票券與有效狀態判定

As a 會員,
I want 我的票在到期日當天仍可使用、過期或用完就不可用,
So that 我不會在有效期內被誤拒，也不會用到失效的票。

**對應：** FR 3.2（資料結構）、3.8（派生狀態）｜R4（扣次與到期）、R14｜AD-8、AD-14、AD-4
**分工：** 後端：Alembic 建 `member_ticket`（`member_id`、`ticket_type_id`、`total_uses`、`remaining_uses`、`start_date`、`end_date`、`status`(`active|refunded`)、`amount_paid`；`CHECK (remaining_uses IS NULL OR remaining_uses >= 0)`；索引 `(member_id,status)`）與資料庫 view `member_ticket_effective(on_date)`；`domain` 純函式 `effective_status(ticket, today)` 回傳 `active|expired|exhausted|refunded`。前端：無。

**Acceptance Criteria:**

**Given** 計次卡 `end_date=2026-12-04`、`remaining_uses=3`
**When** `today` 為 2026-12-04 與 2026-12-05
**Then** 分別為 `active` 與 `expired`（R4／R14 邊界：到期日當天仍有效，隔天失效）

**Given** 計次卡 `remaining_uses=0`、尚未過期
**When** 判定
**Then** `exhausted`（R4 邊界：剩 0 次）

**Given** 月票（`remaining_uses IS NULL`）`end_date=2026-12-04`
**When** `today` 為 2026-12-04 與 2026-12-05
**Then** 分別為 `active` 與 `expired`

**Given** `status='refunded'`
**When** 判定
**Then** 一律 `refunded`（不論次數與日期）

**Given** 一組涵蓋上述所有組合的測試資料
**When** 以 SQL view `member_ticket_effective` 篩選有效票券，並與 Python `effective_status` 逐列比對
**Then** 兩者結果完全一致（AD-8：不得各自重寫條件）

**Given** `today` 的取得
**When** 查詢
**Then** 由呼叫端傳入台北日期（Clock），UTC 2026-12-04T16:30 視為台北 12-05（NFR-8）

**Given** 資料庫
**When** 嘗試寫入 `remaining_uses = -1`
**Then** CHECK 約束拒絕

### Story 5.3: 線上購買會員票券

As a 會員,
I want 在線上選擇票種、依我的身分別折扣付款後取得會員票券,
So that 我不必去櫃台排隊就能買票。

**對應：** FR 3.2、5.1｜R3、R13｜AD-6、AD-7、AD-2
**分工：** 後端：access 實作 `PayableSource`（`source_type=member_ticket`）並註冊：`prepare` 驗證票種 `on_sale`、算 `simple_amount(price, 折扣)`（折扣取 Clock 當天已生效最晚一筆）；`apply_paid` 建立 `member_ticket`（`start_date`＝購買日台北日期、`end_date`＝`start_date + valid_days − 1`、剩餘次數依票種類型）；使用 Story 3.2 的 `POST /payments`（`target={ticket_type_id}`）；錯誤 `TICKET_TYPE_UNAVAILABLE`（422）。前端：票券商店頁（上架票種、依自己身分別顯示折後價）→ 付款畫面 → 回「我的票券」。

**Acceptance Criteria:**

**Given** 一般會員，10 次計次卡價格 1000、有效 90 天，NOW=2026-11-05
**When** 付款成功
**Then** 建立 `member_ticket`：`total_uses=10`、`remaining_uses=10`、`start_date=2026-11-05`、`end_date=2027-02-02`（11-05 加 90 天減 1 天）、`amount_paid=1000`
**And** `payment` 新增一列金額 1000、`source_id` 為該 `member_ticket.id`

**Given** 長者會員、同一票種
**When** 付款
**Then** 實付金額 500；票種價格 999、在地居民（0.8）時為 799（799.2 四捨五入）

**Given** 單次票、月票（有效 30 天）
**When** 各自購買
**Then** 單次票 `remaining_uses=1`；月票 `remaining_uses IS NULL`；月票 `end_date` 為購買日＋29 天

**Given** 有效天數為 1 的票種
**When** 購買
**Then** `end_date = start_date`

**Given** 使用者選「付款失敗」
**When** 送出
**Then** 不建立 `member_ticket`、無 `payment`

**Given** 同一個 `Idempotency-Key` 連點兩次付款成功
**When** 送出
**Then** 只建立 1 張 `member_ticket`、1 筆 `payment`（無既有來源列，靠冪等鍵擋重複購買）

**Given** 已下架票種
**When** 預覽或付款
**Then** 回 422 `TICKET_TYPE_UNAVAILABLE`，無任何寫入

**Given** 購買後營運主管把長者折扣改為 0.6
**When** 查詢該票券
**Then** `amount_paid` 仍為購買當下金額

**Given** 付款流程在 `apply_paid` 建立票券後、寫入 `payment` 前發生例外
**When** 交易回滾
**Then** `member_ticket` 與 `payment` 都不存在

### Story 5.4: 櫃台售票

As a 櫃台人員,
I want 替現場的會員購買票券並以櫃台現場付款,
So that 不使用線上系統的民眾也能當場入場。

**對應：** FR 3.3、1.1、1.7｜R3、R13｜AD-6、AD-7、AD-11、AD-10｜NFR-9
**分工：** 後端：`POST /api/v1/staff/ticket-sales`（`member_no`、`ticket_type_id`），權限鍵 `sell_ticket`；內部呼叫 `payments.pay(method="counter")`，`handled_by_staff_id` 為該員工；同交易 `audit.record(action="ticket.counter_sale")`；找不到會員回 404 `MEMBER_NOT_FOUND`；會員已停用回 422 `MEMBER_DISABLED`。前端：櫃台售票頁（輸入會員編號／掃描 → 顯示會員姓名與身分別 → 選票種 → 顯示折後金額 → 確認收款）；找不到會員時提示並連到「代註冊」。

**Acceptance Criteria:**

**Given** 櫃台已登入，會員 M000001 為長者
**When** 售出 1000 元的 10 次計次卡
**Then** 建立 `member_ticket`；`payment` 金額 500、`method=counter`、`handled_by_staff_id` 為該櫃台員工

**Given** 同一會員、同一票種
**When** 比較線上購買（Story 5.3）與櫃台售票的實付金額
**Then** 兩者相同（共用 `simple_amount`；以參數化測試涵蓋 4 種身分別）

**Given** 售票成功
**When** 查詢 `audit_log`
**Then** 有一筆含櫃台員工、動作 `ticket.counter_sale`、目標 `member_ticket`、時間（NFR-9）

**Given** 輸入不存在的會員編號
**When** 售票
**Then** 回 404 `MEMBER_NOT_FOUND`，無任何寫入；前端顯示「請先代為註冊」並連結

**Given** 已停用的會員
**When** 售票
**Then** 回 422 `MEMBER_DISABLED`

**Given** 下架票種
**When** 售票
**Then** 回 422 `TICKET_TYPE_UNAVAILABLE`

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/staff/ticket-sales`
**Then** 一律被拒絕（401／403），不回資料

**Given** 櫃台連點「確認收款」
**When** 前端帶同一 `Idempotency-Key` 送出兩次
**Then** 只建立 1 張票券

### Story 5.5: 刷卡入場（票券驗證與扣次）

As a 櫃台人員,
I want 選擇入場場地後掃描會員 QR code 或輸入會員編號，系統驗證票券並允許或拒絕入場,
So that 會員憑有效票券入場，次數正確扣除。

**對應：** FR 3.4、1.7｜R4、R14｜AD-3（扣次鎖）、AD-8、AD-4、AD-10｜NFR-5、NFR-8
**分工：** 後端：Alembic 建 `entry`（`member_id`、`member_ticket_id`、`venue_id`、`entry_at`、`exit_at`、`is_auto_exit`；partial unique `(member_id, venue_id) WHERE exit_at IS NULL`；索引 `(venue_id) WHERE exit_at IS NULL`）；`POST /api/v1/staff/entries`（`venue_id`、`member_no`；權限鍵 `entry_scan`）；選票規則 月票 → 到期日最早的計次卡 → 單次票；鎖定選中的 `member_ticket` 列後扣次；入場時間取自 Clock。錯誤碼 `VENUE_CLOSED`、`OUTSIDE_OPENING_HOURS`（`details` 含開放時間）、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED`、`ALREADY_INSIDE`、`MEMBER_DISABLED`。前端：櫃台刷卡入場頁（選場地、輸入／掃描會員編號、綠色放行／紅色拒絕大字結果，顯示原因、剩餘次數）。

**Acceptance Criteria:**

**Given** 場地開放 08:00–22:00；會員有一張適用該場地的計次卡（剩 3 次、到期日 = 今天）
**When** NOW=10:00 刷卡入場
**Then** 建立 `entry`（`exit_at` 為空）、剩餘次數變 2
**And** 同一張卡在到期日隔天刷卡則被拒絕 `TICKET_EXPIRED`（R4／R14 邊界）

**Given** 計次卡剩 1 次
**When** 入場成功
**Then** 剩餘次數 0，該卡效力變為 `exhausted`
**And** 以資料庫將該入場紀錄補上 `exit_at` 模擬離場後，再次刷卡被拒絕 `TICKET_EXHAUSTED`（不依賴 Story 5.7）

**Given** 月票有效
**When** 入場、（以資料庫補上 `exit_at` 模擬離場，不依賴 Story 5.7）再入場，共 3 次
**Then** 皆成功且 `remaining_uses` 維持 NULL（R14：不扣次）

**Given** 會員同時有月票、到期日 12-10 的計次卡、到期日 12-01 的計次卡、單次票
**When** 刷卡入場一次
**Then** 使用月票；月票失效後依序用 12-01 計次卡 → 12-10 計次卡 → 單次票（參數化測試）

**Given** 會員只有適用「泳池」的票
**When** 在「健身房」刷卡入場
**Then** 回 422 `NO_VALID_TICKET`，不扣次

**Given** 會員有票但全部已過期（或全部剩 0 次、或只剩已退費票）
**When** 刷卡
**Then** 依序回 `TICKET_EXPIRED`、`TICKET_EXHAUSTED`、`NO_VALID_TICKET`（以最近失效的一張決定原因；已退費視同不存在）

**Given** 場地開放 08:00–22:00
**When** NOW 分別為 07:59、08:00、21:59、22:00 刷卡
**Then** 07:59 與 22:00 回 `OUTSIDE_OPENING_HOURS` 且 `details` 含 `open_time=08:00`、`close_time=22:00`；08:00 與 21:59 成功
**And** 場地狀態為 `maintenance` 時回 `VENUE_CLOSED`

**Given** 會員已有未離場的入場紀錄在同一場地
**When** 再刷卡
**Then** 回 409 `ALREADY_INSIDE`，不扣次

**Given** 會員帳號已停用
**When** 刷卡
**Then** 回 422 `MEMBER_DISABLED`
**And** 另一位會員的票券所屬票種雖已下架，只要票券本身仍有效就可入場（票種下架不影響已售票券）

**Given** 任何拒絕情形
**When** 檢查資料庫
**Then** 沒有 `entry` 新增、沒有任何扣次（整筆回滾）

**Given** 輸入不存在的會員編號
**When** 刷卡
**Then** 回 404 `MEMBER_NOT_FOUND`

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/staff/entries`
**Then** 一律被拒絕（401／403）

### Story 5.6: 在場人數上限（R5／R16）

As a 營運主管,
I want 場地在場人數達到容量時拒絕入場,
So that 健身房與泳池不會超過安全人數。

**對應：** FR 3.4（容量）｜R5、R16｜AD-3（venue 列鎖）、AD-8、AD-2
**分工：** 後端：`access.occupancy(venue_id)`＝`entry` 中 `exit_at IS NULL` 的筆數（不存欄位）；入場流程先 `SELECT … FOR UPDATE` 鎖 `venue` 列，再算在場人數，滿則回 409 `VENUE_FULL`（`details` 含 `current`、`capacity`），最後才鎖 `member_ticket` 扣次（鎖順序 venue → 來源列）。前端：入場結果面板顯示「目前 60／60」。

**Acceptance Criteria:**

**Given** 健身房容量 60，在場 59 人
**When** 第 60 位會員刷卡
**Then** 成功，在場人數 60

**Given** 在場 60 人
**When** 第 61 位刷卡
**Then** 回 409 `VENUE_FULL`，`details` 為 `current=60`、`capacity=60`
**And** 該會員票券不扣次，沒有 `entry` 新增

**Given** 健身房已滿（60／60）、泳池容量 40 在場 10 人
**When** 會員在泳池刷卡
**Then** 成功（R16：各場地依各自容量；健身房滿不影響泳池）

**Given** 泳池容量 40，在場 40 人
**When** 會員在泳池刷卡
**Then** 回 409 `VENUE_FULL`（R16）

**Given** 把健身房容量改為 61
**When** 在場 60 人時再刷一人
**Then** 成功（容量取自 `venue` 欄位，不寫死 60）

**Given** `venue` 表與 `access` 程式碼
**When** 檢查欄位與快取
**Then** 沒有任何儲存「目前人數」的欄位；人數只由 `occupancy()` 計算（AD-8 守門測試）

**Given** 多個檢查同時失敗（已在場內且場地已滿）
**When** 刷卡
**Then** 回 `ALREADY_INSIDE`（依序：開放時間 → 已在場內 → 票券 → 容量；序位由單元測試固定）

### Story 5.7: 刷卡離場

As a 櫃台人員,
I want 掃描會員 QR code 或輸入會員編號補登離場時間,
So that 在場人數即時釋出名額給下一位會員。

**對應：** FR 3.5、1.7｜R5｜AD-8、AD-10
**分工：** 後端：`POST /api/v1/staff/exits`（`venue_id`、`member_no`；權限鍵 `entry_scan`）；找到該會員在該場地 `exit_at IS NULL` 的入場紀錄並填入 Clock 時間；錯誤 `NO_ENTRY_RECORD`（404，message「查無在場紀錄」）。前端：櫃台刷卡離場頁（與入場頁同一版型，切換入場／離場）。

**Acceptance Criteria:**

**Given** 會員在健身房有未離場入場紀錄
**When** 櫃台刷卡離場
**Then** `exit_at` 為 NOW，`is_auto_exit=false`，健身房在場人數減 1

**Given** 會員沒有未離場的入場紀錄
**When** 刷卡離場
**Then** 回 404 `NO_ENTRY_RECORD`，message「查無在場紀錄」

**Given** 會員的入場紀錄在泳池、卻在健身房刷卡離場
**When** 送出
**Then** 回 404 `NO_ENTRY_RECORD`，泳池紀錄不受影響

**Given** 離場成功
**When** 檢查會員票券
**Then** 剩餘次數不變（不退還次數）

**Given** 健身房已滿 60／60
**When** 一位會員離場後，另一位會員刷卡入場
**Then** 入場成功（離場釋出名額，R5）

**Given** 離場後同一會員
**When** 再次刷卡入場
**Then** 允許（partial unique 僅限制未離場紀錄）；已離場者再刷離場回 `NO_ENTRY_RECORD`

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/staff/exits`
**Then** 一律被拒絕（401／403）

### Story 5.8: 閉館自動離場

As a 營運主管,
I want 閉館時間到時系統自動為尚未離場的會員補登離場,
So that 隔天開館時在場人數是 0，不會有人被卡在「還在場內」。

**對應：** FR 3.6｜R17｜AD-5、AD-4、AD-2｜NFR-10
**分工：** 後端：實作 job `auto_exit_at_closing(now)`：對 `exit_at IS NULL` 且「入場日（台北）的閉館時間 ≤ now」的 `entry`（`FOR UPDATE SKIP LOCKED`，鎖內重查），逐筆交易將 `exit_at` 設為該入場日的閉館時間（不是 `now`）、`is_auto_exit=true`；若閉館時間早於 `entry_at`（開放時間被改過），`exit_at` 取 `entry_at`。前端：我的入場紀錄中顯示「自動離場」。

**Acceptance Criteria:**

**Given** 健身房閉館 22:00，3 位會員 19:00、20:00、21:30 入場未離場
**When** `run_due_jobs(2026-11-05 21:59)`
**Then** 三筆維持未離場

**Given** 同上
**When** `run_due_jobs(2026-11-05 22:00)`
**Then** 三筆 `exit_at=2026-11-05 22:00`、`is_auto_exit=true`，該場地在場人數為 0（R17）

**Given** 排程於隔天 2026-11-06 09:00 才補跑
**When** `run_due_jobs`
**Then** `exit_at` 仍為 2026-11-05 22:00（依入場日閉館時間，不是補跑時間）

**Given** 有一位會員已於 21:00 手動離場
**When** 閉館 job 執行
**Then** 該筆 `exit_at` 與 `is_auto_exit=false` 不變

**Given** job 已執行
**When** 立刻再執行一次
**Then** 無任何變化（冪等）

**Given** 兩個場地（健身房 22:00 閉館、泳池 21:00 閉館）各有未離場者
**When** `run_due_jobs(21:30)`
**Then** 只有泳池的被補登離場

**Given** 閉館自動離場後
**When** 會員次日再刷卡入場
**Then** 不會被 `ALREADY_INSIDE` 擋住

**Given** dev 環境
**When** 快轉時鐘到 22:00 並觸發 tick
**Then** 展示時可見在場人數歸零

### Story 5.9: 即時在場人數查詢

As a 訪客、會員或員工,
I want 看到各入場制場地目前的在場人數與容量,
So that 我知道現在要不要去運動。

**對應：** FR 3.7、1.7｜R5、R16｜AD-8、AD-12
**分工：** 後端：`GET /api/v1/venues/occupancy`（公開，免登入）：回各 `usage_mode=entry` 且 `status=open` 場地的 `{venue_id, name, current, capacity}`，`current` 由 `occupancy()` 即時計算，不設快取。前端：首頁與各角色頁首的「在場人數」元件，格式「42／60」，每 5 秒輪詢（TanStack Query `refetchInterval`）。

**Acceptance Criteria:**

**Given** 未登入的訪客
**When** `GET /venues/occupancy`
**Then** 回 200，列出健身房與泳池各自的 `current` 與 `capacity`

**Given** 健身房在場 42 人、容量 60
**When** 前端顯示
**Then** 為「42／60」

**Given** 一位會員剛入場成功
**When** 立即查詢（不等待）
**Then** `current` 已 +1；離場後立即 −1（沒有快取，滿足「10 秒內更新」）

**Given** 前端元件
**When** 使用假計時器推進 5 秒
**Then** 觸發重新抓取（元件測試）

**Given** 預約制場地（羽球場）與 `maintenance` 的入場制場地
**When** 查詢
**Then** 不出現在結果中

**Given** 閉館自動離場執行後
**When** 查詢
**Then** `current=0`

### Story 5.10: 我的會員票券與入場紀錄

As a 會員,
I want 查看我的票券（剩餘次數、到期日、狀態）與最近入場紀錄,
So that 我知道票還能用幾次、什麼時候到期。

**對應：** FR 3.8、1.8（櫃台查詢顯示有效票券）、1.7｜R4、R14｜AD-8、AD-10｜NFR-5、NFR-8
**分工：** 後端：`GET /api/v1/member-tickets/mine`、`GET /api/v1/entries/mine?limit=`；狀態由 `effective_status`（以台北今日）於讀取時判定，不依賴排程；Story 2.5 的櫃台會員查詢回應追加「狀態為有效的會員票券」（使用 view `member_ticket_effective`）。前端：我的票券頁（票種、剩餘次數／月票「不限」、啟用日、到期日、狀態）與最近入場紀錄表；櫃台會員查詢結果卡顯示有效票券。

**Acceptance Criteria:**

**Given** 會員有計次卡（剩 7）、月票、已用完的單次票、已過期的計次卡
**When** `GET /member-tickets/mine`
**Then** 每張含票種、剩餘次數（月票為 `null`，前端顯示「不限」）、啟用日、到期日、狀態
**And** 狀態依序為 `active`、`active`、`exhausted`、`expired`（前端皆以「有效／失效」中文字典呈現）

**Given** 計次卡到期日 2026-12-04
**When** NOW=2026-12-05 00:00 查詢（排程尚未執行任何工作）
**Then** 狀態已是失效（讀取時判定）

**Given** 會員有 12 筆入場紀錄
**When** `GET /entries/mine?limit=10`
**Then** 回最近 10 筆（入場時間遞減），含場地、入場時間、離場時間、是否自動離場

**Given** 會員 A 與會員 B
**When** A 查詢
**Then** 只看到自己的票券與入場紀錄；以 B 的 id 取詳情回 404

**Given** 櫃台查詢會員 M000001
**When** 該會員有 1 張有效票與 1 張失效票
**Then** 結果只列出 1 張有效票（Story 2.5 的查詢）

**Given** 會員沒有任何票券
**When** 查詢
**Then** 回空陣列；前端顯示空狀態並提供「購買票券」連結

**Given** 訪客、員工
**When** 呼叫 `/member-tickets/mine`
**Then** 訪客 401，員工 403

### Story 5.11: 入場人數併發正確性（R9）

As a 專案組員,
I want 在場人數只差 1 人就達容量時，100 個同時刷卡只會有 1 人成功,
So that 我們能證明容量上限由資料庫鎖保證，不會超額也不會多扣次。

**對應：** FR 3.4｜R9、R5、R16、R4｜NFR-1｜AD-3、AD-14｜SM-1
**分工：** 後端：`tests/concurrency/test_entry_race.py`（標記 `R9`、`R5`），100 位各自持有有效計次卡的會員、獨立連線、barrier 同步起跑。前端：無。

**Acceptance Criteria:**

**Given** 健身房容量 60、已在場 59 人，100 位會員各持有剩 5 次的計次卡
**When** 100 個執行緒同時刷卡入場
**Then** 恰有 1 個成功，99 個回 409 `VENUE_FULL`
**And** 在場人數恰為 60（絕不超過容量）
**And** 成功者的計次卡剩 4 次，其餘 99 人的卡仍為 5 次（失敗者不扣次）

**Given** 同一位會員、剩 1 次的計次卡
**When** 100 個執行緒同時以同一會員編號在同一場地刷卡
**Then** 恰有 1 次成功（其餘 `ALREADY_INSIDE`），剩餘次數為 0，不出現負數

**Given** 容量 60、在場 59，同時有 50 人刷卡入場與 1 人刷卡離場
**When** 同時執行
**Then** 任何時刻在場人數 ≤ 60；結束後在場人數 = 59 − 1 + 成功入場數，且成功入場數 ≤ 2

**Given** 健身房與泳池各差 1 人滿，各 100 人同時搶
**When** 同時送出
**Then** 各場地各恰有 1 人成功（R16，容量各自判斷）

**Given** 第一個情境
**When** 重複執行 20 回
**Then** 每回成功數皆為 1

**Given** 所有情境
**When** 檢查回應
**Then** 無 5xx、無死結錯誤（鎖順序 venue → member_ticket 一致）

**Given** 測試報告
**When** 產出
**Then** 列出各情境成功數、失敗數、耗時，供期中報告 (g) 引用


## Epic 6: 期中示範與規則覆蓋驗收

團隊能在第 12 週不改資料庫、在畫面上一次走完 SM-2 的兩條流程，並有 R1～R18 期中規則的自動化測試對照表（SM-1）。

### Story 6.1: SM-2 流程 A 驗收（註冊 → 身分別 → 預約 → 付款 → 點交）

As a 專案組員,
I want 一份自動化端到端測試與示範腳本涵蓋流程 A,
So that 期中示範時能在畫面上一次走完，且事先已被測試證明可行。

**對應：** SM-2（UC-01、02、05、06、12、13、29）｜FR 1.1、1.2、1.4、1.5、2.3、2.4、2.6、5.1｜R3、R10、R13、R18
**分工：** 後端：`tests/e2e/test_sm2_flow_a.py`，只經 HTTP 與 dev 時鐘操作（不直接寫 SQL）；`seed-demo` 補齊流程所需資料。前端／PM：`docs/demo/flow-a.md` 示範腳本（逐步畫面、預期金額、測試帳號、時間快轉時機），並在 Chrome 與 Edge 各實跑一次。

**Acceptance Criteria:**

**Given** 乾淨資料庫僅執行 `create-admin` 與 `seed-demo`，Clock 固定 NOW=2026-11-05 10:00
**When** 依序：訪客註冊 → 會員登入 → 申請長者身分別（上傳 PDF）→ 櫃台登入並核准 → 會員查詢 2026-11-06 羽球場空檔
**Then** 註冊成功；空檔頁平日 17:00 格顯示 100（原價 200 × 0.5）、18:00 夜間格顯示 150

**Given** 上述會員
**When** 預約 2026-11-06 18:00 起 1 小時 → 到付款畫面選「付款成功」
**Then** 預約 `confirmed`、`amount_payable=150`、`payment` 一列金額 150

**Given** 時鐘快轉到 2026-11-06 17:50
**When** 櫃台以會員編號點交
**Then** 預約變 `used`

**Given** 同一流程
**When** 選「付款失敗」再重試成功
**Then** 第一次沒有 `payment`、預約仍待繳費，第二次成功

**Given** 流程中另一位會員在付款前已逾期
**When** 快轉超過期限並觸發 tick
**Then** 預約被取消，示範腳本註記此為加分展示

**Given** 整個測試
**When** 掃描測試程式碼
**Then** 沒有直接 `INSERT/UPDATE` SQL（SM-2 要求不手動改資料庫）

**Given** 示範腳本
**When** 組員在 Chrome 與 Edge 依腳本操作
**Then** 全程可完成，結果記錄於 `docs/demo/flow-a.md` 的檢核表

### Story 6.2: SM-2 流程 B 驗收（購買計次卡 → 刷卡入場 → 刷卡離場）

As a 專案組員,
I want 一份自動化端到端測試與示範腳本涵蓋流程 B,
So that 期中示範時能展示票券與入場控管。

**對應：** SM-2（UC-19、20、21、23）｜FR 3.2、3.4、3.5、3.7、5.1｜R4、R5、R13、R14
**分工：** 後端：`tests/e2e/test_sm2_flow_b.py`（同樣只經 HTTP）。前端／PM：`docs/demo/flow-b.md`，含「在場人數 1／60」畫面與滿額展示（以 seed 預先填入 59 人）。

**Acceptance Criteria:**

**Given** 已登入的一般會員、`seed-demo` 的 10 次計次卡（價格 1000）
**When** 線上購買並選「付款成功」
**Then** 我的票券顯示剩餘 10 次、到期日＝購買日＋有效天數−1

**Given** 該會員
**When** 櫃台於開放時間內在健身房刷卡入場
**Then** 成功；剩餘次數 9；公開在場人數頁顯示「1／60」

**Given** 同一會員
**When** 櫃台刷卡離場
**Then** `exit_at` 有值；在場人數回到「0／60」；剩餘次數仍 9

**Given** 展示用資料健身房已有 59 人在場
**When** 示範兩次刷卡入場
**Then** 第一位成功（60／60），第二位顯示「人數已滿」及 60／60

**Given** 時鐘快轉到閉館 22:00 並觸發 tick
**When** 查詢在場人數
**Then** 為 0／60

**Given** 櫃台售票變體
**When** 櫃台為另一位長者會員現場售出同一票種
**Then** 金額 500、付款方式為櫃台現場付款

**Given** 整個測試
**When** 掃描測試程式碼
**Then** 沒有直接 SQL 寫入

### Story 6.3: R 規則覆蓋對照表與跨瀏覽器驗收

As a PM／文件組員,
I want 一張「規則 × 測試」對照表，並完成瀏覽器相容性驗收,
So that SM-1 能被證明，期中報告 (g) 有現成的證據。

**對應：** SM-1、NFR-4｜R1、R3、R4、R5、R9、R10、R11、R13、R14、R16、R17、R18
**分工：** 後端：pytest 標記 `@pytest.mark.rule("R11")`；`scripts/rule_coverage.py` 掃描標記並輸出 `docs/test/rule-coverage.md`，任一期中規則沒有測試時以非 0 退出碼失敗（可掛進本機檢查）。PM／文件：依 PRD §3「測試方式」欄核對邊界案例是否齊全，並填手動驗收表。前端：NFR-4 手動驗收（Chrome、Edge 桌面版跑流程 A、B；手機 Chrome 開會員 QR 頁）。

**Acceptance Criteria:**

**Given** 專案的所有測試
**When** 執行 `scripts/rule_coverage.py`
**Then** 輸出表格，R1、R3、R4、R5、R9、R10、R11、R13、R14、R16、R17、R18 每一列都至少有 1 個測試案例
**And** 任一列為空時指令失敗

**Given** 對照表
**When** 核對 PRD §3 的測試方式欄
**Then** 邊界案例都有對應：R1 頭尾相接與重疊 1 分鐘；R3 四種身分別；R4 到期日當天與剩 0 次；R5＋R9 差 1 人容量；R10 第 0、14、15 天；R11 1、2、3 小時；R13 四種身分別於票券；R14 到期日當天與隔天；R16 健身房與泳池各自容量；R17 模擬時鐘；R18 期限前後 1 分鐘
**And** 缺少者列入 `docs/test/rule-coverage.md` 的「缺口」並開 Story 補齊

**Given** 對照表
**When** 檢視 R4、R9、R13、R18
**Then** 標明期中只涵蓋的部分（R4 扣次與到期、R9 實作正確性、R13 票券、R18 一般預約），期末部分標「期末」

**Given** 手動驗收表
**When** 在 Chrome 與 Edge 桌面版各跑一次流程 A、B
**Then** 兩個瀏覽器皆無阻斷問題，結果與日期填入驗收表

**Given** 手機版 Chrome
**When** 開啟會員個人頁
**Then** QR code 完整顯示且可被另一台裝置掃描解出 `member_no`

**Given** 密碼規則、權限矩陣、付款不可改、稽核
**When** 檢視對照表的 NFR 區
**Then** NFR-1、3、5、7、8、9、10 各有對應測試檔名（NFR-4 為手動）


## 附錄 A：期末功能清單（本次不切 Story）

| 模組 | 功能 | 備註（期中已預留的介面） |
| --- | --- | --- |
| 1.0 | FR 1.9 站內通知 | `Notifier` 協定已在 Story 1.7 建立 |
| 2.0 | FR 2.8 抽籤時段設定、FR 2.9 抽籤登記、FR 2.10 自動開獎與備取遞補（R2、R12） | 預約檢查清單已留 R12 位置（AD-15）；`reservation.cancel_reason` 已含 `lottery_forfeit` |
| 2.0 | FR 2.11 場地停用時取消既有預約並退款（R7） | 期中以 Story 4.5 的「有未來預約則拒絕」取代；`cancel_reason` 已含 `venue_closed` |
| 4.0 | FR 4.1～4.9 課程、場次、報名、候補、遞補、取消、教練課表、點名、我的報名（R6、R13 報名部分） | `PayableSource` 可直接新增 `enrollment` 來源 |
| 5.0 | FR 5.3 取消場地預約與退費、FR 5.4 會員票券退費、FR 5.5 退款紀錄（R4 退費部分、R7、R15） | `payments.refund`、`apply_refunded` 介面已在 Story 3.1 保留 |
| 6.0 | FR 6.1 未到場判定與記點、FR 6.2 自動停權、FR 6.3 違規紀錄查詢與撤銷（R8） | 檢查清單已留 R8 位置；`mark_no_show` job 名稱已保留 |
| 6.0 | FR 6.4 營運儀表板、FR 6.5 規則參數設定畫面 | `RuleParams` 讀寫層已在 Story 1.7 建立 |
| 壓力／效能 | NFR-1 完整壓力測試（SM-3）、NFR-2 效能（SM-4）、NFR-6 抽籤可重現 | 期中已有 Story 4.11、5.11 的併發正確性測試 |

## 附錄 B：待確認事項（需組員決定）

1. ~~**R11 是否計入 `used` 狀態**~~ ✅ **已決定（2026-11-03）：計入。** 否則點交後同日可再訂而超過上限，且 EXCLUDE 約束已納入 `used`。PRD §3 R11、ARCHITECTURE-SPINE AD-3、C 文件已同步修改，Story 4.6 已加對應測試。
2. **點交與繳費期限的端點是否含邊界：** Story 4.9（開始前 15 分鐘與結束時間皆含）、Story 4.7（`now == payment_deadline` 視為逾期）為 `[ASSUMPTION]`。
3. **同時違反多項入場規則的錯誤優先序：** Story 5.6 暫定「開放時間 → 已在場內 → 票券 → 容量」。
4. **會員 A 以 `member=B` 查付款紀錄：** Story 3.3 要求固定為「忽略參數」或「403」其中之一，請定案。
5. **健身房／泳池的 `seed-demo` 容量：** 暫用 60／40。
6. **Story 4.7 前端的「前往付款」** 在 Story 4.5 建立預約後即出現，但付款在 4.7 才通；若兩張由不同人做，請先約定 4.5 的前端只顯示狀態、4.7 再接按鈕。
