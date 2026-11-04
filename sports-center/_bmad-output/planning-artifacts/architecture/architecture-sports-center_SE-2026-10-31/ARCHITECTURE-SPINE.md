---
name: 運動中心整合管理系統
type: architecture-spine
purpose: build-substrate
altitude: initiative
paradigm: 模組化單體（Modular Monolith）＋ 模組內分層（Controller → Service → Repository）
scope: 運動中心整合管理系統全系統：6 個 PRD 模組、47 項 FR、37 個 UC、18 條商業規則、10 項 NFR
status: draft
created: 2026-10-31
updated: 2026-10-31
binds: [FR 1.1-6.5, R1-R18, NFR-1-NFR-10]
sources:
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/prd.md
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/addendum.md
  - docs/project-brief.md
companions:
  - cd-design-material.md
---

# Architecture Spine — 運動中心整合管理系統

## Design Paradigm

**模組化單體**：一個後端程式、一個資料庫、一個前端，依 PRD 的 6 個模組切成 Python package。每個模組內部固定三層：Controller（router）→ Service → Repository。

| PRD 模組 | package | 擁有的資料表 |
| --- | --- | --- |
| 1.0 會員與身分管理 | `identity` | member, staff, category_application, category_discount |
| 2.0 場地預約與抽籤 | `booking` | venue, price_rule, reservation, lottery_slot_rule, lottery_entry, lottery_draw |
| 3.0 票券與入場管理 | `ticketing` | ticket_type, member_ticket, entry |
| 4.0 團體課程與候補 | `courses` | course, course_session, enrollment |
| 5.0 付款與退費 | `payments` | payment |
| 6.0 違規管理與儀表板 | `compliance`、`reporting` | violation, suspension（compliance）；無（reporting） |
| 跨模組共用 | `platform` | notification, audit_log, rule_parameter, rule_parameter_log |

## Invariants & Rules

```mermaid
graph TD
  R[router] --> S[service]
  S --> P[repository]
  P --> M[(models / DB)]
  subgraph 模組依賴方向
    reporting -.唯讀.-> booking & ticketing & courses & payments & compliance
    booking --> payments
    ticketing --> payments
    courses --> payments
    booking --> compliance
    courses --> compliance
    booking --> identity
    ticketing --> identity
    courses --> identity
    compliance --> identity
    payments --> platform
    identity --> platform
    compliance --> platform
  end
```

### AD-1 — 分層與模組邊界 [ADOPTED]

- **Binds:** all
- **Prevents:** 商業邏輯散在 router 或 repository；模組互相讀寫對方的資料表，造成規則重複或不一致
- **Rule:**
  1. router 只做：解析請求、驗證 schema、權限檢查、呼叫一個 service 方法、回傳。不寫查詢、不寫規則。
  2. service 擁有商業規則與交易邊界。repository 只做資料存取，不含規則、不呼叫其他 repository。
  3. 模組只能呼叫其他模組的 **service**（見上圖箭頭方向，不可反向、不可循環）。不可 import 其他模組的 repository 或 model 來寫入。
  4. 例外：`reporting` 只能以唯讀查詢讀取其他模組的資料表，不可寫入，也不可被其他模組 import。

### AD-2 — 狀態只能由擁有者改變

- **Binds:** Reservation, Enrollment, MemberTicket, LotteryEntry, Member（停用）, CourseSession（FR 2.5, 2.10, 4.5, 4.6, 5.3, 5.4, 6.1）
- **Prevents:** 兩個功能各自 `UPDATE ... SET status`，繞過規則（例如逾時取消沒觸發抽籤遞補）
- **Rule:** 每個有狀態的實體，只有擁有它的模組 service 提供「狀態轉換方法」（例如 `cancel_reservation(reason)`、`mark_no_show()`）。其他模組、排程、router 都呼叫這些方法，不直接改欄位。每個轉換方法自己檢查「從哪個狀態可以轉到哪個狀態」，違反則拋 `InvalidStateTransition`。

### AD-3 — 併發正確性由資料庫保證（R9、NFR-1）[ADOPTED]

- **Binds:** FR 2.4, 2.10, 3.4, 4.3, 4.6, 5.1；R1, R5, R9, R11, R12
- **Prevents:** 只在程式裡「先查再寫」，100 人同時搶時出現重複預約、超額報名、超過容量的在場人數
- **Rule:** 下表的每一項都必須實作，且各有一個併發測試（100 個請求）。

