---
name: 運動中心整合管理系統
type: architecture-spine
purpose: build-substrate
altitude: initiative
paradigm: 模組化單體（Modular Monolith）＋分層（Router → Service → Repository）
scope: 運動中心整合管理系統全系統：6 個 PRD 模組（47 項 FR，期中 25／期末 22）
status: final
created: '2026-11-01'
updated: '2026-11-01'
binds: [FR-1.x, FR-2.x, FR-3.x, FR-4.x, FR-5.x, FR-6.x, NFR-1, NFR-5, NFR-7, NFR-8, NFR-9, NFR-10, R1-R18]
sources:
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/prd.md
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/addendum.md
companions: []
---

# Architecture Spine — 運動中心整合管理系統

標 `[ASSUMPTION]` 者為 Fast path 推定，待組員確認；標 `[ADOPTED]` 者為 PRD 或附錄已定。

## Design Paradigm

**模組化單體 ＋ 分層。** 一個後端行程、一個 PostgreSQL、一個 React SPA。模組對應 PRD 的六個模組，各自擁有自己的資料表。

| 層 | 責任 | 禁止 |
| --- | --- | --- |
| Router（API） | 驗證輸入格式、檢查角色權限、呼叫 Service、轉換錯誤 | 商業規則、直接查 DB |
| Service | 商業規則、開啟交易、本人資料檢查、協調 Repository 與其他模組 | 組 SQL、回傳 ORM 物件給 Router |
| Repository | 唯一碰 SQL／ORM 的層，只存取自己模組的表 | 商業規則判斷 |
| Domain（純函式） | 計價、時段類型、退費計算、抽籤排序、R 規則判斷；無 I/O、不取時間 | import DB 或 clock |

```mermaid
graph TD
  FE[React SPA] -->|REST /api/v1| R[Router]
  SCH[Scheduler tick] --> S
  R --> S[Service]
  S --> D[Domain 純函式]
  S --> REPO[Repository]
  S -->|公開 Service 介面| S2[其他模組 Service]
  S --> P[Platform: clock・rule_params・audit・notify・auth]
  REPO --> DB[(PostgreSQL)]
```

模組（`backend/app/modules/`）與資料擁有權：

| 模組 | 對應 PRD | 擁有的表 | 可依賴 |
| --- | --- | --- | --- |
| identity | 1.0 | member, staff, category_application, category_discount, notification | platform |
| booking | 2.0 | venue, price_rule, reservation, lottery_slot_rule, lottery_entry, lottery_draw | identity, payments, compliance |
| access | 3.0 | ticket_type, member_ticket, entry | identity, booking（僅讀 venue）, payments |
| courses | 4.0 | course, course_session, enrollment | identity, booking（僅讀 venue）, payments, compliance |
| payments | 5.0 | payment | 無（只認 PayableSource 協定） |
| compliance | 6.0 前半 | violation, suspension | identity |
| reporting | 6.0 後半 | 無（唯讀報表查詢，可讀任何表） | 全部（唯讀） |
| platform | 橫切 | rule_parameter, rule_parameter_log, audit_log | 無 |

依賴必須無環：`reporting → {booking, access, courses, payments, compliance, identity} → platform`；`booking/courses → compliance → identity`；`booking/access/courses → payments`。

## Invariants & Rules

### AD-1 — 模組擁有資料，跨模組只走公開 Service `[ADOPTED: PRD §4.1 模組劃分]`

- **Binds:** all
- **Prevents:** 兩個模組各自寫同一張表、繞過規則直接改別人的狀態（例如 courses 直接 UPDATE payment）。
- **Rule:** 每張表只有一個擁有模組，只有該模組的 Repository 可以 INSERT／UPDATE／DELETE。其他模組要改資料，必須呼叫擁有模組 `service` 的公開函式（模組 `__init__.py` 匯出者）。唯讀跨模組查詢可走對方的公開查詢函式；僅 `reporting` 可直接 JOIN 多模組的表。

### AD-2 — 一個請求一個交易，副作用同交易

- **Binds:** FR 2.4, 3.2, 3.4, 4.3, 5.1, 5.3, 5.4, NFR-1, NFR-9
- **Prevents:** 付款成功但來源狀態沒更新；名額已滿卻已扣款；操作成功但沒有稽核紀錄。
- **Rule:** Service 的每個公開寫入函式在單一資料庫交易內完成全部變更，包括：來源狀態、Payment、audit_log、notification、違規紀錄。Router 與 Repository 不得 commit。排程對每個待處理項目各開一個交易，單一項目失敗不影響其他項目。隔離等級維持 PostgreSQL 預設 READ COMMITTED，正確性靠 AD-3 的顯式鎖與約束，不依賴 SERIALIZABLE。**跨模組呼叫規則：** 凡是會被其他模組在寫入流程中呼叫的公開 Service 函式，第一個參數一律是呼叫者的 `uow`，函式內不得自行開新交易；只有直接由 Router 或排程呼叫的入口函式才開交易。這避免同一請求占用兩條連線造成鎖等待死結。

