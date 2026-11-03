---
status: draft
stepsCompleted: [1, 2, 3, 4]
workflowMode: fast-path
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/prd.md
  - _bmad-output/planning-artifacts/architecture/architecture-sports-center_SE-2026-11-01/ARCHITECTURE-SPINE.md
  - docs/C-軟體設計文件.md
  - docs/D-物件設計文件.md
---

# 運動中心整合管理系統（sports-center_SE）— Epic 與 Story 拆解

## 概述

本文件把定稿的 PRD（47 項 FR、10 項 NFR、R1～R18）與架構脊柱（AD-1～AD-15）拆成可獨立完成與驗收的 Epic 與 Story。無 UX 設計文件；介面細節由前端負責人依 PRD 的驗收條件決定（架構 Deferred 已授權）。

### 閱讀方式

**角色縮寫**：PM＝PM／文件；RD＝需求與設計；FE＝前端；BE＝後端。

**每張 Story 的固定欄位**：優先順序、對應 FR／規則／NFR、架構決策（AD）、設計文件位置（C＝`docs/C-軟體設計文件.md`、D＝`docs/D-物件設計文件.md`）、依賴、前後端分工、驗收條件。

**優先順序**：

| 優先 | 意義 | 範圍 |
| --- | --- | --- |
| 高 | PRD 標 `[期中]`，並支撐 SM-2 兩條示範流程 | Epic 1～6 |
| 中 | 期末功能，影響公平性或金流（R2、R6、R7、R8、R15） | Epic 7～10 |
| 低 | 期末功能，唯讀報表、參數畫面、效能量測 | Epic 11 |

高優先的 Epic 全部排在中、低之前；Epic 之間依賴為單向（見〈Epic 清單〉）。

**驗收條件的寫法**：每條 AC 編號 `AC-<story>.<n>`，格式為 Given／When／Then，數字與日期都是具體值，可直接寫成 pytest 或 Playwright 案例。測試檔依架構慣例放在 `backend/tests/{unit,integration,concurrency}`，規則測試以 `test_r<n>_*.py` 命名（SM-1）。

**共用測試約定**（所有 Story 的 AC 預設成立，不再逐條重複）：
- 整合測試連真 PostgreSQL（`sports_test`），不使用 SQLite（AD-14）。
- 時間一律由注入的固定 Clock 提供，除非另有說明，**「現在」＝ 2026-11-05（週四）10:00 +08:00**。
- 錯誤回應格式為 `{"error":{"code","message","details"}}`（AD-12）；AC 只寫 `code` 與 HTTP 狀態。
- 每張 Story 的「Definition of Done」：AC 對應的自動化測試全數通過、OpenAPI 已更新並重新產生前端型別、PR 經另一位組員審核後 merge。

## 需求清單（Requirements Inventory）

### 功能需求（FR）

階段欄：期中＝高優先；期末＝中或低（Story 內標明）。

| 模組 | FR | 名稱 | 階段 |
| --- | --- | --- | --- |
| 1.0 | 1.1 | 會員註冊（含櫃台代註冊） | 期中 |
| | 1.2 | 登入與登出 | 期中 |
| | 1.3 | 個人資料與會員 QR code | 期中 |
| | 1.4 | 身分別申請 | 期中 |
| | 1.5 | 身分別審核 | 期中 |
| | 1.6 | 員工帳號管理 | 期中 |
| | 1.7 | 角色權限控管 | 期中 |
| | 1.8 | 會員資料維護 | 期中 |
| | 1.9 | 站內通知 | 期末 |
| 2.0 | 2.1 | 場地維護 | 期中 |
| | 2.2 | 價格規則與身分別折扣維護 | 期中 |
| | 2.3 | 查詢場地空檔 | 期中 |
| | 2.4 | 預約一般時段 | 期中 |
| | 2.5 | 待繳費逾時取消 | 期中 |
| | 2.6 | 場地點交 | 期中 |
| | 2.7 | 我的場地預約 | 期中 |
| | 2.8～2.10 | 抽籤時段設定、抽籤登記、自動開獎與備取遞補 | 期末 |
| | 2.11 | 場地停用時取消既有場地預約 | 期末 |
| 3.0 | 3.1 | 票種維護 | 期中 |
| | 3.2 | 線上購買會員票券 | 期中 |
| | 3.3 | 櫃台售票 | 期中 |
| | 3.4 | 刷卡入場 | 期中 |
| | 3.5 | 刷卡離場 | 期中 |
| | 3.6 | 閉館自動離場 | 期中 |
| | 3.7 | 即時在場人數查詢 | 期中 |
| | 3.8 | 我的會員票券 | 期中 |
| 4.0 | 4.1～4.9 | 課程維護、場次與停課、報名、額滿候補與截止、取消報名、候補遞補、教練課表、點名、我的報名 | 期末 |
| 5.0 | 5.1 | 模擬付款 | 期中 |
| | 5.2 | 付款紀錄查詢 | 期中 |
| | 5.3 | 取消場地預約與退費 | 期末 |
| | 5.4 | 會員票券退費 | 期末 |
| | 5.5 | 退款紀錄 | 期末 |
| 6.0 | 6.1 | 未到場判定與記點 | 期末 |
| | 6.2 | 自動停權 | 期末 |
| | 6.3 | 違規紀錄查詢與撤銷 | 期末 |
| | 6.4 | 營運儀表板 | 期末 |
| | 6.5 | 規則參數設定 | 期末 |

### 非功能需求（NFR）

| 編號 | 內容 | 階段 | 主要落點 |
| --- | --- | --- | --- |
| NFR-1 | 100 個併發請求搶同一名額，成功數＝1，無重疊／超額／超過容量，失敗者不扣款 | 期中實作；期末壓測 | Epic 6、Story 10.x |
| NFR-2 | 30 人同時使用，p95 < 2 秒 | 期末 | Story 11.3 |
| NFR-3 | 密碼 ≥ 8 碼含英數，不存明文 | 期中 | Story 1.5、2.1 |
| NFR-4 | Chrome／Edge 桌面版；QR 頁手機 Chrome 可顯示 | 期中 | Story 2.3 |
| NFR-5 | 伺服器端角色權限，會員只能存取自己的資料 | 期中 | Story 1.5、2.5 |
| NFR-6 | 相同種子與名單重跑開獎結果相同 | 期末 | Story 9.2 |
| NFR-7 | 付款只增不改，退款合計 ≤ 付款合計 | 期中（退款期末） | Story 1.2、3.1、7.2 |
| NFR-8 | 所有時間以台北時間為準 | 期中 | Story 1.3、1.9 |
| NFR-9 | 指定操作記錄操作者與時間 | 期中 | Story 1.6 與各操作 Story |
| NFR-10 | 可模擬系統時間；規則參數集中管理 | 期中 | Story 1.3、1.4、1.6 |

### 商業規則落點（R1～R18，SM-1）

| 規則 | 優先 | 主要 Story | 測試層級 |
| --- | --- | --- | --- |
| R1 時段衝突 | 高 | 1.2（約束）、4.4 | 單元（邊界）＋整合 |
| R2 抽籤 | 中 | 9.2、9.3 | 單元＋整合 |
| R3 身分別計價 | 高 | 1.9、4.4 | 單元（等價類別） |
| R4 扣次與到期 | 高 | 5.4 | 單元（到期日當天、剩 0 次） |
| R4 退費部分 | 中 | 7.4 | 單元 |
| R5 即時人數上限 | 高 | 5.4、6.2 | 整合＋壓力 |
| R6 候補遞補 | 中 | 10.4、10.5 | 整合 |
| R7 取消退費 | 中 | 7.3、10.5 | 單元（邊界） |
| R8 違規停權 | 中 | 8.1、8.2 | 決策表 |
| R9 併發 | 高 | 6.1、6.2、6.3、10.3 | 壓力 |
| R10 預約窗口 | 高 | 4.3、4.4 | 單元（第 0、14、15 天） |
| R11 每日上限 | 高 | 4.4 | 單元（1、2、3 小時） |
| R12 抽籤時程 | 中 | 9.1～9.3 | 單元＋決策表 |
| R13 折扣適用範圍 | 高（報名部分中） | 1.9、2.6、5.2、5.3 | 單元 |
| R14 月票 | 高 | 5.4 | 單元（到期日當天與隔天） |
| R15 單次票與月票退費 | 中 | 7.4 | 單元（決策表） |
| R16 泳池人數上限 | 高 | 5.4 | 整合 |
| R17 閉館自動離場 | 高 | 5.6 | 整合（模擬時鐘） |
| R18 繳費期限 | 高（抽籤部分中） | 4.4、4.5 | 單元（前後 1 分鐘） |

### 架構附加需求（影響 Story 拆法）

- 無外部 starter template；專案骨架由 Epic 1 自建（FastAPI＋SQLAlchemy＋Alembic；Vite＋React＋TypeScript＋TanStack Query＋React Router）。
- 單機 docker compose：`postgres`（含 `sports_dev`、`sports_test` 兩個資料庫）、`api`（uvicorn 單 worker）、`web`。環境 `APP_ENV` ∈ `dev|test|demo|production`，缺省 `production`（AD-4）。
- Schema 只經 Alembic；EXCLUDE、trigger、partial unique、CHECK、`member_ticket_effective` view、預設規則參數都在 migration（AD-14）。期中寫入的表欄位一次到位，期末專用表可延後（AD-15）。
- 分層 Router → Service → Repository ＋ Domain 純函式；跨模組只走公開 Service，且第一個參數是 `uow`（AD-1、AD-2）。
- 時間只經 Clock；排程為 tick 模型、job 冪等（AD-4、AD-5）。
- 付款走單一帳本與 `PayableSource` 協定，`Idempotency-Key` 防重送（AD-6）。
- 計價只在 `domain/pricing.py`，最後只四捨五入一次；身分別折扣取「建立交易當天」已生效者（AD-7）。
- 派生狀態不落欄位（AD-8）；規則參數集中於 `rule_parameter`（AD-9）。
- HttpOnly cookie＋argon2；權限表只在 `platform/permissions.py`；本人檢查在 Service（AD-10）。
- 前端型別由 OpenAPI 產生；錯誤依 `code` 分支；狀態值中文字典集中在 `frontend/src/shared/`（AD-12）。
- 證明文件存 `storage/certificates/`，UUID 檔名，只能經登入端點讀取。

### 已知取捨

- **PRD 的「期中」均標為高優先。** 其中 FR 3.1、3.2、3.3、FR 1.6、1.8、FR 5.2 不在 SM-2 兩條流程上，但屬期中範圍，故仍為高，排序上放在流程所需 Story 之後。
- **R9 獨立成 Epic 6**，並在 Story 4.4、5.4 的 AC 保留單執行緒下的重疊、容量判斷，多執行緒測試只放 Epic 6，避免重複。
- **SM-2 示範自動化**（Story 6.3）排在高優先最後，作為高優先完成的驗收閘門。

## Epic 清單

| Epic | 名稱 | 優先 | 依賴 | Story 數 |
| --- | --- | --- | --- | --- |
| 1 | 專案骨架與平台基礎 | 高 | — | 9 |
| 2 | 會員與身分管理（identity） | 高 | 1 | 8 |
| 3 | 模擬付款與付款紀錄（payments） | 高 | 1、2 | 2 |
| 4 | 場地預約（booking，一般時段） | 高 | 1、2、3 | 7 |
| 5 | 票券與入場（access） | 高 | 1、2、3 | 7 |
| 6 | 併發正確性與期中示範驗收 | 高 | 4、5 | 3 |
| 7 | 站內通知、取消與退費 | 中 | 3、4、5 | 5 |
| 8 | 違規與停權（compliance） | 中 | 4、7 | 3 |
| 9 | 熱門時段抽籤 | 中 | 4、7、8 | 3 |
| 10 | 團體課程與候補（courses） | 中 | 3、7、8 | 7 |
| 11 | 營運儀表板、規則參數與效能 | 低 | 全部 | 3 |

**平行分工建議**：Epic 1 完成後，Epic 2（BE 主導）與 Epic 3 的骨架可同時進行；Epic 4、5 彼此獨立，可由兩位工程師分別擔任主導（FE／BE 互換搭配）；PM 與 RD 在每個 Epic 開工前先把 AC 轉成測試案例清單（SM-1 追蹤表），Epic 完成時更新規則覆蓋矩陣。

---

## Epic 1：專案骨架與平台基礎

**目標**：四人能在同一台 `docker compose up` 起來的環境上開發；資料庫約束、時鐘、排程、認證、稽核、規則參數、錯誤格式與型別產生都已就緒，後續 Epic 只需新增模組內容。**其餘所有 Epic 依賴本 Epic。**

### Story 1.1：docker compose 與專案骨架

- **優先**：高
- **對應**：NFR-4（瀏覽器）；AD-12、AD-14；Consistency（設定、日誌）
- **設計文件**：C 參、容器與部署；C 壹.二 技術選型；C 陸 一致性慣例
- **依賴**：無
- **前端（FE）**：以 Vite 建立 React＋TypeScript 專案於 `frontend/`；`src/features/<7 個模組>/`、`src/shared/`、`src/api/` 目錄就位；Vite dev proxy 將 `/api` 轉到 api；首頁顯示「運動中心」與後端 `/api/v1/health` 結果。
- **後端（BE）**：`backend/app/` 依架構目錄建立（`platform/`、`domain/`、`modules/<7 個>/`）；`Settings`（pydantic-settings）讀 `APP_ENV`、資料庫 URL、`ENABLE_DEV_TOOLS`；JSON 結構化日誌輸出 stdout（欄位含 `request_id`、`principal`、`now`，不含密碼與 token）；`GET /api/v1/health`。
- **維運／文件（PM／RD）**：`docker-compose.yml`（`postgres` 18 含 `sports_dev`／`sports_test`、`api`、`web`）；README 寫明啟動、測試、demo 環境指令；`.env.example`。
- **驗收條件**：
  - AC-1.1.1 Given 全新 clone，When 執行 `docker compose up`，Then 三個服務皆 healthy，`GET /api/v1/health` 回 200 `{"status":"ok"}`。
  - AC-1.1.2 Given `postgres` 已啟動，When 查詢資料庫清單，Then 同時存在 `sports_dev` 與 `sports_test`。
  - AC-1.1.3 Given 未設定 `APP_ENV`，When 載入 `Settings`，Then `app_env == "production"`（單元測試，AD-4）。
  - AC-1.1.4 Given 任一請求，When 處理完成，Then stdout 出現一行 JSON 日誌且含 `request_id`；密碼欄位值不出現在任何日誌（以送出含密碼的請求後掃描日誌驗證）。
  - AC-1.1.5 Given 開啟 `http://localhost:<web port>`，When 頁面載入，Then 顯示後端健康狀態（手動，Chrome 與 Edge 各一次）。

### Story 1.2：Alembic migration 與資料庫約束

- **優先**：高
- **對應**：R1、R9、NFR-1、NFR-7、NFR-9；FR 5.1、1.4、3.4
- **架構決策**：AD-3、AD-6、AD-8、AD-14、AD-15
- **設計文件**：C 肆.三 關聯圖與屬性；C 肆.四 資料庫層級約束與索引
- **依賴**：1.1
- **前端**：無。
- **後端**：Alembic 初始化；migration 建立 `btree_gist` extension 與**期中會寫入的全部表**（member、staff、category_application、category_discount、venue、price_rule、reservation、ticket_type、member_ticket、entry、payment、rule_parameter、rule_parameter_log、audit_log），欄位依 PRD §7 一次到位（含 `cancel_reason` 的 `venue_closed`、`lottery_forfeit`）。必要約束：reservation EXCLUDE（含 `used`）、`CHECK (end_at > start_at)`、`use_date` 一致性 CHECK；payment partial unique `(source_type, source_id) WHERE type='payment'`、unique `(member_id, idempotency_key)`、禁止 UPDATE／DELETE 的 trigger、`CHECK (amount > 0)`；audit_log 禁止 UPDATE／DELETE trigger；entry partial unique `(member_id, venue_id) WHERE exit_at IS NULL`；member_ticket `CHECK (remaining_uses IS NULL OR remaining_uses >= 0)`；category_application partial unique `(member_id) WHERE status='pending'`；price_rule、category_discount 唯一鍵；所有列舉欄位 CHECK；`member_ticket_effective` view；排程與查詢用索引。`env.py` 能對 dev 與 test 兩庫執行；pytest fixture 在測試前 `alembic upgrade head`。
- **RD**：核對 migration 與 C 肆.三 屬性表一致，列出差異。
- **驗收條件**（`tests/integration/test_schema_constraints.py`，用 SQL 直接插入驗證）：
  - AC-1.2.1 Given 空資料庫，When `alembic upgrade head`，Then 無錯誤；再 `downgrade base` 再 `upgrade head` 亦無錯誤。
  - AC-1.2.2 Given 場地 V 已有 10:00–11:00 的 `pending_payment` 預約，When 插入 V 的 11:00–12:00 預約，Then 成功（R1 頭尾相接）；插入 10:30–11:30，Then 違反 EXCLUDE。
  - AC-1.2.3 Given V 有一筆 `used` 的 10:00–11:00，When 插入同時段，Then 違反 EXCLUDE；Given 該筆為 `cancelled` 或 `no_show`，Then 可插入。
  - AC-1.2.4 Given reservation 的 `use_date` 與 `start_at` 的台北日期不同，When 插入，Then 違反 CHECK。
  - AC-1.2.5 Given 已有 `payment`（source=reservation:1、type=payment），When 再插入同 source 的 type=payment，Then 違反 partial unique；插入 type=refund，Then 成功。
  - AC-1.2.6 Given 兩筆 payment 的 `(member_id, idempotency_key)` 相同，When 插入第二筆，Then 違反 unique。
  - AC-1.2.7 Given 任一 payment 或 audit_log 列，When 執行 UPDATE 或 DELETE，Then 被 trigger 拒絕（NFR-7、NFR-9）。
  - AC-1.2.8 Given `payment.amount = 0`，When 插入，Then 違反 CHECK。
  - AC-1.2.9 Given 會員 M 在 venue V 有 `exit_at IS NULL` 的 entry，When 再插入 `(M, V, exit_at NULL)`，Then 違反 partial unique。
  - AC-1.2.10 Given `member_ticket.remaining_uses = -1`，When 插入，Then 違反 CHECK。
  - AC-1.2.11 Given 會員已有 `pending` 的身分別申請，When 再插入 `pending`，Then 違反 partial unique；前一筆為 `approved` 時可插入。
  - AC-1.2.12 Given 任一列舉欄位（例如 `reservation.status`），When 插入未定義的值 `"已確認"`，Then 違反 CHECK（AD-12 詞彙）。
  - AC-1.2.13 Given view `member_ticket_effective(today)`，When 票券 `end_date = today`、`remaining_uses = 1`、`status='active'`，Then 判為有效；`end_date = today - 1` 則為失效；`status='refunded'` 則為已退費。

