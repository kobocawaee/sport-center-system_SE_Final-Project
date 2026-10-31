---
title: (d) 物件設計文件
status: draft
created: 2026-11-01
sources:
  - docs/C-軟體設計文件.md
  - _bmad-output/planning-artifacts/architecture/architecture-sports-center_SE-2026-11-01/ARCHITECTURE-SPINE.md
---

# 運動中心整合管理系統 — (d) 物件設計文件

> 格式參考 `docs/reference/D-物件設計文件-軟工期末-G2.pdf`，內容依本組系統撰寫。(c) 軟體設計文件決定架構與資料；本文件說明每個模組的類別、關鍵流程的物件互動，以及共用介面。類別與方法名稱以 Python 命名（snake_case 方法、PascalCase 類別），實作時以程式碼為準。

## 壹、物件設計概述

### 一、分層與物件職責

每個模組由四類物件組成，呼叫方向固定為 Router → Service → Repository，Domain 純函式由 Service 呼叫。

| 物件類型 | 命名 | 職責 | 不可做 |
| --- | --- | --- | --- |
| Router | `<Module>Router`（FastAPI `APIRouter`） | 解析 Pydantic 請求、`require(permission)` 權限檢查、呼叫 Service、回傳回應 | 商業規則、SQL、commit |
| Service | `<Entity>Service` | 開啟 `UnitOfWork`、套用商業規則、本人資料檢查、協調 Repository 與其他模組的公開 Service | 組 SQL |
| Repository | `<Entity>Repository` | 該模組資料表的 CRUD 與鎖定查詢（`for_update`） | 商業規則、commit |
| Domain | 模組函式（如 `pricing.reservation_amount`） | 無 I/O 的計算 | 讀 DB、取系統時間 |

### 二、交易與例外

- **UnitOfWork**：Service 以 `with self._uow_factory() as uow:` 開啟交易；離開區塊且無例外時 commit，有例外時 rollback。Repository 透過 `uow.session` 工作，不自行 commit。
- **DomainError**：商業規則不符時 Service 拋 `DomainError(code, details)`；Router 的全域例外處理器轉為 `{"error": {"code", "message", "details"}}` 與對應 HTTP 狀態（見 (c) AD-12）。
- **跨模組呼叫的 uow 規則**：會被其他模組在寫入流程中呼叫的公開 Service 函式（例如 `MemberService.lock_member`、`VenueService.get`、`CategoryService.discount_rate`）第一個參數一律是呼叫者的 `uow`，不自行開交易（(c) AD-2）。本文件類別圖為簡潔省略此參數。
- **Principal**：登入者，`kind` 為 `member` 或 `staff`，員工另有 `role`。由 Router 的相依注入取得，Service 方法的第一個參數。

## 貳、共用介面與基礎物件

### 一、Clock（時鐘埠）

所有「現在」都來自 Clock（(c) AD-4）。Service 在建構時注入 Clock；排程的 `run_due_jobs(now)` 以參數接收。

```python
from datetime import datetime, timedelta
from typing import Protocol

TAIPEI = ZoneInfo("Asia/Taipei")

class Clock(Protocol):
    def now(self) -> datetime:
        """目前時間，timezone-aware，時區為 Asia/Taipei。"""

class SystemClock:
    """正式與一般環境使用，讀系統時間。唯讀，沒有任何修改方法。"""
    def now(self) -> datetime: ...

class OffsetClock:
    """僅在 dev_tools_enabled 時才被建立。以「真實時間加偏移」運作，設定後時間仍會往前走。"""
    def now(self) -> datetime: ...
    def set(self, moment: datetime) -> None: ...      # 設為指定時間
    def advance(self, delta: timedelta) -> None: ...  # 快轉
    def reset(self) -> None: ...                      # 回到真實時間

class FixedClock:
    """單元與整合測試使用，時間固定不動，由測試手動調整。"""
    def __init__(self, moment: datetime): ...
    def now(self) -> datetime: ...
    def set(self, moment: datetime) -> None: ...

def taipei_date(moment: datetime) -> date: ...   # domain 內唯一的日期換算入口
```