### AD-3 — 併發正確性由資料庫保證（R9／NFR-1） `[ADOPTED: addendum §C]`

- **Binds:** FR 2.4, 3.4, 4.3, 5.1, R1, R9, R11, R5, R16, NFR-1
- **Prevents:** 「先查再寫」的競態：重疊預約、超額報名、在場人數超過容量、重複付款。
- **Rule:** 每個競爭點固定使用下列機制，不得改成只在應用程式檢查：

| 競爭點 | 機制 |
| --- | --- |
| 場地預約時段重疊（R1） | `reservation` 上的 EXCLUDE 約束（`btree_gist`）：`(venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE status IN ('pending_payment','confirmed','used')`（`used` 必須納入，否則點交後時段會被重複預約）。違反時轉為 `RESERVATION_OVERLAP`（409）。 |
| 每日預約上限（R11） | 先 `SELECT … FOR UPDATE` 鎖定該 member 列，再統計同使用日、同場地類型的待繳費＋已確認＋已使用時數，再 INSERT。**所有會 INSERT reservation 的路徑（一般預約、開獎建立預約、備取遞補）都必須先鎖定該會員列**，不得只有一般預約路徑遵守。 |
| 入場人數上限（R5／R16） | `SELECT … FOR UPDATE` 鎖定該 venue 列，再計算 `exit_at IS NULL` 的 entry 數，再 INSERT。 |
| 課程名額（FR 4.3） | 鎖定該 course_session 列，計算有效名額，在同一交易內完成「付款＋建立已報名」。額滿時回滾，不產生 Payment。 |
| 會員票券扣次 | 鎖定該 member_ticket 列後再讀剩餘次數並扣除。 |
| 重複付款 | `payment` 的 partial unique index：`(source_type, source_id) WHERE type='payment'`。 |
| 同一會員重複報名同場次 | partial unique index：`(member_id, session_id) WHERE status IN ('enrolled','waitlisted')`。 |

**鎖順序（防死結）：** 一個交易需要多把鎖時，固定依 `member → venue／course_session → 來源列（reservation／member_ticket／enrollment）→ 寫入 payment` 的順序取得，不得倒序。

### AD-4 — 時間只經 Clock，業務時區為台北（NFR-8／NFR-10） `[ADOPTED]`

- **Binds:** R2, R6, R8, R10, R12, R17, R18, FR 2.5, 3.6, 4.4, 6.1, NFR-8, NFR-10
- **Prevents:** 測試無法固定時間；程式裡混用 UTC、本地時間與 SQL `now()` 造成跨日錯誤。
- **Rule:**
  - `platform/clock.py` 提供 `Clock.now()`，回傳帶 `Asia/Taipei` 的 aware datetime。Service、Domain、排程**不得**呼叫 `datetime.now()`／`date.today()`／SQL `now()`／`CURRENT_DATE`；需要「現在」一律由呼叫端傳入或取自注入的 Clock。
  - 資料庫時間欄位一律 `timestamptz`；「使用日」「到期日」等純日期用 `date`，其值為台北日期，由 `Clock` 或 domain 的 `taipei_date(dt)` 換算。
  - 開發用路由 `POST /api/dev/clock`（`set`／`advance`／`reset`）與 `POST /api/dev/scheduler/tick` **只在 dev、test、demo 環境啟用，production 必須關閉**。關閉機制有三層，缺一不可：
    1. **不註冊**：`main.py` 組裝時，僅當 `Settings.dev_tools_enabled` 為真才 `include_router(dev_router)`；否則路由不存在，請求得到 404。`dev_tools_enabled` 的值：`ENABLE_DEV_TOOLS` 有明確設定就依它；沒設定則 `APP_ENV in {dev, test, demo}` 為真、`production` 為假。`demo` 環境供期中、期末展示時快轉時間，因此開啟，啟動指令見專案 README。
    2. **啟動即擋**：`Settings` 驗證器在 `APP_ENV=production` 且 `ENABLE_DEV_TOOLS=true` 時直接拋錯、拒絕啟動，環境變數無法在正式環境把它打開；`APP_ENV=demo` 允許 `ENABLE_DEV_TOOLS=true`。
    3. **時鐘不可被改**：正式環境只實例化唯讀的 `SystemClock`；可設定的 `OffsetClock` 類別僅在 dev_tools_enabled 時才被建立，因此即使路由被誤開也沒有可改的時鐘。
  - `APP_ENV` 缺省值為 `production`（安全預設），開發環境須明確設為 `dev`。`OffsetClock` 的狀態存在行程記憶體，因此 `dev_tools_enabled` 為真時應用只能以單一 worker 啟動，啟動檢查發現多 worker 即拒絕。
  - 測試以同一介面注入固定時鐘；必有一個測試以 `APP_ENV=production` 啟動應用並斷言 `/api/dev/*` 回 404、`ENABLE_DEV_TOOLS=true` 時啟動失敗。