### Story 1.3：Clock 與 dev 路由

- **優先**：高
- **對應**：NFR-8、NFR-10；R17、R18 的可測試性
- **架構決策**：AD-4
- **設計文件**：D 貳.一 Clock；C AD-4
- **依賴**：1.1
- **前端**：dev 工具浮動面板（僅 `GET /api/v1/system/info` 回報 `dev_tools_enabled=true` 時顯示）：顯示目前系統時間、「前進 N 分鐘／N 小時／N 天」「設定為指定時間」「重設」「立即執行排程」。
- **後端**：`platform/clock.py`：`Clock` 協定、`SystemClock`（唯讀）、`OffsetClock`（僅 dev_tools_enabled 時建立），`now()` 回傳 `Asia/Taipei` aware datetime；`domain/time_slots.py` 的 `taipei_date(dt)`；`POST /api/dev/clock`（`set`／`advance`／`reset`）；`main.py` 僅在 `dev_tools_enabled` 時 `include_router(dev_router)`；`Settings` 驗證器：`production` 且 `ENABLE_DEV_TOOLS=true` 拒絕啟動；`dev_tools_enabled` 為真時偵測多 worker 即拒絕啟動；測試用 `FixedClock` fixture。
- **驗收條件**（`tests/unit/test_clock.py`、`tests/integration/test_dev_tools_gate.py`）：
  - AC-1.3.1 Given `FixedClock(2026-11-05T10:00+08:00)`，When 呼叫 `now()`，Then 回傳該值且 `tzinfo` 為 `Asia/Taipei`。
  - AC-1.3.2 Given UTC 時間 2026-11-05T16:30Z，When `taipei_date()`，Then 回 `2026-11-06`；Given 15:59:59Z，Then 回 `2026-11-05`（NFR-8 跨日）。
  - AC-1.3.3 Given `APP_ENV=dev`，When `POST /api/dev/clock {"op":"advance","minutes":90}`，Then 後續 `Clock.now()` 增加 90 分鐘；`reset` 後回到系統時間。
  - AC-1.3.4 Given `APP_ENV=production`，When 啟動應用並呼叫 `/api/dev/clock` 與 `/api/dev/scheduler/tick`，Then 皆回 404。
  - AC-1.3.5 Given `APP_ENV=production` 且 `ENABLE_DEV_TOOLS=true`，When 載入 `Settings`，Then 拋錯拒絕啟動。
  - AC-1.3.6 Given `APP_ENV=demo` 且 `ENABLE_DEV_TOOLS=true`，When 啟動，Then 成功且 dev 路由可用。
  - AC-1.3.7 Given `APP_ENV=production`，When 檢查 container，Then 未建立 `OffsetClock` 實例（`SystemClock` 無 `set` 方法）。
  - AC-1.3.8 Given dev 環境以 2 個 worker 啟動，When 啟動檢查，Then 拒絕啟動。
  - AC-1.3.9 Given 掃描 `app/` 原始碼（排除 `platform/clock.py`），When grep `datetime.now(`、`date.today(`、`now()`（SQL 字串）、`CURRENT_DATE`，Then 無命中（靜態檢查測試，AD-4）。

### Story 1.4：排程 tick 骨架

- **優先**：高
- **對應**：NFR-10；R17、R18（後續 job 的載體）
- **架構決策**：AD-5、AD-4
- **設計文件**：C AD-5；D 肆.五
- **依賴**：1.2、1.3
- **前端**：dev 面板的「立即執行排程」按鈕呼叫 `POST /api/dev/scheduler/tick` 並顯示各 job 處理筆數。
- **後端**：`platform/scheduler.py`：`run_due_jobs(now)` 依序呼叫已註冊的 job（`job(now) -> int`，回傳處理筆數）；job 註冊表（模組在 `main.py` 組裝時註冊）；APScheduler 每 30 秒呼叫一次；以 PostgreSQL advisory lock 確保同時只有一個實例執行；每個待處理項目各開一個交易（單一項目失敗不影響其他）；提供「`FOR UPDATE SKIP LOCKED` 取待處理項目」的 Repository 輔助；`POST /api/dev/scheduler/tick`（受 1.3 的三層機制控管）。本 Story 只含一個範例 job（空轉），真實 job 由各 Epic 新增。
- **驗收條件**（`tests/integration/test_scheduler_tick.py`）：
  - AC-1.4.1 Given 註冊兩個 job A、B，When `run_due_jobs(now)`，Then A、B 各被呼叫一次且收到同一個 `now`。
  - AC-1.4.2 Given job A 處理第 2 筆時拋例外，When 執行，Then 第 1、3 筆已提交、第 2 筆回滾、tick 回傳錯誤摘要但不中斷 job B。
  - AC-1.4.3 Given 同一批資料連續呼叫 `run_due_jobs(now)` 兩次，When 第二次執行，Then 處理筆數為 0（冪等）。
  - AC-1.4.4 Given 另一連線持有 tick 的 advisory lock，When 再呼叫 `run_due_jobs`，Then 立即回傳「略過」，不執行任何 job。
  - AC-1.4.5 Given 兩個執行緒同時取同一批待處理列，When 各自使用 `SKIP LOCKED`，Then 每一列只被其中一個執行緒處理。
  - AC-1.4.6 Given dev 環境，When `POST /api/dev/scheduler/tick`，Then 回傳各 job 的處理筆數；production 回 404（同 AC-1.3.4）。

### Story 1.5：認證與權限骨架

- **優先**：高
- **對應**：FR 1.2、1.7；NFR-3、NFR-5
- **架構決策**：AD-10、AD-12
- **設計文件**：C AD-10；D 貳.三 其他共用物件；D 陸 權限鍵
- **依賴**：1.2
- **前端**：登入頁（會員／員工兩個入口）、`AuthProvider`（`GET /api/v1/auth/me`）、路由守衛（依角色導向）、版面頁首顯示登入者與登出；收到 401 導向登入、403 顯示「無權限」頁。
- **後端**：argon2 雜湊；密碼規則驗證函式（NFR-3）；簽章 token 放 HttpOnly、SameSite=Lax cookie；`Principal={kind,id,role}`；`get_principal` 依賴**每個請求重查帳號狀態**；`platform/permissions.py` 單一權限表（FR 1.7）與 `require(permission)`；`POST /api/v1/auth/login`（會員 Email、員工帳號分兩個端點：`/auth/member/login`、`/auth/staff/login`）、`/auth/logout`、`/auth/me`；`must_change_password` 為真時只允許改密碼端點；本人檢查的 Service 輔助函式。
- **驗收條件**（`tests/unit/test_password_policy.py`、`tests/integration/test_auth_skeleton.py`）：
  - AC-1.5.1 Given 密碼 `Abc1234`（7 碼），When 驗證，Then 拒絕；`12345678`（純數字）、`abcdefgh`（純英文）拒絕；`Abcd1234` 通過（NFR-3）。
  - AC-1.5.2 Given 密碼雜湊後，When 讀取資料庫，Then 欄位值以 `$argon2` 開頭且不含明文。
  - AC-1.5.3 Given 帳號正確、密碼錯誤與帳號不存在，When 登入，Then 兩者皆回 401 `INVALID_CREDENTIALS` 且 `message` 完全相同。
  - AC-1.5.4 Given 登入成功，When 檢查回應，Then `Set-Cookie` 含 `HttpOnly` 與 `SameSite=Lax`，body 不含 token。
  - AC-1.5.5 Given 已登入的員工，When 該員工被停用後再發任一請求，Then 回 401（即時失效，不等 token 過期）。
  - AC-1.5.6 Given 狀態為停用的會員，When 登入，Then 回 401 `INVALID_CREDENTIALS`（不透露停用）。
  - AC-1.5.7 Given 未登入，When 呼叫需登入端點，Then 回 401；Given 已登入的會員，When 呼叫需 `manage_venue` 的端點，Then 回 403 且 body 無資料欄位。
  - AC-1.5.8 Given `must_change_password=true` 的會員，When 呼叫改密碼以外的端點，Then 回 403 `PASSWORD_CHANGE_REQUIRED`。
  - AC-1.5.9 Given 會員 A 的 token，When 以 A 的身分查詢會員 B 的資源 id，Then 回 404（AD-10：查他人資源回 404）。
  - AC-1.5.10 Given 權限表，When 單元測試列舉 6 種身分 × 全部權限鍵，Then 結果與 PRD FR 1.7 表格逐格一致（表格以資料驅動，作為 Story 2.5 的基準）。

### Story 1.6：稽核與規則參數

- **優先**：高
- **對應**：NFR-9、NFR-10；R4、R6、R7、R8、R10、R11、R12、R18 的參數
- **架構決策**：AD-9、AD-11、AD-2
- **設計文件**：C AD-9、AD-11；D 貳.三
- **依賴**：1.2、1.5
- **前端**：員工端「稽核紀錄」唯讀列表（依對象類型與編號查詢），供示範 NFR-9；僅系統管理員與營運主管可見。
- **後端**：`platform/audit.py`：`audit.record(uow, actor, action, target_type, target_id, detail)`，與業務變更同交易；`actor=(member|staff|system, id)`；`platform/rule_params.py`：`RuleParams.get(key)`，預設值由 migration 植入（預約窗口 14、每日上限 2、備取上限 5、停權門檻 3、停權天數 30、手續費 0.10、候補截止 2 小時、繳費期限 24 小時、點交提前 15 分鐘、取消退費期限等）；寫入須同交易寫 `rule_parameter_log` 與 `audit_log`（本階段只提供寫入 API，不做畫面）；測試用覆寫參數的 fixture。
- **驗收條件**（`tests/unit/test_rule_params.py`、`tests/integration/test_audit.py`）：
  - AC-1.6.1 Given 剛完成 migration，When 讀取 `RuleParams.get("booking_window_days")`、`daily_cap_hours`、`lottery_waitlist_max`、`suspension_threshold`、`suspension_days`、`punch_card_fee_ratio`、`waitlist_cutoff_hours`、`payment_deadline_hours`、`checkin_lead_minutes`，Then 值依序為 14、2、5、3、30、0.10、2、24、15。
  - AC-1.6.2 Given 讀取不存在的 key，When `get`，Then 拋 `UNKNOWN_RULE_PARAMETER`（不回預設值）。
  - AC-1.6.3 Given 在交易內呼叫 `audit.record(...)` 後交易回滾，When 查 `audit_log`，Then 無該筆（同生共死，AD-11）。
  - AC-1.6.4 Given `audit.record(staff 3, "category.approve", "category_application", 9, {...})` 並提交，When 查詢，Then 取得 actor、action、target、時間（Clock 時間，非 DB now）。
  - AC-1.6.5 Given 更新參數 `daily_cap_hours` 2→3，When 提交，Then `rule_parameter_log` 有「舊值 2、新值 3、修改人、時間」且 `audit_log` 有一筆。
  - AC-1.6.6 Given 掃描 `app/modules` 與 `app/domain`，When grep 數字常數（`14`、`24`、`30` 於規則判斷處）改以 `RuleParams` 取得——以「測試把 `booking_window_days` 改為 7 後，窗口判斷隨之改變」驗證（於 Story 4.3 實作時補測）。

### Story 1.7：CLI create-admin 與 seed-demo

- **優先**：高
- **對應**：FR 1.6（首位管理員）；SM-2（示範資料）
- **架構決策**：AD-10、AD-14
- **設計文件**：C AD-10
- **依賴**：1.2、1.5、1.6
- **前端**：無。
- **後端**：`python -m app.cli create-admin --username --name --phone`（密碼以互動輸入或 `--password-env`；已有同帳號則報錯）；`python -m app.cli seed-demo`（可重複執行、冪等）。seed-demo 植入：員工 4 人（front_desk、coach、ops_manager，sys_admin 用 create-admin）、場地 5 個（羽球場 A、B 為 `reservation`；桌球室 `reservation`；健身房容量 60、泳池容量 30 為 `entry`）、價格規則（羽球場：平日 200、夜間 300、假日 400）、身分別折扣（general 1.0、senior 0.5、disability 0.5、local_resident 0.8，生效日 2026-01-01）、票種（單次票 100、10 次計次卡 800、月票 1200）、示範會員 2 人。種子密碼符合 NFR-3 並寫在 README，不得用於 production（`APP_ENV=production` 時 seed-demo 拒絕執行）。
- **PM**：把示範帳號清單寫入 README。
- **驗收條件**（`tests/integration/test_cli.py`）：
  - AC-1.7.1 Given 空資料庫，When 執行 `create-admin`，Then `staff` 有一筆 `role=sys_admin`、`status=active`，且可用該帳號登入。
  - AC-1.7.2 Given 已存在同帳號，When 再執行 `create-admin`，Then 非 0 結束碼且不新增。
  - AC-1.7.3 Given `create-admin` 密碼 `1234`，When 執行，Then 被 NFR-3 規則拒絕。
  - AC-1.7.4 Given 空資料庫，When 連續執行 `seed-demo` 兩次，Then 資料筆數相同（冪等）：4 個員工角色齊全、5 個場地、3 筆價格規則、4 筆折扣、3 個票種。
  - AC-1.7.5 Given `APP_ENV=production`，When 執行 `seed-demo`，Then 拒絕並非 0 結束碼。
  - AC-1.7.6 Given seed-demo 完成，When 以櫃台人員、營運主管登入，Then 皆成功（示範可直接使用）。

### Story 1.8：API 錯誤格式與 OpenAPI 型別產生

- **優先**：高
- **對應**：所有 FR 的錯誤顯示；NFR-5
- **架構決策**：AD-12
- **設計文件**：C AD-12；D 陸、錯誤碼與端點約定
- **依賴**：1.1
- **前端**：`npm run gen:api` 以 OpenAPI 產生 `src/api/` 型別與 client（不手寫重複型別）；共用 `ApiError` 處理與 `ErrorMessage` 元件（依 `code` 分支顯示，不比對 `message`）；`shared/dictionary.ts` 放狀態值→中文（reservation、member_ticket、payment、category、role…）；TanStack Query provider；`QueryClient` 對 401 全域導向登入。
- **後端**：`DomainError(code, details)` 與全域 handler，統一成 `{"error":{"code","message","details"}}`；對應狀態碼（400、401、403、404、409、422）；Pydantic 驗證失敗轉為 400 `VALIDATION_ERROR` 並在 `details` 列欄位；各模組 `errors.py` 空檔就位；共用錯誤碼 `FORBIDDEN`、`NOT_FOUND`、`VALIDATION_ERROR`；日期時間序列化為帶 `+08:00` 的 ISO 8601；OpenAPI 輸出於 `/api/v1/openapi.json`。
- **驗收條件**（`tests/integration/test_error_format.py`）：
  - AC-1.8.1 Given 測試用路由丟 `DomainError("RESERVATION_OVERLAP")`，When 呼叫，Then 回 409 且 body 為 `{"error":{"code":"RESERVATION_OVERLAP","message":<非空繁中>,"details":{}}}`。
  - AC-1.8.2 Given 請求缺少必填欄位，When 呼叫，Then 回 400 `VALIDATION_ERROR` 且 `details` 含欄位名稱。
  - AC-1.8.3 Given 任一回傳時間欄位，When 序列化，Then 格式符合 `YYYY-MM-DDTHH:MM:SS+08:00`；純日期為 `YYYY-MM-DD`。
  - AC-1.8.4 Given 未捕捉的例外，When 呼叫，Then 回 500 `INTERNAL_ERROR`，body 不含堆疊追蹤。
  - AC-1.8.5 Given 後端 OpenAPI 變更，When 在 CI 或本機執行 `npm run gen:api && npm run typecheck`，Then 型別更新且前端編譯通過；若手動改壞產生檔，`git diff` 檢查失敗（`gen:api` 為可重現）。
  - AC-1.8.6 Given 前端收到 `code=SLOT_IN_PAST`，When 渲染 `ErrorMessage`，Then 依字典顯示對應繁中文案，不顯示英文 `code`（元件測試）。

