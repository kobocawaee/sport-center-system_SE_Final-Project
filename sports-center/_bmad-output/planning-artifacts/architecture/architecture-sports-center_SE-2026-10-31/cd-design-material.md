---
name: (c)(d) 設計文件素材
type: architecture-companion
status: draft
created: 2026-10-31
updated: 2026-10-31
spine: ARCHITECTURE-SPINE.md
---

# (c)(d) 設計文件素材

本檔是整理 (c) 軟體設計文件、(d) 物件設計文件的素材。決策以 `ARCHITECTURE-SPINE.md` 的 AD 編號為準；本檔與骨幹衝突時，以骨幹為準。章節結構參考作品 C、D（只參考格式），內容為本系統自己的設計。

## 一、後端框架比較：FastAPI 與 Express

本組已選 FastAPI。以下是比較依據，可放進 (c) 的「技術選型」。

| 面向 | FastAPI（採用） | Express 5 |
| --- | --- | --- |
| 本專案最在意的併發正確性 | SQLAlchemy 對 `FOR UPDATE`、advisory lock、`EXCLUDE` 約束的錯誤轉換都有成熟寫法 | 要靠 Drizzle 或 Prisma；原生 SQL 鎖可用，但 ORM 對鎖與 `EXCLUDE` 的支援較弱，常要退回手寫 SQL |
| API 文件與前端型別 | 自動產生 OpenAPI，可直接匯出成 (c) 的 API 規格，也可產生前端型別 | 要另外加套件與註解才有 OpenAPI |
| 請求驗證 | Pydantic 內建 | 需另選 Zod 等 |
| 排程 | APScheduler 同進程執行 | node-cron 同進程執行，兩者差不多 |
| 前後端語言 | 兩種語言（Python、TypeScript） | 同一種語言，組員可互相支援 |
| 學習門檻 | 需要懂 Python 型別標註與依賴注入 | 概念簡單，但結構要自己規定 |
| 與參考作品 | 與作品 C、D 相同，格式好對照 | 不同 |

取捨：放棄「前後端同一種語言」的好處，換取資料庫層併發控制與自動 API 文件。若組員完全不熟 Python，這會是最大風險。

## 二、(c) 軟體設計文件章節建議

| 章節 | 內容來源 |
| --- | --- |
| 壹、系統簡介 | PRD §1；專案動機、系統特色、使用者定位 |
| 貳、一、系統架構圖 | 骨幹「系統與部署」圖，補上排程與磁碟區 |
| 貳、二、技術選型 | 骨幹 Stack 表＋本檔第一節比較 |
| 貳、三、各層說明 | 骨幹 AD-1（router／service／repository 各自的職責與禁止事項） |
| 參、資料庫設計 | 本檔第三節 ER 圖與資料表清單 |
| 肆、API 規格 | 本檔第四節端點清單，細節由 `/openapi.json` 匯出 |
| 伍、併發、交易與排程設計 | 骨幹 AD-3、AD-4、AD-5、AD-6、AD-7 |
| 陸、安全設計 | 骨幹 AD-10 |

## 三、資料庫設計

PRD §7 的 13 張表加上下列新增表，共 21 張，已超過教授要求的 6 張。

| 新增資料表 | 來源 |
| --- | --- |
| category_application 身分別申請 | FR 1.4、1.5 |
| category_discount 身分別折扣 | FR 2.2 |
| lottery_slot_rule 抽籤時段設定 | FR 2.8 |
| lottery_draw 開獎紀錄（含亂數種子） | FR 2.10、NFR-6 |
| notification 站內通知 | FR 1.9 |
| violation 違規紀錄 | FR 6.1、6.3 |
| suspension 停權紀錄 | FR 6.2 |
| rule_parameter、rule_parameter_log 規則參數與修改紀錄 | FR 6.5、NFR-9 |
| audit_log 稽核紀錄 | NFR-9 |

完整 ER 圖（含主要欄位）：