| 情境 | 機制 |
| --- | --- |
| 場地時段不重疊（R1） | `reservation` 加 `EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at, end_at) WITH &&) WHERE (status IN ('待繳費','已確認'))`；需要 `btree_gist` extension。違反時轉成 `SlotConflict` |
| 每日上限（R11） | 建立前先取 `pg_advisory_xact_lock(member_id, use_date)`，再計算已有時數 |
| 抽籤登記只能 1 筆（R12） | `lottery_entry` 有 `venue_type` 欄位，加唯一部分索引 `(member_id, use_date, hour, venue_type) WHERE status='已登記'` |
| 在場人數（R5、R16） | 刷卡入場交易內先 `SELECT ... FROM venue WHERE id=? FOR UPDATE`，再計算未離場的 `entry` 筆數 |
| 課程名額（R9、FR 4.3） | 交易內先鎖 `course_session` 該列 `FOR UPDATE`，計算名額，再建立報名與付款紀錄 |
| 抽籤開獎與遞補 | 以 `lottery_draw` 唯一鍵 `(venue_id, use_date, hour)` 保證每個抽籤時段只開獎一次；遞補時鎖該列 |
| 重複付款（FR 5.1） | `payment` 加唯一部分索引 `(source_type, source_id) WHERE type='付款'` |

- 鎖定順序固定為：**場地／課程場次／開獎列 → 會員 → 會員票券／報名／場地預約**，避免死結。
- 預設隔離等級 READ COMMITTED，不使用 SERIALIZABLE。

### AD-4 — 交易邊界

- **Binds:** all
- **Prevents:** 一個業務動作寫到一半失敗，留下半套資料（例如扣了次數卻沒有入場紀錄、付款了卻沒有報名）
- **Rule:** 每個 HTTP 請求用一個 SQLAlchemy `Session`（同步，psycopg 3），由 FastAPI dependency 開啟，請求成功時 commit、發生例外時 rollback。service 與 repository **不可自行 commit**。排程工作同理：每次執行用一個交易。通知與稽核紀錄寫在同一個交易內。

### AD-5 — 付款模式（FR 5.1、4.3、3.2）

- **Binds:** FR 3.2, 3.3, 4.3, 4.4, 5.1, 5.3-5.5；NFR-7
- **Prevents:** 付款成功但來源沒建立、付款失敗卻扣款、退款超過付款、付款紀錄被改
- **Rule:**
  1. `payments` 只提供 `charge(...)`、`refund(...)`、查詢。它不 import 任何其他模組；由來源模組的 service 在**自己的交易內**呼叫它。
  2. 場地預約：先建立「待繳費」，再由 `POST /reservations/{id}/pay` 付款。
  3. 會員票券與報名：購買／報名的 API 帶 `payment_result`（`success` 或 `fail`）；只有 `success` 時，在同一交易內建立來源並呼叫 `charge`。`fail` 時什麼都不寫。
  4. `payment` 表只新增，不 UPDATE、不 DELETE（資料庫層以權限或 trigger 擋下）。退款是新增一筆 `type='退款'`，且同一來源退款合計不得超過付款合計，於同一交易內檢查。

### AD-6 — 時間只能從 Clock 取得（NFR-8、NFR-10）

- **Binds:** R2, R6, R7, R8, R10, R12, R14, R17, R18；所有排程
- **Prevents:** 程式裡直接呼叫 `datetime.now()`，導致時間規則無法用固定時間測試；時區混亂
- **Rule:**
  1. 全專案只有 `platform/clock.py` 可以讀系統時間；其他地方一律注入 `Clock`。
  2. 資料庫時間欄位用 `timestamptz`，內部儲存 UTC；所有「某一天」「幾點」的商業判斷一律轉成 `Asia/Taipei` 後計算（使用日、閉館時間、跨日邊界）。
  3. `APP_ENV` 為 `test` 或 `dev` 時，開放 `/api/v1/_test/clock`（設定、前進時間）與 `/api/v1/_test/jobs/{name}/run`（立即執行某個排程）；`prod` 時這些路由不存在。

### AD-7 — 排程工作

- **Binds:** FR 2.5, 2.10, 3.6, 4.4, 6.1；R2, R6, R12, R17, R18
- **Prevents:** 排程與 API 對同一筆資料各算各的；排程重複執行造成重複退款、重複記點
- **Rule:**
  1. 用 APScheduler 3.x 在 `api` 容器內執行，只啟動 1 個實例（`SCHEDULER_ENABLED=true` 只設在一個容器）。
  2. 每個工作是 `def job(session, clock)` 的一般函式，每分鐘輪詢「資料庫現況」找出該處理的資料，**不靠記憶體裡的計時器**。因此重啟、補跑都安全，且必須具備冪等性（已處理過的資料不會再被選中）。
  3. 工作清單與各自呼叫的 service：`payment_timeout`（FR 2.5）、`lottery_draw`（FR 2.10）、`auto_exit`（FR 3.6）、`no_show_sweep`（FR 6.1）、`waitlist_cutoff_refund`（FR 4.4）。
  4. 會員票券到期與停權結束都由日期推算，不建立排程（PRD 已決議）。