開發用路由 `DevRouter`（`/api/dev/clock`、`/api/dev/scheduler/tick`）只在 `Settings.dev_tools_enabled` 為真時由 `main.py` 註冊；`main.py` 組裝時，`dev_tools_enabled` 為假就建立 `SystemClock` 且不註冊 `DevRouter`；`Settings` 驗證器在 `APP_ENV=production` 且 `ENABLE_DEV_TOOLS=true` 時拒絕啟動。`APP_ENV` 缺省為 `production`；`dev`、`test`、`demo` 預設啟用開發用路由（`demo` 供展示時快轉時間）。

### 二、PayableSource（可付款來源協定）

`payments` 模組只認這個協定，不 import 來源模組。booking、access、courses 各實作一份並在啟動時註冊（(c) AD-6）。

```python
from typing import ClassVar, Protocol
from dataclasses import dataclass

@dataclass(frozen=True)
class PreparedPayable:
    source_type: str          # 'reservation' | 'member_ticket' | 'enrollment'
    member_id: int            # 付款會員
    amount: int               # 實付金額（整數元），由 domain.pricing 算出
    context: dict             # 來源自己在 apply_paid 要用的資料（如 session_id、是否候補、既有 source_id）

class PayableSource(Protocol):
    source_type: ClassVar[str]

    def prepare(self, uow: "UnitOfWork", payer: "Principal", target: dict) -> PreparedPayable:
        """鎖定必要的列、驗證可以付款，回傳應付金額。
        - reservation：target = {'reservation_id'}，來源已存在，須為 pending_payment 且未過期。
        - member_ticket：target = {'ticket_type_id'}，來源尚不存在。
        - enrollment：target = {'session_id', 'join_waitlist'}，來源尚不存在。
        不符規則時拋 DomainError，此時尚未寫入任何付款紀錄。"""

    def apply_paid(self, uow: "UnitOfWork", prepared: PreparedPayable) -> int:
        """付款紀錄寫入『之前』呼叫：既有來源改為已付款狀態，或建立來源列。回傳 source_id。
        reservation：pending_payment → confirmed。
        member_ticket：建立 active 的會員票券。
        enrollment：建立 enrolled 或 waitlisted 的報名。"""

    def apply_refunded(self, uow: "UnitOfWork", source_id: int, payment: "PaymentRecord") -> None:
        """退款紀錄寫入後呼叫（期末使用）。只處理退款專屬的來源標記（如 member_ticket → refunded）；
        來源因取消、停課、停用而改成 cancelled 等狀態，由來源模組的 Service 自己設定，不在此處。"""

class PaymentService:
    def register(self, source: PayableSource) -> None: ...                    # 啟動時註冊
    def pay(self, payer: Principal, source_type: str, target: dict,
            method: str, outcome: str,
            idempotency_key: str) -> "PaymentView": ...                      # outcome: 'success' | 'failed'
    def refund(self, actor: Principal, source_type: str, source_id: int,
               amount: int) -> "PaymentView": ...                              # 期末
```

`pay` 的順序固定：以 `(member_id, idempotency_key)` 查是否已處理過，有就直接回傳第一次的結果 → `outcome == 'failed'` 直接回傳失敗、不寫任何列 → `prepare` → `apply_paid` → INSERT `payment`。後三步在同一個 UnitOfWork 內。

### 三、其他共用物件

| 物件 | 位置 | 說明 |
| --- | --- | --- |
| `Principal` | platform/auth | `kind`、`id`、`role` |
| `UnitOfWork` | platform/db | 交易範圍，提供 `session` 與 `lock_row(model, id)` |
| `RuleParams` | platform/rule_params | `get(key) -> int／Decimal／str`；預設值由 migration 植入 |
| `Audit` | platform/audit | `record(uow, actor, action, target_type, target_id, detail)` |
| `Notifier` | platform/notify（協定）；實作在 identity 的 `NotificationService` | `notify(uow, member_id, event_type, payload)`；啟動時註冊，platform 不依賴 identity |
| `DomainError` | platform/errors | `code`、`details`；各模組 `errors.py` 定義錯誤碼常數 |
| `Permission` | platform/permissions | 權限對照表（FR 1.7）與 `require(permission)` 相依 |
| `Scheduler` | platform/scheduler | `run_due_jobs(now)`；內含各 job；APScheduler 每 30 秒呼叫 |