```mermaid
erDiagram
  MEMBER {
    bigint id PK
    text member_no UK
    text name
    text category "一般/長者/身障/在地居民"
    date birthday
    text phone
    text email UK
    text password_hash
    text status "啟用/停用"
    bool must_change_password
  }
  STAFF {
    bigint id PK
    text account UK
    text name
    text role "櫃台人員/教練/營運主管/系統管理員"
    text phone
    text password_hash
    text status
  }
  CATEGORY_APPLICATION {
    bigint id PK
    bigint member_id FK
    text category
    text proof_path
    text status "審核中/通過/駁回"
    bigint reviewed_by FK
    timestamptz reviewed_at
    text reject_reason
  }
  CATEGORY_DISCOUNT {
    bigint id PK
    text category
    numeric rate
    date effective_from
  }
  VENUE {
    bigint id PK
    text name
    text venue_type
    text usage_mode "預約制/入場制/課程制"
    int capacity
    time open_time
    time close_time
    text status "開放/維修中/停用"
  }
  PRICE_RULE {
    bigint id PK
    bigint venue_id FK
    text time_type "平日/假日/夜間"
    int hourly_price
    date effective_from
  }
  RESERVATION {
    bigint id PK
    bigint member_id FK
    bigint venue_id FK
    date use_date
    timestamptz start_at
    timestamptz end_at
    text status "待繳費/已確認/已使用/未到場/已取消"
    int amount_payable
    timestamptz payment_deadline
    text cancel_reason
    timestamptz created_at
  }
  LOTTERY_SLOT_RULE {
    bigint id PK
    bigint venue_id FK
    int weekday
    time start_time
    time end_time
    date effective_from
  }
  LOTTERY_DRAW {
    bigint id PK
    bigint venue_id FK
    date use_date
    int hour
    bigint seed
    timestamptz drawn_at
  }
  LOTTERY_ENTRY {
    bigint id PK
    bigint member_id FK
    bigint venue_id FK
    text venue_type
    date use_date
    int hour
    text status "已登記/已取消"
    text result "中籤/備取/未中/放棄"
    int waitlist_position
    bigint draw_id FK
    timestamptz registered_at
  }
  TICKET_TYPE {
    bigint id PK
    text name
    bigint venue_id FK
    text kind "單次票/計次卡/月票"
    int times
    int valid_days
    int price
    text status "上架/下架"
  }
  MEMBER_TICKET {
    bigint id PK
    bigint member_id FK
    bigint ticket_type_id FK
    int total_times
    int remaining_times
    date start_date
    date end_date
    text status "有效/失效/已退費"
    int amount_paid
  }
  ENTRY {
    bigint id PK
    bigint member_id FK
    bigint member_ticket_id FK
    bigint venue_id FK
    timestamptz entered_at
    timestamptz exited_at
    bool auto_exit
  }
  COURSE {
    bigint id PK
    text name
    bigint coach_id FK
    bigint room_id FK
    int seat_limit
    int price
    text description
    text status "上架/下架"
  }
  COURSE_SESSION {
    bigint id PK
    bigint course_id FK
    timestamptz start_at
    timestamptz end_at
    text status "開課/停課"
  }
  ENROLLMENT {
    bigint id PK
    bigint member_id FK
    bigint session_id FK
    text status "已報名/候補/已取消/出席/缺席"
    int waitlist_position
    timestamptz enrolled_at
    int amount_paid
  }
  PAYMENT {
    bigint id PK
    bigint member_id FK
    text source_type "場地預約/會員票券/報名"
    bigint source_id
    int amount
    text type "付款/退款"
    text method "線上模擬/櫃台現場"
    bigint staff_id FK
    timestamptz created_at
  }
  VIOLATION {
    bigint id PK
    bigint member_id FK
    text source_type
    bigint source_id
    text reason
    timestamptz created_at
    bool revoked
    text revoke_reason
    bigint revoked_by
  }
  SUSPENSION {
    bigint id PK
    bigint member_id FK
    date start_date
    date end_date
    bool cancelled
  }
  NOTIFICATION {
    bigint id PK
    bigint member_id FK
    text event_type
    text content
    timestamptz created_at
    bool is_read
  }
  AUDIT_LOG {
    bigint id PK
    text actor_type
    bigint actor_id
    text action
    text target
    jsonb detail
    timestamptz created_at
  }
  RULE_PARAMETER {
    text key PK
    text value
  }
  RULE_PARAMETER_LOG {
    bigint id PK
    text key
    text old_value
    text new_value
    bigint changed_by
    timestamptz changed_at
  }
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

重要約束（對應骨幹 AD-3、AD-5）：

| 表 | 約束 |
| --- | --- |
| reservation | `EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at,end_at) WITH &&) WHERE status IN ('待繳費','已確認')` |
| lottery_entry | 唯一部分索引 `(member_id, use_date, hour, venue_type) WHERE status='已登記'` |
| lottery_draw | 唯一 `(venue_id, use_date, hour)` |
| enrollment | 唯一部分索引 `(member_id, session_id) WHERE status IN ('已報名','候補')` |
| payment | 唯一部分索引 `(source_type, source_id) WHERE type='付款'`；禁止 UPDATE／DELETE |
| entry | 部分索引 `(venue_id) WHERE exited_at IS NULL`，加速在場人數計算 |

## 四、API 端點清單（起點）

前綴 `/api/v1`。實際以 OpenAPI 為準。「階段」沿用 PRD。

| 模組 | 方法與路徑 | 說明 | 角色 | 階段 | FR |
| --- | --- | --- | --- | --- | --- |
| identity | POST `/auth/register` | 訪客註冊 | 訪客 | 期中 | 1.1 |
| | POST `/auth/login`、`/auth/logout` | 登入登出 | 全部 | 期中 | 1.2 |
| | GET／PATCH `/me` | 個人資料與 QR 內容 | 會員 | 期中 | 1.3 |
| | POST `/category-applications`（含檔案上傳） | 申請身分別 | 會員 | 期中 | 1.4 |
| | GET `/category-applications`、POST `/{id}/approve`、`/{id}/reject` | 審核 | 櫃台 | 期中 | 1.5 |
| | CRUD `/staff` | 員工帳號 | 系統管理員 | 期中 | 1.6 |
| | GET／POST／PATCH `/members`、POST `/members/{id}/reset-password` | 會員維護、代註冊 | 櫃台 | 期中 | 1.1, 1.8 |
| | GET `/notifications`、POST `/notifications/{id}/read` | 站內通知 | 會員 | 期末 | 1.9 |
| booking | CRUD `/venues` | 場地維護 | 系統管理員 | 期中 | 2.1, 2.11 |
| | CRUD `/price-rules`、`/category-discounts` | 價格與折扣 | 營運主管 | 期中 | 2.2 |
| | GET `/venues/{id}/slots?date=` | 查詢空檔與價格 | 會員 | 期中 | 2.3 |
| | POST `/reservations`、POST `/reservations/{id}/pay`、POST `/{id}/cancel` | 預約、付款、取消 | 會員／櫃台 | 期中；取消期末 | 2.4, 5.3 |
| | GET `/reservations/me` | 我的預約 | 會員 | 期中 | 2.7 |
| | POST `/reservations/{id}/check-in` | 場地點交 | 櫃台 | 期中 | 2.6 |
| | CRUD `/lottery-slot-rules` | 抽籤時段設定 | 營運主管 | 期末 | 2.8 |
| | POST／DELETE `/lottery-entries` | 抽籤登記與取消 | 會員 | 期末 | 2.9 |
| ticketing | CRUD `/ticket-types` | 票種維護 | 營運主管 | 期中 | 3.1 |
| | POST `/member-tickets/purchase`（帶 `payment_result`）、POST `/member-tickets/counter-sale` | 線上購票、櫃台售票 | 會員／櫃台 | 期中 | 3.2, 3.3 |
| | GET `/member-tickets/me` | 我的票券 | 會員 | 期中 | 3.8 |
| | POST `/entries/scan-in`、`/entries/scan-out` | 刷卡入場／離場 | 櫃台 | 期中 | 3.4, 3.5 |
| | POST `/member-tickets/{id}/refund` | 退費 | 會員／櫃台 | 期末 | 5.4 |
| reporting | GET `/occupancy` | 即時在場人數 | 訪客 | 期中 | 3.7 |
| | GET `/dashboard?from=&to=` | 營運儀表板 | 營運主管 | 期末 | 6.4 |
| courses | CRUD `/courses`、`/course-sessions` | 課程與場次維護、停課 | 營運主管 | 期末 | 4.1, 4.2 |
| | GET `/course-sessions`、POST `/course-sessions/{id}/enrollments`（帶 `payment_result`、`waitlist`） | 瀏覽、報名 | 會員 | 期末 | 4.3, 4.4 |
| | POST `/enrollments/{id}/cancel`、GET `/enrollments/me` | 取消、我的報名 | 會員 | 期末 | 4.5, 4.9 |
| | GET `/coach/sessions`、POST `/enrollments/{id}/attendance` | 課表、點名 | 教練 | 期末 | 4.7, 4.8 |
| payments | GET `/payments`、GET `/payments/me` | 付款紀錄查詢 | 櫃台／營運主管／會員 | 期中 | 5.2 |
| compliance | GET `/violations/me`、GET `/violations`、POST `/violations/{id}/revoke` | 違規查詢與撤銷 | 會員／櫃台／營運主管 | 期末 | 6.3 |
| platform | GET／PATCH `/rule-parameters` | 規則參數 | 營運主管 | 期末 | 6.5 |
| | POST `/_test/clock`、POST `/_test/jobs/{name}/run` | 測試用 | 僅 test/dev | 期中 | NFR-10 |

## 五、(d) 物件設計文件素材

### 5.1 各模組的物件分工

每個模組都有 Router、Service、Repository、Model、Schema 五種物件。下表列各模組 Service 的主要方法，作為類別圖的起點。

| 模組 | Service | 主要方法 |
| --- | --- | --- |
| identity | `AuthService` | `register`、`login`、`change_password` |
| | `MemberService` | `get_profile`、`update_profile`、`search`、`deactivate`、`reset_password` |
| | `CategoryService` | `apply`、`approve`、`reject`、`get_discount(category, on_date)` |
| booking | `ReservationService` | `list_slots`、`create`、`pay`、`cancel`、`check_in`、`mark_no_show`、`expire_unpaid` |
| | `LotteryService` | `register`、`cancel_entry`、`draw(venue, date, hour)`、`promote_next`、`forfeit` |
| | `VenueService` | `create`、`update`、`change_status`（含 FR 2.11 取消既有預約） |
| ticketing | `TicketService` | `purchase`、`counter_sale`、`refund`、`list_mine` |
| | `EntryService` | `scan_in`、`scan_out`、`auto_exit(venue)`、`occupancy(venue)` |
| courses | `EnrollmentService` | `enroll`、`join_waitlist`、`cancel`、`promote_next`、`cutoff_refund`、`mark_attendance` |
| | `CourseService` | `create_course`、`schedule_session`、`cancel_session` |
| payments | `PaymentService` | `charge`、`refund`、`list` |
| compliance | `ViolationService` | `record`、`revoke`、`points_of(member)`、`assert_not_suspended(member)` |
| platform | `Clock`、`RuleParams`、`PricingService`、`NotificationService`、`AuditService` | `now`、`get`、`price`、`notify`、`audit` |

### 5.2 類別圖（核心服務關係）

```mermaid
classDiagram
  class ReservationService {
    +list_slots(venue, date)
    +create(member, venue, slots)
    +pay(reservation_id, result)
    +cancel(reservation_id, actor)
    +check_in(reservation_id, staff)
    +mark_no_show(reservation_id)
    +expire_unpaid()
  }
  class LotteryService {
    +register(member, venue, date, hour)
    +draw(venue, date, hour)
    +promote_next(draw)
  }
  class PaymentService {
    +charge(source, amount, method)
    +refund(source, amount)
  }
  class ViolationService {
    +assert_not_suspended(member)
    +record(member, source)
    +revoke(violation, actor, reason)
  }
  class PricingService {
    +price(items, category) int
  }
  class CategoryService {
    +get_discount(category, on_date) numeric
  }
  class RuleParams {
    +get(key)
  }
  class Clock {
    +now()
  }
  ReservationService --> PaymentService
  ReservationService --> ViolationService
  ReservationService --> PricingService
  ReservationService --> RuleParams
  ReservationService --> Clock
  LotteryService --> ReservationService
  LotteryService --> ViolationService
  PricingService --> CategoryService
  ViolationService --> Clock