### AD-8 — 規則數值集中管理（R4、R6、R7、R8、R10、R11、R12、R18）

- **Binds:** FR 6.5；上述所有規則
- **Prevents:** 同一個數字（例如 2 小時、14 天）散落多處，之後調整時漏改，或期中與期末行為不一致
- **Rule:** 所有可調的規則數值只存放在 `rule_parameter` 表，只能經由 `RuleParams` service 讀取，程式碼裡不得出現這些數字的字面值。期中以 seed 資料填入 PRD §3 的預設值，不提供修改畫面；期末加上 FR 6.5 的畫面與 `rule_parameter_log`。

### AD-9 — 單一計價函式（R3、R13、FR 2.2）

- **Binds:** FR 2.2, 2.3, 2.4, 3.2, 3.3, 4.3
- **Prevents:** 空檔畫面顯示的價格與實際扣款不同；四捨五入方式不一致
- **Rule:** 金額一律用整數（新台幣元）。實付金額 = 各項目價格 × 身分別折扣，加總後**只四捨五入一次**（四捨五入到整數）。計算只能經過 `platform/pricing.py` 的函式；「顯示價格」與「建立交易」呼叫同一個函式。折扣率由 `identity` 提供，價格規則由 `booking` 提供。

### AD-10 — 身分驗證與授權（NFR-3、NFR-5）

- **Binds:** FR 1.2, 1.7；NFR-3, NFR-5, NFR-9
- **Prevents:** 只靠前端隱藏按鈕；會員讀到別人的資料；停用帳號仍能用舊 token
- **Rule:**
  1. 登入後發 JWT，單一短效 token（約 8 小時），不做 refresh，放在 `httpOnly` cookie。token **只含** `sub` 與 `typ`（member／staff），不含角色或狀態。密碼用 argon2id。
  2. **每次請求**，身分驗證 dependency 都從資料庫重新讀取該帳號的**狀態與角色**，以資料庫為準，不採信 token 內的任何權限資訊。帳號停用、角色變更因此立即生效（FR 1.6、NFR-5）。
  3. 每個 router 方法都要宣告所需角色（FR 1.7 權限表），以 FastAPI dependency 對照步驟 2 取得的角色檢查；沒有宣告的路由視為測試失敗。
  4. 「只能存取本人資料」由 service 以 `current_user.id` 過濾，不接受前端傳來的 member_id。
  5. 必須有整合測試：停用帳號後，用舊 token 呼叫任何 API 都被拒絕；變更角色後，用舊 token 立即套用新權限。

### AD-11 — 通知與稽核

- **Binds:** FR 1.9；NFR-9
- **Prevents:** 事件發生了卻沒通知；重要操作沒留下是誰做的
- **Rule:** 通知（站內）與稽核紀錄只能透過 `platform.notify(...)`、`platform.audit(...)` 寫入，且必須與觸發它的業務動作在同一個交易內。稽核範圍以 NFR-9 列出的操作為準。

### AD-12 — 唯讀統計不影響交易

- **Binds:** FR 3.7, 6.4
- **Prevents:** 儀表板查詢拖慢刷卡入場，或統計數字與明細不一致
- **Rule:** `reporting` 的統計一律即時由明細表計算（營收 = 付款 − 退款），不另存統計表。即時在場人數由前端每 5 秒輪詢（滿足 FR 3.7 的 10 秒），不使用 WebSocket；營運儀表板（FR 6.4）的即時在場人數沿用同一個輪詢機制與同一支 API。

### AD-13 — 執行環境：兩種方式，都用 PostgreSQL

