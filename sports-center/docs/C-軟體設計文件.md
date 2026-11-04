---
title: (c) 軟體設計文件
status: draft
created: 2026-11-01
sources:
  - _bmad-output/planning-artifacts/architecture/architecture-sports-center_SE-2026-11-01/ARCHITECTURE-SPINE.md
  - _bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/prd.md
---

# 運動中心整合管理系統 — (c) 軟體設計文件

> 本文件由架構脊柱（ARCHITECTURE-SPINE.md）整理而成，格式參考 `docs/reference/C-軟體設計文件-軟工期末-G2.pdf` 的章節結構，內容依本組系統撰寫。脊柱是設計決策的來源；兩者不一致時，以脊柱為準並回頭修正本文件。物件層級的類別圖與循序圖見 (d) 物件設計文件。

## 壹、系統架構概述

### 一、架構範式

本系統採用**模組化單體（Modular Monolith）加分層架構**：一個後端行程、一個 PostgreSQL 資料庫、一個 React 單頁應用。後端依 PRD 的六個模組切分，每個模組擁有自己的資料表，模組內部再分為 Router、Service、Repository 三層，商業計算放在無 I/O 的 Domain 純函式。

選擇單體而非微服務的理由：四人小組、單一場館、期中即要展示；而併發正確性（R9）需要跨資料表的單一資料庫交易，單體最容易做對。

| 層 | 責任 | 禁止 |
| --- | --- | --- |
| Router（API） | 驗證輸入格式、檢查角色權限、呼叫 Service、將例外轉為統一錯誤格式 | 商業規則、直接查 DB |
| Service | 商業規則、開啟與結束交易、本人資料檢查、協調 Repository 與其他模組 | 組 SQL、回傳 ORM 物件給 Router |
| Repository | 唯一存取 SQL／ORM 的層，只存取自己模組的資料表 | 商業規則判斷 |
| Domain（純函式） | 計價、時段類型、退費計算、抽籤排序、R 規則判斷 | 讀 DB、取系統時間 |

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

### 二、技術選型（已由全組決定，2026-11-01）

| 項目 | 選擇 | 版本 |
| --- | --- | --- |
| 資料庫 | PostgreSQL（需 `btree_gist`） | 18.6 |
| 後端 | Python、FastAPI、uvicorn | Python 3.12 以上、FastAPI 0.162.0、uvicorn 0.54.0 |
| ORM／migration | SQLAlchemy、Alembic、psycopg v3 | 2.1.6、1.20.1、3.3.6 |
| 驗證／序列化 | Pydantic | 2.14.2 |
| 排程計時器 | APScheduler（3.x） | 3.11.3 |
| 密碼雜湊 | argon2-cffi | 25.1.0 |
| 後端測試 | pytest | 9.2.0 |
| 前端 | React、Vite、React Router、TanStack Query | 19.3.1、8.3.5、7.18.5、5.105.0 |
| 容器 | Docker Compose（postgres＋api＋web） | — |

後端框架比較（FastAPI 對 Express）：決定採用 FastAPI，原因是組員較熟 Python、可沿用參考作品 C 的作法、OpenAPI 文件自動產生、Pydantic 與 SQLAlchemy 生態成熟。未採用的 Express 需自行補 OpenAPI 產生與 migration 工具。

## 貳、模組劃分

對應 PRD §1.4，共六個模組，加上一個唯讀的報表模組與橫切的 platform。

| 模組 | 對應 PRD | 擁有的資料表 | 可依賴的模組 |
| --- | --- | --- | --- |
| identity | 1.0 會員與身分管理 | member, staff, category_application, category_discount, notification | platform |
| booking | 2.0 場地預約與抽籤 | venue, price_rule, reservation, lottery_slot_rule, lottery_draw, lottery_entry | identity, payments, compliance |
| access | 3.0 票券與入場管理 | ticket_type, member_ticket, entry | identity, booking（僅讀 venue）, payments |
| courses | 4.0 團體課程與候補 | course, course_session, enrollment | identity, booking（僅讀 venue）, payments, compliance |
| payments | 5.0 付款與退費 | payment | 無（只認 PayableSource 協定） |
| compliance | 6.0 違規管理 | violation, suspension | identity |
| reporting | 6.0 營運儀表板 | 無（唯讀報表，可讀任何資料表） | 全部（唯讀） |
| platform | 橫切 | rule_parameter, rule_parameter_log, audit_log；另含 clock、auth、permissions、scheduler，以及 `Notifier` 協定（由 identity 實作） | 無 |

依賴方向必須無環：

```mermaid
graph TD
  reporting -.唯讀.-> booking
  reporting -.唯讀.-> access
  reporting -.唯讀.-> courses
  reporting -.唯讀.-> payments
  reporting -.唯讀.-> compliance
  booking --> compliance
  courses --> compliance
  booking --> payments
  access --> payments
  courses --> payments
  compliance --> identity
  booking --> identity
  access --> identity
  courses --> identity
  access -->|讀 venue| booking
  courses -->|讀 venue| booking
  identity --> platform
  booking --> platform
  access --> platform
  courses --> platform
  payments --> platform
  compliance --> platform
```

模組內檔案（每個模組相同）：`router.py`、`service.py`、`repository.py`、`models.py`、`schemas.py`、`errors.py`。

## 參、容器與部署

```mermaid
graph LR
  U[瀏覽器 Chrome/Edge<br/>會員 QR 頁：手機 Chrome] -->|HTTP| W[web: React SPA<br/>Vite dev / 靜態檔]
  W -->|/api/v1 + cookie<br/>即時人數每 5 秒輪詢| A[api: FastAPI<br/>uvicorn 單 worker]
  A --> DB[(PostgreSQL 18<br/>sports_dev / sports_test)]
  A --> ST[(storage/certificates 證明文件)]
  A -. 同行程 .-> T[Scheduler tick<br/>每 30 秒]
  T --> A
```