```

### 5.3 循序圖：預約場地並付款（UC-12、FR 2.4、5.1）

```mermaid
sequenceDiagram
  actor M as 會員
  participant R as ReservationRouter
  participant S as ReservationService
  participant V as ViolationService
  participant P as PricingService
  participant Repo as ReservationRepository
  participant Pay as PaymentService
  participant DB as PostgreSQL
  M->>R: POST /reservations
  R->>S: create(member, venue, slots)
  S->>V: assert_not_suspended(member)
  S->>S: 檢查場地狀態、預約窗口 R10
  S->>DB: pg_advisory_xact_lock(member, date)
  S->>Repo: 計算當日已預約時數 R11
  S->>P: price(slots, category)
  S->>Repo: insert reservation(待繳費)
  Repo->>DB: INSERT（EXCLUDE 約束檢查 R1）
  DB-->>Repo: 成功或違反約束
  Repo-->>S: SlotConflict（若違反）
  S-->>R: reservation + 繳費期限
  R-->>M: 201
  M->>R: POST /reservations/{id}/pay (success)
  R->>S: pay(id, success)
  S->>Pay: charge(source, amount)
  Pay->>DB: INSERT payment（唯一索引擋重複）
  S->>DB: reservation 改為已確認
  R-->>M: 200
```

### 5.4 循序圖：刷卡入場（UC-20、FR 3.4）

```mermaid
sequenceDiagram
  actor C as 櫃台人員
  participant R as EntryRouter
  participant S as EntryService
  participant DB as PostgreSQL
  C->>R: POST /entries/scan-in (venue, member_no)
  R->>S: scan_in(venue, member_no)
  S->>DB: SELECT venue FOR UPDATE
  S->>DB: 找可用票券（月票→計次卡→單次票）
  S->>DB: SELECT member_ticket FOR UPDATE
  S->>DB: COUNT 未離場 entry
  alt 人數已達容量
    S-->>R: CapacityFull
  else 允許入場
    S->>DB: 扣次、INSERT entry
    S-->>R: 入場成功
  end
  R-->>C: 結果與原因