### 四、Domain 純函式

| 函式 | 輸入 → 輸出 | 規則 |
| --- | --- | --- |
| `time_slots.time_type(start_at)` | 時段起點 → weekday／holiday／night | FR 2.2 |
| `pricing.reservation_amount(slots, price_rules, discount_rate)` | → 整數元（最後只四捨五入一次） | R3、R13 |
| `pricing.simple_amount(price, discount_rate)` | → 整數元 | R13 |
| `CategoryService.discount_rate(uow, category, on_date)` | `on_date` 必須是建立交易當天（`taipei_date(clock.now())`），不是使用日 | FR 2.2 |
| `time_slots.payment_deadline(created_at, start_at)` | → `min(created_at + 24h, start_at)` | R18 |
| `time_slots.in_booking_window(use_date, today)` | → bool（今天至第 14 天） | R10 |
| `time_slots.within_opening_hours(start_at, end_at, open_time, close_time)` | → bool（整點、同一天、落在營業時間內） | FR 2.4 |
| `refund.reservation_refund(amount, use_date, now)` | → 退款金額 | R7 |
| `refund.punch_card_refund(paid, remaining, total, fee_rate)` | → 退款金額 | R4 |
| `refund.single_or_monthly_refund(paid, ever_entered)` | → 退款金額 | R15 |
| `lottery.draw_order(seed, entry_ids)` | → 依 SHA-256(seed:entry_id) 遞增排序的 id 清單 | R2、NFR-6 |

## 參、各模組類別圖

圖中只列對外責任的關鍵方法；實作可再拆輔助方法。`«module»` 箭頭表示依賴其他模組的公開 Service。

### 一、identity（1.0 會員與身分管理）

```mermaid
classDiagram
  class IdentityRouter {
    +POST /auth/member/login
    +POST /auth/staff/login
    +POST /members (register)
    +GET /members/me
    +PATCH /members/me
    +POST /category-applications
    +POST /category-applications/id/review
    +GET POST PATCH /staff
    +GET PUT /category-discounts
  }
  class MemberService {
    +register(cmd) MemberView
    +register_by_staff(actor, cmd) MemberView
    +get_me(principal) MemberView
    +update_me(principal, cmd) MemberView
    +search(actor, query) list
    +update_by_staff(actor, id, cmd) MemberView
    +disable(actor, id) void
    +find_by_member_no(member_no) Member
    +lock_member(uow, id) Member
  }
  class AuthService {
    +login_member(email, password) Token
    +login_staff(username, password) Token
    +resolve_principal(token) Principal
    +change_password(principal, old, new) void
  }
  class CategoryService {
    +apply(principal, category, file) ApplicationView
    +review(actor, id, decision, reason) void
    +discount_rate(category, on_date) Decimal
    +set_discount(actor, category, rate, effective) void
  }
  class StaffService {
    +create(actor, cmd) StaffView
    +update(actor, id, cmd) StaffView
    +disable(actor, id) void
  }
  class NotificationService {
    +list(principal) list
    +mark_read(principal, id) void
  }
  class MemberRepository
  class StaffRepository
  class CategoryRepository
  class NotificationRepository
  IdentityRouter --> MemberService
  IdentityRouter --> AuthService
  IdentityRouter --> CategoryService
  IdentityRouter --> StaffService
  IdentityRouter --> NotificationService
  MemberService --> MemberRepository
  AuthService --> MemberRepository
  AuthService --> StaffRepository
  CategoryService --> CategoryRepository
  CategoryService --> MemberRepository
  StaffService --> StaffRepository
  NotificationService --> NotificationRepository
```

### 二、booking（2.0 場地預約與抽籤）