| 環境 | 用途 | 資料庫 | 開發用路由（`/api/dev/*`） |
| --- | --- | --- | --- |
| dev | 日常開發 | sports_dev | 啟用 |
| test | 自動化測試 | sports_test | 啟用 |
| demo | 期中、期末展示 | sports_demo（由 `seed-demo` 植入展示資料） | 啟用（允許 `ENABLE_DEV_TOOLS=true`），供展示時快轉時間 |
| production | 不實際部署，保留語意 | — | **必須關閉**；`ENABLE_DEV_TOOLS=true` 時拒絕啟動 |

部署假設：單機 docker compose；閉館時間不跨午夜；證明文件存本機磁碟；不使用雲端與 CI/CD。

## 肆、資料設計

### 一、資料表總覽與統計

PRD §7 的 13 張資料表為起點，加上 PRD §7「另外需要保存的資料」與架構需要的表，共 23 張。

| 範圍 | 資料表數 | 屬性總數 | 平均每表屬性數 |
| --- | --: | --: | --: |
| 全系統 | 23 | 179 | 7.8 |
| 期中需建立 | 13 | 105 | 8.1 |
| 期末新增 | 10 | 74 | 7.4 |

課程規定：至少 6 張資料表、平均每表約 6 個屬性。本設計共 23 張、平均 7.8 個屬性（含 id 與外鍵），符合規定。

| 模組 | 資料表 | 表數 | 屬性數 |
| --- | --- | --: | --: |
| 1.0 會員與身分管理 | member、staff、category_application、category_discount、notification | 5 | 38 |
| 2.0 場地預約與抽籤 | venue、price_rule、reservation、lottery_slot_rule、lottery_draw、lottery_entry | 6 | 49 |
| 3.0 票券與入場管理 | ticket_type、member_ticket、entry | 3 | 25 |
| 4.0 團體課程與候補 | course、course_session、enrollment | 3 | 22 |
| 5.0 付款與退費 | payment | 1 | 10 |
| 6.0 違規管理 | violation、suspension | 2 | 16 |
| 橫切：規則參數與稽核 | rule_parameter、rule_parameter_log、audit_log | 3 | 19 |
| **合計** | | **23** | **179** |



### 二、與 PRD §7 的差異

| 項目 | 差異 | 理由 |
| --- | --- | --- |
| Member 的「停權結束日」 | 移除，改由 `suspension` 表為唯一來源（已同步修改 PRD §7 與 §10 Q10） | 避免會員表與停權表兩處資料不一致（AD-8） |
| Enrollment 的「候補順位」 | 不存欄位，依 `(enrolled_at, id)` 推算 | 有人取消時順位自動前移，不需逐筆更新（AD-8） |
| Entry 的「在場人數」 | 不存計數，由 `exit_at IS NULL` 計算 | 避免計數與紀錄漂移（AD-8） |
| LotteryEntry 增加 `venue_type`、`draw_rank`、`draw_id` | 新增 | `venue_type` 供 R12 的唯一約束；`draw_rank` 記錄不可變的抽出順序 |
| Reservation 增加 `lottery_entry_id` | 新增 | 追蹤由中籤產生的預約，逾時時回頭把抽籤結果改為放棄 |
| Payment 增加 `idempotency_key` | 新增 | 擋雙擊重複送出（AD-6） |
| CourseSession 增加 `classroom_id`、`coach_id` | 新增 | 由課程複製，供 FR 4.2 的不重疊 EXCLUDE 約束使用 |
| LotteryDraw 增加 `released` | 新增 | 記錄抽籤時段是否轉為一般時段（R12） |
| Payment 的「來源編號」 | 多型參照，不建外鍵 | 一欄對應三張來源表；由 Service 在交易內驗證來源存在 |
| 新增 category_discount 等 10 張表 | 新增 | 對應 PRD §7「另外需要保存的資料」 |

### 三、關聯圖與屬性（含型別）

全系統外鍵關聯（不含屬性）：

```mermaid
erDiagram
  MEMBER ||--o{ CATEGORY_APPLICATION : "member_id"
  STAFF ||--o{ CATEGORY_APPLICATION : "reviewer_id"
  MEMBER ||--o{ NOTIFICATION : "member_id"
  VENUE ||--o{ PRICE_RULE : "venue_id"
  MEMBER ||--o{ RESERVATION : "member_id"
  VENUE ||--o{ RESERVATION : "venue_id"
  LOTTERY_ENTRY ||--o{ RESERVATION : "lottery_entry_id"
  VENUE ||--o{ LOTTERY_SLOT_RULE : "venue_id"
  VENUE ||--o{ LOTTERY_DRAW : "venue_id"
  MEMBER ||--o{ LOTTERY_ENTRY : "member_id"
  VENUE ||--o{ LOTTERY_ENTRY : "venue_id"
  LOTTERY_DRAW ||--o{ LOTTERY_ENTRY : "draw_id"
  VENUE ||--o{ TICKET_TYPE : "venue_id"
  MEMBER ||--o{ MEMBER_TICKET : "member_id"
  TICKET_TYPE ||--o{ MEMBER_TICKET : "ticket_type_id"
  MEMBER ||--o{ ENTRY : "member_id"
  MEMBER_TICKET ||--o{ ENTRY : "member_ticket_id"
  VENUE ||--o{ ENTRY : "venue_id"
  STAFF ||--o{ COURSE : "coach_id"
  VENUE ||--o{ COURSE : "classroom_id"
  COURSE ||--o{ COURSE_SESSION : "course_id"
  VENUE ||--o{ COURSE_SESSION : "classroom_id"
  STAFF ||--o{ COURSE_SESSION : "coach_id"
  MEMBER ||--o{ ENROLLMENT : "member_id"
  COURSE_SESSION ||--o{ ENROLLMENT : "session_id"
  MEMBER ||--o{ PAYMENT : "member_id"
  STAFF ||--o{ PAYMENT : "staff_id"
  MEMBER ||--o{ VIOLATION : "member_id"
  STAFF ||--o{ VIOLATION : "revoked_by"
  MEMBER ||--o{ SUSPENSION : "member_id"
  RULE_PARAMETER ||--o{ RULE_PARAMETER_LOG : "param_key"
  STAFF ||--o{ RULE_PARAMETER_LOG : "changed_by"
```