### AD-5 — 排程採 tick 模型，job 冪等

- **Binds:** FR 2.5, 2.10, 3.6, 4.4, 6.1, R2, R6, R8, R12, R17, R18, NFR-10
- **Prevents:** 排程漏跑就永遠漏處理；排程與使用者操作同時處理同一筆；測試必須真的等時間。
- **Rule:** 系統只有一個排程入口 `run_due_jobs(now)`。每個 job 是一個函式 `job(now)`，**依資料狀態與 `now` 判斷是否到期**（例如「狀態為 pending_payment 且 payment_deadline ≤ now」），而不是「在某個時刻觸發一次」，因此補跑安全、重複跑無副作用。取待處理項目時使用 `FOR UPDATE SKIP LOCKED`，處理前在鎖內重新檢查狀態。`APScheduler`（3.x）只負責每 30 秒呼叫一次 `run_due_jobs(Clock.now())`；整合測試直接呼叫 `run_due_jobs(fixed_now)`。手動觸發的 `/api/dev/scheduler/tick` 與其受 AD-4 的三層機制同步開關；正式環境只剩 APScheduler 自動計時一條入口。job 清單：`expire_pending_reservations`（R18）、`auto_exit_at_closing`（R17）、`lottery_draw`（R12）、`mark_no_show`（R8）、`cancel_waitlist_at_cutoff`（R6）。排程行程以 PostgreSQL advisory lock 確保同時只有一個實例執行 tick。**逾期待繳費的即時釋出（FR 2.5）：** tick 有最多 30 秒延遲，而 EXCLUDE 約束不能使用 `now()`；因此預約建立流程在 INSERT 之前，於同一交易內先取消與目標時段重疊、且 `payment_deadline ≤ now` 的待繳費預約（惰性逾期），讓時段在期限一到就可被預約。

### AD-6 — 付款：單一 Payment 帳本，來源以協定接入 `[ADOPTED: NFR-7]`

- **Binds:** FR 5.1–5.5, 3.2, 3.3, 2.4, 4.3, NFR-7
- **Prevents:** 三種服務各自實作付款；付款紀錄被改寫；退款超過付款；payments 與來源模組互相 import 成環。
- **Rule:**
  - `payments` 是唯一寫入 `payment` 的模組。來源模組（booking／access／courses）實作 `PayableSource` 協定（`prepare(uow, payer, target) → PreparedPayable`、`apply_paid(uow, prepared) → source_id`、`apply_refunded(uow, source_id, payment)`），於啟動時註冊到 payments 的 registry；`payments` 只依賴該協定，不 import 來源模組。
  - 付款流程：`payments.pay(payer, source_type, target, method)` 在同一交易內依序：`prepare`（鎖定來源或前置列、驗證可付款、算出金額）→ `apply_paid`（既有來源改為已付款，或建立來源列，回傳 `source_id`）→ INSERT 付款紀錄。任何一步拋 `DomainError` 即整筆回滾。
  - 會員票券與報名在付款成功時才建立（FR 3.2、4.3）：它們的建立動作發生在 `apply_paid`，與付款紀錄同一交易，不先建立「待付款」列。場地預約則先建立 `pending_payment` 列再付款（FR 2.4）。
  - `payment` 只新增：資料庫 trigger 拒絕 UPDATE 與 DELETE。退款是 `type='refund'` 的新列，來源欄位與原付款相同；`payments.refund(...)` 在鎖定來源列後確認「該來源退款合計 + 本次 ≤ 付款合計」。
  - 付款失敗（使用者選「付款失敗」）不寫入任何列。
  - **防重複送出：** `pay` 要求 `Idempotency-Key`（前端每次開啟付款畫面產生一個 UUID）；`payment` 以 `(member_id, idempotency_key)` 唯一，重複送出回傳第一次的結果。這是會員票券與報名「付款時才建立來源」的情況下，唯一能擋雙擊重複購買的機制（來源尚不存在，`(source_type, source_id)` 約束無從發揮）。
  - **退款責任分工：** 來源被取消、停課、停用等狀態變更由來源模組的 Service 自己設定；`apply_refunded` 只處理退款專屬的來源標記（如 member_ticket → refunded）。避免兩邊都改同一個狀態。