```mermaid
classDiagram
  class BookingRouter {
    +GET /venues
    +GET /venues/id/slots
    +POST /reservations
    +GET /reservations/me
    +POST /reservations/id/check-in
    +POST /reservations/id/cancel
    +GET POST PATCH /venues (admin)
    +GET POST /price-rules
    +POST /lottery-entries
    +GET POST /lottery-slot-rules
  }
  class VenueService {
    +list_open(venue_type) list
    +create(actor, cmd) VenueView
    +update(actor, id, cmd) VenueView
    +change_status(actor, id, status) void
    +get(venue_id) Venue
  }
  class PriceRuleService {
    +set_rule(actor, cmd) void
    +rules_for(venue_id, on_date) list
  }
  class AvailabilityService {
    +slots(member, venue_type, use_date) list~SlotView~
  }
  class ReservationService {
    +create(principal, cmd) ReservationView
    +check_in(actor, reservation_id) void
    +list_mine(principal) list
    +cancel(principal, id) void 期末
    +expire_pending(now) int
  }
  class ReservationPayable {
    +prepare(uow, payer, target) PreparedPayable
    +apply_paid(uow, prepared) int
    +apply_refunded(uow, id, payment) void
  }
  class LotteryService {
    +register(principal, cmd) EntryView
    +cancel_entry(principal, id) void
    +draw_due(now) int
    +promote_next(uow, slot) void
  }
  class ReservationChecks {
    +venue_open()
    +within_opening_hours()
    +not_suspended() 期末
    +in_window()
    +slot_not_in_past()
    +regular_slot() 期末
    +no_overlap()
    +daily_cap()
  }
  class VenueRepository
  class PriceRuleRepository
  class ReservationRepository
  class LotteryRepository
  BookingRouter --> VenueService
  BookingRouter --> ReservationService
  BookingRouter --> AvailabilityService
  BookingRouter --> LotteryService
  BookingRouter --> PriceRuleService
  ReservationService --> ReservationChecks
  ReservationService --> ReservationRepository
  ReservationService --> VenueRepository
  ReservationService --> PriceRuleRepository
  ReservationPayable --> ReservationRepository
  LotteryService --> LotteryRepository
  LotteryService --> ReservationRepository
  VenueService --> VenueRepository
  PriceRuleService --> PriceRuleRepository
  ReservationService ..> MemberService : 鎖會員、取身分別
  ReservationService ..> CategoryService : 取折扣率
  ReservationService ..> ComplianceService : 期末檢查停權
  ReservationPayable ..|> PayableSource
```

`ReservationChecks` 是依 FR 2.4 順序執行的檢查清單，期中不含 `not_suspended`、`regular_slot`；期末加入即可（(c) AD-15）。`within_opening_hours` 與 `slot_not_in_past` 已於 2026-11-01 確認並納入 PRD（FR 2.4 條件 2、5；(c) 玖 G1、G2）。

### 三、access（3.0 票券與入場管理）

```mermaid
classDiagram
  class AccessRouter {
    +GET POST PATCH /ticket-types
    +GET /member-tickets/me
    +POST /counter/tickets (櫃台售票)
    +POST /venues/id/entry-scan
    +POST /venues/id/exit-scan
    +GET /venues/occupancy (訪客可用)
    +GET /entries/me
  }
  class TicketTypeService {
    +create(actor, cmd) TicketTypeView
    +update(actor, id, cmd) TicketTypeView
    +deactivate(actor, id) void
    +list_active(venue_id) list
  }
  class MemberTicketService {
    +list_mine(principal) list
    +effective_status(ticket, today) str
    +pick_ticket(uow, member_id, venue_id, today) MemberTicket
    +refund(actor, id) void
  }
  class MemberTicketPayable {
    +prepare(uow, payer, target) PreparedPayable
    +apply_paid(uow, prepared) int
    +apply_refunded(uow, id, payment) void
  }
  class EntryService {
    +scan_in(actor, venue_id, member_no) EntryResult
    +scan_out(actor, venue_id, member_no) void
    +occupancy(venue_id) OccupancyView
    +occupancy_all() list
    +auto_exit_at_closing(now) int
    +list_mine(principal) list
  }
  class TicketTypeRepository
  class MemberTicketRepository
  class EntryRepository
  AccessRouter --> TicketTypeService
  AccessRouter --> MemberTicketService
  AccessRouter --> EntryService
  TicketTypeService --> TicketTypeRepository
  MemberTicketService --> MemberTicketRepository
  MemberTicketPayable --> MemberTicketRepository
  MemberTicketPayable --> TicketTypeRepository
  EntryService --> EntryRepository
  EntryService --> MemberTicketService
  EntryService ..> MemberService : 以會員編號找人
  EntryService ..> VenueService : 讀容量與狀態
  MemberTicketPayable ..|> PayableSource
```