- **Binds:** all；NFR-1, NFR-10
- **Prevents:** 組員環境不同（尤其資料庫不同），導致併發控制在某些電腦上正常、某些電腦上失效；設定散落各處
- **Rule:**
  1. 支援兩種執行方式，**資料庫一律是 PostgreSQL 18，且需啟用 `btree_gist`**。任何環境、任何測試都**不可使用 SQLite** 或其他資料庫。
  2. **建議方式：Docker Compose**（`db`、`api`、`web` 三個服務），一個指令啟動。
  3. **備用方式：本機安裝**。安裝 PostgreSQL 18 → 建立資料庫與帳號 → 啟用 `btree_gist` → 後端與前端各自啟動。步驟見 companion 第六節。
  4. 兩種方式使用同一份 Alembic migration、同一組環境變數（`APP_ENV`、`DATABASE_URL`、`JWT_SECRET`、`SCHEDULER_ENABLED`）與同一份 `.env.example`；程式碼不得出現「是否在 Docker」的分支。
  5. 兩種方式都必須能跑完整的測試（含 100 併發測試）。測試開始前用 migration 建庫，確認 `btree_gist` 已啟用，否則直接失敗並顯示原因。

## Consistency Conventions

| Concern | Convention |
| --- | --- |
| Naming | 資料表單數 snake_case（`member_ticket`）；Python 檔與函式 snake_case，類別 PascalCase；API 路徑複數 kebab-case（`/api/v1/member-tickets`）；JSON 欄位 snake_case；列舉值存中文原值（與 PRD 狀態名稱一致，例如 `待繳費`） |
| Data & formats | 主鍵為 `bigint generated always as identity`；會員另有顯示用 `member_no`（掃描內容）；日期時間 ISO 8601 含時區；金額整數；所有列表 API 支援 `?page=&page_size=`；錯誤回應固定 `{code, message, details}`，`code` 為英文穩定值（如 `SLOT_CONFLICT`），`message` 為繁體中文 |
| State & cross-cutting | 只用 AD-2 的轉換方法改狀態；領域錯誤為自訂例外，由單一 exception handler 轉成 HTTP 狀態碼；設定來自環境變數（`APP_ENV`、`DATABASE_URL`、`JWT_SECRET`、`SCHEDULER_ENABLED`）；日誌用 Python `logging` 的 JSON 格式，不印密碼與 token |
| Database | 所有結構變更都走 Alembic migration，不手動改資料庫；資料表只停用不刪除（會員、員工、場地、課程、票種）；外鍵一律建立；需要 `btree_gist` extension |
| Frontend | 依功能分資料夾，對應後端模組；API 型別由 FastAPI 的 OpenAPI 用 `openapi-typescript` 產生，不手寫；前端不實作任何商業規則，只呈現與送出；伺服器資料用 TanStack Query 管理 |
| Testing | pytest 對真實 PostgreSQL（Compose 內），不用 SQLite；時間相關測試用 AD-6 的 Clock；併發測試以 100 個並行請求驗證成功數 = 1；每條 R1–R18 至少一個測試，測試名稱含規則編號（如 `test_r11_...`） |

## Stack

| Name | Version |
| --- | --- |
| Python | 3.13（Docker image `python:3.13-slim`） |
| FastAPI | 0.162.0 |
| Uvicorn | 0.54.0 |
| Pydantic | 2.14.2 |
| SQLAlchemy | 2.1.6 |
| psycopg | 3.3.6 |
| Alembic | 1.20.1 |
| APScheduler | 3.11.3 |
| PyJWT | 2.15.1 |
| argon2-cffi | 25.1.0 |
| PostgreSQL | 18（目前 18.6） |
| Node.js | 24（LTS） |
| React | 19.3.1 |
| Vite | 8.3.5 |
| TypeScript | 7.0.2 |
| TanStack Query | 5.105.0 |
| React Router | 8.5.1 |
| qrcode.react | 4.2.0 |
| openapi-typescript | 7.13.0 |
| pytest | 9.2.0 |
| httpx | 0.28.1 |
| Vitest | 5.0.5 |
| Playwright | 1.64.1 |
| Docker Compose | 本機（services：db、api、web）；建議方式，見 AD-13 |

## Structural Seed

**系統與部署（本機 Docker Compose）**

```mermaid
graph LR
  U[瀏覽器<br/>Chrome / Edge] -->|HTTPS 本機| W[web<br/>React 靜態檔 / Vite]
  W -->|REST /api/v1<br/>JWT cookie| A[api<br/>FastAPI + APScheduler<br/>單一實例]
  A -->|SQLAlchemy / psycopg| D[(db<br/>PostgreSQL 18)]
  A --> F[/uploads 磁碟區<br/>身分別證明文件/]
```

**核心實體關係（只列名稱與關係；欄位見 PRD §7 與 companion）**