```

### 5.5 狀態圖

場地預約：

```mermaid
stateDiagram-v2
  [*] --> 待繳費
  待繳費 --> 已確認: 付款成功
  待繳費 --> 已取消: 逾時或會員取消
  已確認 --> 已使用: 場地點交
  已確認 --> 未到場: 結束仍未點交
  已確認 --> 已取消: 會員取消或場地停用
  已使用 --> [*]
  未到場 --> [*]
  已取消 --> [*]
```

課程報名：

```mermaid
stateDiagram-v2
  [*] --> 已報名: 付款且有名額
  [*] --> 候補: 付款且額滿
  候補 --> 已報名: 遞補
  候補 --> 已取消: 取消、停課、候補截止
  已報名 --> 已取消: 取消或停課
  已報名 --> 出席: 點名
  已報名 --> 缺席: 點名
  缺席 --> 出席: 當日更正
  出席 --> [*]
  缺席 --> [*]
  已取消 --> [*]
```

抽籤登記結果：

```mermaid
stateDiagram-v2
  [*] --> 已登記
  已登記 --> 已取消: 開獎前取消
  已登記 --> 中籤: 開獎抽中
  已登記 --> 備取: 開獎抽中備取
  已登記 --> 未中: 開獎未抽中或不合格
  備取 --> 中籤: 遞補
  備取 --> 未中: 中籤者已付款
  中籤 --> 放棄: 逾時未繳或自行取消