### 四、courses（4.0 團體課程與候補，期末）

```mermaid
classDiagram
  class CoursesRouter {
    +GET POST PATCH /courses
    +POST /courses/id/sessions
    +POST /sessions/id/cancel
    +GET /sessions
    +GET /sessions/id/roster
    +POST /enrollments/id/cancel
    +GET /enrollments/me
    +POST /sessions/id/roll-call
  }
  class CourseService {
    +create(actor, cmd) CourseView
    +update(actor, id, cmd) CourseView
    +deactivate(actor, id) void
  }
  class SessionService {
    +schedule(actor, course_id, cmd) SessionView
    +cancel_session(actor, id) void
    +list_upcoming() list
    +coach_schedule(principal) list
    +roster(principal, session_id) RosterView
  }
  class EnrollmentService {
    +cancel(principal, id) void
    +promote_waitlist(uow, session_id, now) void
    +cancel_waitlist_at_cutoff(now) int
    +roll_call(principal, session_id, marks) void
    +list_mine(principal) list
    +waitlist_position(enrollment) int
  }
  class EnrollmentPayable {
    +prepare(uow, payer, target) PreparedPayable
    +apply_paid(uow, prepared) int
    +apply_refunded(uow, id, payment) void
  }
  class CourseRepository
  class SessionRepository
  class EnrollmentRepository
  CoursesRouter --> CourseService
  CoursesRouter --> SessionService
  CoursesRouter --> EnrollmentService
  CourseService --> CourseRepository
  SessionService --> SessionRepository
  EnrollmentService --> EnrollmentRepository
  EnrollmentPayable --> EnrollmentRepository
  EnrollmentPayable --> SessionRepository
  EnrollmentService ..> PaymentService : 退款
  EnrollmentService ..> ComplianceService : 缺席記點
  EnrollmentPayable ..> ComplianceService : 檢查停權
  EnrollmentPayable ..|> PayableSource
```

### 五、payments（5.0 付款與退費）

```mermaid
classDiagram
  class PaymentsRouter {
    +POST /payments (模擬付款)
    +GET /payments (查詢)
    +POST /payments/refund
  }
  class PaymentService {
    +register(source) void
    +pay(payer, source_type, target, method, outcome) PaymentView
    +refund(actor, source_type, source_id, amount) PaymentView
    +list(principal, filters) list
  }
  class PaymentRepository {
    +insert(payment) Payment
    +sum_by_source(source_type, source_id, type) int
    +search(filters) list
  }
  class PayableSource {
    <<interface>>
    +prepare()
    +apply_paid()
    +apply_refunded()
  }
  PaymentsRouter --> PaymentService
  PaymentService --> PaymentRepository
  PaymentService o-- PayableSource : registry
```

### 六、compliance（6.0 違規管理，期末）

```mermaid
classDiagram
  class ComplianceRouter {
    +GET /violations
    +POST /violations/id/revoke
    +GET /members/id/suspension
  }
  class ComplianceService {
    +record_violation(uow, member_id, source_type, source_id, reason, now) void
    +revoke(actor, violation_id, reason) void
    +revoke_by_source(uow, source_type, source_id, actor, reason) void
    +active_suspension(member_id, today) Suspension
    +assert_not_suspended(member_id, today) void
    +points(member_id) int
  }
  class ViolationRepository
  class SuspensionRepository
  ComplianceRouter --> ComplianceService
  ComplianceService --> ViolationRepository
  ComplianceService --> SuspensionRepository
  ComplianceService ..> Notifier : 記點與停權通知
  ComplianceService ..> Audit : 撤銷稽核
```

`revoke_by_source` 供教練更正點名（缺席改出席）時由 courses 呼叫，操作者為該教練，不經過 `ComplianceRouter` 的員工撤銷權限（FR 1.7、6.3）。`record_violation` 在同一交易內完成：INSERT 違規紀錄 → 重新計算點數 → 點數達門檻且目前不在停權中，INSERT 停權紀錄 → 通知。`revoke` 後依 FR 6.3 重算點數，必要時取消停權。

### 七、reporting（營運儀表板，期末）與 platform