```mermaid
erDiagram
  MEMBER ||--o{ CATEGORY_APPLICATION : applies
  MEMBER ||--o{ RESERVATION : books
  MEMBER ||--o{ LOTTERY_ENTRY : registers
  MEMBER ||--o{ MEMBER_TICKET : owns
  MEMBER ||--o{ ENTRY : enters
  MEMBER ||--o{ ENROLLMENT : enrolls
  MEMBER ||--o{ PAYMENT : pays
  MEMBER ||--o{ VIOLATION : incurs
  MEMBER ||--o{ SUSPENSION : suffers
  MEMBER ||--o{ NOTIFICATION : receives
  STAFF ||--o{ COURSE : teaches
  VENUE ||--o{ PRICE_RULE : prices
  VENUE ||--o{ RESERVATION : hosts
  VENUE ||--o{ LOTTERY_SLOT_RULE : configures
  VENUE ||--o{ LOTTERY_ENTRY : targets
  VENUE ||--o{ ENTRY : admits
  VENUE ||--o{ COURSE : "room of"
  LOTTERY_DRAW ||--o{ LOTTERY_ENTRY : decides
  TICKET_TYPE ||--o{ MEMBER_TICKET : instantiates
  MEMBER_TICKET ||--o{ ENTRY : consumed_by
  COURSE ||--o{ COURSE_SESSION : schedules
  COURSE_SESSION ||--o{ ENROLLMENT : has
```

`payment`、`violation` 以 `(source_type, source_id)` 指向 reservation／member_ticket／enrollment，是刻意的多型關聯，不建外鍵，由 service 保證存在。

```text
sports-center/
  compose.yaml
  backend/
    pyproject.toml
    alembic/                 # migration
    app/
      main.py                # 組裝 router、啟動排程
      platform/              # clock, config, db, auth, errors, audit, notify, pricing, rule_params, scheduler
      identity/  booking/  ticketing/  courses/  payments/  compliance/  reporting/
        router.py  service.py  repository.py  models.py  schemas.py  jobs.py(如有)
    tests/                   # 與 app 同結構；含 concurrency/
  frontend/
    src/
      features/<module>/     # 與後端模組同名
      shared/                # api client（產生）、元件、hooks
  uploads/                   # 本機磁碟區，不進版本控制
```

## Capability → Architecture Map

| Capability / Area | Lives in | Governed by |
| --- | --- | --- |
| FR 1.1–1.8 會員、員工、身分別、權限 | `identity` | AD-1, AD-10, AD-11 |
| FR 1.9 站內通知 | `platform` | AD-11 |
| FR 2.1–2.7 場地、價格、一般時段預約、點交 | `booking` | AD-2, AD-3, AD-9, AD-6 |
| FR 2.8–2.11 抽籤、場地停用取消 | `booking`（lottery 子套件） | AD-3, AD-7, AD-2 |
| FR 3.1–3.8 票種、購票、入場、離場 | `ticketing` | AD-3, AD-5, AD-7 |
| FR 4.1–4.9 課程、報名、候補、點名 | `courses` | AD-3, AD-5, AD-7 |
| FR 5.1–5.5 付款與退款 | `payments` | AD-5 |
| FR 6.1–6.3 違規與停權 | `compliance` | AD-2, AD-7, AD-6 |
| FR 6.4 儀表板、FR 3.7 在場人數 | `reporting` | AD-1(例外), AD-12 |
| FR 6.5 規則參數 | `platform` | AD-8 |
| NFR-1 併發 | 各模組 repository／service | AD-3 |
| NFR-2 效能 | api、db | 連線池 20＋溢出 20；Deferred 中的索引調校 |
| NFR-6 開獎可重現 | `booking.lottery` | `lottery_draw.seed`；`random.Random(seed)`，登記名單依登記編號排序後抽取 |
| NFR-8, NFR-10 時間 | `platform/clock.py` | AD-6 |

## Deferred

- **索引與查詢調校**：先照 AD-3 建必要的約束與索引，效能調校待期末 NFR-2 負載測試後再做。
- **資料表的完整欄位型別、約束細節**：由 (c) 的 ER 圖與 Alembic migration 決定，PRD §7 欄位為起點。
- **API 路徑與請求格式的完整清單**：由實作時的 OpenAPI 為準，(c) 文件從 OpenAPI 匯出。
- **前端頁面清單與導覽**：待 `bmad-ux` 的設計產出後決定。
- **上傳檔案的病毒掃描、雲端儲存**：不在課程範圍。
- **CI/CD 與雲端部署**：課程以本機 Docker Compose 展示；若之後要上雲再另開一輪。
- **token 更新（refresh）機制**：已決定不做；單一 token 約 8 小時，到期重新登入。