### AD-7 — 金額規則集中在一個計價函式

- **Binds:** R3, R13, FR 2.2, 2.3, 2.4, 3.2, 3.3, 4.3, 5.3, 5.4
- **Prevents:** 同一筆交易在預約、購票、報名三處各自四捨五入，結果差 1 元；時段類型判定不一致。
- **Rule:**
  - 金額一律為整數新台幣（`INTEGER`）；折扣率 `NUMERIC(3,2)`；程式中不使用浮點數計算金額。
  - `domain/pricing.py` 是唯一的計價入口：`reservation_amount(slots, rules, discount)`、`simple_amount(price, discount)`；先把所有項目價格 × 折扣加總，**最後只四捨五入一次**（FR 2.2）。時段類型判定（週六日＝假日、平日 18:00 起＝夜間，國定假日不特別處理）只在此檔實作。價格規則取「使用日已生效且生效日最晚」一筆；**身分別折扣率取「建立交易當天（Clock）已生效且生效日最晚」一筆**（修改折扣只影響之後建立的交易，FR 2.2），兩者的基準日不同，不可共用同一個 `on_date` 參數。
  - 計算出的實付金額在建立交易時寫入該列（`amount_payable`）；之後身分別或折扣變動不改寫既有交易。
  - 計次卡退款公式與取整只在 `domain/refund.py` 實作。

### AD-8 — 派生狀態不落欄位，只有一個計算點

- **Binds:** FR 3.7, 3.8, 4.4, 4.6, 6.2, 6.3, R5, R14, R8
- **Prevents:** 快取欄位與真實資料不一致（人數對不上、停權沒解除、票券過期仍顯示有效）。
- **Rule:** 下列值**不存成可更新欄位**，一律由單一函式從來源資料算出：

| 值 | 計算點 |
| --- | --- |
| 在場人數 | `access.occupancy(venue_id)` ＝ `entry` 中 `exit_at IS NULL` 的筆數 |
| 課程候補順位 | 同場次、狀態 `waitlisted` 的報名依 `(enrolled_at, id)` 排序的名次 |
| 會員票券是否失效 | `member_ticket.effective_status(today)`：`refunded` 為落欄位；其餘依剩餘次數與到期日於讀取時判定（到期日當天仍有效）。SQL 篩選（刷卡選票、會員資料維護的有效票券）一律使用資料庫 view `member_ticket_effective`，不得各自重寫條件，避免與 Python 函式不一致 |
| 停權中 | `compliance.active_suspension(member_id, now)`：依 `suspension` 表（`start_date ≤ today ≤ end_date` 且未取消） |
| 違規點數 | 最近一次停權開始後、未撤銷的 `violation` 筆數；`Member` 表**不存**停權結束日（刻意偏離 PRD §7，改由 suspension 表為準） |
| 抽籤備取有效順位 | 開獎時寫入固定的 `draw_rank`（不可變）；有效順位由仍在等待者的 `draw_rank` 排序導出 |

### AD-9 — 規則參數集中，程式不寫死

- **Binds:** R1–R18 的可調數值, FR 6.5, NFR-9, NFR-10
- **Prevents:** 每日上限、窗口天數、停權天數等數字散落在多處程式碼，測試無法調整。
- **Rule:** 可調數值（預約窗口 14 天、每日上限 2 小時、備取上限 5、停權門檻 3 點、停權天數 30、手續費 10%、在場容量由 venue 欄位而非參數、候補截止 2 小時、繳費期限 24 小時、點交提前 15 分鐘等）存在 `rule_parameter`（key／value／型別），預設值由 migration 植入。只能經 `RuleParams.get(key)` 讀取，寫入須同交易寫 `rule_parameter_log` 與 `audit_log`。期中即建表與讀取層；調整畫面（FR 6.5）期末才做。身分別折扣不是規則參數，存 `category_discount`（Q6）。

### AD-10 — 認證與授權