```mermaid
classDiagram
  class ReportingRouter {
    +GET /dashboard/occupancy
    +GET /dashboard/utilization
    +GET /dashboard/fill-rate
    +GET /dashboard/revenue
  }
  class DashboardQueries {
    +occupancy() list
    +venue_utilization(range) list
    +fill_rate(range) list
    +revenue(range) list
  }
  class RuleParamsRouter {
    +GET /rule-parameters
    +PUT /rule-parameters/key
  }
  class RuleParams {
    +get(key) value
    +set(actor, key, value) void
  }
  ReportingRouter --> DashboardQueries
  RuleParamsRouter --> RuleParams
```

`DashboardQueries` 是唯一可直接 JOIN 多模組資料表的類別，只做唯讀查詢。

## 肆、關鍵流程循序圖

### 一、預約一般時段（FR 2.4、R1／R9／R11）

重點：先鎖會員列，再依序檢查；R1 的最終防線是資料庫 EXCLUDE 約束，不是前面的查詢。

```mermaid
sequenceDiagram
  actor M as 會員
  participant R as BookingRouter
  participant S as ReservationService
  participant C as ReservationChecks
  participant ID as MemberService
  participant RP as ReservationRepository
  participant DB as PostgreSQL
  M->>R: POST /reservations {venue_id, use_date, start, hours}
  R->>R: require(reserve) ＋ 驗證格式
  R->>S: create(principal, cmd)
  S->>S: BEGIN (UnitOfWork)
  S->>ID: lock_member(uow, member_id)
  ID->>DB: SELECT … FROM member WHERE id=? FOR UPDATE
  S->>RP: cancel_expired_overlapping(uow, venue, start, end, now)（惰性逾期，FR 2.5）
  S->>C: venue_open → within_opening_hours → in_window(R10) → slot_not_in_past →（期末：停權、一般時段）
  C-->>S: 通過，否則拋 DomainError
  S->>RP: count_hours(member, use_date, venue_type)
  RP->>DB: SELECT sum(hours) …（會員列已鎖，同會員請求排隊）
  S->>C: daily_cap(R11)：已預約＋本次 ≤ 2 小時
  S->>S: pricing.reservation_amount(slots, rules, discount)
  S->>RP: insert(reservation pending_payment, deadline=min(now+24h,start))
  RP->>DB: INSERT INTO reservation …
  alt 與他人時段重疊
    DB-->>RP: ExclusionViolation
    RP-->>S: 轉為 DomainError(RESERVATION_OVERLAP)
    S->>S: ROLLBACK
    S-->>R: 409
  else 成功
    S->>S: COMMIT
    S-->>R: ReservationView（金額、繳費期限）
    R-->>M: 201
  end
```

付款是另一個請求：會員按「前往付款」→ `POST /payments`，見循序圖（五）。

### 二、刷卡入場（FR 3.4、R4／R5／R14／R16）

重點：鎖 venue 列後才計數，讓「只差 1 人就額滿」時多人同刷也不超過容量。

```mermaid
sequenceDiagram
  actor F as 櫃台人員
  participant R as AccessRouter
  participant S as EntryService
  participant MS as MemberService
  participant VS as VenueService
  participant TS as MemberTicketService
  participant ER as EntryRepository
  participant DB as PostgreSQL
  F->>R: POST /venues/{id}/entry-scan {member_no 或 QR 內容}
  R->>R: require(entry_scan)
  R->>S: scan_in(actor, venue_id, member_no)
  S->>S: BEGIN
  S->>MS: find_by_member_no(member_no)
  MS-->>S: Member（停用 → DomainError MEMBER_DISABLED）
  S->>VS: get(uow, venue_id)（須為 open 且 usage_mode=entry；閉館時間外 → VENUE_CLOSED，FR 3.4）
  S->>DB: SELECT … FROM venue WHERE id=? FOR UPDATE
  S->>ER: find_open_entry(member, venue)
  ER-->>S: 已在場內 → DomainError ALREADY_INSIDE
  S->>TS: pick_ticket(uow, member, venue, today)
  TS->>DB: 篩選可用票券（月票→到期日最早計次卡→單次票）FOR UPDATE
  TS-->>S: 無票/過期/次數用完 → DomainError（分別的 code）
  S->>ER: count_open(venue)
  ER->>DB: SELECT count(*) FROM entry WHERE venue_id=? AND exit_at IS NULL
  alt 在場人數 ≥ 容量
    S-->>R: DomainError VENUE_FULL（附人數與容量）
  else 允許
    S->>ER: insert(entry)
    S->>TS: 計次卡/單次票 remaining_uses −1，減到 0 視為失效；月票不扣
    S->>S: COMMIT
    S-->>R: EntryResult（目前人數/容量）
  end
```