`payment` 與 `violation` 的 `source_type`＋`source_id` 是多型參照（指向 reservation、member_ticket 或 enrollment），無法建立外鍵，因此圖上沒有這些連線。

各模組的完整屬性如下。型別為 PostgreSQL 型別；金額一律為整數新台幣元；時間欄位為 `timestamptz`（台北時間輸入輸出），日期欄位為台北日期。

#### 1.0 會員與身分管理

```mermaid
erDiagram
  MEMBER {
    BIGINT id PK
    VARCHAR member_no UK
    VARCHAR name
    VARCHAR category
    DATE birth_date
    VARCHAR phone
    VARCHAR email UK
    TEXT password_hash
    VARCHAR status
    BOOLEAN must_change_password
    timestamptz created_at
  }
  STAFF {
    BIGINT id PK
    VARCHAR name
    VARCHAR role
    VARCHAR phone
    VARCHAR username UK
    TEXT password_hash
    VARCHAR status
    timestamptz created_at
  }
  CATEGORY_APPLICATION {
    BIGINT id PK
    BIGINT member_id FK
    VARCHAR category
    TEXT document_path
    VARCHAR status
    BIGINT reviewer_id FK
    timestamptz reviewed_at
    TEXT reject_reason
    timestamptz created_at
  }
  CATEGORY_DISCOUNT {
    BIGINT id PK
    VARCHAR category
    NUMERIC discount_rate
    DATE effective_date
  }
  NOTIFICATION {
    BIGINT id PK
    BIGINT member_id FK
    VARCHAR event_type
    TEXT content
    BOOLEAN is_read
    timestamptz created_at
  }
  MEMBER ||--o{ CATEGORY_APPLICATION : "member_id"
  STAFF ||--o{ CATEGORY_APPLICATION : "reviewer_id"
  MEMBER ||--o{ NOTIFICATION : "member_id"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **member** 會員（期中，11 欄） | id | BIGINT | PK | 主鍵 |
|  | member_no | VARCHAR(7) | UNIQUE | 會員編號，M+6 位數字，QR code 內容 |
|  | name | VARCHAR(50) |  | 姓名 |
|  | category | VARCHAR(20) |  | 身分別，預設 general |
|  | birth_date | DATE |  | 生日 |
|  | phone | VARCHAR(20) |  | 電話 |
|  | email | VARCHAR(254) | UNIQUE | Email，登入帳號 |
|  | password_hash | TEXT |  | argon2 雜湊 |
|  | status | VARCHAR(10) |  | active／disabled |
|  | must_change_password | BOOLEAN |  | 首次登入須改密碼 |
|  | created_at | TIMESTAMPTZ |  | 建立時間 |
| **staff** 員工（期中，8 欄） | id | BIGINT | PK |  |
|  | name | VARCHAR(50) |  | 姓名 |
|  | role | VARCHAR(20) |  | front_desk／coach／ops_manager／sys_admin |
|  | phone | VARCHAR(20) |  | 電話 |
|  | username | VARCHAR(50) | UNIQUE | 員工帳號 |
|  | password_hash | TEXT |  |  |
|  | status | VARCHAR(10) |  | active／disabled |
|  | created_at | TIMESTAMPTZ |  |  |
| **category_application** 身分別申請（期中，9 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | category | VARCHAR(20) |  | 申請的身分別 |
|  | document_path | TEXT |  | 證明文件相對路徑 |
|  | status | VARCHAR(10) |  | pending／approved／rejected |
|  | reviewer_id | BIGINT | FK→staff、可空 | 審核員工 |
|  | reviewed_at | TIMESTAMPTZ | 可空 |  |
|  | reject_reason | TEXT | 可空 |  |
|  | created_at | TIMESTAMPTZ |  |  |
| **category_discount** 身分別折扣（期中，4 欄） | id | BIGINT | PK |  |
|  | category | VARCHAR(20) |  | 身分別 |
|  | discount_rate | NUMERIC(3,2) |  | 折扣率，例 0.50 |
|  | effective_date | DATE |  | 生效日 |
| **notification** 站內通知（期末，6 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | event_type | VARCHAR(40) |  | 事件類型 |
|  | content | TEXT |  |  |
|  | is_read | BOOLEAN |  |  |
|  | created_at | TIMESTAMPTZ |  |  |

#### 2.0 場地預約與抽籤

```mermaid
erDiagram
  VENUE {
    BIGINT id PK
    VARCHAR name UK
    VARCHAR venue_type
    VARCHAR usage_mode
    INTEGER capacity
    TIME open_time
    TIME close_time
    VARCHAR status
  }
  PRICE_RULE {
    BIGINT id PK
    BIGINT venue_id FK
    VARCHAR time_type
    INTEGER price_per_hour
    DATE effective_date
  }
  RESERVATION {
    BIGINT id PK
    BIGINT member_id FK
    BIGINT venue_id FK
    DATE use_date
    timestamptz start_at
    timestamptz end_at
    VARCHAR status
    INTEGER amount_payable
    timestamptz payment_deadline
    VARCHAR cancel_reason
    BIGINT lottery_entry_id FK
    timestamptz created_at
  }
  LOTTERY_SLOT_RULE {
    BIGINT id PK
    BIGINT venue_id FK
    SMALLINT weekday
    SMALLINT start_hour
    SMALLINT end_hour
    DATE effective_from
  }
  LOTTERY_DRAW {
    BIGINT id PK
    BIGINT venue_id FK
    DATE use_date
    SMALLINT slot_hour
    VARCHAR seed
    timestamptz drawn_at
    BOOLEAN released
  }
  LOTTERY_ENTRY {
    BIGINT id PK
    BIGINT member_id FK
    BIGINT venue_id FK
    VARCHAR venue_type
    DATE use_date
    SMALLINT slot_hour
    timestamptz registered_at
    VARCHAR status
    VARCHAR result
    SMALLINT draw_rank
    BIGINT draw_id FK
  }
  VENUE ||--o{ PRICE_RULE : "venue_id"
  MEMBER ||--o{ RESERVATION : "member_id"
  VENUE ||--o{ RESERVATION : "venue_id"
  LOTTERY_ENTRY ||--o{ RESERVATION : "lottery_entry_id"
  VENUE ||--o{ LOTTERY_SLOT_RULE : "venue_id"
  VENUE ||--o{ LOTTERY_DRAW : "venue_id"
  MEMBER ||--o{ LOTTERY_ENTRY : "member_id"
  VENUE ||--o{ LOTTERY_ENTRY : "venue_id"
  LOTTERY_DRAW ||--o{ LOTTERY_ENTRY : "draw_id"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **venue** 場地（期中，8 欄） | id | BIGINT | PK |  |
|  | name | VARCHAR(50) | UNIQUE |  |
|  | venue_type | VARCHAR(30) |  | 場地類型，R11 計算單位 |
|  | usage_mode | VARCHAR(15) |  | reservation／entry／course |
|  | capacity | INTEGER |  | 容量 |
|  | open_time | TIME |  | 開館時間 |
|  | close_time | TIME |  | 閉館時間（不跨午夜） |
|  | status | VARCHAR(15) |  | open／maintenance／disabled |
| **price_rule** 價格規則（期中，5 欄） | id | BIGINT | PK |  |
|  | venue_id | BIGINT | FK→venue |  |
|  | time_type | VARCHAR(10) |  | weekday／holiday／night |
|  | price_per_hour | INTEGER |  | 每小時價格（元） |
|  | effective_date | DATE |  | 生效日 |
| **reservation** 場地預約（期中，12 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | venue_id | BIGINT | FK→venue |  |
|  | use_date | DATE |  | 使用日（台北） |
|  | start_at | TIMESTAMPTZ |  | 開始時間 |
|  | end_at | TIMESTAMPTZ |  | 結束時間 |
|  | status | VARCHAR(20) |  | pending_payment／confirmed／used／no_show／cancelled |
|  | amount_payable | INTEGER |  | 實付金額快照 |
|  | payment_deadline | TIMESTAMPTZ | 可空 | 繳費期限（待繳費時） |
|  | cancel_reason | VARCHAR(20) | 可空 | 取消原因 |
|  | lottery_entry_id | BIGINT | FK→lottery_entry、可空 | 由中籤產生時 |
|  | created_at | TIMESTAMPTZ |  |  |
| **lottery_slot_rule** 抽籤時段設定（期末，6 欄） | id | BIGINT | PK |  |
|  | venue_id | BIGINT | FK→venue |  |
|  | weekday | SMALLINT |  | 1–7 |
|  | start_hour | SMALLINT |  | 起（含） |
|  | end_hour | SMALLINT |  | 迄（不含） |
|  | effective_from | DATE |  | 生效起日 |
| **lottery_draw** 開獎紀錄（期末，7 欄） | id | BIGINT | PK |  |
|  | venue_id | BIGINT | FK→venue |  |
|  | use_date | DATE |  |  |
|  | slot_hour | SMALLINT |  | 時段起始小時 |
|  | seed | VARCHAR(64) |  | 亂數種子 |
|  | drawn_at | TIMESTAMPTZ |  | 開獎時間 |
|  | released | BOOLEAN |  | 無人合格或備取用完仍無人付款→轉為一般時段 |
| **lottery_entry** 抽籤登記（期末，11 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | venue_id | BIGINT | FK→venue |  |
|  | venue_type | VARCHAR(30) |  | 登記時場地類型快照，供 R12 唯一約束 |
|  | use_date | DATE |  |  |
|  | slot_hour | SMALLINT |  |  |
|  | registered_at | TIMESTAMPTZ |  |  |
|  | status | VARCHAR(12) |  | registered／cancelled |
|  | result | VARCHAR(12) | 可空 | won／waitlisted／lost／forfeited |
|  | draw_rank | SMALLINT | 可空 | 開獎抽出順序，不可變 |
|  | draw_id | BIGINT | FK→lottery_draw、可空 |  |

#### 3.0 票券與入場管理

```mermaid
erDiagram
  TICKET_TYPE {
    BIGINT id PK
    VARCHAR name
    BIGINT venue_id FK
    VARCHAR kind
    INTEGER uses
    INTEGER valid_days
    INTEGER price
    VARCHAR status
  }
  MEMBER_TICKET {
    BIGINT id PK
    BIGINT member_id FK
    BIGINT ticket_type_id FK
    INTEGER total_uses
    INTEGER remaining_uses
    DATE start_date
    DATE end_date
    VARCHAR status
    INTEGER amount_payable
    timestamptz created_at
  }
  ENTRY {
    BIGINT id PK
    BIGINT member_id FK
    BIGINT member_ticket_id FK
    BIGINT venue_id FK
    timestamptz entry_at
    timestamptz exit_at
    BOOLEAN auto_exit
  }
  VENUE ||--o{ TICKET_TYPE : "venue_id"
  MEMBER ||--o{ MEMBER_TICKET : "member_id"
  TICKET_TYPE ||--o{ MEMBER_TICKET : "ticket_type_id"
  MEMBER ||--o{ ENTRY : "member_id"
  MEMBER_TICKET ||--o{ ENTRY : "member_ticket_id"
  VENUE ||--o{ ENTRY : "venue_id"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **ticket_type** 票種（期中，8 欄） | id | BIGINT | PK |  |
|  | name | VARCHAR(50) |  |  |
|  | venue_id | BIGINT | FK→venue | 適用場地 |
|  | kind | VARCHAR(12) |  | single／punch_card／monthly |
|  | uses | INTEGER | 可空 | 次數（計次卡必填） |
|  | valid_days | INTEGER |  | 有效天數 |
|  | price | INTEGER |  | 價格（元） |
|  | status | VARCHAR(10) |  | active／inactive |
| **member_ticket** 會員票券（期中，10 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | ticket_type_id | BIGINT | FK→ticket_type |  |
|  | total_uses | INTEGER | 可空 | 月票為 NULL |
|  | remaining_uses | INTEGER | 可空 | 月票為 NULL |
|  | start_date | DATE |  | 啟用日 |
|  | end_date | DATE |  | 到期日（含） |
|  | status | VARCHAR(10) |  | active／refunded |
|  | amount_payable | INTEGER |  | 實付金額快照 |
|  | created_at | TIMESTAMPTZ |  |  |
| **entry** 入場紀錄（期中，7 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | member_ticket_id | BIGINT | FK→member_ticket |  |
|  | venue_id | BIGINT | FK→venue |  |
|  | entry_at | TIMESTAMPTZ |  |  |
|  | exit_at | TIMESTAMPTZ | 可空 | NULL＝在場 |
|  | auto_exit | BOOLEAN |  | 是否閉館自動離場 |

#### 4.0 團體課程與候補

```mermaid
erDiagram
  COURSE {
    BIGINT id PK
    VARCHAR name
    BIGINT coach_id FK
    BIGINT classroom_id FK
    INTEGER seat_limit
    INTEGER price
    TEXT description
    VARCHAR status
  }
  COURSE_SESSION {
    BIGINT id PK
    BIGINT course_id FK
    BIGINT classroom_id FK
    BIGINT coach_id FK
    DATE session_date
    timestamptz start_at
    timestamptz end_at
    VARCHAR status
  }
  ENROLLMENT {
    BIGINT id PK
    BIGINT member_id FK
    BIGINT session_id FK
    VARCHAR status
    timestamptz enrolled_at
    INTEGER amount_payable
  }
  STAFF ||--o{ COURSE : "coach_id"
  VENUE ||--o{ COURSE : "classroom_id"
  COURSE ||--o{ COURSE_SESSION : "course_id"
  VENUE ||--o{ COURSE_SESSION : "classroom_id"
  STAFF ||--o{ COURSE_SESSION : "coach_id"
  MEMBER ||--o{ ENROLLMENT : "member_id"
  COURSE_SESSION ||--o{ ENROLLMENT : "session_id"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **course** 課程（期末，8 欄） | id | BIGINT | PK |  |
|  | name | VARCHAR(100) |  |  |
|  | coach_id | BIGINT | FK→staff |  |
|  | classroom_id | BIGINT | FK→venue | 教室 |
|  | seat_limit | INTEGER |  | 名額 |
|  | price | INTEGER |  |  |
|  | description | TEXT |  |  |
|  | status | VARCHAR(10) |  | active／inactive |
| **course_session** 課程場次（期末，8 欄） | id | BIGINT | PK |  |
|  | course_id | BIGINT | FK→course |  |
|  | classroom_id | BIGINT | FK→venue | 由課程複製，供教室不重疊約束 |
|  | coach_id | BIGINT | FK→staff | 由課程複製，供教練不重疊約束 |
|  | session_date | DATE |  |  |
|  | start_at | TIMESTAMPTZ |  |  |
|  | end_at | TIMESTAMPTZ |  |  |
|  | status | VARCHAR(10) |  | open／cancelled |
| **enrollment** 課程報名（期末，6 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | session_id | BIGINT | FK→course_session |  |
|  | status | VARCHAR(12) |  | enrolled／waitlisted／cancelled／attended／absent |
|  | enrolled_at | TIMESTAMPTZ |  | 報名時間，候補順位依此推算 |
|  | amount_payable | INTEGER |  |  |

#### 5.0 付款與退費

```mermaid
erDiagram
  PAYMENT {
    BIGINT id PK
    BIGINT member_id FK
    VARCHAR source_type
    BIGINT source_id
    INTEGER amount
    VARCHAR type
    VARCHAR method
    BIGINT staff_id FK
    VARCHAR idempotency_key
    timestamptz created_at
  }
  MEMBER ||--o{ PAYMENT : "member_id"
  STAFF ||--o{ PAYMENT : "staff_id"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **payment** 付款紀錄（期中，10 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | source_type | VARCHAR(15) |  | reservation／member_ticket／enrollment |
|  | source_id | BIGINT |  | 來源編號（多型，無 FK） |
|  | amount | INTEGER |  | 金額（元，恆為正） |
|  | type | VARCHAR(10) |  | payment／refund |
|  | method | VARCHAR(12) |  | online_sim／counter |
|  | staff_id | BIGINT | FK→staff、可空 | 經手員工 |
|  | idempotency_key | VARCHAR(64) |  | 防重複送出，前端每次開啟付款畫面產生 |
|  | created_at | TIMESTAMPTZ |  |  |

#### 6.0 違規管理

```mermaid
erDiagram
  VIOLATION {
    BIGINT id PK
    BIGINT member_id FK
    VARCHAR source_type
    BIGINT source_id
    VARCHAR reason
    timestamptz created_at
    BOOLEAN revoked
    TEXT revoke_reason
    BIGINT revoked_by FK
    timestamptz revoked_at
  }
  SUSPENSION {
    BIGINT id PK
    BIGINT member_id FK
    DATE start_date
    DATE end_date
    BOOLEAN cancelled
    timestamptz created_at
  }
  MEMBER ||--o{ VIOLATION : "member_id"
  STAFF ||--o{ VIOLATION : "revoked_by"
  MEMBER ||--o{ SUSPENSION : "member_id"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **violation** 違規紀錄（期末，10 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | source_type | VARCHAR(15) |  | reservation／enrollment |
|  | source_id | BIGINT |  | 多型，無 FK |
|  | reason | VARCHAR(100) |  |  |
|  | created_at | TIMESTAMPTZ |  |  |
|  | revoked | BOOLEAN |  |  |
|  | revoke_reason | TEXT | 可空 |  |
|  | revoked_by | BIGINT | FK→staff、可空 |  |
|  | revoked_at | TIMESTAMPTZ | 可空 |  |
| **suspension** 停權紀錄（期末，6 欄） | id | BIGINT | PK |  |
|  | member_id | BIGINT | FK→member |  |
|  | start_date | DATE |  |  |
|  | end_date | DATE |  | 停權結束日（含） |
|  | cancelled | BOOLEAN |  | 撤銷違規後取消 |
|  | created_at | TIMESTAMPTZ |  |  |

#### 橫切：規則參數與稽核

```mermaid
erDiagram
  RULE_PARAMETER {
    VARCHAR param_key PK
    TEXT param_value
    VARCHAR value_type
    TEXT description
    timestamptz updated_at
  }
  RULE_PARAMETER_LOG {
    BIGINT id PK
    VARCHAR param_key FK
    TEXT old_value
    TEXT new_value
    BIGINT changed_by FK
    timestamptz changed_at
  }
  AUDIT_LOG {
    BIGINT id PK
    VARCHAR actor_type
    BIGINT actor_id
    VARCHAR action
    VARCHAR target_type
    BIGINT target_id
    JSONB detail
    timestamptz created_at
  }
  RULE_PARAMETER ||--o{ RULE_PARAMETER_LOG : "param_key"
  STAFF ||--o{ RULE_PARAMETER_LOG : "changed_by"
```

| 資料表 | 屬性 | 型別 | 鍵／可空 | 說明 |
| --- | --- | --- | --- | --- |
| **rule_parameter** 規則參數（期中，5 欄） | param_key | VARCHAR(60) | PK | 參數鍵 |
|  | param_value | TEXT |  |  |
|  | value_type | VARCHAR(10) |  | int／decimal／text |
|  | description | TEXT |  |  |
|  | updated_at | TIMESTAMPTZ |  |  |
| **rule_parameter_log** 規則參數修改紀錄（期末，6 欄） | id | BIGINT | PK |  |
|  | param_key | VARCHAR(60) | FK→rule_parameter |  |
|  | old_value | TEXT |  |  |
|  | new_value | TEXT |  |  |
|  | changed_by | BIGINT | FK→staff |  |
|  | changed_at | TIMESTAMPTZ |  |  |
| **audit_log** 稽核紀錄（期中，8 欄） | id | BIGINT | PK |  |
|  | actor_type | VARCHAR(10) |  | member／staff／system |
|  | actor_id | BIGINT | 可空 | system 時為 NULL |
|  | action | VARCHAR(50) |  |  |
|  | target_type | VARCHAR(30) |  |  |
|  | target_id | BIGINT | 可空 |  |
|  | detail | JSONB |  |  |
|  | created_at | TIMESTAMPTZ |  |  |



### 四、資料庫層級約束與索引

下列約束是併發正確性與資料一致性的根據，必須由 Alembic migration 建立，不能只在應用程式檢查。

| 資料表 | 約束 | 保證 |
| --- | --- | --- |
| reservation | `EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status IN ('pending_payment','confirmed','used'))` | R1 時段不重疊，頭尾相接不算衝突；R9 同一時段只有一人成功；已使用的預約仍占用時段 |
| reservation | `CHECK (end_at > start_at)`；`CHECK (use_date = (start_at AT TIME ZONE 'Asia/Taipei')::date)`；`CHECK (status IN (…))` | `use_date` 與開始時間不會不一致；時段整點與營業時間內由 Service 檢查 |
| course_session | `EXCLUDE USING gist (classroom_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status = 'open')`；同樣一條作用於 `coach_id` | FR 4.2 同一教室、同一教練的課程場次不重疊；課程改教練或教室時須同步更新其未來場次 |
| payment | unique `(member_id, idempotency_key)` | 雙擊送出不會重複購買會員票券或重複報名 |
| member_ticket（view） | `member_ticket_effective`：依 `status`、`remaining_uses`、`end_date` 與傳入日期算出有效／失效／已退費 | 所有 SQL 篩選共用同一套有效條件（AD-8） |
| payment | partial unique `(source_type, source_id) WHERE type = 'payment'` | 同一來源不可重複付款成功（FR 5.1） |
| payment | trigger 拒絕 UPDATE 與 DELETE；`CHECK (amount > 0)` | NFR-7 付款紀錄只能新增 |
| enrollment | partial unique `(member_id, session_id) WHERE status IN ('enrolled','waitlisted')` | 同一會員對同一場次只有一筆有效報名（FR 4.3） |
| entry | partial unique `(member_id, venue_id) WHERE exit_at IS NULL` | 已在場內不可重複入場（FR 3.4） |
| member_ticket | `CHECK (remaining_uses IS NULL OR remaining_uses >= 0)` | 次數不為負 |
| lottery_entry | partial unique `(member_id, use_date, slot_hour, venue_type) WHERE status = 'registered'` | R12 同一使用日、同一小時、同一場地類型只能登記 1 次 |
| lottery_draw | unique `(venue_id, use_date, slot_hour)` | 每個抽籤時段只開獎一次 |
| category_application | partial unique `(member_id) WHERE status = 'pending'` | FR 1.4 同時只能有一筆審核中的申請 |
| price_rule | unique `(venue_id, time_type, effective_date)` | 同場地、同時段類型、同生效日只有一筆 |
| category_discount | unique `(category, effective_date)` | 同身分別同生效日只有一筆 |
| member、staff | unique `email`／`member_no`／`username` | 帳號與會員編號唯一 |
| audit_log | trigger 拒絕 UPDATE 與 DELETE | NFR-9 稽核紀錄不可改寫 |
| 全部列舉欄位 | `CHECK (col IN (…))`，值見「陸、一致性慣例」 | 狀態值只有一套寫法 |

主要索引（唯一索引已列於上表；以下為效能與排程查詢用）：

| 資料表 | 索引 | 用途 |
| --- | --- | --- |
| reservation | `(member_id, use_date)` | R11 統計、我的場地預約 |
| reservation | `(payment_deadline) WHERE status = 'pending_payment'` | 逾時取消排程只掃待繳費列 |
| reservation | `(venue_id, use_date)` | 查詢場地空檔 |
| entry | `(venue_id) WHERE exit_at IS NULL` | 在場人數、閉館自動離場 |
| member_ticket | `(member_id, status)` | 刷卡選票、我的會員票券 |
| enrollment | `(session_id, status, enrolled_at)` | 名額計算、候補順位 |
| payment | `(member_id, created_at)`、`(source_type, source_id)` | 付款紀錄查詢、退款合計 |
| audit_log | `(target_type, target_id)` | 依對象查稽核紀錄 |

## 伍、架構決策（AD）

下列 15 條決策是跨模組一致性的契約。`[ADOPTED]` 表示 PRD 或附錄已定。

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

## 陸、一致性慣例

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

## 柒、功能與非功能需求對照

### 一、FR 對照表

欄位：模組＝實作所在模組；資料表＝主要讀寫的表；AD＝受哪些決策約束。

| FR | 功能 | 階段 | 模組 | 主要資料表 | AD |
| --- | --- | --- | --- | --- | --- |
| 1.1 | 會員註冊 | 期中 | identity | member | 10 |
| 1.2 | 登入與登出 | 期中 | identity | member, staff | 10 |
| 1.3 | 個人資料與會員 QR code | 期中 | identity | member | 8, 10 |
| 1.4 | 身分別申請 | 期中 | identity | category_application | 10 |
| 1.5 | 身分別審核 | 期中 | identity | category_application, member, audit_log | 11 |
| 1.6 | 員工帳號管理 | 期中 | identity | staff, audit_log | 10, 11 |
| 1.7 | 角色權限控管 | 期中 | platform | （permissions 對照表） | 10 |
| 1.8 | 會員資料維護 | 期中 | identity | member | 10, 11 |
| 1.9 | 站內通知 | 期末 | identity | notification | 11 |
| 2.1 | 場地維護 | 期中 | booking | venue | 1 |
| 2.2 | 價格規則與身分別折扣維護 | 期中 | booking（價格）、identity（折扣） | price_rule, category_discount, audit_log | 7, 11 |
| 2.3 | 查詢場地空檔 | 期中 | booking | venue, price_rule, reservation | 4, 7 |
| 2.4 | 預約一般時段 | 期中 | booking | reservation, member | 2, 3, 7, 15 |
| 2.5 | 待繳費逾時取消 | 期中 | booking＋scheduler | reservation | 4, 5 |
| 2.6 | 場地點交 | 期中 | booking | reservation | 4, 10 |
| 2.7 | 我的場地預約 | 期中 | booking | reservation, lottery_entry | 10 |
| 2.8 | 抽籤時段設定 | 期末 | booking | lottery_slot_rule | 1 |
| 2.9 | 抽籤登記 | 期末 | booking | lottery_entry | 3 |
| 2.10 | 自動開獎與備取遞補 | 期末 | booking＋scheduler | lottery_draw, lottery_entry, reservation | 5, 8, 13 |
| 2.11 | 場地停用時取消既有場地預約 | 期末 | booking | reservation, payment | 2, 6 |
| 3.1 | 票種維護 | 期中 | access | ticket_type | 1 |
| 3.2 | 線上購買會員票券 | 期中 | access＋payments | member_ticket, payment | 6, 7 |
| 3.3 | 櫃台售票 | 期中 | access＋payments | member_ticket, payment, audit_log | 6, 11 |
| 3.4 | 刷卡入場 | 期中 | access | entry, member_ticket, venue | 3, 8 |
| 3.5 | 刷卡離場 | 期中 | access | entry | 8 |
| 3.6 | 閉館自動離場 | 期中 | access＋scheduler | entry | 4, 5 |
| 3.7 | 即時在場人數查詢 | 期中 | access | entry, venue | 8 |
| 3.8 | 我的會員票券 | 期中 | access | member_ticket, entry | 8 |
| 4.1 | 課程維護 | 期末 | courses | course | 1 |
| 4.2 | 課程場次排定與停課 | 期末 | courses | course_session, enrollment, payment | 2, 6 |
| 4.3 | 瀏覽與報名課程 | 期末 | courses＋payments | enrollment, payment | 3, 6 |
| 4.4 | 額滿候補與候補截止 | 期末 | courses＋scheduler | enrollment | 5, 8 |
| 4.5 | 取消報名 | 期末 | courses | enrollment, payment | 6 |
| 4.6 | 候補自動遞補 | 期末 | courses | enrollment | 8 |
| 4.7 | 教練課表與報名名單 | 期末 | courses | course_session, enrollment | 10 |
| 4.8 | 課程點名 | 期末 | courses | enrollment, violation | 4 |
| 4.9 | 我的報名 | 期末 | courses | enrollment | 8 |
| 5.1 | 模擬付款 | 期中 | payments | payment | 2, 6 |
| 5.2 | 付款紀錄查詢 | 期中 | payments | payment | 10 |
| 5.3 | 取消場地預約與退費 | 期末 | booking＋payments | reservation, payment | 6, 7 |
| 5.4 | 會員票券退費 | 期末 | access＋payments | member_ticket, payment | 6, 7 |
| 5.5 | 退款紀錄 | 期末 | payments | payment | 6 |
| 6.1 | 未到場判定與記點 | 期末 | booking／courses 的排程 job 呼叫 compliance | violation, reservation, enrollment | 5 |
| 6.2 | 自動停權 | 期末 | compliance | suspension | 8 |
| 6.3 | 違規紀錄查詢與撤銷 | 期末 | compliance | violation, suspension | 8, 11 |
| 6.4 | 營運儀表板 | 期末 | reporting | （唯讀） | 1 |
| 6.5 | 規則參數設定 | 期末 | platform | rule_parameter, rule_parameter_log | 9, 11 |

### 二、NFR 對照表

| NFR | 需求 | 設計對應 | AD |
| --- | --- | --- | --- |
| NFR-1 | 併發正確性 | EXCLUDE 約束、列鎖、partial unique index | 3, 14 |
| NFR-2 | 效能（30 人 p95 < 2 秒） | 單體加索引；派生值即時計算但範圍小；期末以負載測試驗證 | 8 |
| NFR-3 | 密碼規則與雜湊 | argon2；Pydantic 驗證密碼格式 | 10 |
| NFR-4 | 瀏覽器相容 | React SPA；QR 頁面響應式 | — |
| NFR-5 | 權限於伺服器端 | `require(permission)` ＋ Service 本人檢查 | 10 |
| NFR-6 | 抽籤可重現 | SHA-256 排序純函式＋種子紀錄 | 13 |
| NFR-7 | 付款紀錄不可改 | trigger ＋ 退款合計檢查 | 6 |
| NFR-8 | 台北時間 | Clock ＋ timestamptz ＋ 台北日期 | 4 |
| NFR-9 | 可稽核 | audit_log 同交易 | 11 |
| NFR-10 | 可模擬時間 | Clock 埠 ＋ tick 排程 ＋ 開發用路由（三層關閉機制） | 4, 5 |

### 三、商業規則（R1～R18）落點

| 規則 | 落點 | 規則 | 落點 |
| --- | --- | --- | --- |
| R1 | reservation EXCLUDE 約束 | R10 | booking 預約檢查 pipeline ＋ rule_parameter |
| R2 | booking 抽籤；AD-13 | R11 | booking：鎖 member 列後統計 |
| R3 | domain/pricing | R12 | booking 抽籤；lottery_entry 唯一約束 |
| R4 | access 扣次；domain/refund（期末） | R13 | domain/pricing（折扣）；單一入口 |
| R5 | access：鎖 venue 後計數 | R14 | access 票券選用與扣次 |
| R6 | courses 候補截止；scheduler | R15 | domain/refund（期末） |
| R7 | domain/refund 與取消流程 | R16 | access：以 venue 容量判斷 |
| R8 | compliance；AD-8 | R17 | scheduler `auto_exit_at_closing` |
| R9 | AD-3 | R18 | scheduler `expire_pending_reservations` |

## 捌、延後決定事項

| 項目 | 為何可延後 |
| --- | --- |
| 前端 UI 元件庫、路由守衛細節、表單函式庫 | 不影響跨單元一致性；由前端負責人於開工時選定 |
| 期末表的欄位細節（lottery_slot_rule、lottery_draw、violation、suspension、notification） | 期中不會寫入；期末開工前依 PRD §7「另外需要保存的資料」補 migration |
| 抽籤中籤者遞補的完整狀態機、場地停用批次取消流程 | 期末功能；已被 AD-5、AD-6、AD-13 限制 |
| 營運儀表板的查詢與圖表 | 唯讀，遵守 AD-1 的 reporting 例外即可 |
| 雲端部署、CI/CD、備份、監控 | 專案為課程展示，單機 compose 足夠；若需線上展示再決定 |
| 證明文件的正式儲存（物件儲存）與掃毒 | 本機磁碟即可；超出課程範圍 |
| QR 掃描的實作（相機掃描 vs 手動輸入會員編號） | PRD 允許以輸入模擬；前端自行決定，後端只認 `member_no` |

## 玖、設計審查發現的規則缺口（已確認並納入 PRD）

審查時發現 PRD 原本未規範的三個情況，全組已於 2026-11-01 同意下列設計，並寫入 PRD 的 FR 2.3、2.4、3.4、UC-12、UC-20，以及 §10 的 Q11～Q13。

| 編號 | 缺口 | 確認的行為 | 對應 PRD |
| --- | --- | --- | --- |
| G1 | FR 2.4 沒有說已開始或已過去的時段能不能預約 | 拒絕 `start_at ≤ 現在` 的時段，錯誤碼 `SLOT_IN_PAST` | FR 2.4 條件 5、Q11 |
| G2 | FR 2.4 沒有說時段是否必須在場地開放時間內 | 拒絕超出 `open_time`～`close_time` 的時段，錯誤碼 `OUTSIDE_OPENING_HOURS` | FR 2.4 條件 2、Q12 |
| G3 | FR 3.4 沒有說閉館後或開館前能不能刷卡入場 | 拒絕，錯誤碼 `VENUE_CLOSED`；否則閉館自動離場會補出早於入場時間的離場時間 | FR 3.4、Q13 |