- **Binds:** FR 1.1–1.8, NFR-3, NFR-5
- **Prevents:** 只靠前端隱藏按鈕；會員讀到他人資料；停用的帳號仍可操作；員工與會員身分混淆。
- **Rule:**
  - 會員與員工分表（member、staff），登入端點分開；`Principal = {kind: member|staff, id, role}`。角色固定為 `front_desk | coach | ops_manager | sys_admin`（會員無角色）。
  - 以簽章 token 放在 HttpOnly cookie 傳遞；**每個請求**都重新查 DB 的帳號狀態，停用即時失效（FR 1.6）。密碼以 argon2 雜湊（NFR-3），不記錄明文。
  - 權限表（FR 1.7）只存在 `platform/permissions.py` 一處，以 `require(permission)` 依賴套用在 Router。**本人資料檢查在 Service 層**（`member_id == principal.id`），不在 Router。未授權一律回 403 且不帶資料；查他人資源回 404。
  - Cookie 設 `HttpOnly`、`SameSite=Lax`；所有狀態變更只用 POST／PUT／PATCH／DELETE，GET 不得有副作用；前端與 API 以同源方式提供（Vite dev proxy、正式以反向代理），因此不開 CORS。
  - 系統第一個系統管理員帳號由 CLI `python -m app.cli create-admin` 建立（FR 1.6 需要既有管理員才能新增員工），示範資料由 `python -m app.cli seed-demo` 植入；兩者不是 HTTP 端點。
  - 「首次登入須改密碼」旗標為 `member.must_change_password`；為 true 時只允許改密碼端點。

### AD-11 — 稽核與通知與交易同生共死 `[ADOPTED: NFR-9]`

- **Binds:** NFR-9, FR 1.5, 1.6, 2.2, 3.3, 5.3, 5.4, 6.3, 6.5, FR 1.9
- **Prevents:** 操作成功卻查不到是誰做的；通知寄出但交易回滾。
- **Rule:** 需稽核的操作（NFR-9 清單）由 Service 呼叫 `audit.record(actor, action, target_type, target_id, detail)`，與業務變更同一交易。`actor` 為 `(actor_type: member|staff|system, actor_id)`。站內通知由事件擁有者的 Service 呼叫 `Notifier.notify(uow, member_id, event_type, payload)`，同交易寫入。`Notifier` 是 platform 內的協定，由 identity 的 `NotificationService` 實作並在啟動時註冊（`notification` 表仍只由 identity 寫入，platform 不依賴 identity）。

### AD-12 — API 契約與詞彙

- **Binds:** all
- **Prevents:** 前後端欄位、狀態值、錯誤格式各寫各的；中英文狀態混用。
- **Rule:**
  - REST + JSON，前綴 `/api/v1`，OpenAPI 為契約的唯一來源；前端型別由 OpenAPI 產生，不手寫重複型別。
  - 錯誤回傳 `{"error": {"code": "UPPER_SNAKE", "message": "<繁中>", "details": {}}}`；`code` 定義在各模組 `errors.py`，前端依 `code` 分支，不比對 `message`。狀態碼：400 格式錯誤、401 未登入、403 無權限、404 不存在、409 衝突（重疊、額滿、重複）、422 違反商業規則。
  - DB、API、程式中的列舉值一律英文 snake_case；中文只出現在前端字典。PRD 術語對應的英文識別碼見下表「Consistency Conventions」。
  - 日期時間以 ISO 8601 帶 `+08:00` 輸出；純日期為 `YYYY-MM-DD`（台北日期）。

### AD-13 — 抽籤可重現（NFR-6，期末）

- **Binds:** R2, R12, FR 2.10, NFR-6
- **Prevents:** 換 Python／Node 版本或換語言後，同一種子抽出不同結果。
- **Rule:** 抽出順序＝對每筆有效登記計算 `SHA-256(seed || ":" || entry_id)`，依雜湊值遞增排序；前 1 名為中籤候選，其後最多 5 名備取，其餘未中；資格不符者跳過並順延。此排序是 `domain/lottery.py` 的純函式，輸入（種子、登記名單）相同則輸出完全相同。每次開獎寫入 `lottery_draw`（時段、種子、開獎時間）。種子由 `secrets` 產生。

### AD-14 — Schema 只經 migration，約束寫在 DB，測試打真 PostgreSQL

- **Binds:** all, NFR-1, NFR-7
- **Prevents:** 各人本機 schema 不同；以 SQLite 測試時漏掉 EXCLUDE／trigger／部分索引，導致併發測試無意義。
- **Rule:** 所有 schema 變更（含 extension、EXCLUDE、trigger、partial index、預設參數資料）只能由 Alembic migration 產生，不使用 `create_all`。狀態值以 CHECK 約束限制。測試一律連真 PostgreSQL（docker compose 的 test 資料庫），不使用 SQLite。併發測試用多執行緒、各自獨立連線。

### AD-15 — 期中先做，期末可插入