### Story 1.9：計價與時段 domain 純函式

- **優先**：高
- **對應**：R3、R10（時段切分）、R13；FR 2.2；NFR-8
- **架構決策**：AD-7、AD-4、AD-15
- **設計文件**：D 貳.四 Domain 純函式；C AD-7
- **依賴**：1.1（純函式，不碰 DB；Epic 4、5、10 共用）
- **前端**：無（金額顯示用的格式化函式 `formatTwd` 放 `shared/`，整數元、千分位）。
- **後端**：`domain/time_slots.py`：`time_type_of(dt)`（週六日＝`holiday`；平日 18:00 起＝`night`；其餘 `weekday`；國定假日不特別處理）、`split_into_hour_slots(start, end)`、`is_whole_hour`；`domain/pricing.py`：`reservation_amount(slots, rules, discount)`、`simple_amount(price, discount)`；金額為整數，折扣用 `Decimal`，最後只四捨五入一次（ROUND_HALF_UP）；價格規則挑選「使用日已生效且生效日最晚」者；折扣取「建立交易當天已生效且生效日最晚」者，兩個 `on_date` 參數分開。
- **驗收條件**（`tests/unit/test_r3_pricing.py`、`test_time_slots.py`）：
  - AC-1.9.1 時段類型：週五 17:00→`weekday`；週五 18:00→`night`；週六 10:00→`holiday`；週六 19:00→`holiday`（假日不分夜間）；週日 18:00→`holiday`；2026-10-10（國慶日，週六）→`holiday`、2026-10-09（週五）10:00→`weekday`。
  - AC-1.9.2 跨日換算：UTC 2026-11-06T10:30Z（台北 18:30，週五）→`night`。
  - AC-1.9.3 R3 等價類別：單時段 200 元，一般 1.0→200、長者 0.5→100、身障 0.5→100、在地居民 0.8→160。
  - AC-1.9.4 一次取整：3 個時段各 55 元、長者 0.5 → (55×3)×0.5=82.5→**83**；若每時段各自先取整則為 84，測試必須斷言 83。
  - AC-1.9.5 混合時段：週四 17:00–19:00（17:00 平日 200、18:00 夜間 300）、長者 → (200+300)×0.5=250。
  - AC-1.9.6 價格規則生效日：同場地平日有 2026-01-01 價 200 與 2026-11-10 價 250 兩筆；使用日 2026-11-09→200，2026-11-10→250（當天生效）。
  - AC-1.9.7 折扣基準日：折扣長者 0.5（2026-01-01 起）與 0.6（2026-11-06 起）；交易建立日 2026-11-05、使用日 2026-11-20 → 取 0.5；價格規則仍以使用日 2026-11-20 判斷。
  - AC-1.9.8 `simple_amount(800, 0.8)`→640；`simple_amount(100, 0.5)`→50；`simple_amount(99, 0.5)`→50（49.5 進位）。
  - AC-1.9.9 `is_whole_hour(10:30)` 為假；`split_into_hour_slots(10:00, 13:00)` 回 3 個時段；跨日輸入拋 `DomainError`。

---

## Epic 2：會員與身分管理（identity）

**目標**：訪客能註冊成會員並登入；會員申請身分別、櫃台審核；管理員管理員工與角色；權限在伺服器端確實生效。**依賴 Epic 1。**

### Story 2.1：會員註冊與櫃台代註冊

- **優先**：高
- **對應**：FR 1.1；NFR-3；SM-2 流程一
- **架構決策**：AD-10、AD-2、AD-12
- **設計文件**：D 參.一 identity；C 肆 member 表
- **依賴**：1.5、1.8
- **前端**：註冊頁（姓名、生日、電話、Email、密碼，即時顯示密碼規則）；櫃台「代為註冊」表單（不填密碼，送出後顯示一次性初始密碼供交給會員）；重複 Email 以錯誤訊息顯示。
- **後端**：`POST /api/v1/members`（訪客自註冊）；`POST /api/v1/staff/members`（`front_desk`，產生符合 NFR-3 的隨機初始密碼，`must_change_password=true`）；`member_no` = `M` + 6 位數字、唯一（以資料庫序列產生）；預設身分別 `general`、狀態 `active`；Email 唯一（不分大小寫）。
- **驗收條件**（`tests/integration/test_member_register.py`）：
  - AC-2.1.1 Given 全新 Email，When 自註冊且資料完整，Then 回 201，`member_no` 符合 `^M\d{6}$`，`category=general`、`status=active`、`must_change_password=false`。
  - AC-2.1.2 Given Email 已被註冊（大小寫不同亦同），When 再註冊，Then 回 409 `EMAIL_TAKEN`，資料庫會員數不變。
  - AC-2.1.3 Given 缺少生日，When 註冊，Then 回 400 `VALIDATION_ERROR`。
  - AC-2.1.4 Given 密碼 `abcdefgh`，When 註冊，Then 回 422 `WEAK_PASSWORD`，不建立帳號。
  - AC-2.1.5 Given 櫃台登入，When 代註冊，Then 回應含一次性初始密碼（符合 NFR-3），會員 `must_change_password=true`；之後 GET 該會員不再回傳初始密碼。
  - AC-2.1.6 Given 會員或教練身分，When 呼叫代註冊，Then 回 403。
  - AC-2.1.7 Given 連續註冊 2 位會員，When 比較 `member_no`，Then 不相同。

### Story 2.2：登入登出、首次登入改密碼

- **優先**：高
- **對應**：FR 1.2、1.3（改密碼）；NFR-3、NFR-5
- **架構決策**：AD-10
- **設計文件**：D 參.一 identity
- **依賴**：1.5、2.1
- **前端**：登入頁串接會員／員工兩個入口；`must_change_password` 時強制導向改密碼頁；登出按鈕；登入後依角色顯示選單（FR 1.7 的畫面端，不取代伺服器檢查）。
- **後端**：串接 1.5 的登入端點到 identity Service；`POST /api/v1/auth/change-password`（需舊密碼，新密碼須符合 NFR-3，成功後清除旗標）；登出清除 cookie。
- **驗收條件**（`tests/integration/test_login.py`）：
  - AC-2.2.1 Given 正確會員 Email 與密碼，When 會員登入，Then 回 200 與 `kind=member`；員工以員工帳號登入回 `kind=staff` 與角色。
  - AC-2.2.2 Given 以員工帳號呼叫會員登入端點，When 登入，Then 回 401 `INVALID_CREDENTIALS`。
  - AC-2.2.3 Given 登入後呼叫 `/auth/logout`，When 再用原 cookie 呼叫 `/auth/me`，Then 回 401。
  - AC-2.2.4 Given `must_change_password=true`，When 以新密碼 `Newpass123` 呼叫 change-password 並提供正確舊密碼，Then 旗標變 false，後續可呼叫一般端點。
  - AC-2.2.5 Given 新密碼 `short1`，When change-password，Then 回 422 `WEAK_PASSWORD`；舊密碼錯誤回 401 `INVALID_CREDENTIALS`。
  - AC-2.2.6 Given 停用的員工，When 登入，Then 回 401。
  - AC-2.2.7 Given 前端（元件測試）已登入為 `front_desk`，When 渲染選單，Then 只出現櫃台可用項目。

### Story 2.3：個人資料與會員 QR code

- **優先**：高
- **對應**：FR 1.3；NFR-4
- **架構決策**：AD-10
- **設計文件**：D 參.一 identity
- **依賴**：2.2
- **前端**：個人頁：顯示姓名、生日、電話、Email、身分別、身分別申請狀態、會員編號與 QR code（內容＝`member_no`）；編輯電話、Email、密碼；手機版 Chrome 版面可正常顯示 QR code（響應式）。
- **後端**：`GET /api/v1/members/me`；`PATCH /api/v1/members/me`（只接受電話、Email）；姓名與生日欄位送入時回 422 `FIELD_NOT_EDITABLE`；Email 改為已被使用者回 409 `EMAIL_TAKEN`。
- **驗收條件**（`tests/integration/test_profile.py`＋前端元件測試）：
  - AC-2.3.1 Given 已登入會員，When `GET /members/me`，Then 含 `member_no`、`category`、`category_application`（狀態與駁回原因，如有）。
  - AC-2.3.2 Given 會員修改電話為 `0912345678`，When PATCH，Then 回 200 並持久化。
  - AC-2.3.3 Given 會員 PATCH 姓名，When 送出，Then 回 422 `FIELD_NOT_EDITABLE`，姓名不變。
  - AC-2.3.4 Given Email 改為他人 Email，When PATCH，Then 回 409 `EMAIL_TAKEN`。
  - AC-2.3.5 Given 個人頁，When 解碼頁面上的 QR code 影像，Then 內容等於 `member_no`（元件測試，使用 qrcode 解碼函式庫）。
  - AC-2.3.6 Given 視窗寬度 390px，When 渲染個人頁，Then QR code 完整顯示、無水平捲軸（NFR-4，手動於手機 Chrome 驗證一次並截圖附在 PR）。
  - AC-2.3.7 Given 期中階段，When 渲染個人頁，Then 不顯示違規點數與停權欄位（期末啟用）。

### Story 2.4：員工帳號管理

- **優先**：高
- **對應**：FR 1.6；NFR-9
- **架構決策**：AD-10、AD-11
- **設計文件**：D 參.一 identity
- **依賴**：1.6、1.7、2.2
- **前端**：系統管理員的員工列表、新增／編輯表單（角色下拉）、停用按鈕（含確認對話框）；停用最後一位管理員時顯示拒絕原因。
- **後端**：`POST/GET/PATCH /api/v1/staff`、`POST /api/v1/staff/{id}/deactivate`（權限 `manage_staff`）；帳號唯一；一人一角色；不提供刪除；停用最後一位啟用中的 `sys_admin` 回 422 `LAST_ADMIN`；新增、修改、停用皆 `audit.record`。
- **驗收條件**（`tests/integration/test_staff_admin.py`）：
  - AC-2.4.1 Given 管理員登入，When 新增員工（姓名、角色 `coach`、電話、帳號 `coach01`、初始密碼 `Coach1234`），Then 回 201；重複帳號回 409 `USERNAME_TAKEN`。
  - AC-2.4.2 Given 角色值 `chef`，When 新增，Then 回 400 `VALIDATION_ERROR`。
  - AC-2.4.3 Given 停用 `coach01`，When 該員工以原密碼登入，Then 回 401；其歷史資料仍存在（無刪除端點，`DELETE` 回 405）。
  - AC-2.4.4 Given 僅剩 1 位啟用中的 `sys_admin`，When 停用該帳號，Then 回 422 `LAST_ADMIN`，狀態不變；Given 有 2 位，停用其中 1 位成功。
  - AC-2.4.5 Given 新增、修改、停用各一次，When 查 `audit_log`，Then 有 3 筆，actor 為該管理員，時間為 Clock 時間（NFR-9）。
  - AC-2.4.6 Given `front_desk` 或 `ops_manager`，When 呼叫員工管理端點，Then 回 403 且無資料。

### Story 2.5：角色權限矩陣驗證

- **優先**：高
- **對應**：FR 1.7；NFR-5
- **架構決策**：AD-10
- **設計文件**：D 陸 權限鍵；PRD FR 1.7 權限表
- **依賴**：1.5；與各 Epic 端點同步補齊（本 Story 在 Epic 2 完成時先驗證已存在端點，之後每個新端點的 Story 在 AC 內補一列）
- **前端**：各角色首頁導覽只顯示可用功能；未授權路由導向「無權限」頁（輔助，不取代伺服器檢查）。
- **後端**：`platform/permissions.py` 權限鍵與角色對照完整落入；本人資料檢查在 Service；補一支「端點掃描」測試：列舉所有已註冊路由，每個路由都必須宣告 `require(...)` 或明確標為公開。
- **PM／RD**：維護 SM-1 追蹤表中的 NFR-5 對照矩陣（路由×角色）。
- **驗收條件**（`tests/integration/test_permission_matrix.py`，資料驅動）：
  - AC-2.5.1 Given 6 種身分（訪客、會員、櫃台、教練、營運主管、系統管理員）與矩陣內每個已實作端點，When 以各身分呼叫，Then 授權者非 401／403；未授權者回 401（訪客）或 403，且 body 不含業務資料欄位。
  - AC-2.5.2 Given 路由表，When 掃描，Then 沒有未宣告權限的路由（公開路由白名單：`/health`、`/auth/*`、`POST /members`、`GET /venues/occupancy`、`/system/info`）。
  - AC-2.5.3 Given 會員 A 持有預約 R，When 會員 B 以 id 查詢 R，Then 回 404（不是 403，不洩漏存在，AD-10）。
  - AC-2.5.4 Given 訪客，When 查即時在場人數，Then 回 200（FR 1.7 第一列）。
  - AC-2.5.5 Given 只隱藏按鈕的前端，When 以 curl 直接送出 `POST /api/v1/venues`（會員 cookie），Then 回 403（NFR-5 伺服器端檢查）。

### Story 2.6：身分別折扣維護與身分別申請

- **優先**：高
- **對應**：FR 1.4、FR 2.2（折扣部分）；R3、R13；NFR-9
- **架構決策**：AD-7、AD-11、AD-10（檔案上傳）
- **設計文件**：C 肆 category_application、category_discount；C 陸 檔案上傳
- **依賴**：1.6、1.7、2.2
- **前端**：會員「申請身分別」頁（選身分別、上傳 JPG／PNG／PDF、顯示審核狀態與駁回原因）；營運主管「身分別折扣」頁（四個身分別目前折扣、生效日、新增一筆）。
- **後端**：`POST /api/v1/category-applications`（multipart，≤ 5 MB，僅 JPG／PNG／PDF，檔名 UUID，存 `storage/certificates/`，DB 存相對路徑）；`GET /api/v1/category-applications/me`；`GET /api/v1/category-applications/{id}/file`（需登入：櫃台可讀全部，會員只能讀自己）；折扣維護 `GET/POST /api/v1/category-discounts`（權限 `manage_price`）；新增折扣寫 `audit_log`（NFR-9）；`identity` 公開查詢函式 `get_discount(category, on_date)`。
- **驗收條件**（`tests/integration/test_category_application.py`、`test_category_discount.py`）：
  - AC-2.6.1 Given 會員上傳 2 MB 的 PNG 並選 `senior`，When 送出，Then 回 201，狀態 `pending`，會員 `category` 仍為 `general`（審核完成前計價不變）。
  - AC-2.6.2 Given 檔案 5 MB（5,242,880 位元組）通過；5,242,881 位元組回 422 `FILE_TOO_LARGE`。
  - AC-2.6.3 Given 副檔名 `.exe` 或內容簽章不是 JPG／PNG／PDF，When 上傳，Then 回 422 `INVALID_FILE_TYPE`，無檔案寫入磁碟。
  - AC-2.6.4 Given 已有 `pending` 申請，When 再送一筆，Then 回 409 `APPLICATION_PENDING`（對應 DB partial unique）。
  - AC-2.6.5 Given 已是 `senior` 的會員，When 申請 `disability`，Then 可送出，審核通過前仍為 `senior`。
  - AC-2.6.6 Given 未登入或他人，When 讀取證明文件，Then 401／404；櫃台可讀全部；`storage/` 不能以 `/static` 或任何靜態路徑取得（GET 該相對路徑回 404）。
  - AC-2.6.7 Given 預設折扣，When 列出，Then 長者 0.5、身障 0.5、在地居民 0.8、一般 1.0。
  - AC-2.6.8 Given 營運主管新增「長者 0.6，生效日 2026-11-06」，When 查詢 `get_discount(senior, 2026-11-05)`→0.5，`get_discount(senior, 2026-11-06)`→0.6；`audit_log` 記錄修改人與時間。
  - AC-2.6.9 Given 折扣率 1.5 或 -0.1，When 新增，Then 回 400 `VALIDATION_ERROR`（0 < 折扣 ≤ 1）。
  - AC-2.6.10 Given 櫃台或會員，When 呼叫折扣維護，Then 回 403。

### Story 2.7：身分別審核

