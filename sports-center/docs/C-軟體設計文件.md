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

本系統採用**模組化單體（Modular Monolith）加分層架構**：一個後端行程、一個 PostgreSQL 資料庫、一個 React 單頁應用。後端依需求文件的六個模組切分，每個模組擁有自己的資料表，模組內部再分為 Router、Service、Repository 三層，商業計算放在無 I/O 的 Domain 純函式。

選擇單體而非微服務的理由：四人小組、單一運動中心、開發時程短；而並行正確性（R8）需要跨資料表的單一資料庫交易，單體最容易做對。

| 層 | 責任 | 禁止 |
| --- | --- | --- |
| Router（API） | 驗證輸入格式、檢查角色權限、呼叫 Service、將例外轉為統一錯誤格式 | 商業規則、直接查 DB |
| Service | 商業規則、開啟與結束交易、本人資料檢查、協調 Repository 與其他模組 | 組 SQL、回傳 ORM 物件給 Router |
| Repository | 唯一存取 SQL／ORM 的層，只存取自己模組的資料表 | 商業規則判斷 |
| Domain（純函式） | 計價、時段類型、退費計算、R 規則判斷 | 讀 DB、取系統時間 |

```mermaid
graph TD
  FE[React SPA] -->|REST /api/v1| R[Router]
  SCH[Scheduler tick] --> S
  R --> S[Service]
  S --> D[Domain 純函式]
  S --> REPO[Repository]
  S -->|公開 Service 介面| S2[其他模組 Service]
  S --> P[Platform: clock・rule_params・notify・auth]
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

對應需求文件「壹、四（一）」，共六個模組，加上一個唯讀的報表模組與橫切的 platform。

| 模組 | 對應需求 | 擁有的資料表 | 可依賴的模組 |
| --- | --- | --- | --- |
| identity | 1.0 會員與身分管理 | member, staff, category_application, category_discount, notification | platform |
| booking | 2.0 場地預約 | venue, price_rule, reservation | identity, payments, compliance |
| access | 3.0 票券與入場管理 | ticket_type, member_ticket, entry | identity, booking（僅讀 venue）, payments |
| courses | 4.0 團體課程與候補 | course, course_session, enrollment | identity, booking（僅讀 venue）, payments, compliance |
| payments | 5.0 付款與退費 | payment | 無（只認 PayableSource 協定） |
| compliance | 6.0 違規管理 | violation, suspension | identity |
| reporting | 6.0 營運儀表板 | 無（唯讀報表，可讀任何資料表） | 全部（唯讀） |
| platform | 橫切 | rule_parameter, rule_parameter_log；另含 clock、auth、permissions、scheduler，以及 `Notifier` 協定（由 identity 實作） | 無 |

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
| demo | 課堂展示 | sports_demo（由 `seed-demo` 植入展示資料） | 啟用（允許 `ENABLE_DEV_TOOLS=true`），供展示時快轉時間 |
| production | 不實際部署，保留語意 | — | **必須關閉**；`ENABLE_DEV_TOOLS=true` 時拒絕啟動 |

部署假設：單機 docker compose；閉館時間不跨午夜；證明文件存本機磁碟；不使用雲端與 CI/CD。

## 肆、資料庫約束與索引

本系統共 19 張資料表，各表的欄位、型別與實體關聯圖見 (b) 軟體需求分析文件「參、五、實體關聯圖」。本章說明資料庫層級的約束與索引。

下列約束是並行正確性與資料一致性的根據，必須由 Alembic migration 建立，不能只在應用程式檢查。

| 資料表 | 約束 | 保證 |
| --- | --- | --- |
| reservation | `EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status IN ('pending_payment','confirmed','in_use','completed'))` | R1 時段不重疊，頭尾相接不算衝突；R8 同一時段只有一人成功；使用中與已完成的預約仍占用時段 |
| reservation | `CHECK (end_at > start_at)`；`CHECK (use_date = (start_at AT TIME ZONE 'Asia/Taipei')::date)`；`CHECK (status IN (…))` | `use_date` 與開始時間不會不一致；時段整點與營業時間內由 Service 檢查 |
| course_session | `EXCLUDE USING gist (classroom_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status = 'open')`；同樣一條作用於 `coach_id` | FR 4.2 同一教室、同一教練的課程場次不重疊；課程改教練或教室時須同步更新其未來場次，有衝突時整筆拒絕；場次須落在教室開閉館時間內由 Service 檢查 |
| payment | partial unique `(member_id, idempotency_key) WHERE idempotency_key IS NOT NULL` | 雙擊送出不會重複購買會員票券或重複報名 |
| payment | `CHECK ((type = 'payment') = (idempotency_key IS NOT NULL))` | 付款必填防重複識別碼，退款為 NULL |
| payment | `CHECK (type <> 'payment' OR method <> 'counter' OR staff_id IS NOT NULL)` | 櫃台付款必須記錄經手員工（FR 3.3） |
| member_ticket（view） | `member_ticket_effective`：依 `status`、`remaining_uses`、`end_date` 與傳入日期算出有效／失效／已退費 | 所有 SQL 篩選共用同一套有效條件（AD-8） |
| payment | partial unique `(source_type, source_id) WHERE type = 'payment'` | 同一來源不可重複付款成功（FR 5.1） |
| payment | trigger 拒絕 UPDATE 與 DELETE；`CHECK (amount > 0)` | NFR-7 付款紀錄只能新增 |
| rule_parameter_log | trigger 拒絕 UPDATE 與 DELETE | NFR-9 規則參數修改紀錄不可改寫 |
| enrollment | partial unique `(member_id, session_id) WHERE status IN ('enrolled','waitlisted','pending_payment')` | 同一會員對同一場次只有一筆有效報名（FR 4.3） |
| violation | partial unique `(source_type, source_id) WHERE revoked = false` | 同一來源同時只有一筆未撤銷的違規紀錄（FR 6.1） |
| violation | `CHECK ((revoked AND revoke_reason IS NOT NULL AND revoked_by IS NOT NULL AND revoked_at IS NOT NULL) OR (NOT revoked AND revoke_reason IS NULL AND revoked_by IS NULL AND revoked_at IS NULL))` | 撤銷原因、撤銷員工、撤銷時間與 `revoked` 一致（FR 6.3） |
| entry | partial unique `(member_id, venue_id) WHERE exit_at IS NULL` | 已在場內不可重複入場（FR 3.4） |
| member_ticket | `CHECK (remaining_uses IS NULL OR remaining_uses >= 0)` | 次數不為負 |
| ticket_type | `CHECK ((kind = 'punch_card' AND uses IS NOT NULL) OR (kind <> 'punch_card' AND uses IS NULL))` | 只有計次卡記錄次數 |
| category_application | partial unique `(member_id) WHERE status = 'pending'` | FR 1.4 同時只能有一筆審核中的申請 |
| price_rule | unique `(venue_id, time_type, effective_date)` | 同場地、同時段類型、同生效日只有一筆 |
| category_discount | unique `(category, effective_date)` | 同身分別同生效日只有一筆 |
| member、staff | unique `email`／`member_no`／`username` | 帳號與會員編號唯一 |
| 全部列舉欄位 | `CHECK (col IN (…))`，值見「陸、一致性慣例」 | 狀態值只有一套寫法 |

主要索引（唯一索引已列於上表；以下為效能與排程查詢用）：

| 資料表 | 索引 | 用途 |
| --- | --- | --- |
| reservation | `(member_id, use_date)` | R10 統計、查詢場地預約紀錄 |
| reservation | `(payment_deadline) WHERE status = 'pending_payment'` | 逾時取消排程只掃待繳費列 |
| reservation | `(venue_id, use_date)` | 查詢場地空檔 |
| entry | `(venue_id) WHERE exit_at IS NULL` | 在場人數、閉館自動離場 |
| member_ticket | `(member_id, status)` | 刷卡選票、查詢會員票券與入場紀錄 |
| enrollment | `(session_id, status, enrolled_at)` | 名額計算、候補順位 |
| enrollment | `(payment_deadline) WHERE status = 'pending_payment'` | 逾期取消排程只掃待繳費列 |
| payment | `(member_id, created_at)`、`(source_type, source_id)` | 付款紀錄查詢、退款合計 |

## 伍、架構決策（AD）

下列 14 條決策是跨模組一致性的契約。

### AD-1 — 模組擁有資料，跨模組只走公開 Service

- **適用範圍：** 全部模組
- **避免的問題：** 兩個模組各自寫同一張表、繞過規則直接改別人的狀態（例如 courses 直接 UPDATE payment）。
- **規則：** 每張表只有一個擁有模組，只有該模組的 Repository 可以 INSERT／UPDATE／DELETE。其他模組要改資料，必須呼叫擁有模組 `service` 的公開函式（模組 `__init__.py` 匯出者）。唯讀跨模組查詢可走對方的公開查詢函式；僅 `reporting` 可直接 JOIN 多模組的表。

### AD-2 — 一個請求一個交易，副作用同交易

- **適用範圍：** FR 2.4, 3.2, 3.4, 4.3, 5.1, 5.3, 5.4, NFR-1, NFR-9
- **避免的問題：** 付款成功但來源狀態沒更新；名額已滿卻已扣款；操作成功但沒有留下經手人員。
- **規則：** Service 的每個公開寫入函式在單一資料庫交易內完成全部變更，包括：來源狀態、Payment、notification、違規紀錄。Router 與 Repository 不得 commit。排程對每個待處理項目各開一個交易，單一項目失敗不影響其他項目。隔離等級維持 PostgreSQL 預設 READ COMMITTED，正確性靠 AD-3 的顯式鎖與約束，不依賴 SERIALIZABLE。**跨模組呼叫規則：** 凡是會被其他模組在寫入流程中呼叫的公開 Service 函式，第一個參數一律是呼叫者的 `uow`，函式內不得自行開新交易；只有直接由 Router 或排程呼叫的入口函式才開交易。這避免同一請求占用兩條連線造成鎖等待死結。

### AD-3 — 並行正確性由資料庫保證（R8／NFR-1）

- **適用範圍：** FR 2.4, 3.4, 4.3, 5.1, R1, R8, R10, R4, R14, NFR-1
- **避免的問題：** 「先查再寫」的競態：重疊預約、超額報名、在場人數超過容量、重複付款。
- **規則：** 每個競爭點固定使用下列機制，不得改成只在應用程式檢查：

| 競爭點 | 機制 |
| --- | --- |
| 場地預約時段重疊（R1） | `reservation` 上的 EXCLUDE 約束（`btree_gist`）：`(venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE status IN ('pending_payment','confirmed','in_use','completed')`（`in_use` 與 `completed` 必須納入，否則點交後時段會被重複預約）。違反時轉為 `RESERVATION_OVERLAP`（409）。 |
| 每日預約上限（R10） | 先 `SELECT … FOR UPDATE` 鎖定該 member 列，再統計同使用日、同場地類型的待繳費＋已確認＋使用中＋已完成時數，再 INSERT。**INSERT reservation 前都必須先鎖定該會員列**。 |
| 入場人數上限（R4／R14） | `SELECT … FOR UPDATE` 鎖定該 venue 列，再計算 `exit_at IS NULL` 的 entry 數，再 INSERT。 |
| 課程名額（FR 4.3） | 鎖定該 course_session 列，計算已占用名額（已報名、出席、缺席與待繳費），在同一交易內完成「付款＋建立已報名」。額滿時回滾，不產生 Payment。 |
| 會員票券扣次 | 鎖定該 member_ticket 列後再讀剩餘次數並扣除。 |
| 重複付款 | `payment` 的 partial unique index：`(source_type, source_id) WHERE type='payment'`。 |
| 同一會員重複報名同場次 | partial unique index：`(member_id, session_id) WHERE status IN ('enrolled','waitlisted','pending_payment')`。 |

**鎖順序（防死結）：** 一個交易需要多把鎖時，固定依 `member → venue／course_session → 來源列（reservation／member_ticket／enrollment）→ 寫入 payment` 的順序取得，不得倒序。

### AD-4 — 時間只經 Clock，業務時區為台北（NFR-8／NFR-10）

- **適用範圍：** R5, R7, R9, R15, R16, FR 2.5, 3.6, 4.4, 6.1, NFR-8, NFR-10
- **避免的問題：** 測試無法固定時間；程式裡混用 UTC、本地時間與 SQL `now()` 造成跨日錯誤。
- **規則：**
  - `platform/clock.py` 提供 `Clock.now()`，回傳帶 `Asia/Taipei` 的 aware datetime。Service、Domain、排程**不得**呼叫 `datetime.now()`／`date.today()`／SQL `now()`／`CURRENT_DATE`；需要「現在」一律由呼叫端傳入或取自注入的 Clock。
  - 資料庫時間欄位一律 `timestamptz`；「使用日」「到期日」等純日期用 `date`，其值為台北日期，由 `Clock` 或 domain 的 `taipei_date(dt)` 換算。
  - 開發用路由 `POST /api/dev/clock`（`set`／`advance`／`reset`）與 `POST /api/dev/scheduler/tick` **只在 dev、test、demo 環境啟用，production 必須關閉**。關閉機制有三層，缺一不可：
    1. **不註冊**：`main.py` 組裝時，僅當 `Settings.dev_tools_enabled` 為真才 `include_router(dev_router)`；否則路由不存在，請求得到 404。`dev_tools_enabled` 的值：`ENABLE_DEV_TOOLS` 有明確設定就依它；沒設定則 `APP_ENV in {dev, test, demo}` 為真、`production` 為假。`demo` 環境供課堂展示時快轉時間，因此開啟，啟動指令見專案 README。
    2. **啟動即擋**：`Settings` 驗證器在 `APP_ENV=production` 且 `ENABLE_DEV_TOOLS=true` 時直接拋錯、拒絕啟動，環境變數無法在正式環境把它打開；`APP_ENV=demo` 允許 `ENABLE_DEV_TOOLS=true`。
    3. **時鐘不可被改**：正式環境只實例化唯讀的 `SystemClock`；可設定的 `OffsetClock` 類別僅在 dev_tools_enabled 時才被建立，因此即使路由被誤開也沒有可改的時鐘。
  - `APP_ENV` 缺省值為 `production`（安全預設），開發環境須明確設為 `dev`。`OffsetClock` 的狀態存在行程記憶體，因此 `dev_tools_enabled` 為真時應用只能以單一 worker 啟動，啟動檢查發現多 worker 即拒絕。
  - 測試以同一介面注入固定時鐘；必有一個測試以 `APP_ENV=production` 啟動應用並斷言 `/api/dev/*` 回 404、`ENABLE_DEV_TOOLS=true` 時啟動失敗。

### AD-5 — 排程採 tick 模型，job 冪等

- **適用範圍：** FR 2.5, 2.6, 3.6, 4.4, 6.1, R5, R7, R15, R16, NFR-10
- **避免的問題：** 排程漏跑就永遠漏處理；排程與使用者操作同時處理同一筆；測試必須真的等時間。
- **規則：** 系統只有一個排程入口 `run_due_jobs(now)`。每個 job 是一個函式 `job(now)`，**依資料狀態與 `now` 判斷是否到期**（例如「狀態為 pending_payment 且 payment_deadline ≤ now」），而不是「在某個時刻觸發一次」，因此補跑安全、重複跑無副作用。取待處理項目時使用 `FOR UPDATE SKIP LOCKED`，處理前在鎖內重新檢查狀態。`APScheduler`（3.x）只負責每 30 秒呼叫一次 `run_due_jobs(Clock.now())`；整合測試直接呼叫 `run_due_jobs(fixed_now)`。手動觸發的 `/api/dev/scheduler/tick` 與其受 AD-4 的三層機制同步開關；正式環境只剩 APScheduler 自動計時一條入口。job 清單：`expire_pending_reservations`（R16）、`complete_finished_reservations`（FR 2.6）、`auto_exit_at_closing`（R15）、`mark_no_show`（R7）、`expire_pending_enrollments`（R5）、`cancel_waitlist_at_cutoff`（R5）。排程行程以 PostgreSQL advisory lock 確保同時只有一個實例執行 tick。**逾期待繳費的即時釋出（FR 2.5）：** tick 有最多 30 秒延遲，而 EXCLUDE 約束不能使用 `now()`；因此預約建立流程在 INSERT 之前，於同一交易內先取消與目標時段重疊、且 `payment_deadline ≤ now` 的待繳費預約（惰性逾期），讓時段在期限一到就可被預約。

### AD-6 — 付款：單一 Payment 帳本，來源以協定接入

- **適用範圍：** FR 5.1–5.5, 3.2, 3.3, 2.4, 4.3, NFR-7
- **避免的問題：** 三種服務各自實作付款；付款紀錄被改寫；退款超過付款；payments 與來源模組互相 import 成環。
- **規則：**
  - `payments` 是唯一寫入 `payment` 的模組。來源模組（booking／access／courses）實作 `PayableSource` 協定（`prepare(uow, payer, target) → PreparedPayable`、`apply_paid(uow, prepared) → source_id`、`apply_refunded(uow, source_id, payment)`），於啟動時註冊到 payments 的 registry；`payments` 只依賴該協定，不 import 來源模組。
  - 付款流程：`payments.pay(payer, source_type, target, method)` 在同一交易內依序：`prepare`（鎖定來源或前置列、驗證可付款、算出金額）→ `apply_paid`（既有來源改為已付款，或建立來源列，回傳 `source_id`）→ INSERT 付款紀錄。任何一步拋 `DomainError` 即整筆回滾。
  - 會員票券與直接報名在付款成功時才建立（FR 3.2、4.3）：它們的建立動作發生在 `apply_paid`，與付款紀錄同一交易，不先建立「待付款」列。場地預約與候補遞補則先有 `pending_payment` 列再付款（FR 2.4、4.6）；加入候補不經過付款（FR 4.4）。
  - `payment` 只新增：資料庫 trigger 拒絕 UPDATE 與 DELETE。退款是 `type='refund'` 的新列，來源欄位與付款方式都與原付款相同，`idempotency_key` 為 NULL；`payments.refund(...)` 在鎖定來源列後確認「該來源退款合計 + 本次 ≤ 付款合計」。
  - 付款失敗（使用者選「付款失敗」）不寫入任何列。
  - **防重複送出：** `pay` 要求 `Idempotency-Key`（前端每次開啟付款畫面產生一個 UUID）；`payment` 以 `(member_id, idempotency_key)` 唯一，重複送出回傳第一次的結果。這是會員票券與報名「付款時才建立來源」的情況下，唯一能擋雙擊重複購買的機制（來源尚不存在，`(source_type, source_id)` 約束無從發揮）。
  - **退款責任分工：** 來源被取消、停課、停用等狀態變更由來源模組的 Service 自己設定；`apply_refunded` 只處理退款專屬的來源標記（如 member_ticket → refunded）。避免兩邊都改同一個狀態。

### AD-7 — 金額規則集中在一個計價函式

- **適用範圍：** R2, R11, FR 2.2, 2.3, 2.4, 3.2, 3.3, 4.3, 5.3, 5.4
- **避免的問題：** 同一筆交易在預約、購票、報名三處各自四捨五入，結果差 1 元；時段類型判定不一致。
- **規則：**
  - 金額一律為整數新台幣（`INTEGER`）；折扣率 `NUMERIC(3,2)`；程式中不使用浮點數計算金額。
  - `domain/pricing.py` 是唯一的計價入口：`reservation_amount(slots, rules, discount)`、`simple_amount(price, discount)`；先把所有項目價格 × 折扣加總，**最後只四捨五入一次**（FR 2.2）。時段類型判定（週六日＝假日、其餘＝平日，國定假日不特別處理）只在此檔實作。價格規則取「使用日已生效且生效日最晚」一筆；**身分別折扣率取「建立交易當天（Clock）已生效且生效日最晚」一筆**（修改折扣只影響之後建立的交易，FR 2.2），兩者的基準日不同，不可共用同一個 `on_date` 參數。
  - 計算出的實付金額在建立交易時寫入該列（`amount_payable`）；之後身分別或折扣變動不改寫既有交易。
  - 計次卡退款公式與取整只在 `domain/refund.py` 實作。

### AD-8 — 派生狀態不落欄位，只有一個計算點

- **適用範圍：** FR 3.7, 3.8, 4.4, 4.6, 6.2, 6.3, R4, R12, R7
- **避免的問題：** 快取欄位與真實資料不一致（人數對不上、停權沒解除、票券過期仍顯示有效）。
- **規則：** 下列值**不存成可更新欄位**，一律由單一函式從來源資料算出：

| 值 | 計算點 |
| --- | --- |
| 在場人數 | `access.occupancy(venue_id)` ＝ `entry` 中 `exit_at IS NULL` 的筆數 |
| 課程候補順位 | 同場次、狀態 `waitlisted` 的報名依 `(enrolled_at, id)` 排序的名次 |
| 會員票券是否失效 | `member_ticket.effective_status(today)`：`refunded` 為落欄位；其餘依剩餘次數與到期日於讀取時判定（到期日當天仍有效）。SQL 篩選（刷卡選票、會員資料維護的有效票券）一律使用資料庫 view `member_ticket_effective`，不得各自重寫條件，避免與 Python 函式不一致 |
| 停權中 | `compliance.active_suspension(member_id, now)`：依 `suspension` 表（`start_date ≤ today ≤ end_date` 且未取消） |
| 違規點數 | 最近一次停權開始後、未撤銷的 `violation` 筆數；計入某次停權門檻點數的紀錄，指該次停權開始前、上一次未取消的停權之後，未撤銷的 `violation`；`Member` 表**不存**停權結束日（刻意偏離需求文件的資料需求，改由 suspension 表為準） |

### AD-9 — 規則參數集中，程式不寫死

- **適用範圍：** R1–R16 的可調數值, FR 6.5, NFR-9, NFR-10
- **避免的問題：** 每日上限、窗口天數、停權天數等數字散落在多處程式碼，測試無法調整。
- **規則：** 可調數值（預約窗口 14 天、每日上限 2 小時、停權門檻 3 點、停權天數 30、手續費 10%、在場容量由 venue 欄位而非參數、候補截止 2 小時、繳費期限 24 小時（場地預約與候補遞補共用）、點交前後 15 分鐘等）存在 `rule_parameter`（key／value／型別），預設值由 migration 植入。只能經 `RuleParams.get(key)` 讀取，寫入前由 Service 檢查範圍（比例介於 0 到 1 之間；天數、小時與點數都是大於 0 的整數），超出時回傳 `RULE_PARAMETER_OUT_OF_RANGE`；寫入須同交易寫 `rule_parameter_log`。身分別折扣不是規則參數，存 `category_discount`。

### AD-10 — 認證與授權

- **適用範圍：** FR 1.1–1.8, NFR-3, NFR-5
- **避免的問題：** 只靠前端隱藏按鈕；會員讀到他人資料；停用的員工帳號仍可操作；員工與會員身分混淆。
- **規則：**
  - 會員與員工分表（member、staff），登入端點分開；`Principal = {kind: member|staff, id, role}`。角色固定為 `front_desk | coach | ops_manager | sys_admin`（會員無角色）。
  - 以簽章 token 放在 HttpOnly cookie 傳遞；**每個請求**都重新查 DB 確認帳號存在；員工另查 `staff.status`，停用即時失效（FR 1.6）。密碼以 argon2 雜湊（NFR-3），不記錄明文。
  - 權限表（FR 1.7）只存在 `platform/permissions.py` 一處，以 `require(permission)` 依賴套用在 Router。**本人資料檢查在 Service 層**（`member_id == principal.id`），不在 Router。未授權一律回 403 且不帶資料；查他人資源回 404。
  - Cookie 設 `HttpOnly`、`SameSite=Lax`；所有狀態變更只用 POST／PUT／PATCH／DELETE，GET 不得有副作用；前端與 API 以同源方式提供（Vite dev proxy、正式以反向代理），因此不開 CORS。
  - 系統第一個系統管理員帳號由 CLI `python -m app.cli create-admin` 建立（FR 1.6 需要既有管理員才能新增員工），示範資料由 `python -m app.cli seed-demo` 植入；兩者不是 HTTP 端點。

### AD-11 — 通知與交易同生共死

- **適用範圍：** FR 1.9
- **避免的問題：** 通知寄出但交易回滾。
- **規則：** 站內通知由事件擁有者的 Service 呼叫 `Notifier.notify(uow, member_id, event_type, payload)`，同交易寫入。`Notifier` 是 platform 內的協定，由 identity 的 `NotificationService` 實作並在啟動時註冊（`notification` 表仍只由 identity 寫入，platform 不依賴 identity）。

### AD-12 — API 契約與詞彙

- **適用範圍：** 全部模組
- **避免的問題：** 前後端欄位、狀態值、錯誤格式各寫各的；中英文狀態混用。
- **規則：**
  - REST + JSON，前綴 `/api/v1`，OpenAPI 為契約的唯一來源；前端型別由 OpenAPI 產生，不手寫重複型別。
  - 錯誤回傳 `{"error": {"code": "UPPER_SNAKE", "message": "<繁中>", "details": {}}}`；`code` 定義在各模組 `errors.py`，前端依 `code` 分支，不比對 `message`。狀態碼：400 格式錯誤、401 未登入、403 無權限、404 不存在、409 衝突（重疊、額滿、重複）、422 違反商業規則。
  - DB、API、程式中的列舉值一律英文 snake_case；中文只出現在前端字典。需求文件術語對應的英文識別碼見下表「Consistency Conventions」。
  - 日期時間以 ISO 8601 帶 `+08:00` 輸出；純日期為 `YYYY-MM-DD`（台北日期）。

### AD-14 — Schema 只經 migration，約束寫在 DB，測試打真 PostgreSQL

- **適用範圍：** 全部模組, NFR-1, NFR-7
- **避免的問題：** 各人本機 schema 不同；以 SQLite 測試時漏掉 EXCLUDE／trigger／部分索引，導致並行測試無意義。
- **規則：** 所有 schema 變更（含 extension、EXCLUDE、trigger、partial index、預設參數資料）只能由 Alembic migration 產生，不使用 `create_all`。狀態值以 CHECK 約束限制。測試一律連真 PostgreSQL（docker compose 的 test 資料庫），不使用 SQLite。並行測試用多執行緒、各自獨立連線。

### AD-15 — 規則檢查可擴充，資料表欄位一次到位

- **適用範圍：** FR 2.4, 2.5, 4.x, 6.x
- **避免的問題：** 日後新增規則檢查（例如停權）時需要重寫預約流程。
- **規則：** 預約建立的規則檢查是一條依 FR 2.4 順序（場地開放 → 營業時間內 → 停權 R7 → 窗口 R9 → 時段尚未開始 → 重疊 R1 → 每日上限 R10）執行的 check 清單，第一個失敗者決定回傳的錯誤。「營業時間內」（時段須整點、同一天、落在 venue 開閉館時間內）與「時段尚未開始」（`start_at > now`）已納入需求文件（FR 2.4 條件 2、5）。新增規則只需在清單中加入 check，不改流程。各資料表（`reservation`、`payment`、`entry`、`member_ticket`、`rule_parameter` 等）欄位依需求文件一次到位，包含後續功能才用到的欄位（如 `cancel_reason` 的 `venue_closed`），避免日後改欄位型別或 CHECK；課程、違規等功能專用的表可延後建立。

## 陸、一致性慣例

| 項目 | 慣例 |
| --- | --- |
| 主鍵 | 各表 `id BIGINT GENERATED ALWAYS AS IDENTITY`；對外識別碼只有 `member_no`（`M` + 6 位數字，唯一，QR code 內容） |
| 欄位命名 | snake_case；時間 `*_at`（timestamptz）、日期 `*_date`；外鍵 `<entity>_id`；金額 `amount_*`（整數元） |
| 表名 | 單數 snake_case（`member_ticket`、`course_session`）；ORM 類別 PascalCase；與需求文件的對應：Member→member、Staff→staff、Venue→venue、PriceRule→price_rule、Reservation→reservation、TicketType→ticket_type、MemberTicket→member_ticket、Entry→entry、Course→course、CourseSession→course_session、Enrollment→enrollment、Payment→payment |
| 狀態列舉 | 見下表 |
| 路由 | 資源複數 kebab-case：`/reservations`、`/member-tickets`；動作以子資源動詞：`POST /reservations/{id}/cancel`、`POST /payments`；路徑不帶角色，權限一律由 `require(permission)` 檢查；只有同一種資料需要另一個員工視角的集合時，才以角色作前綴：`/counter/…`（工作人員，例如 `/counter/tickets`）、`/coach/…`（教練，例如 `/coach/sessions`）；`/staff` 專指員工帳號資源（FR 1.6） |
| 前端 | `frontend/src/features/<module>/`；與後端模組同名；API 呼叫經 TanStack Query；頁面不直接 fetch |
| 錯誤 | Service 丟 `DomainError(code, details)`；Router 層統一轉成 AD-12 格式；不吞例外、不回傳 200 帶錯誤 |
| 日誌 | JSON 結構化日誌輸出到 stdout，欄位含 `request_id`、`principal`、`now`（Clock 時間）；不記錄密碼與 token |
| 設定 | 環境變數經單一 `Settings`（pydantic-settings）；`APP_ENV` ∈ `dev|test|demo|production`，缺省 `production` |
| 場地類型 | `venue_type` 存入前做 trim 與全形半形正規化，並建立正規化後的唯一性比對；前端新增場地時優先從既有類型選擇，避免打字差異讓 R10 的計算單位分裂 |
| 檔案上傳 | 證明文件存 `storage/certificates/`，DB 只存相對路徑；僅 JPG／PNG／PDF，≤ 5 MB，檔名以 UUID 命名；不以靜態目錄對外提供，只能經需登入的端點讀取（櫃台人員可讀全部、會員只能讀自己的） |
| 測試 | `tests/unit`（domain，純函式）、`tests/integration`（真 DB＋固定 Clock）、`tests/concurrency`；規則測試以 `R<n>` 命名檔或標記 |

**狀態列舉（DB／API 值）**

| 實體 | 值 |
| --- | --- |
| reservation.status | `pending_payment` `confirmed` `in_use` `completed` `no_show` `cancelled`；`cancel_reason`：`payment_timeout` `member_cancelled` `staff_cancelled` `venue_closed` |
| enrollment.status | `enrolled` `waitlisted` `pending_payment` `cancelled` `attended` `absent` |
| member_ticket.status（落欄位） | `active` `refunded`（`expired`／`exhausted` 為派生，見 AD-8） |
| venue.status／usage_mode | `open` `maintenance` `disabled`；`reservation` `entry` `course` |
| payment.type／source_type／method | `payment` `refund`；`reservation` `member_ticket` `enrollment`；`online_sim` `counter` |
| ticket_type.kind | `single` `punch_card` `monthly` |
| time_type | `weekday` `holiday` |
| category | `general` `senior` `disability` `local_resident` |
| role | `front_desk` `coach` `ops_manager` `sys_admin` |

## 柒、功能與非功能需求對照

### 一、FR 對照表

欄位：模組＝實作所在模組；資料表＝主要讀寫的表；AD＝受哪些決策約束。

| FR | 功能 | 模組 | 主要資料表 | AD |
| --- | --- | --- | --- | --- |
| 1.1 | 會員註冊 | identity | member | 10 |
| 1.2 | 登入與登出 | identity | member, staff | 10 |
| 1.3 | 個人資料與會員 QR code | identity | member | 8, 10 |
| 1.4 | 身分別申請 | identity | category_application | 10 |
| 1.5 | 身分別審核 | identity | category_application, member | — |
| 1.6 | 員工帳號管理 | identity | staff | 10 |
| 1.7 | 角色權限控管 | platform | （permissions 對照表） | 10 |
| 1.8 | 會員資料維護 | identity | member | 10 |
| 1.9 | 查看站內通知 | identity | notification | 11 |
| 2.1 | 維護場地 | booking | venue | 1 |
| 2.2 | 價格規則與身分別折扣維護 | booking（價格）、identity（折扣） | price_rule, category_discount | 7 |
| 2.3 | 查詢場地空檔 | booking | venue, price_rule, reservation | 4, 7 |
| 2.4 | 預約場地 | booking | reservation, member | 2, 3, 7, 15 |
| 2.5 | 待繳費逾時取消 | booking＋scheduler | reservation | 4, 5 |
| 2.6 | 場地點交 | booking＋scheduler | reservation | 4, 5, 10 |
| 2.7 | 查詢場地預約紀錄 | booking | reservation | 10 |
| 2.8 | 場地停用時取消既有場地預約 | booking | reservation, payment | 2, 6 |
| 3.1 | 票種維護 | access | ticket_type | 1 |
| 3.2 | 線上購買會員票券 | access＋payments | member_ticket, payment | 6, 7 |
| 3.3 | 櫃台售票 | access＋payments | member_ticket, payment | 6 |
| 3.4 | 刷卡入場 | access | entry, member_ticket, venue | 3, 8 |
| 3.5 | 刷卡離場 | access | entry | 8 |
| 3.6 | 閉館自動離場 | access＋scheduler | entry | 4, 5 |
| 3.7 | 即時在場人數查詢 | access | entry, venue | 8 |
| 3.8 | 查詢會員票券與入場紀錄 | access | member_ticket, entry | 8 |
| 4.1 | 課程維護 | courses | course | 1 |
| 4.2 | 課程場次排定與停課 | courses | course_session, enrollment, payment | 2, 6 |
| 4.3 | 瀏覽與報名課程 | courses＋payments | enrollment, payment | 3, 6 |
| 4.4 | 額滿候補與候補截止 | courses＋scheduler | enrollment | 5, 8 |
| 4.5 | 取消報名 | courses | enrollment, payment | 6 |
| 4.6 | 候補自動遞補 | courses | enrollment | 8 |
| 4.7 | 教練課表與報名名單 | courses | course_session, enrollment | 10 |
| 4.8 | 課程點名 | courses | enrollment, violation | 4 |
| 4.9 | 查詢報名紀錄 | courses | enrollment | 8 |
| 5.1 | 模擬付款 | payments | payment | 2, 6 |
| 5.2 | 付款紀錄查詢 | payments | payment | 10 |
| 5.3 | 取消場地預約與退費 | booking＋payments | reservation, payment | 6, 7 |
| 5.4 | 會員票券退費 | access＋payments | member_ticket, payment | 6, 7 |
| 5.5 | 退款紀錄 | payments | payment | 6 |
| 6.1 | 未到場判定與記點 | booking／courses 的排程 job 呼叫 compliance | violation, reservation, enrollment | 5 |
| 6.2 | 自動停權 | compliance | suspension | 8 |
| 6.3 | 違規紀錄查詢與撤銷 | compliance | violation, suspension | 8 |
| 6.4 | 檢視營運儀表板 | reporting | （唯讀） | 1 |
| 6.5 | 規則參數設定 | platform | rule_parameter, rule_parameter_log | 9 |

### 二、NFR 對照表

| NFR | 需求 | 設計對應 | AD |
| --- | --- | --- | --- |
| NFR-1 | 並行正確性 | EXCLUDE 約束、列鎖、partial unique index | 3, 14 |
| NFR-2 | 效能 | 單體加索引；派生值即時計算但範圍小；以 hey 工具進行負載測試驗證 | 8 |
| NFR-3 | 安全：密碼 | argon2；Pydantic 驗證密碼格式 | 10 |
| NFR-4 | 相容性 | React SPA；QR 頁面響應式 | — |
| NFR-5 | 安全：權限 | `require(permission)` ＋ Service 本人檢查 | 10 |
| NFR-7 | 資料一致性 | trigger ＋ 退款合計檢查 | 6 |
| NFR-8 | 時間 | Clock ＋ timestamptz ＋ 台北日期 | 4 |
| NFR-9 | 可稽核性 | 各表記錄經手人員：reviewer_id、staff_id、revoked_by、changed_by | — |
| NFR-10 | 可測試性 | Clock 埠 ＋ tick 排程 ＋ 開發用路由（三層關閉機制） | 4, 5 |

### 三、商業規則落點

| 規則 | 落點 | 規則 | 落點 |
| --- | --- | --- | --- |
| R1 | reservation EXCLUDE 約束 | R9 | booking 預約檢查 pipeline ＋ rule_parameter |
| R2 | domain/pricing | R10 | booking：鎖 member 列後統計 |
| R3 | access 扣次；domain/refund | R11 | domain/pricing（折扣）；單一入口 |
| R4 | access：鎖 venue 後計數 | R12 | access 票券選用與扣次 |
| R5 | courses 候補截止；scheduler | R13 | domain/refund |
| R6 | domain/refund 與取消流程 | R14 | access：以 venue 容量判斷 |
| R7 | compliance；AD-8 | R15 | scheduler `auto_exit_at_closing` |
| R8 | AD-3 | R16 | scheduler `expire_pending_reservations` |