- **Binds:** FR 2.4, 2.5, 4.x, 6.x
- **Prevents:** 期末加抽籤、停權時需要重寫期中的預約流程。
- **Rule:** 預約建立的規則檢查是一條依 FR 2.4 順序（場地開放 → 營業時間內 → 停權 R8 → 窗口 R10 → 時段尚未開始 → 一般時段 R12 → 重疊 R1 → 每日上限 R11）執行的 check 清單，第一個失敗者決定回傳的錯誤。「營業時間內」（時段須整點、同一天、落在 venue 開閉館時間內）與「時段尚未開始」（`start_at > now`）已於 2026-11-01 確認並納入 PRD（FR 2.4 條件 2、5；§10 Q11、Q12）。期中清單不含 R8、R12；期末加入只是新增 check，不改流程。期中寫入的表（`reservation`、`payment`、`entry`、`member_ticket`、`rule_parameter`、`audit_log` 等）欄位依 PRD §7 一次到位，包含期末才用到的欄位（如 `cancel_reason` 的 `venue_closed`、`lottery_forfeit`），避免期末改欄位型別或 CHECK；期末專用的表可延後建立（見 Deferred）。

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| 主鍵 | 各表 `id BIGINT GENERATED ALWAYS AS IDENTITY`；對外識別碼只有 `member_no`（`M` + 6 位數字，唯一，QR code 內容） |
| 欄位命名 | snake_case；時間 `*_at`（timestamptz）、日期 `*_date`；外鍵 `<entity>_id`；金額 `amount_*`（整數元） |
| 表名 | 單數 snake_case（`member_ticket`、`course_session`）；ORM 類別 PascalCase；與 PRD §7 的對應：Member→member、Staff→staff、Venue→venue、PriceRule→price_rule、Reservation→reservation、LotteryEntry→lottery_entry、TicketType→ticket_type、MemberTicket→member_ticket、Entry→entry、Course→course、CourseSession→course_session、Enrollment→enrollment、Payment→payment |
| 狀態列舉 | 見下表 |
| 路由 | 資源複數 kebab-case：`/reservations`、`/member-tickets`；動作以子資源動詞：`POST /reservations/{id}/cancel`、`POST /payments`；員工專屬路徑前綴 `/staff/…` 僅用於員工視角的集合 |
| 前端 | `frontend/src/features/<module>/`；與後端模組同名；API 呼叫經 TanStack Query；頁面不直接 fetch |
| 錯誤 | Service 丟 `DomainError(code, details)`；Router 層統一轉成 AD-12 格式；不吞例外、不回傳 200 帶錯誤 |
| 日誌 | JSON 結構化日誌輸出到 stdout，欄位含 `request_id`、`principal`、`now`（Clock 時間）；不記錄密碼與 token |
| 設定 | 環境變數經單一 `Settings`（pydantic-settings）；`APP_ENV` ∈ `dev|test|demo|production`，缺省 `production` |
| 場地類型 | `venue_type` 存入前做 trim 與全形半形正規化，並建立正規化後的唯一性比對；前端新增場地時優先從既有類型選擇，避免打字差異讓 R11、R12 的計算單位分裂 |
| 檔案上傳 | 證明文件存 `storage/certificates/`，DB 只存相對路徑；僅 JPG／PNG／PDF，≤ 5 MB，檔名以 UUID 命名；不以靜態目錄對外提供，只能經需登入的端點讀取（櫃台人員可讀全部、會員只能讀自己的） |
| 測試 | `tests/unit`（domain，純函式）、`tests/integration`（真 DB＋固定 Clock）、`tests/concurrency`；規則測試以 `R<n>` 命名檔或標記，對應 SM-1 |

**狀態列舉（DB／API 值）**

| 實體 | 值 |
| --- | --- |
| reservation.status | `pending_payment` `confirmed` `used` `no_show` `cancelled`；`cancel_reason`：`payment_timeout` `member_cancelled` `staff_cancelled` `venue_closed` `lottery_forfeit` |
| enrollment.status | `enrolled` `waitlisted` `cancelled` `attended` `absent` |
| member_ticket.status（落欄位） | `active` `refunded`（`expired`／`exhausted` 為派生，見 AD-8） |
| lottery_entry.status／result | status：`registered` `cancelled`；result：`won` `waitlisted` `lost` `forfeited` |
| venue.status／usage_mode | `open` `maintenance` `disabled`；`reservation` `entry` `course` |
| payment.type／source_type／method | `payment` `refund`；`reservation` `member_ticket` `enrollment`；`online_sim` `counter` |
| ticket_type.kind | `single` `punch_card` `monthly` |
| time_type | `weekday` `holiday` `night` |
| category | `general` `senior` `disability` `local_resident` |
| role | `front_desk` `coach` `ops_manager` `sys_admin` |