### 三、報名課程並付款（FR 4.3，期末）

重點：付款成功與建立報名在同一交易；額滿時回滾，不產生付款紀錄。

```mermaid
sequenceDiagram
  actor M as 會員
  participant R as PaymentsRouter
  participant PS as PaymentService
  participant EP as EnrollmentPayable
  participant CS as ComplianceService
  participant PR as PaymentRepository
  participant DB as PostgreSQL
  M->>R: POST /payments {source_type: enrollment, session_id, join_waitlist, outcome: success}
  R->>PS: pay(principal, 'enrollment', target, 'online_sim', 'success')
  PS->>PS: BEGIN
  PS->>EP: prepare(uow, payer, target)
  EP->>DB: SELECT … FROM course_session WHERE id=? FOR UPDATE
  EP->>CS: assert_not_suspended(member, today)
  EP->>EP: 場次開課、課程上架、尚未開始；無有效報名
  EP->>DB: SELECT count(*) 已報名＋出席＋缺席 vs 名額
  alt 額滿且未選候補
    EP-->>PS: DomainError SESSION_FULL
    PS->>PS: ROLLBACK（無付款紀錄）
    PS-->>M: 409，前端詢問是否加入候補
  else 額滿且距開始不足 2 小時
    EP-->>PS: DomainError WAITLIST_CLOSED
  else 可報名或可候補
    EP-->>PS: PreparedPayable(amount = pricing.simple_amount(price, discount))
    PS->>EP: apply_paid(uow, prepared)
    EP->>DB: INSERT INTO enrollment(status = enrolled 或 waitlisted)
    EP-->>PS: enrollment_id
    PS->>PR: insert(payment, source_id = enrollment_id)
    PS->>PS: COMMIT
    PS-->>M: 付款成功，報名狀態與（候補）順位
  end
```

100 人搶最後一個名額：全部在 `course_session` 列鎖上排隊，第一個 COMMIT 後，其餘人讀到名額已滿，各自回滾，沒有人被扣款（NFR-1）。

### 四、抽籤開獎與備取遞補（FR 2.10、R2／R12／R18，期末）

重點：開獎由排程觸發，每個抽籤時段一個交易；排序是種子的純函式，可重現。

```mermaid
sequenceDiagram
  participant T as Scheduler.run_due_jobs(now)
  participant LS as LotteryService
  participant LR as LotteryRepository
  participant D as domain.lottery
  participant CS as ComplianceService
  participant RS as ReservationRepository
  participant N as Notifier
  participant DB as PostgreSQL
  T->>LS: draw_due(now)
  LS->>LR: find_due_slots(now)（由 lottery_slot_rule 展開成具體時段：使用日前 3 天 00:00 已到、尚無 lottery_draw；無人登記的時段也會產生 lottery_draw，released = true）
  loop 每個抽籤時段（各自一個交易）
    LS->>LS: BEGIN
    LS->>LR: insert lottery_draw(seed = secrets.token_hex)，UNIQUE 防重複開獎
    LS->>LR: load registered entries（FOR UPDATE SKIP LOCKED）
    LS->>LS: 依 member_id 遞增順序鎖定這些會員列（AD-3：寫入 reservation 前必先鎖會員，且固定順序防死結）
    LS->>D: draw_order(seed, entry_ids)
    D-->>LS: 依 SHA-256(seed:entry_id) 遞增的順序
    loop 依序檢查資格
      LS->>CS: 是否停權中？
      LS->>RS: 中籤後會超過每日上限 R11？
      LS->>LS: 合格者依序為 won（1 位）、waitlisted（至多 5 位，記 draw_rank）；其餘 lost
    end
    alt 沒有合格者
      LS->>LR: lottery_draw.released = true（轉為一般時段）
    else 有中籤者
      LS->>RS: insert reservation(pending_payment, deadline=min(now+24h, start), lottery_entry_id)
      LS->>N: 通知中籤、備取（含順位）、未中
    end
    LS->>LS: COMMIT
  end
  Note over T,DB: 中籤者逾時由 expire_pending 取消（FR 2.5）
  T->>LS: promote_next(uow, slot)
  LS->>LR: 原中籤改 forfeited；鎖定下一位備取的會員列，取仍合格者（draw_rank 最小）
  LS->>RS: 為其 insert 新的 pending_payment 預約，新的繳費期限
  LS->>N: 通知遞補
  Note over LS: 備取用完或到達使用開始時間 → released = true；有人付款 → 其餘備取改 lost
```