```

會員票券：

```mermaid
stateDiagram-v2
  [*] --> 有效: 付款成功
  有效 --> 失效: 次數用完或過期（由日期推算）
  有效 --> 已退費: 退費
```

### 5.6 與 PRD 用語的對照提醒

類別、資料表、列舉值必須沿用 PRD §2 名詞解釋的用語（例如「場地點交」「候補截止」「違規點數」），避免文件 b、c、d 用詞不一致。可請 AI 以 PRD §5.4 的方式，對 (c)(d) 做一次用詞一致性檢查，結果可作為文件 g 的素材。

## 六、執行環境（對應骨幹 AD-13）

兩種方式都使用 PostgreSQL 18，不可改用 SQLite，原因是 NFR-1 的併發控制（排他約束、`FOR UPDATE`、advisory lock）是 PostgreSQL 的功能，換資料庫行為就不同。

### 6.1 建議方式：Docker Compose

前置：安裝 Docker Desktop（Windows 家用版需先啟用 WSL2）。

```powershell
copy .env.example .env
docker compose up --build        # 啟動 db、api、web
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed   # 規則參數與示範資料
```

- 前端 `http://localhost:5173`，後端 `http://localhost:8000/docs`。
- 資料存在 Docker volume，`docker compose down -v` 會清空。

### 6.2 備用方式：不使用 Docker 的本機安裝

前置：Python 3.13、Node.js 24、PostgreSQL 18（Windows 用官方安裝程式，已包含 `btree_gist`）。

```powershell
# 1. 建立資料庫（以 postgres 超級使用者執行一次）
psql -U postgres -c "CREATE USER sports WITH PASSWORD 'sports';"
psql -U postgres -c "CREATE DATABASE sports OWNER sports;"
psql -U postgres -d sports -c "CREATE EXTENSION IF NOT EXISTS btree_gist;"

# 2. 後端
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -e .
copy ..\.env.example ..\.env     # DATABASE_URL 改指向 localhost:5432
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000

# 3. 前端（另開一個終端機）
cd frontend
npm install
npm run dev
```

### 6.3 兩種方式共通的檢查

| 檢查 | 方式 |
| --- | --- |
| 資料庫版本 | `SELECT version();` 必須是 PostgreSQL 18 |
| extension | `SELECT extname FROM pg_extension WHERE extname='btree_gist';` 必須有一列 |
| 併發測試 | `pytest tests/concurrency`，兩種環境結果都必須是成功數 = 1 |
| 排程 | 只在一個 api 實例設 `SCHEDULER_ENABLED=true` |