## Stack

`[ADOPTED]` 後端框架已由全組於 2026-11-01 決定採用 FastAPI（組員較熟 Python、沿用參考作品 C）。AD-1～AD-15 與框架無關。版本於 2026-11-01 查自 PyPI／npm／endoflife.date。

| Name | Version |
| --- | --- |
| PostgreSQL（需 `btree_gist` extension） | 18.6 |
| Python | 3.12 以上 |
| FastAPI／uvicorn | 0.162.0／0.54.0 |
| SQLAlchemy／Alembic | 2.1.6／1.20.1 |
| Pydantic | 2.14.2 |
| psycopg（v3） | 3.3.6 |
| APScheduler（3.x，僅作計時器） | 3.11.3 |
| argon2-cffi | 25.1.0 |
| pytest／freezegun（非必要，優先用注入 Clock） | 9.2.0／1.5.5 |
| Node.js（前端建置） | 24 LTS |
| React／Vite | 19.3.1／8.3.5 |
| React Router／TanStack Query | 7.18.5／5.105.0 |
| TypeScript | 依 Vite 範本鎖定 |
| Docker Compose | 本機 postgres＋api＋web |

未採用：Express 5.3.0＋TypeScript（需自行補 OpenAPI 產生與 migration 工具）。

## Structural Seed

**容器與環境**（`[ADOPTED]` 單機 docker compose；前端即時人數每 5 秒輪詢；閉館時間不跨午夜；證明文件存本機磁碟）

```mermaid
graph LR
  U[瀏覽器 Chrome/Edge<br/>會員QR頁:手機Chrome] -->|HTTP| W[web: React SPA<br/>Vite dev / 靜態檔]
  W -->|/api/v1 + cookie| A[api: FastAPI<br/>uvicorn 單 worker]
  A --> DB[(PostgreSQL 18<br/>db: sports_dev / sports_test)]
  A --> ST[(storage/ 證明文件)]
  A -. 同行程 .-> T[Scheduler tick<br/>每 30 秒]
  T --> A
```

環境：`dev`（日常開發，開發用路由啟用）、`test`（自動化測試，獨立資料庫，開發用路由啟用）、`demo`（期中／期末展示，開發用路由啟用以便快轉時間，且允許 `ENABLE_DEV_TOOLS=true`）、`production`（開發用路由必須關閉，且 `ENABLE_DEV_TOOLS=true` 時拒絕啟動，見 AD-4）。

**核心實體關係**（PRD §7 的 13 張表＋新增表；`*` 為期末）

```mermaid
erDiagram
  MEMBER ||--o{ CATEGORY_APPLICATION : applies
  MEMBER ||--o{ RESERVATION : books
  MEMBER ||--o{ MEMBER_TICKET : owns
  MEMBER ||--o{ ENTRY : scans
  MEMBER ||--o{ ENROLLMENT : enrolls
  MEMBER ||--o{ PAYMENT : pays
  MEMBER ||--o{ LOTTERY_ENTRY : registers
  MEMBER ||--o{ NOTIFICATION : receives
  MEMBER ||--o{ VIOLATION : incurs
  MEMBER ||--o{ SUSPENSION : suspended
  STAFF ||--o{ CATEGORY_APPLICATION : reviews
  STAFF ||--o{ COURSE : coaches
  STAFF ||--o{ PAYMENT : handles
  VENUE ||--o{ PRICE_RULE : priced_by
  VENUE ||--o{ RESERVATION : reserved
  VENUE ||--o{ TICKET_TYPE : applies_to
  VENUE ||--o{ ENTRY : hosts
  VENUE ||--o{ COURSE : classroom
  VENUE ||--o{ LOTTERY_SLOT_RULE : configured
  TICKET_TYPE ||--o{ MEMBER_TICKET : sold_as
  MEMBER_TICKET ||--o{ ENTRY : used_by
  COURSE ||--o{ COURSE_SESSION : has
  COURSE_SESSION ||--o{ ENROLLMENT : enrolled_in
  LOTTERY_SLOT_RULE ||--o{ LOTTERY_DRAW : drawn
  LOTTERY_ENTRY }o--|| LOTTERY_DRAW : result_of
  RESERVATION |o--o| LOTTERY_ENTRY : from_lottery
  PAYMENT }o..|| RESERVATION : source
  PAYMENT }o..|| MEMBER_TICKET : source
  PAYMENT }o..|| ENROLLMENT : source
  VIOLATION }o..|| RESERVATION : source
  VIOLATION }o..|| ENROLLMENT : source
```