### 五、模擬付款（既有場地預約）與待繳費逾時取消

```mermaid
sequenceDiagram
  actor M as 會員
  participant R as PaymentsRouter
  participant PS as PaymentService
  participant RP as ReservationPayable
  participant PR as PaymentRepository
  participant T as Scheduler
  participant RS as ReservationService
  M->>R: POST /payments {source_type: reservation, reservation_id, outcome: success}
  R->>PS: pay(principal, 'reservation', {reservation_id}, 'online_sim', 'success')
  PS->>PS: BEGIN
  PS->>RP: prepare()：鎖預約列；須為本人、pending_payment、now < payment_deadline
  RP-->>PS: PreparedPayable(amount = reservation.amount_payable)
  PS->>RP: apply_paid()：status → confirmed
  PS->>PR: insert(payment)；partial unique 擋重複付款
  PS->>PS: COMMIT
  Note over T,RS: 以下為不付款的情況
  T->>RS: expire_pending(now)（每 30 秒；FOR UPDATE SKIP LOCKED）
  RS->>RS: 逐筆在鎖內重查：仍 pending_payment 且 payment_deadline ≤ now
  RS->>RS: status → cancelled，cancel_reason = payment_timeout；不記違規點數
```

## 伍、期中與期末的分工標記

類別圖中標「期末」的方法、整個 `courses`、`compliance`、`reporting` 與 `LotteryService` 都是期末內容。期中不需實作，但 `payments` 的 `refund`、`PayableSource.apply_refunded` 須保留介面（可先拋 `NotImplementedError`），避免期末改動協定。

## 陸、錯誤碼與端點約定

| 項目 | 約定 |
| --- | --- |
| 錯誤碼 | 各模組 `errors.py` 定義，UPPER_SNAKE，例：`RESERVATION_OVERLAP`、`DAILY_CAP_EXCEEDED`、`OUT_OF_WINDOW`、`VENUE_FULL`、`ALREADY_INSIDE`、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED`、`SESSION_FULL`、`WAITLIST_CLOSED`、`SUSPENDED`、`PAYMENT_DEADLINE_PASSED`、`ALREADY_PAID`、`SLOT_IN_PAST`、`OUTSIDE_OPENING_HOURS`、`VENUE_CLOSED`、`FORBIDDEN`、`NOT_FOUND` |
| HTTP 狀態 | 400 格式、401 未登入、403 無權限、404 不存在、409 衝突（重疊、額滿、重複）、422 違反商業規則 |
| 路由 | `/api/v1` 前綴；資源複數 kebab-case；動作為子資源動詞 |
| 權限鍵 | `reserve`、`entry_scan`、`sell_ticket`、`review_category`、`manage_staff`、`manage_venue`、`manage_price`、`manage_ticket_type`、`view_all_payments` 等，單一對照表在 `platform/permissions.py` |
| 時間格式 | 回應一律 ISO 8601 帶 `+08:00`；純日期 `YYYY-MM-DD` |

## 柒、與 (c) 的對應

| (c) 章節 | 本文件對應 |
| --- | --- |
| 貳、模組劃分 | 參、各模組類別圖 |
| 伍、AD-2、AD-3 | 肆、循序圖（一）至（四） |
| 伍、AD-4、AD-5 | 貳.一 Clock；肆.四 與 肆.五 的排程 |
| 伍、AD-6 | 貳.二 PayableSource；肆.三 與 肆.五 |
| 伍、AD-13 | 貳.四 lottery.draw_order；肆.四 |