- **優先**：高
- **對應**：FR 1.5；R13；NFR-9；SM-2 流程一
- **架構決策**：AD-2、AD-11
- **設計文件**：D 參.一 identity
- **依賴**：2.6
- **前端**：櫃台「待審核申請」列表、詳情（顯示證明文件預覽）、「通過」「駁回（必填原因）」；會員個人頁顯示駁回原因。
- **後端**：`GET /api/v1/staff/category-applications?status=pending`；`POST /api/v1/category-applications/{id}/approve`、`/reject`（權限 `review_category`）；通過時同交易更新 `member.category`、記審核員工與時間、`audit.record`；已處理的申請不可再審（409）。
- **驗收條件**（`tests/integration/test_category_review.py`）：
  - AC-2.7.1 Given `pending` 的長者申請，When 櫃台通過，Then 申請 `approved`、會員 `category=senior`、`reviewer_id` 與 `reviewed_at` 有值、`audit_log` 有一筆。
  - AC-2.7.2 Given 通過前已有一筆待繳費預約（實付 200），When 通過長者，Then 該預約 `amount_payable` 仍為 200（已建立交易不重新計價）。
  - AC-2.7.3 Given 通過後，When 會員建立新預約，Then 以 0.5 折計價（與 Story 4.4 銜接）。
  - AC-2.7.4 Given 駁回時原因為空，When 駁回，Then 回 400 `VALIDATION_ERROR`；原因 `文件不清楚` 時成功，會員 `GET /members/me` 看得到原因，`category` 不變。
  - AC-2.7.5 Given 已 `approved` 的申請，When 再次通過或駁回，Then 回 409 `APPLICATION_ALREADY_REVIEWED`。
  - AC-2.7.6 Given 原為 `senior` 的會員，When 另一筆 `local_resident` 申請通過，Then `category=local_resident`（取代，不疊加，R13）。
  - AC-2.7.7 Given 會員或教練呼叫審核端點，When 送出，Then 回 403。
  - AC-2.7.8 Given 通過動作在寫 `audit_log` 時失敗（以 mock 模擬），When 交易結束，Then 會員身分別仍為原值（同交易回滾）。

### Story 2.8：會員資料維護（櫃台）

- **優先**：高
- **對應**：FR 1.8；NFR-9
- **架構決策**：AD-1、AD-2、AD-8
- **設計文件**：D 參.一 identity
- **依賴**：2.1、2.2；停用檢查需要預約與報名資料——依 AD-1 呼叫 booking 公開查詢函式（Epic 4 完成前以空實作回傳「無」，Epic 4／10 Story 補上並新增 AC）
- **前端**：櫃台會員搜尋（會員編號、姓名、電話）、會員詳情（基本資料、身分別、有效會員票券）、修改姓名／生日／電話、重設密碼、停用（被拒絕時列出阻擋項目）。
- **後端**：`GET /api/v1/staff/members?q=`；`PATCH /api/v1/staff/members/{id}`；`POST /api/v1/staff/members/{id}/reset-password`（設 `must_change_password=true`，回傳一次性新密碼）；`POST /api/v1/staff/members/{id}/deactivate`；有效會員票券一律查 view `member_ticket_effective`；停用前檢查未來的待繳費／已確認預約（期末加有效報名），有則回 422 `MEMBER_HAS_ACTIVE_ITEMS` 並在 `details` 列出。
- **驗收條件**（`tests/integration/test_member_maintenance.py`）：
  - AC-2.8.1 Given 會員 M000001「王小明」電話 0911222333，When 分別以會員編號、姓名片段「小明」、電話查詢，Then 都找到該會員。
  - AC-2.8.2 Given 會員持有 1 張有效與 1 張已過期票券，When 查詢詳情，Then 只列有效的 1 張。
  - AC-2.8.3 Given 櫃台修改姓名、生日、電話，When PATCH，Then 持久化。
  - AC-2.8.4 Given 重設密碼，When 會員以新密碼登入，Then 必須先改密碼（`must_change_password=true`）；舊密碼失效。
  - AC-2.8.5 Given 會員有一筆未來的 `confirmed` 預約，When 櫃台停用，Then 回 422 `MEMBER_HAS_ACTIVE_ITEMS` 且 `details` 含該預約編號；會員仍為 `active`（此 AC 於 Story 4.4 完成後啟用）。
  - AC-2.8.6 Given 無未來項目，When 停用，Then 成功；之後該會員登入回 401、刷卡入場被拒（銜接 Story 5.4）。
  - AC-2.8.7 Given 不存在刪除端點，When `DELETE /staff/members/{id}`，Then 回 405。
  - AC-2.8.8 Given 會員或教練，When 呼叫，Then 回 403。

---

## Epic 3：模擬付款與付款紀錄（payments）

**目標**：三種服務共用的付款帳本就緒：付款成功才改變來源狀態、失敗不留紀錄、不可重複付款、紀錄不可改。來源模組之後只需實作 `PayableSource`。**依賴 Epic 1、2。**

### Story 3.1：模擬付款與 PayableSource 協定

- **優先**：高
- **對應**：FR 5.1；NFR-7；SM-2 兩條流程
- **架構決策**：AD-6、AD-2、AD-3（重複付款）、AD-1
- **設計文件**：D 貳.二 PayableSource；D 肆.五 模擬付款；C AD-6
- **依賴**：1.2、1.5、1.6
- **前端**：共用「模擬付款」頁／對話框：顯示來源類型、項目、實付金額，兩個按鈕「付款成功」「付款失敗」；每次開啟產生 `Idempotency-Key`（UUID）；成功導向來源的列表頁、失敗留在原頁並顯示提示；防雙擊（送出中停用按鈕）。
- **後端**：`modules/payments`：`PayableSource` 協定（`prepare`／`apply_paid`／`apply_refunded`）與 registry；`payments.pay(uow, payer, source_type, target, method, idempotency_key)`：同交易 `prepare`（鎖來源、驗證可付款、算金額）→`apply_paid`→INSERT payment；`POST /api/v1/payments`（`Idempotency-Key` 標頭必填，body 含 `source_type`、`target`、`outcome: success|fail`）；失敗不寫任何列；相同 `(member_id, idempotency_key)` 重送回傳第一次結果；`refund` 與 `apply_refunded` 保留介面（拋 `NotImplementedError`，D 伍）；為測試提供一個測試用假來源 `FakeSource`。
- **驗收條件**（`tests/integration/test_payments.py`，使用 `FakeSource`；真實來源於 Story 4.5、5.2、5.3 補測）：
  - AC-3.1.1 Given 可付款的來源，When `outcome=success`，Then 新增一筆 `type=payment` 的 payment（金額＝來源實付金額），來源狀態更新，兩者同一交易。
  - AC-3.1.2 Given `outcome=fail`，When 送出，Then payment 筆數不變、來源狀態不變，回應仍為 200 並帶 `result=failed`。
  - AC-3.1.3 Given 來源已付款，When 再付款（不同 `Idempotency-Key`），Then 回 409 `ALREADY_PAID`，payment 筆數不變。
  - AC-3.1.4 Given 同一 `Idempotency-Key` 連送兩次，When 第二次，Then 回傳第一次的結果且 payment 只有一筆。
  - AC-3.1.5 Given `apply_paid` 拋 `DomainError`，When 執行，Then payment 與來源皆回滾（無半套狀態）。
  - AC-3.1.6 Given 缺少 `Idempotency-Key` 標頭，When 送出，Then 回 400 `VALIDATION_ERROR`。
  - AC-3.1.7 Given 會員 A 對會員 B 的來源付款，When 送出，Then 回 404（本人檢查在 Service，AD-10）。
  - AC-3.1.8 Given payments 模組，When 靜態掃描 import，Then 不 import booking／access／courses（只依賴協定，AD-6、AD-1）。
  - AC-3.1.9 Given 前端（元件測試），When 連點「付款成功」兩次，Then 只送出一次請求。

### Story 3.2：付款紀錄查詢

- **優先**：高
- **對應**：FR 5.2；NFR-7；R13（不涉及）
- **架構決策**：AD-6、AD-10
- **設計文件**：D 參.五 payments
- **依賴**：3.1
- **前端**：會員「我的付款紀錄」；櫃台／營運主管「付款紀錄查詢」（依會員、日期區間、來源類型篩選）；表格欄位：時間、會員、來源類型、來源編號、類型（付款／退款）、金額、經手員工。
- **後端**：`GET /api/v1/payments`（會員自動限縮為本人）、`GET /api/v1/staff/payments?member_id&from&to&source_type`（權限 `view_all_payments`）；不提供 PUT／PATCH／DELETE。
- **驗收條件**（`tests/integration/test_payment_query.py`）：
  - AC-3.2.1 Given 會員 A 有 2 筆、會員 B 有 1 筆付款，When A 查詢，Then 只看到自己的 2 筆。
  - AC-3.2.2 Given 櫃台以 `member_id=B` 查，Then 看到 B 的 1 筆；營運主管亦可；教練與系統管理員回 403。
  - AC-3.2.3 Given 櫃台現場付款的紀錄，When 查詢，Then `method=counter` 且含經手員工；線上付款的經手員工為空。
  - AC-3.2.4 Given 日期區間 2026-11-05～2026-11-05，When 查詢，Then 只含該日（台北日）的紀錄；含邊界 00:00 與 23:59:59。
  - AC-3.2.5 Given 任一付款紀錄，When `PUT`／`PATCH`／`DELETE /payments/{id}`，Then 回 405；以 SQL 直接 UPDATE 被 trigger 拒絕（銜接 AC-1.2.7）。
  - AC-3.2.6 Given 篩選 `source_type=member_ticket`，When 查詢，Then 只回該類型。

---

## Epic 4：場地預約（booking，一般時段）

**目標**：營運主管與管理員設定場地與價格，會員查空檔、預約（含身分別折扣與規則檢查）、付款、逾時自動釋出，櫃台完成場地點交。**依賴 Epic 1、2、3。**

### Story 4.1：場地維護

- **優先**：高
- **對應**：FR 2.1
- **架構決策**：AD-10、AD-11、AD-12（venue_type 正規化）
- **設計文件**：C 肆 venue；C 陸 場地類型
- **依賴**：1.5、1.7
- **前端**：系統管理員的場地列表與新增／編輯表單（場地類型優先從既有類型下拉選擇，也可輸入新類型）；狀態切換。
- **後端**：`POST/GET/PATCH /api/v1/venues`（權限 `manage_venue`）；`venue_type` 存入前 trim 與全形轉半形並用正規化後的值比對唯一性；開放時間不跨午夜且開館 < 閉館；容量 > 0；將狀態改為 `maintenance`／`disabled` 時，若有未來的 `pending_payment`／`confirmed` 預約則回 422 `VENUE_HAS_RESERVATIONS` 並列出（期末改由 Story 7.5 處理）；`GET /api/v1/venues` 供會員查詢時只回 `open` 且合乎使用方式的場地。
- **驗收條件**（`tests/integration/test_venue_admin.py`）：
  - AC-4.1.1 Given 管理員新增「羽球場 A／場地類型 羽球場／使用方式 reservation／容量 4／09:00–22:00／open」，Then 回 201。
  - AC-4.1.2 Given 場地類型輸入 ` 羽球場 `（前後空白）與全形 `羽球場Ａ`，When 存入，Then 正規化後與既有「羽球場」同類；`羽球場` 與 ` 羽球場 ` 視為同一類型。
  - AC-4.1.3 Given 開館 22:00、閉館 09:00（或閉館 24:00 跨午夜），When 新增，Then 回 400 `VALIDATION_ERROR`。
  - AC-4.1.4 Given 場地有未來一筆 `confirmed` 預約，When 改為 `maintenance`，Then 回 422 `VENUE_HAS_RESERVATIONS` 且 `details` 列出該預約；狀態不變。
  - AC-4.1.5 Given 場地無未來預約，When 改為 `disabled`，Then 成功；會員的場地清單、空檔查詢不再出現，嘗試預約回 422 `VENUE_NOT_OPEN`。
  - AC-4.1.6 Given 會員、營運主管，When 呼叫新增，Then 回 403。
  - AC-4.1.7 Given 缺少使用方式或容量，When 新增，Then 回 400。

### Story 4.2：價格規則維護

- **優先**：高
- **對應**：FR 2.2（價格規則部分）；R3；NFR-9
- **架構決策**：AD-7、AD-11
- **設計文件**：C 肆 price_rule；D 貳.四 pricing
- **依賴**：1.9、4.1
- **前端**：營運主管選場地後，維護三種時段類型（平日／假日／夜間）的每小時價格與生效日；顯示歷史版本。
- **後端**：`POST/GET /api/v1/price-rules`（權限 `manage_price`）；同場地、同時段類型、同生效日重複回 409；價格 > 0 整數；提供 `booking` 公開函式 `price_for(venue_id, time_type, use_date)`。
- **驗收條件**（`tests/integration/test_price_rule.py`）：
  - AC-4.2.1 Given 營運主管新增「羽球場 A／weekday／200／2026-01-01」，Then 回 201；重複同三鍵回 409 `PRICE_RULE_EXISTS`。
  - AC-4.2.2 Given 同場地同類型有 2026-01-01 價 200 與 2026-11-10 價 250，When `price_for(..., 2026-11-09)`→200；`(…, 2026-11-10)`→250。
  - AC-4.2.3 Given 價格 0 或 -50 或 199.5，When 新增，Then 回 400。
  - AC-4.2.4 Given 場地沒有任何已生效規則，When 查詢空檔，Then 該場地時段顯示「不開放」且預約回 422 `NO_PRICE_RULE`（避免 0 元交易）。
  - AC-4.2.5 Given 系統管理員或會員，When 呼叫，Then 回 403。

### Story 4.3：查詢場地空檔

- **優先**：高
- **對應**：FR 2.3；R3、R10、R13；R12／R8（期末啟用，本 Story 不含）
- **架構決策**：AD-7、AD-8、AD-4
- **設計文件**：D 參.二 booking
- **依賴**：1.9、4.1、4.2
- **前端**：空檔頁：選場地類型與使用日（日期選擇器只能選預約窗口內）；格狀顯示各場地各小時的狀態（可預約／已被預約／不開放）與該會員的實付金額；可多選連續時段進入預約流程（Story 4.4）。
- **後端**：`GET /api/v1/venues/availability?venue_type=&use_date=`；每時段狀態：`available`／`booked`／`closed`；`booked`＝有 `pending_payment`／`confirmed`／`used` 的預約；開放時間外、已開始或已過去的時段為 `closed`；`available` 時間隙附 `amount_payable`（依登入會員身分別，折扣取今天）；窗口外使用日回 422 `OUT_OF_WINDOW`；窗口天數取自 `RuleParams`。
- **驗收條件**（`tests/integration/test_availability.py`）：
  - AC-4.3.1 Given 現在 2026-11-05 10:00、羽球場 A 開放 09:00–22:00，When 查 2026-11-05，Then 09:00 與 10:00 為 `closed`（已開始），11:00 起為 `available`，22:00 之後無時段。
  - AC-4.3.2 Given 11:00–12:00 有 `pending_payment` 預約，When 查詢，Then 11:00 為 `booked`；預約 `cancelled` 後為 `available`。
  - AC-4.3.3 Given `used` 的預約，When 查詢，Then 該時段為 `booked`。
  - AC-4.3.4 R10 邊界：現在 2026-11-05；查詢 2026-11-05（第 0 天）→200；2026-11-19（第 14 天）→200；2026-11-20（第 15 天）→422 `OUT_OF_WINDOW`；2026-11-04（過去）→422。
  - AC-4.3.5 Given 長者會員與一般會員，When 查同一個平日 14:00 時段（價 200），Then 長者看到 100、一般看到 200（R3、R13）。
  - AC-4.3.6 Given 夜間 18:00 時段價 300、週六 10:00 價 400，Then 金額分別依時段類型計算。
  - AC-4.3.7 Given 將 `booking_window_days` 改為 7，When 查詢第 8 天，Then 回 422 `OUT_OF_WINDOW`（驗證 AC-1.6.6）。
  - AC-4.3.8 Given 未登入，When 查詢，Then 回 401。

### Story 4.4：預約一般時段