`PAYMENT`、`VIOLATION` 到來源的虛線表示多型參照（`source_type` + `source_id`，無法建外鍵，由 Service 在交易內驗證存在）。另有不連線的表：`category_discount`、`rule_parameter`、`rule_parameter_log`、`audit_log`。

**起始目錄**（程式碼成形後以程式碼為準）

```text
sports-center/
  backend/
    app/
      main.py                 # 組裝：註冊 router、PayableSource、Notifier、排程
      cli.py                  # create-admin、seed-demo
      platform/               # clock, settings, db, auth, permissions, audit, notify, rule_params, scheduler, errors
      domain/                 # pricing, refund, time_slots, lottery（純函式，無 I/O）
      modules/
        identity/ booking/ access/ courses/ payments/ compliance/ reporting/
          router.py service.py repository.py models.py schemas.py errors.py
    migrations/               # Alembic
    tests/ unit/ integration/ concurrency/
  frontend/src/
    api/                      # 由 OpenAPI 產生的型別與 client
    features/ identity/ booking/ access/ courses/ payments/ compliance/ reporting/
    shared/                   # 版面、錯誤處理、中文字典（狀態值→中文）
  storage/certificates/
  docker-compose.yml          # postgres(dev,test) + api + web
```

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| FR 1.1–1.8 會員、員工、身分別、權限 | modules/identity, platform/permissions | AD-10, AD-11, AD-12 |
| FR 1.9 站內通知 | identity（保存）＋各事件 Service（寫入） | AD-11 |
| FR 2.1–2.3 場地、價格、空檔 | booking, domain/pricing | AD-7, AD-4 |
| FR 2.4 預約一般時段（R1, R9, R10, R11） | booking | AD-3, AD-15, AD-7 |
| FR 2.5 待繳費逾時取消（R18） | booking＋scheduler | AD-5, AD-4 |
| FR 2.6–2.7 點交、我的預約 | booking | AD-10 |
| FR 2.8–2.11 抽籤、場地停用（期末） | booking, domain/lottery | AD-13, AD-5, AD-8 |
| FR 3.1–3.3, 3.8 票種、購票、我的票券 | access | AD-6, AD-7, AD-8 |
| FR 3.4–3.5 刷卡入離場（R4, R5, R14, R16） | access | AD-3, AD-8 |
| FR 3.6 閉館自動離場（R17） | access＋scheduler | AD-5, AD-4 |
| FR 3.7 即時在場人數 | access（查詢）；前端輪詢 5 秒 | AD-8 |
| FR 4.x 課程、候補（期末） | courses | AD-3, AD-6, AD-8, AD-5 |
| FR 5.1–5.2 模擬付款、付款查詢 | payments | AD-6, AD-2 |
| FR 5.3–5.5 取消、退費（期末） | 來源模組＋payments, domain/refund | AD-6, AD-7 |
| FR 6.1–6.3 違規、停權（期末） | compliance | AD-8, AD-5 |
| FR 6.4 營運儀表板（期末） | reporting | AD-1（唯讀例外） |
| FR 6.5 規則參數（期末） | platform/rule_params | AD-9 |
| NFR-1 併發 | 各 Service＋migration 約束 | AD-3, AD-14 |
| NFR-7 付款不可改 | payments, DB trigger | AD-6 |
| NFR-8, NFR-10 時間、可測試 | platform/clock, scheduler | AD-4, AD-5 |
| NFR-9 稽核 | platform/audit | AD-11 |

## Deferred

| 項目 | 為何可延後 |
| --- | --- |
| 前端 UI 元件庫、路由守衛細節、表單函式庫 | 不影響跨單元一致性；由前端負責人於開工時選定 |
| 期末表的欄位細節（lottery_slot_rule、lottery_draw、violation、suspension、notification） | 期中不會寫入；期末開工前依 PRD §7「另外需要保存的資料」補 migration |
| 抽籤中籤者遞補的完整狀態機、場地停用批次取消流程 | 期末功能；已被 AD-5、AD-6、AD-13 限制 |
| 營運儀表板的查詢與圖表 | 唯讀，遵守 AD-1 的 reporting 例外即可 |
| 雲端部署、CI/CD、備份、監控 | 專案為課程展示，單機 compose 足夠；若需線上展示再決定 |
| 證明文件的正式儲存（物件儲存）與掃毒 | 本機磁碟即可；超出課程範圍 |
| QR 掃描的實作（相機掃描 vs 手動輸入會員編號） | PRD 允許以輸入模擬；前端自行決定，後端只認 `member_no` |