- **優先**：高
- **對應**：FR 2.4；R1、R3、R9（單執行緒判斷）、R10、R11、R13、R18；SM-2 流程一
- **架構決策**：AD-3、AD-15、AD-7、AD-2、AD-5（惰性逾期）
- **設計文件**：D 肆.一 預約一般時段；D 參.二 booking；C 肆.四 reservation 約束
- **依賴**：2.7、3.1、4.1、4.2、4.3
- **前端**：在空檔頁選取同一場地同一天的連續時段後，顯示小計、折扣後實付金額、繳費期限；「立即付款」進入模擬付款（Story 3.1），或「稍後付款」；錯誤依 `code` 顯示（`DAILY_CAP_EXCEEDED`、`RESERVATION_OVERLAP`、`SLOT_IN_PAST` 等）。
- **後端**：`POST /api/v1/reservations`；檢查清單依 FR 2.4 / AD-15 順序執行（場地開放→營業時間內→〔停權，期末〕→窗口→時段尚未開始→〔一般時段，期末〕→重疊→每日上限）；第一個失敗者決定錯誤碼；先 `SELECT … FOR UPDATE` 鎖定會員列再統計 R11；INSERT 前於同交易取消與目標時段重疊且 `payment_deadline ≤ now` 的待繳費預約（惰性逾期）；DB EXCLUDE 違反轉 409 `RESERVATION_OVERLAP`；金額由 `domain/pricing` 計算並寫入 `amount_payable`；繳費期限＝`min(建立時間 + 24 小時, 使用開始時間)`；將「檢查清單」設計為可插入 check 的清單（AD-15）。
- **驗收條件**（`tests/unit/test_r1_overlap.py`、`test_r10_window.py`、`test_r11_daily_cap.py`、`test_r18_deadline.py`、`tests/integration/test_reservation_create.py`）：
  - AC-4.4.1 **R1 邊界**：V 已有 10:00–11:00 待繳費。預約 11:00–12:00 成功；預約 09:00–10:00 成功；預約 10:00–11:00 回 409 `RESERVATION_OVERLAP`；預約 10:00–12:00（含重疊）回 409。
  - AC-4.4.2 **R1**：已 `cancelled` 或 `no_show` 的同時段可再預約；`used` 與 `confirmed` 的不可。
  - AC-4.4.3 **R10**：使用日第 0 天、第 14 天成功；第 15 天回 422 `OUT_OF_WINDOW`。
  - AC-4.4.4 **R11 1、2、3 小時**：同會員同一天同場地類型，已有 1 小時時再訂 1 小時→成功（合計 2）；再訂 1 小時→422 `DAILY_CAP_EXCEEDED`（合計 3）；一次訂 3 個連續時段→422；同一天**不同場地類型**不受限；`cancelled` 預約不計入；跨天不累計。
  - AC-4.4.5 **R11 計算範圍**：`pending_payment`、`confirmed`、`used` 三種狀態都計入，`cancelled`、`no_show` 不計入（與 reservation EXCLUDE 約束納入 `used` 一致）。案例：同會員同使用日同場地類型，已有 1 小時 `used`（已點交）＋1 小時 `confirmed`，再訂 1 小時 → 422 `DAILY_CAP_EXCEEDED`；已有 1 小時 `used` 時再訂 1 小時 → 成功（合計 2），再訂第 3 小時 → 422。
  - AC-4.4.6 **R18**：2026-11-05 10:00 預約 2026-11-05 15:00 時段 → 繳費期限＝**15:00**（不晚於開始）；預約 2026-11-10 15:00 時段 → 期限＝2026-11-06 10:00（24 小時）；剛好 24 小時邊界值亦通過。
  - AC-4.4.7 **R3／R13**：長者預約週四 17:00–19:00（200＋300）→ `amount_payable=250`；一般會員 500；預約成功後身分別變動不改寫此金額。
  - AC-4.4.8 檢查順序：同時違反「窗口外」與「重疊」的請求，回 `OUT_OF_WINDOW`（窗口先於重疊）；時段已開始（10:00 預約 09:00）回 422 `SLOT_IN_PAST`；非整點起算（10:30–11:30）回 422 `OUTSIDE_OPENING_HOURS`（「營業時間內」檢查包含整點、同一天、開館時間內三個條件，不另設 `INVALID_SLOT`）；跨天回 422；場地 `maintenance` 回 422 `VENUE_NOT_OPEN`。
  - AC-4.4.9 成功後狀態為 `pending_payment`，回應含 `amount_payable` 與 `payment_deadline`。
  - AC-4.4.10 **惰性逾期**：V 的 10:00–11:00 預約 P 期限 11-05 09:59 已過但排程未跑，When 另一會員預約同時段，Then 成功，P 變 `cancelled`（`payment_timeout`）。
  - AC-4.4.11 同一請求中任何一步失敗，不留下部分資料（交易回滾，檢查 reservation 與 audit 筆數不變）。
  - AC-4.4.12 角色：教練、櫃台呼叫 `POST /reservations` 回 403（`reserve` 僅會員）。
  - AC-4.4.13 對 Story 2.8：會員有未來的 `confirmed` 預約時，櫃台停用該會員被拒（啟用 AC-2.8.5）。

### Story 4.5：預約的線上付款與待繳費逾時取消

- **優先**：高
- **對應**：FR 2.4（付款成功→已確認）、FR 2.5、FR 5.1；R18；NFR-10
- **架構決策**：AD-5、AD-6、AD-4
- **設計文件**：D 肆.五 模擬付款與逾時取消；C AD-5
- **依賴**：1.4、3.1、4.4
- **前端**：「我的場地預約」中待繳費項目顯示「前往付款」；付款頁顯示場地、時段、金額、期限；付款後狀態自動刷新。
- **後端**：booking 實作 `ReservationPayableSource`（`prepare` 鎖定預約並驗證 `pending_payment` 且 `payment_deadline > now`、`apply_paid`→`confirmed`），啟動時註冊；排程 job `expire_pending_reservations(now)`：選出 `pending_payment` 且 `payment_deadline ≤ now`（`SKIP LOCKED`），逐筆交易改為 `cancelled`、`cancel_reason=payment_timeout`；不記違規；留出「中籤預約→放棄」鉤子（期末）。
- **驗收條件**（`tests/integration/test_reservation_payment.py`、`test_r18_expiry_job.py`）：
  - AC-4.5.1 Given `pending_payment` 預約，When 付款成功，Then 預約 `confirmed`、新增一筆 `payment`（金額＝`amount_payable`、`source_type=reservation`）。
  - AC-4.5.2 Given 付款失敗，Then 預約仍 `pending_payment`、無 payment。
  - AC-4.5.3 Given 期限 15:00，現在 14:59（期限前 1 分鐘）付款成功；現在 15:01（期限後 1 分鐘）付款回 422 `PAYMENT_DEADLINE_PASSED`，無 payment。
  - AC-4.5.4 Given 期限 10:00，When Clock 為 09:59 執行 `expire_pending_reservations`，Then 0 筆；10:00:00 起執行，Then 該筆 `cancelled`、`cancel_reason=payment_timeout`（前後各 1 分鐘邊界）。
  - AC-4.5.5 Given 逾時取消後，When 他人預約同時段，Then 成功；違規紀錄筆數不變（逾時不記點）。
  - AC-4.5.6 Given job 連續執行兩次，Then 第二次處理 0 筆（冪等）；`confirmed` 的預約不受影響。
  - AC-4.5.7 Given 排程取消與使用者付款同時發生（兩執行緒），Then 結果只有「已確認」或「已取消」之一，絕不兩者；已取消者的付款被拒、無 payment。
  - AC-4.5.8 Given 其他會員的預約 id，When 付款，Then 回 404。
  - AC-4.5.9 端到端（SM-2）：使用 Story 1.3 的 dev Clock 前進 25 小時並觸發 tick，畫面上待繳費預約變為已取消（手動示範一次）。

### Story 4.6：場地點交

- **優先**：高
- **對應**：FR 2.6；SM-2 流程一
- **架構決策**：AD-4、AD-10、AD-2
- **設計文件**：D 參.二 booking
- **依賴**：4.5
- **前端**：櫃台「場地點交」頁：輸入會員編號（或貼上 QR 掃描結果）→ 列出該會員當日已確認預約 → 「點交」；成功顯示「已使用」；無可點交顯示「查無可點交的場地預約」。
- **後端**：`GET /api/v1/staff/reservations/checkin-candidates?member_no=`；`POST /api/v1/staff/reservations/{id}/check-in`（權限 `check_in`）；僅 `confirmed` 可點交；時間窗＝開始前 15 分鐘（`RuleParams`）至結束時間；成功改 `used`。
- **驗收條件**（`tests/integration/test_checkin_venue.py`）：
  - AC-4.6.1 Given `confirmed` 預約 14:00–15:00，現在 13:45:00，When 點交，Then 狀態 `used`。
  - AC-4.6.2 Given 現在 13:44:59，When 點交，Then 回 422 `CHECKIN_TOO_EARLY`，狀態不變。
  - AC-4.6.3 Given 現在 15:00:00（等於結束時間）→ 可點交；15:00:01 → 回 422 `CHECKIN_TOO_LATE`。
  - AC-4.6.4 Given 狀態為 `pending_payment`／`cancelled`／`used`，When 點交，Then 回 422 `INVALID_STATE`。
  - AC-4.6.5 Given 會員當天沒有可點交的預約，When 查詢候選，Then 回空清單，畫面顯示「查無可點交的場地預約」。
  - AC-4.6.6 Given 會員編號不存在，When 查詢，Then 回 404。
  - AC-4.6.7 Given 會員或教練，When 點交，Then 回 403。
  - AC-4.6.8 Given 點交後，When 他人預約同一時段，Then 回 409 `RESERVATION_OVERLAP`（`used` 仍占用，銜接 AC-1.2.3）。

### Story 4.7：我的場地預約

- **優先**：高
- **對應**：FR 2.7（抽籤部分期末）
- **架構決策**：AD-10
- **設計文件**：D 參.二 booking
- **依賴**：4.4、4.5
- **前端**：會員「我的場地預約」列表：場地、使用日、時段、實付金額、狀態中文；待繳費者顯示期限與「前往付款」。
- **後端**：`GET /api/v1/reservations`（本人，依使用日排序，可依狀態篩選）；`GET /api/v1/reservations/{id}`（他人回 404）。
- **驗收條件**（`tests/integration/test_my_reservations.py`）：
  - AC-4.7.1 Given 會員 A 有 3 筆、B 有 2 筆預約，When A 查詢，Then 只回自己的 3 筆。
  - AC-4.7.2 Given 一筆 `pending_payment`，Then 回應含 `payment_deadline`；`confirmed` 不含「前往付款」旗標（`payable=false`）。
  - AC-4.7.3 Given 會員 A 查 B 的預約 id，Then 回 404。
  - AC-4.7.4 Given 狀態篩選 `status=confirmed`，Then 只回已確認。
  - AC-4.7.5 Given 期中階段，Then 回應不含抽籤登記欄位（期末啟用）。

---

## Epic 5：票券與入場（access）

**目標**：營運主管維護票種；會員線上購票或櫃台售票；櫃台刷卡入場／離場並控管容量；閉館自動離場；任何人可看即時人數。**依賴 Epic 1、2、3。**

### Story 5.1：票種維護

- **優先**：高
- **對應**：FR 3.1
- **架構決策**：AD-10、AD-11
- **設計文件**：C 肆 ticket_type；D 參.三 access
- **依賴**：4.1（需要 venue）
- **前端**：營運主管票種列表、新增／編輯、上下架；單次票／月票時隱藏「次數」欄，計次卡必填。
- **後端**：`POST/GET/PATCH /api/v1/ticket-types`（權限 `manage_ticket_type`）；`GET /api/v1/ticket-types?status=on_sale`（會員）；必填欄位驗證（計次卡必填次數）；修改不影響已售出票券（票券建立時複製次數、有效天數、價格）。
- **驗收條件**（`tests/integration/test_ticket_type.py`）：
  - AC-5.1.1 Given 新增計次卡「健身房 10 次卡／gym／punch_card／10 次／90 天／800 元」，Then 回 201。
  - AC-5.1.2 Given 計次卡未填次數，When 新增，Then 回 400 `VALIDATION_ERROR`；單次票與月票可不填次數。
  - AC-5.1.3 Given 適用場地為預約制（`usage_mode=reservation`）的場地，When 新增，Then 回 422 `VENUE_NOT_ENTRY_MODE`。
  - AC-5.1.4 Given 票種下架，When 會員清單查詢，Then 不再出現；購買回 422 `TICKET_TYPE_OFF_SALE`；已售出的票券不受影響。
  - AC-5.1.5 Given 已售出一張 10 次卡，When 營運主管把次數改為 20、價格改為 1000，Then 該會員票券仍為 10 次、實付 800。
  - AC-5.1.6 Given 會員、櫃台，When 新增票種，Then 回 403。

### Story 5.2：線上購買會員票券

- **優先**：高
- **對應**：FR 3.2；R3、R13；SM-2 流程二
- **架構決策**：AD-6、AD-7、AD-8、AD-3（重複送出）
- **設計文件**：D 參.三 access；D 貳.二 PayableSource
- **依賴**：1.9、3.1、5.1
- **前端**：會員「購買票券」頁：票種卡片顯示原價與依身分別折扣後實付金額；點選進入模擬付款；成功後導向「我的會員票券」。
- **後端**：access 實作 `MemberTicketPayableSource`：`prepare` 驗票種上架並計算金額（`simple_amount`）、`apply_paid` 建立 `member_ticket`；`POST /api/v1/payments` 的 `source_type=member_ticket`、`target={ticket_type_id}`；啟用日＝購買當日（Clock 台北日期）；到期日＝啟用日＋有效天數−1；剩餘次數：計次卡＝票種次數、單次票＝1、月票＝NULL。
- **驗收條件**（`tests/unit/test_ticket_dates.py`、`tests/integration/test_buy_ticket.py`）：
  - AC-5.2.1 Given 一般會員購買 800 元 10 次卡（有效 90 天），現在 2026-11-05，When 付款成功，Then 建立票券：啟用日 2026-11-05、到期日 **2027-02-02**（11-05＋90−1）、剩餘次數 10、實付 800，一筆 payment。
  - AC-5.2.2 Given 長者購買同一票種，Then 實付 400（R13）；在地居民 640。
  - AC-5.2.3 Given 付款失敗，Then 無 `member_ticket`、無 payment。
  - AC-5.2.4 Given 月票有效 30 天，現在 2026-11-05，Then 到期日 2026-12-04、`remaining_uses` 為 NULL；單次票剩餘次數 1。
  - AC-5.2.5 Given 同一 `Idempotency-Key` 連送兩次，Then 只建立 1 張票券與 1 筆 payment（AD-6）。
  - AC-5.2.6 Given 下架的票種，Then 回 422 `TICKET_TYPE_OFF_SALE`，無付款。
  - AC-5.2.7 Given 付款時 `INSERT member_ticket` 成功但 `INSERT payment` 失敗（mock），Then 兩者皆回滾。
  - AC-5.2.8 Given 23:59:59 與隔天 00:00:00 購買，Then 啟用日分別為當天與隔天（台北日期，NFR-8）。

### Story 5.3：櫃台售票

- **優先**：高
- **對應**：FR 3.3；R3、R13；NFR-9
- **架構決策**：AD-6、AD-11
- **設計文件**：D 參.三 access
- **依賴**：2.1、5.2
- **前端**：櫃台「售票」頁：輸入會員編號找人（找不到提供「代為註冊」連結）→ 選票種 → 顯示折扣後金額 → 「櫃台現場付款完成」。
- **後端**：`POST /api/v1/staff/payments`（權限 `sell_ticket`），`method=counter`，記錄經手員工、`audit.record(...ticket.counter_sale)`；金額計算與 5.2 相同（同一個 `MemberTicketPayableSource`）。
- **驗收條件**（`tests/integration/test_counter_sale.py`）：
  - AC-5.3.1 Given 櫃台為本人會員（`M000001`，在地居民）售出 800 元 10 次卡，Then 票券建立、payment 金額 640、`method=counter`、`handler_staff_id` 為該櫃台、`audit_log` 一筆。
  - AC-5.3.2 Given 會員編號不存在，When 售票，Then 回 404 `MEMBER_NOT_FOUND`。
  - AC-5.3.3 Given 已停用的會員，When 售票，Then 回 422 `MEMBER_INACTIVE`。
  - AC-5.3.4 Given 會員身分呼叫 `/staff/payments`，Then 回 403。
  - AC-5.3.5 Given 同一 `Idempotency-Key` 重送，Then 只售出一張。
  - AC-5.3.6 Given 同一筆金額與 5.2 的線上購買，Then 兩者結果相同（共用同一個計價呼叫，測試以同一票種比對）。

### Story 5.4：刷卡入場

- **優先**：高
- **對應**：FR 3.4；R4（扣次與到期）、R5、R14、R16、R9（單執行緒判斷）；SM-2 流程二
- **架構決策**：AD-3、AD-8、AD-2
- **設計文件**：D 肆.二 刷卡入場；D 參.三 access；C 肆.四 entry、member_ticket_effective
- **依賴**：2.1、4.1、5.2
- **前端**：櫃台「刷卡入場」頁：選擇場地、輸入會員編號或使用 QR 掃描結果（掃描實作由 FE 決定，後端只認 `member_no`）→ 顯示允許或拒絕及明確原因、目前在場人數／容量。
- **後端**：`POST /api/v1/staff/entries`（權限 `entry_scan`）；流程：鎖 venue 列→驗證場地 `open`、使用方式為 `entry`、在開放時間內→會員 `active`（停權不擋，期末）→不在場內→選票（只用 `member_ticket_effective`）→計算 `occupancy`（`exit_at IS NULL`）→INSERT entry→扣次（鎖 member_ticket 列）；選票順序：月票→到期日最早的計次卡→單次票；拒絕原因碼：`VENUE_CLOSED`、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED`、`VENUE_FULL`、`ALREADY_INSIDE`；扣次到 0 即不再有效（派生，不寫狀態欄，AD-8）。
- **驗收條件**（`tests/unit/test_r4_ticket_effective.py`、`tests/integration/test_entry_scan.py`）：
  - AC-5.4.1 **R4 扣次**：10 次卡入場 1 次→剩 9；剩 1 次入場後→剩 0；再入場（先離場）回 422 `TICKET_EXHAUSTED`。
  - AC-5.4.2 **R4 到期日當天**：到期日 2026-11-30，Clock 2026-11-30 10:00 可入場；2026-12-01 回 422 `TICKET_EXPIRED`。
  - AC-5.4.3 **R14**：月票入場 3 次，`remaining_uses` 仍為 NULL；到期日當天可入場、隔天不可。
  - AC-5.4.4 **R5**：健身房容量 60，現有 59 人 → 第 60 人成功；現有 60 人 → 回 422 `VENUE_FULL`，`details` 含 `occupancy=60, capacity=60`，且不扣次。
  - AC-5.4.5 **R16**：泳池容量 30、健身房容量 60，各自獨立判斷：泳池滿 30 時，健身房仍可進入。
  - AC-5.4.6 選票順序：同時持有月票、兩張計次卡（到期日 12-31 與 12-15）與單次票，入場一次，Then 使用月票；月票失效後，使用到期 12-15 的計次卡；再依序 12-31 的計次卡、單次票。
  - AC-5.4.7 票券適用場地不符（持有泳池票刷健身房）→ 422 `NO_VALID_TICKET`。
  - AC-5.4.8 重複入場：會員已在場內再刷 → 422 `ALREADY_INSIDE`，不扣次、不新增 entry。
  - AC-5.4.9 開放時間：場地 06:00–22:00，現在 05:59 → 422 `VENUE_CLOSED` 且 `details` 含開放時間；22:00:00 → 同樣拒絕。
  - AC-5.4.10 會員 `inactive` → 422 `MEMBER_INACTIVE`；場地 `maintenance` → 422 `VENUE_NOT_OPEN`；預約制場地 → 422 `VENUE_NOT_ENTRY_MODE`。
  - AC-5.4.11 `refunded` 的票券不可用於入場（期末 Story 7.4 完成後啟用此 AC）。
  - AC-5.4.12 會員編號不存在 → 404 `MEMBER_NOT_FOUND`；會員或教練呼叫 → 403。
  - AC-5.4.13 扣次與 entry 同一交易：mock 在 INSERT entry 後失敗，Then 次數未被扣。
  - AC-5.4.14 Story 2.8 的停用會員在此被拒（AC-2.8.6）。

### Story 5.5：刷卡離場

- **優先**：高
- **對應**：FR 3.5；R5（釋出名額）；SM-2 流程二
- **架構決策**：AD-8
- **設計文件**：D 參.三 access
- **依賴**：5.4
- **前端**：櫃台「刷卡離場」頁：輸入會員編號、選場地，顯示離場結果與最新在場人數。
- **後端**：`POST /api/v1/staff/entries/exit`（權限 `entry_scan`）；找該會員在該場地 `exit_at IS NULL` 的 entry，填入離場時間（Clock）；不退次；沒有在場紀錄回 422 `NOT_INSIDE`（訊息「查無在場紀錄」）。
- **驗收條件**（`tests/integration/test_exit_scan.py`）：
  - AC-5.5.1 Given 會員在場內，When 離場，Then `exit_at` 為目前 Clock 時間，`occupancy` 減 1。
  - AC-5.5.2 Given 計次卡剩 9 次，When 離場，Then 仍為 9（不退次）。
  - AC-5.5.3 Given 沒有未離場紀錄，When 離場，Then 回 422 `NOT_INSIDE`。
  - AC-5.5.4 Given 場地滿員（60/60）時有人離場，When 下一人入場，Then 成功（R5 釋出名額）。
  - AC-5.5.5 Given 會員在 A 場地入場，When 對 B 場地離場，Then 回 422 `NOT_INSIDE`，A 的紀錄不受影響。
  - AC-5.5.6 Given 離場後再次入場，Then 成功（partial unique 已釋放）。
  - AC-5.5.7 Given 會員或教練，Then 回 403。

### Story 5.6：閉館自動離場

- **優先**：高
- **對應**：FR 3.6；R17；NFR-10
- **架構決策**：AD-5、AD-4
- **設計文件**：C AD-5；D 肆.五
- **依賴**：1.4、5.5
- **前端**：在場人數顯示在 dev 時鐘前進後歸零（沿用 Story 5.7 的畫面）。
- **後端**：排程 job `auto_exit_at_closing(now)`：對 `usage_mode=entry` 且今天已過閉館時間的場地，選出 `exit_at IS NULL` 的 entry（`SKIP LOCKED`），補登 `exit_at`＝**當日閉館時間**（非 `now`）、`auto_exit=true`；補跑安全（例如 tick 延遲或昨日漏跑也會處理）。
- **驗收條件**（`tests/integration/test_r17_auto_exit.py`）：
  - AC-5.6.1 Given 健身房閉館 22:00，有 3 人在場，Clock 為 21:59 → job 處理 0 筆。
  - AC-5.6.2 Given Clock 22:00:30，When `run_due_jobs`，Then 3 筆 `exit_at=2026-11-05T22:00:00+08:00`、`auto_exit=true`，`occupancy=0`。
  - AC-5.6.3 Given 連續執行兩次，Then 第二次 0 筆（冪等）；手動離場者（`auto_exit=false`）不受影響。
  - AC-5.6.4 Given 排程在前一天閉館後未運作，Clock 為隔天 08:00，When 執行，Then 前一天遺留的 entry 補登離場時間為**前一天閉館時間**。
  - AC-5.6.5 Given 泳池與健身房閉館時間不同，Then 各自依自己的閉館時間處理。
  - AC-5.6.6 Given 閉館後離場前的最後一刻刷離場（兩執行緒與 job 同時），Then 每筆只被補登一次（無重複寫入）。

### Story 5.7：即時在場人數與我的會員票券

- **優先**：高
- **對應**：FR 3.7、3.8；R14（到期日當天）；NFR-4
- **架構決策**：AD-8、AD-10
- **設計文件**：D 參.三 access
- **依賴**：5.4、5.5
- **前端**：公開首頁（未登入亦可）每 5 秒輪詢，顯示各入場制場地「在場人數／容量」（例如「42／60」）；會員「我的會員票券」：票種、剩餘次數（月票「不限」）、啟用日、到期日、狀態中文、最近入場紀錄。
- **後端**：`GET /api/v1/venues/occupancy`（公開，格式 `[{venue_id,name,occupancy,capacity}]`，來源 `access.occupancy`）；`GET /api/v1/member-tickets`（本人，狀態以 `member_ticket_effective` 與當日台北日期判定）；`GET /api/v1/entries?limit=`（本人最近入場紀錄）。
- **驗收條件**（`tests/integration/test_occupancy_and_my_tickets.py`）：
  - AC-5.7.1 Given 健身房 42 人在場，容量 60，When 訪客查詢，Then 回 `occupancy=42, capacity=60`；入場一人後再查，Then 43（同一請求週期內即時，滿足 10 秒內更新）。
  - AC-5.7.2 Given `maintenance` 的場地或預約制場地，When 查詢，Then 不出現在清單。
  - AC-5.7.3 Given 到期日 2026-11-30 的票券，When Clock 2026-11-30 查詢，Then 狀態 `active`；2026-12-01 查詢，Then 狀態為失效（不需排程，AD-8）。
  - AC-5.7.4 Given 剩餘次數 0，Then 狀態為失效；月票的剩餘次數欄位顯示「不限」。
  - AC-5.7.5 Given 會員有 12 筆入場紀錄，When 查詢預設，Then 回最近 10 筆，依入場時間遞減，含場地、入場時間、離場時間（可為空）。
  - AC-5.7.6 Given 會員 A，When 只回自己的票券與紀錄，Then 看不到會員 B 的。
  - AC-5.7.7 Given 前端輪詢，When 後端回傳新數字，Then 畫面在下一輪詢（≤ 5 秒）內更新（元件測試，假計時器）。

---

## Epic 6：併發正確性與期中示範驗收

**目標**：以多執行緒測試證明 R9／NFR-1，並用自動化腳本走完 SM-2 兩條流程，作為高優先 Epic 的驗收閘門。**依賴 Epic 4、5。**

### Story 6.1：場地預約併發（100 請求搶同一時段）

- **優先**：高
- **對應**：R9、R1、R11、NFR-1；SM-3（期中實作正確性）
- **架構決策**：AD-3、AD-5（惰性逾期）、AD-14
- **設計文件**：D 肆.一；C AD-3
- **依賴**：4.4、4.5
- **前端**：無。
- **後端／測試**：`tests/concurrency/test_r9_reservation.py`：以 `ThreadPoolExecutor(max_workers=100)`，每個執行緒**獨立資料庫連線**與**獨立會員**，以 `threading.Barrier(100)` 同時放行，對同一場地同一時段呼叫 Service（也提供經 HTTP 的版本）；若發現死結或違反鎖順序（member → venue → 來源列 → payment），修正實作而非放寬測試。
- **驗收條件**：
  - AC-6.1.1 Given 100 位會員同時預約羽球場 A 的 2026-11-06 19:00–20:00，Then 恰好 1 個成功，99 個回 409 `RESERVATION_OVERLAP`；資料庫該場地該時段只有 1 筆 `pending_payment`。
  - AC-6.1.2 Given 100 位會員同時搶「部分重疊」的時段（19:00–21:00 與 20:00–22:00 交錯），Then 資料庫中同場地的 `pending_payment` 彼此無重疊（以 `tstzrange &&` 查詢驗證為 0 對）。
  - AC-6.1.3 Given **同一位會員**同時送出 100 個不同場地（同場地類型、同一天、各 1 小時）的預約，Then 成功數 ≤ 2（R11 每日上限 2 小時，驗證會員列鎖），資料庫中該會員該日該類型的時數 ≤ 2。
  - AC-6.1.4 Given 100 個請求中的失敗者，Then `payment` 筆數為 0（失敗者不被扣款；本測試含「建立後立即付款」流程，成功者付款 1 筆、失敗者 0 筆）。
  - AC-6.1.5 Given 前一筆 `pending_payment` 已逾期（排程未跑），When 100 人同時搶該時段，Then 恰好 1 人成功，舊預約變 `cancelled`（惰性逾期在並發下仍正確）。
  - AC-6.1.6 Given 1 人付款與 99 人預約同時發生於不同時段，Then 無死結，所有請求在 30 秒內結束（逾時視為失敗）。
  - AC-6.1.7 Given 測試重複執行 20 次，Then 每次成功數都恰為 1（排除偶發）。

### Story 6.2：入場容量併發（只差 1 人達容量）

- **優先**：高
- **對應**：R9、R5、R16、NFR-1
- **架構決策**：AD-3、AD-8
- **設計文件**：D 肆.二
- **依賴**：5.4、5.5
- **前端**：無。
- **後端／測試**：`tests/concurrency/test_r9_capacity.py`：預先建立容量 60 的健身房，現有 59 人在場；100 位持有效票券的不同會員，各用獨立連線與 `Barrier` 同時刷卡入場。
- **驗收條件**：
  - AC-6.2.1 Given 59/60，100 人同時入場，Then 恰好 1 人成功，99 人回 422 `VENUE_FULL`；`occupancy` 為 60，**從未超過 60**（測試期間另一執行緒持續輪詢 `occupancy` 並記錄最大值）。
  - AC-6.2.2 Given 失敗者的計次卡，Then 剩餘次數皆未被扣；成功者剩餘次數減 1。
  - AC-6.2.3 Given 泳池容量 30（R16），現有 29 人，100 人同時入場，Then 同樣恰 1 人成功。
  - AC-6.2.4 Given 容量 60、現有 0 人，100 人同時入場，Then 恰好 60 人成功、40 人 `VENUE_FULL`，最終 `occupancy=60`。
  - AC-6.2.5 Given **同一會員**同時送出 20 次入場，Then 恰 1 筆 entry（`ALREADY_INSIDE` 與 partial unique 保護），次數只扣 1。
  - AC-6.2.6 Given 同一張 1 次的單次票，兩個不同裝置同時入場兩個不同場地，Then 只有 1 個成功（member_ticket 列鎖），票券不會被扣成負數。
  - AC-6.2.7 Given 有人離場與 100 人入場同時發生，Then 任何時刻 `occupancy ≤ 容量`。

### Story 6.3：SM-2 期中示範流程自動化與驗收閘門

- **優先**：高
- **對應**：SM-2；UC-01、02、05、06、12、13、19、20、21、29；NFR-4、NFR-10
- **架構決策**：全部期中 AD
- **設計文件**：C 柒 對照表；PRD §9
- **依賴**：Epic 1～5 全部 Story
- **前端（FE）**：使用 Playwright 撰寫兩條端對端測試，從畫面操作（不直接呼叫 API，不手改資料庫）；Chrome 與 Edge 各跑一次。
- **後端（BE）**：提供 `seed-demo` 重設指令（`python -m app.cli seed-demo --reset`，僅限非 production），確保示範可重複執行；示範腳本中使用 dev Clock 固定到 2026-11-05 10:00。
- **PM／RD**：撰寫示範腳本（旁白、操作順序、預期畫面），期中示範前彩排兩次，附規則覆蓋矩陣（R1～R18，期中規則皆有測試）。
- **驗收條件**（`e2e/sm2_flow_a.spec.ts`、`sm2_flow_b.spec.ts`）：
  - AC-6.3.1 **流程一**：訪客註冊（`demo01@example.com`）→ 登入 → 申請長者身分別（上傳 PNG）→ 櫃台登入審核通過 → 會員登入，個人頁顯示「長者」→ 預約羽球場 A 2026-11-06（週五）19:00–20:00（夜間 300）→ 畫面顯示實付 **150**（含 0.5 折）與繳費期限 → 模擬付款「付款成功」→ 預約狀態「已確認」→ 以 dev 時鐘前進到 2026-11-06 18:50 → 櫃台輸入會員編號場地點交 → 狀態「已使用」。全程不手動改資料庫。
  - AC-6.3.2 **流程二**：會員登入 → 購買 10 次計次卡（一般身分 800）→ 付款成功 → 「我的會員票券」顯示剩餘 10 次 → 櫃台刷卡入場（健身房）→ 在場人數 +1 → 票券顯示剩餘 9 次 → 櫃台刷卡離場 → 在場人數 −1。
  - AC-6.3.3 兩條流程各自可在**重設示範資料後重複執行**，結果一致。
  - AC-6.3.4 Given 流程執行中，Then 在 `audit_log` 中可查到身分別審核紀錄；`payment` 有 2 筆（預約 150、計次卡 800）。
  - AC-6.3.5 NFR-4：同一腳本在 Chrome 與 Edge（桌面版）通過；會員 QR code 頁面以手機尺寸模擬（390×844）檢查可見。
  - AC-6.3.6 規則覆蓋矩陣：PM 檢查 `tests/` 內 R1、R3、R4（扣次與到期）、R5、R9、R10、R11、R13、R14、R16、R17、R18 各至少一個 `test_r<n>_*` 檔，缺一即本 Story 不通過（SM-1）。
  - AC-6.3.7 全部高優先 Story 的測試在 `docker compose` 全新環境下一次通過（`pytest` 與 Playwright 皆綠）。

---

## Epic 7：站內通知、取消與退費

**目標**：建立通知保存、退款帳本，讓會員與櫃台能取消預約、退票券，場地停用時自動取消並退款。**優先：中（期末）。依賴 Epic 3、4、5。**

### Story 7.1：站內通知

- **優先**：中
- **對應**：FR 1.9
- **架構決策**：AD-11、AD-2
- **設計文件**：D 參.一 identity（NotificationService）；D 貳.三 Notifier
- **依賴**：1.5
- **前端**：頁首鈴鐺顯示未讀數；通知列表（依時間遞減、未讀標示）；點開即標為已讀。
- **後端**：migration 補 `notification` 表（會員、事件類型、payload、時間、已讀）；`Notifier.notify(uow, member_id, event_type, payload)` 協定在 platform，由 identity 的 `NotificationService` 實作並於啟動時註冊；`GET /api/v1/notifications`、`POST /api/v1/notifications/{id}/read`、`GET /api/v1/notifications/unread-count`；事件類型常數（抽籤中籤／備取／未中／放棄／備取遞補中籤、課程候補遞補／候補截止退款／停課、場地停用取消、記違規點數、停權開始）。
- **驗收條件**（`tests/integration/test_notifications.py`）：
  - AC-7.1.1 Given 在交易內 `notify(...)` 後回滾，Then `notification` 無該筆（同生共死）。
  - AC-7.1.2 Given 會員有 3 筆通知（1 筆已讀），When 查詢，Then 依時間遞減排序且 `unread-count=2`。
  - AC-7.1.3 Given 開啟一筆未讀通知（呼叫 read），Then 該筆 `read=true`、未讀數減 1；重複 read 不報錯。
  - AC-7.1.4 Given 會員 A 嘗試 read 會員 B 的通知，Then 回 404。
  - AC-7.1.5 Given 事件類型清單，When 單元測試比對，Then 與 FR 1.9 列出的 11 種事件逐一對應（缺一即失敗）。
  - AC-7.1.6 Given 前端（元件測試），When 登入後，Then 頁首顯示未讀數；為 0 時不顯示徽章。

### Story 7.2：退款帳本（payments.refund）

- **優先**：中
- **對應**：FR 5.5；NFR-7
- **架構決策**：AD-6、AD-3、AD-2
- **設計文件**：D 參.五 payments；D 伍（保留介面）
- **依賴**：3.1
- **前端**：付款紀錄列表（Story 3.2）顯示退款列（負向標示、連結原來源）。
- **後端**：`payments.refund(uow, source_type, source_id, amount, reason, handler)`：鎖來源列後確認「該來源退款合計＋本次 ≤ 付款合計」，INSERT `type=refund` 的 payment（來源與原付款相同、`amount>0`）；呼叫各來源的 `apply_refunded`（只處理退款專屬標記，狀態變更由來源 Service 自己設定）；實作 `NotImplementedError` 的替換。
- **驗收條件**（`tests/integration/test_refund_ledger.py`）：
  - AC-7.2.1 Given 付款 200，When 退款 200，Then 新增 1 筆 refund，來源類型與編號與原付款相同。
  - AC-7.2.2 Given 付款 200，已退 150，When 再退 60，Then 回 422 `REFUND_EXCEEDS_PAYMENT`，筆數不變；再退 50 成功（合計剛好 200）。
  - AC-7.2.3 Given 兩執行緒同時各退 150（付款 200），Then 只有一筆成功。
  - AC-7.2.4 Given 沒有付款的來源，When 退款，Then 回 422 `NO_PAYMENT_TO_REFUND`。
  - AC-7.2.5 Given 退款成功，Then 原 payment 列不被修改（trigger 仍生效）。
  - AC-7.2.6 Given 退款金額 0 或負數，Then 回 400。

### Story 7.3：取消場地預約與退費

- **優先**：中
- **對應**：FR 5.3；R7；R18／抽籤放棄鉤子；NFR-9
- **架構決策**：AD-6、AD-7、AD-4、AD-11
- **設計文件**：D 參.二 booking；D 貳.四 refund
- **依賴**：4.5、7.2
- **前端**：「我的場地預約」加「取消」按鈕並顯示退款說明；櫃台「代為取消」。
- **後端**：`domain/refund.py: reservation_refund(status, use_date, now)`；`POST /api/v1/reservations/{id}/cancel`（本人）、`POST /api/v1/staff/reservations/{id}/cancel`（權限 `cancel_for_member`，記經手員工與稽核）；`pending_payment` 取消不退款；`confirmed` 在使用日前一天 23:59:59 以前全退，使用日當天不退；使用開始後不可取消；取消原因 `member_cancelled`／`staff_cancelled`；中籤產生的預約取消改走 Story 9.3 的放棄流程。
- **驗收條件**（`tests/unit/test_r7_reservation_refund.py`、`tests/integration/test_cancel_reservation.py`）：
  - AC-7.3.1 **R7 邊界**：使用日 2026-11-10，取消時間 2026-11-09 23:59:59 → 全退；2026-11-10 00:00:00 → 不退（但可取消）；2026-11-10 在開始時間之後 → 422 `CANCEL_TOO_LATE`。
  - AC-7.3.2 Given `pending_payment`，When 取消，Then 無 refund、狀態 `cancelled`、時段立即釋出。
  - AC-7.3.3 Given 已確認、全退，When 取消，Then refund 金額＝原付款金額，狀態 `cancelled`、`cancel_reason=member_cancelled`。
  - AC-7.3.4 Given 當天取消不退，Then 狀態 `cancelled` 且 refund 為 0 筆；回應說明「不退款」。
  - AC-7.3.5 Given 櫃台代取消，Then `cancel_reason=staff_cancelled`，payment（若有退款）記經手員工，`audit_log` 一筆（NFR-9）。
  - AC-7.3.6 Given 他人預約 id，When 會員取消，Then 回 404；已取消再取消回 422 `INVALID_STATE`。
  - AC-7.3.7 Given 取消後，Then 他人可立即預約該時段。

### Story 7.4：會員票券退費

- **優先**：中
- **對應**：FR 5.4；R4（退費）、R15；NFR-9
- **架構決策**：AD-6、AD-7、AD-8
- **設計文件**：D 參.三 access；D 貳.四 refund
- **依賴**：5.4、7.2
- **前端**：「我的會員票券」每張有效票券顯示「申請退費」與預估退款金額；櫃台「代辦退費」。
- **後端**：`domain/refund.py: punch_card_refund(paid, remaining, total, fee_ratio)`＝`paid × remaining ÷ total × (1 − fee_ratio)`，四捨五入一次到整數元；`single_or_monthly_refund(has_entered, paid)`；`POST /api/v1/member-tickets/{id}/refund`、`POST /api/v1/staff/member-tickets/{id}/refund`；僅 `member_ticket_effective` 判定為有效者可退；成功後 `status=refunded`（經 `apply_refunded`），不能再入場；稽核。
- **驗收條件**（`tests/unit/test_r4_refund.py`、`test_r15_refund.py`、`tests/integration/test_refund_ticket.py`）：
  - AC-7.4.1 **R4**：付 800、10 次卡剩 7 次、手續費 10% → 800×7/10×0.9＝**504**。
  - AC-7.4.2 付 640（在地居民）、剩 3 次 → 640×3/10×0.9＝172.8 → **173**。
  - AC-7.4.3 剩 0 次 → 回 422 `TICKET_NOT_REFUNDABLE`（已非有效）；剩 10 次（未用）→ 720（仍扣手續費）。
  - AC-7.4.4 **R15 決策表**：單次票未入場→全額；單次票已入場→422；月票未入場→全額；月票已入場 1 次→422。
  - AC-7.4.5 已過期（到期日隔天）或已退費的票券 → 422 `TICKET_NOT_REFUNDABLE`；到期日當天仍可退。
  - AC-7.4.6 退費成功後 `status=refunded`，刷卡入場回 422 `NO_VALID_TICKET`（啟用 AC-5.4.11）。
  - AC-7.4.7 手續費比例改為 0.20（`RuleParams`）後，付 800 剩 5 次 → 800×0.5×0.8＝320。
  - AC-7.4.8 櫃台代辦：記經手員工與 `audit_log`；會員退他人票券 → 404。
  - AC-7.4.9 同一票券兩執行緒同時退費 → 只有一筆 refund。

### Story 7.5：場地停用時取消既有預約

- **優先**：中
- **對應**：FR 2.11；R7（全退例外）；FR 1.9
- **架構決策**：AD-2、AD-6、AD-11
- **設計文件**：D 參.二 booking
- **依賴**：4.1、7.1、7.2、7.3
- **前端**：管理員將場地改為維修中／停用時，先顯示受影響預約清單與「確認」。
- **後端**：`GET /api/v1/venues/{id}/impact`（列出未來 `pending_payment`／`confirmed`）；`PATCH /api/v1/venues/{id}` 加 `confirm=true` 才執行：預約改 `cancelled`（`venue_closed`）；已確認者全額退款（不受 R7 當天不退限制）；待繳費者無退款；每位會員通知；不記違規；取代 Story 4.1 的拒絕行為。
- **驗收條件**（`tests/integration/test_venue_close.py`）：
  - AC-7.5.1 Given 場地有 1 筆 `pending_payment`、2 筆 `confirmed`（其中 1 筆為使用日當天），When 先查 impact，Then 列出 3 筆。
  - AC-7.5.2 Given 未帶 `confirm=true`，Then 場地狀態不變、預約不變。
  - AC-7.5.3 Given 確認後，Then 3 筆皆 `cancelled`/`venue_closed`；2 筆 `confirmed` 各有全額 refund（含當天那筆）；待繳費無 refund；3 位會員各 1 則通知；違規紀錄 0 筆。
  - AC-7.5.4 Given 已過去的預約，Then 不受影響。
  - AC-7.5.5 Given 交易中任一預約處理失敗，Then 全部回滾，場地狀態不變。
  - AC-7.5.6 Given 非管理員，Then 回 403。

---

## Epic 8：違規與停權（compliance）

**目標**：未到場自動記點、滿 3 點停權 30 天，並能申訴撤銷；停權限制預約、抽籤、報名，不限制入場。**優先：中（期末）。依賴 Epic 4、7。**

### Story 8.1：未到場判定與記點

- **優先**：中
- **對應**：FR 6.1；R8；FR 1.9
- **架構決策**：AD-5、AD-8、AD-1
- **設計文件**：D 參.六 compliance
- **依賴**：4.5、7.1
- **前端**：會員個人頁顯示違規點數與紀錄列表；通知顯示記點。
- **後端**：migration 補 `violation`、`suspension`；`compliance.record_violation(uow, member_id, source_type, source_id, reason)` 公開 Service（供預約排程與課程點名呼叫）；排程 job `mark_no_show(now)`：`confirmed` 且 `end_at ≤ now` → `no_show` 並記點；違規點數＝最近一次停權開始後、未撤銷的筆數（AD-8）。
- **驗收條件**（`tests/integration/test_r8_no_show.py`）：
  - AC-8.1.1 Given `confirmed` 預約結束時間 15:00，Clock 14:59 → 0 筆；15:00:00 → 預約 `no_show`、1 筆違規、點數 1、1 則通知。
  - AC-8.1.2 Given 已點交（`used`）的預約，Then 不記點。
  - AC-8.1.3 Given job 重複執行，Then 不重複記點（冪等）。
  - AC-8.1.4 Given `pending_payment` 逾時取消，Then 不記點。
  - AC-8.1.5 Given 違規紀錄含時間、原因、來源類型與編號。
  - AC-8.1.6 Given 期中行為，Then 未啟用 job 時過期 `confirmed` 維持（旗標關閉測試）。

### Story 8.2：自動停權

- **優先**：中
- **對應**：FR 6.2；R8（決策表）
- **架構決策**：AD-8、AD-15、AD-2
- **設計文件**：D 參.六 compliance
- **依賴**：8.1
- **前端**：個人頁顯示停權結束日；被拒絕時顯示 `SUSPENDED` 與結束日。
- **後端**：`record_violation` 後若點數達門檻（`RuleParams`）→ 建立 `suspension`（開始日＝今天、結束日＝今天＋天數）；`compliance.active_suspension(member_id, now)`；在預約檢查清單新增「停權」check（FR 2.4 條件 3）、抽籤登記與課程報名同樣檢查；入場、取消既有預約／報名不受限。
- **驗收條件**（`tests/unit/test_r8_decision_table.py`、`tests/integration/test_suspension.py`）：
  - AC-8.2.1 決策表：點數 2、停權外→不停權；第 3 點→停權 30 天；停權中再記點→照常建立違規但不延長、不重新停權；期滿後點數歸零，再累積到 3 點→新停權。
  - AC-8.2.2 停權開始 2026-11-05，結束 2026-12-05：2026-12-05 當天仍停權；2026-12-06 解除（不需排程）。
  - AC-8.2.3 停權中預約 → 422 `SUSPENDED`（`details` 含結束日）；刷卡入場成功；取消既有預約成功；停權前已建立的預約維持有效。
  - AC-8.2.4 停權開始時送出通知，內容含結束日。
  - AC-8.2.5 檢查順序：同時停權與窗口外，回 `SUSPENDED`（停權先於窗口，AD-15）。
  - AC-8.2.6 兩個不同來源同時產生第 3 點（兩執行緒），Then 只建立一筆停權。

### Story 8.3：違規紀錄查詢與撤銷

- **優先**：中
- **對應**：FR 6.3；R8；NFR-9
- **架構決策**：AD-8、AD-11
- **設計文件**：D 參.六 compliance
- **依賴**：8.2
- **前端**：會員違規紀錄頁；櫃台／營運主管撤銷表單（必填原因）。
- **後端**：`GET /api/v1/violations`（本人）；`POST /api/v1/staff/violations/{id}/revoke`（`front_desk`、`ops_manager`）；撤銷後重算點數，若撤銷的是造成目前停權的紀錄則停權取消；`compliance.revoke_for_roll_call(...)` 供課程點名更正使用（操作者為教練，原因「點名更正」）。
- **驗收條件**（`tests/integration/test_violation_revoke.py`）：
  - AC-8.3.1 Given 點數 3 且停權，When 撤銷第 3 點，Then 停權取消、點數回到 2。
  - AC-8.3.2 Given 點數 3 且停權，When 撤銷較早的第 1 點（非造成停權的第 3 點），Then 停權維持不變、違規紀錄標為已撤銷（依 FR 6.3 只有「造成停權的紀錄」被撤銷才取消停權）。
  - AC-8.3.3 Given 撤銷原因為空，Then 回 400；成功時記錄員工、時間、原因與 `audit_log`。
  - AC-8.3.4 Given 教練更正點名（缺席→出席），Then 自動撤銷對應違規，原因「點名更正」、操作者為該教練，不需撤銷權限。
  - AC-8.3.5 Given 會員撤銷自己的違規，Then 回 403；他人違規查詢回 404。
  - AC-8.3.6 Given 已撤銷再撤銷，Then 回 409。

---

## Epic 9：熱門時段抽籤

**目標**：營運主管設定抽籤時段，會員在登記期登記，系統開獎、遞補，沒人要的時段轉為一般時段。**優先：中（期末，R2、R12、G2 公平性）。依賴 Epic 4、7、8。**

### Story 9.1：抽籤時段設定與抽籤登記

- **優先**：中
- **對應**：FR 2.8、2.9；R2、R10、R12；R8
- **架構決策**：AD-15、AD-3、AD-10
- **設計文件**：D 參.二 booking（LotteryService）；C 肆.四 lottery_entry
- **依賴**：4.3、4.4、8.2
- **前端**：營運主管抽籤設定（場地、星期、時段）；會員在空檔頁看到抽籤時段與登記期，登記／取消；我的場地預約顯示抽籤登記與結果。
- **後端**：migration 補 `lottery_slot_rule`、`lottery_entry`、`lottery_draw`；`POST /api/v1/lottery-slot-rules`（`ops_manager`，只套用到窗口外，使用日第 15 天起）；`POST /api/v1/lottery-entries`、`POST /api/v1/lottery-entries/{id}/cancel`；預約檢查清單新增「一般時段」check（FR 2.4 條件 6，抽籤時段開獎前不可直接預約）；空檔狀態新增 `lottery`。
- **驗收條件**（`tests/unit/test_r12_registration_window.py`、`tests/integration/test_lottery_entry.py`）：
  - AC-9.1.1 登記期：使用日 2026-11-20，登記期為 11-13（前 7 天）至 11-16（前 4 天）；11-12 → 422 `LOTTERY_NOT_OPEN`；11-13、11-16 成功；11-17 → 422 `LOTTERY_CLOSED`。
  - AC-9.1.2 同一會員、同使用日、同一小時、同場地類型：羽球場 A 19:00 已登記，再登記羽球場 B 19:00 → 409 `LOTTERY_ENTRY_EXISTS`；羽球場 A 20:00 成功；桌球室 19:00（不同類型）成功。
  - AC-9.1.3 停權中登記 → 422 `SUSPENDED`；開獎前取消 → `cancelled`，之後可重新登記；開獎後取消 → 422。
  - AC-9.1.4 設定只套用第 15 天以後；已存在的預約不受影響；設定第 14 天以內的日期 → 422。
  - AC-9.1.5 抽籤時段在開獎前直接預約 → 422 `LOTTERY_SLOT_NOT_DIRECT`。
  - AC-9.1.6 登記時不檢查每日上限（已有 2 小時仍可登記）。
  - AC-9.1.7 非營運主管設定 → 403；登記只限會員。

### Story 9.2：開獎演算法（可重現）

- **優先**：中
- **對應**：R2、R12；NFR-6
- **架構決策**：AD-13
- **設計文件**：D 貳.四 lottery.draw_order
- **依賴**：1.1
- **前端**：無。
- **後端**：`domain/lottery.py: draw_order(seed, entry_ids)`＝依 `SHA-256(seed ":" entry_id)` 遞增排序；`select_results(order, eligible_fn, waitlist_max)`：依順序檢查資格，前 1 名為中籤、其後最多 5 名備取、其餘未中，不合格者跳過（結果未中）；純函式，無 I/O。
- **驗收條件**（`tests/unit/test_lottery_draw.py`）：
  - AC-9.2.1 同一種子與名單，重跑 100 次結果完全相同（NFR-6）。
  - AC-9.2.2 不同種子（至少 5 組）結果不全相同。
  - AC-9.2.3 黃金向量：種子 `"seed-001"`、登記 id 1～8 的抽出順序以固定陣列斷言（RD 以 Python 3.12 產生後寫入，跨版本不變）。
  - AC-9.2.4 8 人登記 → 1 中籤、5 備取、2 未中；3 人登記 → 1 中籤、2 備取；1 人 → 1 中籤；0 人 → 無結果。
  - AC-9.2.5 排序第 1 名不合格（停權），Then 跳過並由下一名遞補，被跳過者為未中。
  - AC-9.2.6 登記名單順序打亂後輸入，結果不變（只依 id 與種子）。
  - AC-9.2.7 種子由 `secrets` 產生並被記錄（Story 9.3 驗證）。

### Story 9.3：自動開獎與備取遞補

- **優先**：中
- **對應**：FR 2.10、2.5（期末啟用）；R2、R11、R12、R18；FR 1.9
- **架構決策**：AD-5、AD-3（鎖順序）、AD-13、AD-6
- **設計文件**：D 肆.四 抽籤開獎與備取遞補
- **依賴**：7.1、7.3、9.1、9.2
- **前端**：我的場地預約顯示中籤（待繳費）、備取順位、未中、放棄；中籤者可前往付款。
- **後端**：排程 job `lottery_draw(now)`：使用日前 3 天 00:00 起、尚無 `lottery_draw` 的抽籤時段；寫入 `lottery_draw`（時段、種子、時間）；每個中籤者**先鎖會員列**再檢查 R11，建立 `pending_payment` 預約（期限依 R18）；放棄（逾時未繳費／自行取消）→ 結果 `forfeited`，備取第一位中符合資格者遞補並取得新期限，依此類推；付款後其餘備取改 `lost`；無合格者或備取用完仍無人付款 → 時段轉一般時段；各結果送通知。
- **驗收條件**（`tests/integration/test_lottery_draw_job.py`）：
  - AC-9.3.1 Given 使用日 2026-11-20，Clock 2026-11-16 23:59 → 不開獎；2026-11-17 00:00 → 開獎。
  - AC-9.3.2 Given 8 人登記，Then 1 人中籤並有 `pending_payment` 預約（期限＝`min(開獎時間 + 24 小時, 使用開始)`）、5 備取（`draw_rank` 1～5）、2 未中；`lottery_draw` 記錄種子；以相同種子與名單重跑演算法結果相同。
  - AC-9.3.3 Given 中籤者逾時（Clock 前進 24 小時＋tick），Then 該結果 `forfeited`、預約 `cancelled`/`lottery_forfeit`、備取 1 遞補為中籤並有新預約與新期限、通知送出。
  - AC-9.3.4 Given 遞補者已超過每日上限（R11），Then 跳過到下一位備取，被跳過者為 `lost`。
  - AC-9.3.5 Given 中籤者付款後，Then 其餘備取全為 `lost`，並收到「未中」通知。
  - AC-9.3.6 Given 無人登記，或全部不合格，或備取用完仍無人付款，Then 時段轉為一般時段，可直接預約。
  - AC-9.3.7 Given 遞補到達使用開始時間，Then 不再遞補，時段轉一般時段。
  - AC-9.3.8 Given job 重複執行，Then 同一時段只開獎一次（`lottery_draw` unique）。
  - AC-9.3.9 Given 開獎建立預約與一般預約同時搶同一時段，Then 仍遵守 EXCLUDE，且兩條路徑都先鎖會員列。
  - AC-9.3.10 Given 備取上限改為 3（`RuleParams`），Then 只有 3 位備取。

---

## Epic 10：團體課程與候補（courses）

**目標**：營運主管開課排場次，會員付款報名、額滿候補、取消與遞補，教練點名並連到違規。**優先：中（期末，R6、R9）。依賴 Epic 3、7、8。**

### Story 10.1：課程維護與課程場次排定、停課

- **優先**：中
- **對應**：FR 4.1、4.2；R1（比照）；FR 1.9
- **架構決策**：AD-3、AD-6、AD-1
- **設計文件**：C 肆 course、course_session
- **依賴**：2.4、4.1、7.2
- **前端**：營運主管課程列表／新增（教練下拉只列啟用教練）、場次排定月曆、停課按鈕。
- **後端**：migration 補 `course`、`course_session`（含教室、教練 EXCLUDE 約束）；`POST/GET/PATCH /api/v1/courses`、`POST /api/v1/courses/{id}/sessions`、`POST /api/v1/course-sessions/{id}/cancel-class`；停課：所有有效報名改 `cancelled` 並全額退款、通知。
- **驗收條件**（`tests/integration/test_course_admin.py`）：
  - AC-10.1.1 名額 30、教室容量 20 → 422 `SEAT_EXCEEDS_CAPACITY`；名額 20 成功。
  - AC-10.1.2 教練必須為 `coach` 且啟用；`front_desk` 或停用教練 → 422。
  - AC-10.1.3 同教室 10:00–11:00 與 11:00–12:00 → 成功（頭尾相接）；10:30–11:30 → 409；同教練不同教室重疊 → 409。
  - AC-10.1.4 課程下架 → 不能再報名，既有場次保留。
  - AC-10.1.5 停課：場次有 5 筆有效報名（含 2 候補），Then 皆 `cancelled`、各有全額 refund、5 則通知。
  - AC-10.1.6 非營運主管 → 403。

### Story 10.2：瀏覽與報名課程

- **優先**：中
- **對應**：FR 4.3；R8、R13
- **架構決策**：AD-3、AD-6、AD-7
- **設計文件**：D 肆.三 報名課程並付款
- **依賴**：8.2、10.1
- **前端**：課程場次列表（剩餘名額、折扣後價格）→ 報名 → 模擬付款；額滿時詢問是否加入候補。
- **後端**：courses 實作 `EnrollmentPayableSource`：`prepare` 驗課程未下架、場次 `open` 且未開始、非停權、無重複有效報名；`apply_paid` 在鎖定場次列後確認仍有名額並建立 `enrolled`；額滿 → 回滾（無 payment）並回 409 `SESSION_FULL`；金額＝`simple_amount(價格, 折扣)`。
- **驗收條件**（`tests/integration/test_enroll.py`）：
  - AC-10.2.1 一般會員報名 500 元課程 → payment 500、`enrolled`；長者 250；在地居民 400（R13 報名部分）。
  - AC-10.2.2 額滿時 → 409 `SESSION_FULL`，無 payment、無 enrollment。
  - AC-10.2.3 重複報名同場次 → 409 `ALREADY_ENROLLED`；取消後可再報。
  - AC-10.2.4 停權中 → 422 `SUSPENDED`；場次已開始 → 422 `SESSION_STARTED`；停課或課程下架 → 422。
  - AC-10.2.5 付款失敗 → 無 enrollment；同 `Idempotency-Key` 重送 → 只有 1 筆。

### Story 10.3：課程名額併發（R9／SM-3）

- **優先**：中
- **對應**：R9、NFR-1、SM-3
- **架構決策**：AD-3
- **設計文件**：D 肆.三
- **依賴**：10.2
- **前端**：無。
- **後端／測試**：`tests/concurrency/test_r9_course.py`：100 位會員、獨立連線、`Barrier`，搶只剩 1 個名額的場次。
- **驗收條件**：
  - AC-10.3.1 100 人同時報名剩 1 名額 → 恰好 1 人 `enrolled`，99 人 409 `SESSION_FULL`，**`payment` 只有 1 筆**（失敗者不被扣款）。
  - AC-10.3.2 名額 20、100 人同時 → 恰好 20 人成功，不超額；`enrolled` 數量 ≤ 名額。
  - AC-10.3.3 同一會員同時送 20 次 → 只有 1 筆有效報名、1 筆 payment。
  - AC-10.3.4 有人取消與 100 人報名同時發生，Then 不超額且不重複遞補。
  - AC-10.3.5 重複執行 20 次皆成立。

### Story 10.4：額滿候補與候補截止

- **優先**：中
- **對應**：FR 4.4；R6
- **架構決策**：AD-5、AD-8
- **設計文件**：D 參.四 courses
- **依賴**：10.2、7.1
- **前端**：額滿時顯示「付款加入候補」與目前候補順位；截止後不顯示。
- **後端**：付款加入候補（狀態 `waitlisted`，順位依 `(enrolled_at, id)` 派生）；開始前不足 2 小時不開放；排程 `cancel_waitlist_at_cutoff(now)`：場次開始前 2 小時起，仍為候補者改 `cancelled` 並全額退款、通知。
- **驗收條件**（`tests/integration/test_r6_waitlist.py`）：
  - AC-10.4.1 場次開始 14:00：現在 12:00:00（剛好 2 小時）→ 加入候補被拒 422 `WAITLIST_CLOSED`；11:59:59 → 成功。
  - AC-10.4.2 3 人依序加入候補，順位 1、2、3（依報名時間）。
  - AC-10.4.3 Clock 12:00，tick → 3 人皆 `cancelled`、各有 refund、各 1 則通知；11:59 tick → 0 筆。
  - AC-10.4.4 job 重複執行不重複退款。

### Story 10.5：取消報名與候補自動遞補

- **優先**：中
- **對應**：FR 4.5、4.6；R6、R7
- **架構決策**：AD-3、AD-5、AD-6
- **設計文件**：D 參.四 courses
- **依賴**：10.4、7.2
- **前端**：「我的報名」取消按鈕與退款說明；被遞補者收到通知。
- **後端**：`POST /api/v1/enrollments/{id}/cancel`；`enrolled` 在開始前 24 小時（含剛好 24 小時）取消全退，之後可取消但不退；`waitlisted` 取消一律全退，後面順位前移；取消 `enrolled` 且距開始超過 2 小時 → 遞補候補第 1 位並通知；多名額同時釋出逐一遞補、不重複。
- **驗收條件**（`tests/unit/test_r7_enroll_refund.py`、`tests/integration/test_promotion.py`）：
  - AC-10.5.1 R7 邊界：開始 2026-11-10 14:00；取消 2026-11-09 14:00:00（剛好 24 小時）→ 全退；14:00:01 → 不退。
  - AC-10.5.2 R6 邊界：釋出時間距開始 2 小時 0 分 1 秒 → 遞補；剛好 2 小時 → 不遞補；1 小時 → 不遞補。
  - AC-10.5.3 滿額、候補 3 人，1 人取消 → 候補 1 轉 `enrolled`，原 2、3 變 1、2，被遞補者收到通知。
  - AC-10.5.4 候補者取消 → 全退，順位前移。
  - AC-10.5.5 兩人同時取消 → 恰好遞補 2 位候補，不重複遞補同一人（兩執行緒）。
  - AC-10.5.6 場次開始後不可取消 → 422。

### Story 10.6：教練課表、報名名單與點名

- **優先**：中
- **對應**：FR 4.7、4.8；R8
- **架構決策**：AD-10、AD-4
- **設計文件**：D 參.四 courses
- **依賴**：8.1、8.3、10.5
- **前端**：教練課表、名單（已報名／名額／候補人數）、點名切換出席／缺席。
- **後端**：`GET /api/v1/coach/sessions`（只含自己）；`GET /api/v1/coach/sessions/{id}/roster`；`POST /api/v1/coach/enrollments/{id}/roll-call`；點名時間窗：開始前 30 分鐘至當日結束；缺席→呼叫 `compliance.record_violation`；缺席改出席→撤銷（原因「點名更正」）；當日結束仍未點名者維持 `enrolled`、不記點。
- **驗收條件**（`tests/integration/test_roll_call.py`）：
  - AC-10.6.1 教練 A 看不到教練 B 的場次（回 404 / 空清單）。
  - AC-10.6.2 場次 14:00，13:30:00 可點名；13:29:59 → 422 `ROLL_CALL_NOT_OPEN`；當日 23:59:59 可改；隔日 00:00 → 422。
  - AC-10.6.3 標缺席 → 1 筆違規、點數 1；改為出席 → 該違規被撤銷、原因「點名更正」、操作者為該教練。
  - AC-10.6.4 當日結束未點名 → 仍 `enrolled`，無違規。
  - AC-10.6.5 候補者不出現在可點名清單；名單顯示已報名人數／名額／候補人數。
  - AC-10.6.6 會員或櫃台 → 403。

### Story 10.7：我的報名

- **優先**：中
- **對應**：FR 4.9
- **架構決策**：AD-8、AD-10
- **設計文件**：D 參.四 courses
- **依賴**：10.2
- **前端**：我的報名列表（課程、場次時間、狀態、候補順位）。
- **後端**：`GET /api/v1/enrollments`（本人）；候補順位派生。
- **驗收條件**（`tests/integration/test_my_enrollments.py`）：
  - AC-10.7.1 只回本人的報名；他人的 id 回 404。
  - AC-10.7.2 候補者顯示目前順位，前面有人取消後順位減 1。
  - AC-10.7.3 顯示出席／缺席紀錄。

---

## Epic 11：營運儀表板、規則參數與效能

**目標**：營運主管檢視數據、調整規則參數，並以負載測試驗證效能。**優先：低（期末）。依賴全部。**

### Story 11.1：營運儀表板

- **優先**：低
- **對應**：FR 6.4；G3
- **架構決策**：AD-1（reporting 唯讀例外）
- **設計文件**：D 參.七 reporting
- **依賴**：Epic 4、5、7、10
- **前端**：儀表板頁：即時在場人數、期間選擇器（預設本月）、場地使用率、入場人次與尖峰人數、課程滿班率、三種服務營收。
- **後端**：`GET /api/v1/reports/dashboard?from&to`（`ops_manager`）；營收＝付款−退款；使用率＝已確認＋已使用時數 ÷ 開放時數；滿班率＝（已報名＋出席＋缺席）÷ 名額合計。
- **驗收條件**（`tests/integration/test_dashboard.py`）：
  - AC-11.1.1 預約制場地開放 10 小時×30 天，已確認 30 小時＋已使用 20 小時 → 使用率 50 / 300＝16.67%。
  - AC-11.1.2 營收＝付款 1000（預約 600、票券 400）−退款 100（預約）→ 預約 500、票券 400、總 900。
  - AC-11.1.3 滿班率：名額 20×2 場，已報名 15、出席 5、缺席 3、候補與取消不計 → 23/40。
  - AC-11.1.4 儀表板數字與明細查詢逐筆加總一致（抽樣比對）。
  - AC-11.1.5 非營運主管 → 403。

### Story 11.2：規則參數設定

- **優先**：低
- **對應**：FR 6.5；R4、R6、R7、R8、R10、R11、R12、R18；NFR-9
- **架構決策**：AD-9、AD-11
- **設計文件**：D 參.七 platform
- **依賴**：1.6
- **前端**：營運主管規則參數頁：分組顯示、編輯、查看修改歷史。
- **後端**：`GET/PATCH /api/v1/rule-parameters`；型別與範圍驗證；修改同交易寫 `rule_parameter_log` 與 `audit_log`；只影響之後的交易。
- **驗收條件**（`tests/integration/test_rule_param_admin.py`）：
  - AC-11.2.1 每日上限 2→3：新預約依 3 小時判斷；已建立的預約不重新驗證。
  - AC-11.2.2 修改記錄：修改人、時間、舊值 2、新值 3。
  - AC-11.2.3 非法值（負數、非整數的天數、手續費 > 1）→ 400。
  - AC-11.2.4 身分別折扣不在此頁（呼叫修改折扣 key → 422）。
  - AC-11.2.5 非營運主管 → 403。

### Story 11.3：效能負載測試（NFR-2）

- **優先**：低
- **對應**：NFR-2；SM-4
- **架構決策**：AD-14
- **設計文件**：PRD NFR-2
- **依賴**：Epic 4、5、10
- **前端**：無。
- **後端／測試**：以 Locust（或 k6）建立 30 個虛擬使用者的混合操作（查空檔、預約、查人數、購票、入場）；資料量為 seed-demo 外加 500 位會員、2000 筆預約。
- **驗收條件**：
  - AC-11.3.1 30 VU 持續 3 分鐘，所有請求的 p95 < 2000 ms，錯誤率 < 1%（預期的商業規則拒絕不計為錯誤）。
  - AC-11.3.2 報告（HTML）存入 `docs/`，並附主要慢查詢與索引說明。
  - AC-11.3.3 若 p95 未達標，Then 開 issue 並附 EXPLAIN 分析（本 Story 以通過或有書面改善紀錄為完成）。

---

## 需求覆蓋對照（FR → Story）

| FR | Story | FR | Story | FR | Story |
| --- | --- | --- | --- | --- | --- |
| 1.1 | 2.1 | 2.7 | 4.7 | 4.4 | 10.4 |
| 1.2 | 1.5、2.2 | 2.8 | 9.1 | 4.5 | 10.5 |
| 1.3 | 2.3 | 2.9 | 9.1 | 4.6 | 10.5 |
| 1.4 | 2.6 | 2.10 | 9.3 | 4.7 | 10.6 |
| 1.5 | 2.7 | 2.11 | 7.5 | 4.8 | 10.6 |
| 1.6 | 2.4 | 3.1 | 5.1 | 4.9 | 10.7 |
| 1.7 | 1.5、2.5 | 3.2 | 5.2 | 5.1 | 3.1 |
| 1.8 | 2.8 | 3.3 | 5.3 | 5.2 | 3.2 |
| 1.9 | 7.1 | 3.4 | 5.4 | 5.3 | 7.3 |
| 2.1 | 4.1 | 3.5 | 5.5 | 5.4 | 7.4 |
| 2.2 | 2.6（折扣）、4.2（價格） | 3.6 | 5.6 | 5.5 | 7.2 |
| 2.3 | 4.3 | 3.7 | 5.7 | 6.1 | 8.1 |
| 2.4 | 4.4 | 3.8 | 5.7 | 6.2 | 8.2 |
| 2.5 | 4.5 | 4.1 | 10.1 | 6.3 | 8.3 |
| 2.6 | 4.6 | 4.2 | 10.1 | 6.4 | 11.1 |
| | | 4.3 | 10.2 | 6.5 | 11.2 |

47 項 FR 皆有對應 Story；NFR-1 於 Story 6.1、6.2、10.3，NFR-2 於 11.3。

## SM-2 示範可達性檢查

| 流程步驟 | Story |
| --- | --- |
| 會員註冊 | 2.1 |
| 身分別申請 | 2.6 |
| 櫃台審核 | 2.7 |
| 預約場地（含折扣） | 1.9、2.6（折扣）、4.1、4.2、4.3、4.4 |
| 模擬付款 | 3.1、4.5 |
| 場地點交 | 4.6 |
| 購買計次卡 | 5.1、5.2 |
| 刷卡入場／離場 | 5.4、5.5 |
| 自動化與閘門 | 6.3 |

登入（UC-02）由 Story 1.5、2.2 提供；示範帳號與場地由 Story 1.7 提供。

## 待確認清單

| 項目 | 決定 | 待辦 |
| --- | --- | --- |
| R11 每日預約上限計入的狀態 | 2026-11-03 決定：`pending_payment`、`confirmed`、`used` 都計入（否則點交後可再訂而超過上限，且 EXCLUDE 約束已納入 `used`） ✅ 2026-11-03 已同步修改：PRD §3 R11、ARCHITECTURE-SPINE AD-3 的 R11 列、C 文件 §肆 每日預約上限列（FR 2.4 只寫「不超過每日預約上限（R11）」，不需改） |
