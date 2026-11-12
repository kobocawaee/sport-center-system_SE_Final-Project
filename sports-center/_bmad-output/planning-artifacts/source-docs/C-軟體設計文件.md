> **參考副本**：由 `docs/` 下同名 Word 檔於 2026-11-12 自動轉出，正本以 Word 檔為準。圖片未轉換（標記為「[圖片：…]」），Word 修改後需重新轉換。

國　立　中　央　大　學

National Central University

資　訊　管　理　所

115 學年度資訊系統專案設計

軟體設計文件

Software Design

題　　目：運動中心整合管理系統

指導教授：許智誠　教授

組　　員：李柏翰　115423046

徐啟翔　115423047

楊宜蓁    115423053

施昀彤　115423057

中　華　民　國　1 1 5　年　11　月   06  日

目錄

壹、系統簡介	3

一、專案動機與目的	3

二、系統特色	3

三、使用者定位	4

貳、系統架構	5

一、系統架構圖	5

（一）前端層與同源代理	7

（二）Router 層（Controller 層）	8

（三）Service 層（業務邏輯層）	9

（四）Repository 層（資料存取層）	10

（五）Domain 純函式層	11

（六）排程與站內通知	12

二、軟體設計架構	13

（一）模組劃分	14

（二）模組依賴方向	14

（三）模組內檔案結構	15

參、容器與部署	16

肆、API 清單	17

一、會員與身分管理	17

二、場地預約	17

三、票券與入場管理	18

四、團體課程與候補	18

五、付款與退費	19

六、違規管理、營運儀表板與規則參數	19

伍、資料庫約束與索引	20

陸、架構決策（AD）	23

AD-1 — 模組擁有資料，跨模組只走公開 Service	23

AD-2 — 一個請求一個交易，副作用同交易	23

AD-3 — 並行正確性由資料庫保證（R8／NFR-1）	24

AD-4 — 時間只經 Clock，業務時區為台北（NFR-8／NFR-10）	24

AD-5 — 排程採 tick 模型，job 冪等	26

AD-6 — 付款：單一 Payment 帳本，來源以協定接入	26

AD-7 — 金額規則集中在一個計價函式	27

AD-8 — 派生狀態不落欄位，只有一個計算點	28

AD-9 — 規則參數集中，程式不寫死	29

AD-10 — 認證與授權	29

AD-11 — 通知與交易同生共死	30

AD-12 — API 契約與詞彙	30

AD-14 — Schema 只經 migration，約束寫在 DB，測試打真 PostgreSQL	31

AD-15 — 規則檢查可擴充，資料表欄位一次到位	31

柒、一致性慣例	32

捌、功能與非功能需求對照	34

一、FR 對照表	34

二、NFR 對照表	35

三、商業規則落點	35

# 壹、系統簡介

## 一、專案動機與目的

國民運動中心同時提供三種服務：球場與桌球室的場地預約、健身房與泳池的票券入場，以及團體課程。傳統作法下，三種服務各自以電話、櫃台排隊與紙本紀錄處理，造成以下問題：會員搶不到熱門時段、不知道健身房現在多少人；櫃台在尖峰時段排隊冗長，人工計算退費容易出錯；營運單位的資料分散在三處，無法一起分析使用率與營收。

本系統的目的是以一個會員帳號、一套資料整合三種服務：會員可線上完成預約、購票、報名、付款與退費，不必到櫃台排隊；場地預約先搶先贏、課程額滿自動候補遞補、未到場記點停權，讓資源分配公平；營運主管則能即時掌握在場人數、場地使用率、滿班率與營收。

## 二、系統特色

本系統提供場地預約、票券購買與刷卡入場、團體課程報名與候補、模擬付款與退費、違規管理與營運儀表板等完整功能，並具備以下設計特色：

- 三種服務共用一套帳號與付款帳本：場地預約、會員票券與課程報名都經同一個模擬付款流程寫入同一張付款紀錄表，付款紀錄只能新增、不能修改或刪除。

- 並行正確性由資料庫保證：以 PostgreSQL 的排他約束（EXCLUDE）、列鎖與唯一索引處理「100 人同時搶最後 1 個名額」的情境，只有 1 人成功，失敗者不會被扣款。

- 時間可模擬：所有「現在」都由單一 Clock 提供，測試與展示時可以快轉時間，驗證逾時取消、閉館自動離場等時間觸發的規則。

- 規則參數集中、關鍵操作可追蹤：每日預約上限、停權天數等數字集中管理，身分別審核、櫃台售票、代辦退費、違規撤銷與規則參數修改都記錄經手人員與時間。

系統示意圖如下：

[圖片：原文件此處有圖，未轉換]

## 三、使用者定位

本系統的使用者分為訪客、會員與四種員工角色。各角色登入後只看到其權限內的功能，且所有權限檢查都在伺服器端執行（FR 1.7、NFR-5）。

| 使用者 | 主要使用的功能 |
|---|---|
| 訪客 | 查詢即時在場人數、註冊會員 |
| 會員 | 預約場地、購買會員票券、報名課程、付款與退費、查詢我的紀錄、查看站內通知 |
| 工作人員 | 現場售票、刷卡入場與離場、場地點交、身分別審核、會員資料維護、代辦取消與退費、違規紀錄撤銷 |
| 教練 | 查看課表與報名名單、點名 |
| 營運主管 | 設定價格規則與身分別折扣、票種、課程、規則參數，查看營運儀表板與付款紀錄，撤銷違規紀錄 |
| 系統管理員 | 維護場地與員工帳號 |

# 貳、系統架構

## 一、系統架構圖

[圖片：原文件此處有圖，未轉換]

本系統整體採用前後端分離之三層式架構，後端再以模組化單體（Modular Monolith）組織：一個前端單頁應用、一個後端行程、一個 PostgreSQL 資料庫。各層所使用之技術與職責說明如下。

首先，前端層負責提供使用者操作介面。本系統前端採用 React 建構單頁式應用程式，以 TanStack Query 呼叫後端 API，API 型別由後端的 OpenAPI 文件自動產生。使用者包含訪客、會員與各角色員工，皆透過瀏覽器存取。前端與 API 以同源方式提供（開發時由 Vite dev proxy、展示時由反向代理轉送 /api），因此不需開放跨來源存取（CORS）。需要即時更新的在場人數，以每 5 秒輪詢取得，不另外建立 WebSocket 連線。

第二，後端應用層為系統核心，負責處理所有商業邏輯與系統流程。本系統後端採用 Python 搭配 FastAPI 框架，並依 (b) 軟體需求分析文件（以下簡稱需求文件）的六大模組（identity、booking、access、courses、payments、compliance）切分程式碼，每個模組擁有自己的資料表。模組內部依職責分為 Router、Service、Repository 三層，商業計算放在無 I/O 的 Domain 純函式。後端以簽章 token 放在 HttpOnly cookie 進行身分驗證，每個請求重新確認帳號，員工帳號停用即時失效。時間觸發的工作（逾時取消、閉館自動離場等）由同一行程內的排程每 30 秒執行一次，不另外使用訊息佇列。

最後，資料庫層負責系統所有資料的持久化儲存。本系統採用 PostgreSQL 作為唯一的資料庫，透過 SQLAlchemy ORM 存取、以 Alembic 管理資料表版本。時段不重疊、同一來源不重複付款、付款紀錄不可修改等規則，都以資料庫約束與 trigger 實作，作為並行正確性的最終防線。系統不使用 Redis 等快取：在場人數、候補順位等派生值都由資料即時計算，避免快取與實際資料不一致。證明文件存放於伺服器本機磁碟，資料庫只記錄相對路徑。

選擇單體而非微服務的理由：四人小組、單一運動中心、開發時程短；而並行正確性（R8）需要跨資料表的單一資料庫交易，單體最容易做對。

技術選型

| 項目 | 選擇 | 版本 |
|---|---|---|
| 資料庫 | PostgreSQL（需 btree_gist） | 18.6 |
| 後端 | Python、FastAPI、uvicorn | Python 3.12 以上、FastAPI 0.162.0、uvicorn 0.54.0 |
| ORM／migration | SQLAlchemy、Alembic、psycopg v3 | 2.1.6、1.20.1、3.3.6 |
| 驗證／序列化 | Pydantic | 2.14.2 |
| 排程計時器 | APScheduler（3.x） | 3.11.3 |
| 密碼雜湊 | argon2-cffi | 25.1.0 |
| 後端測試 | pytest | 9.2.0 |
| 前端 | React、Vite、React Router、TanStack Query | 19.3.1、8.3.5、7.18.5、5.105.0 |
| 容器 | Docker Compose（postgres＋api＋web） | — |

後端框架比較（FastAPI 對 Express）：決定採用 FastAPI，原因是組員較熟 Python、可沿用參考作品 C 的作法、OpenAPI 文件自動產生、Pydantic 與 SQLAlchemy 生態成熟。未採用的 Express 需自行補 OpenAPI 產生與 migration 工具。

各層的職責與禁止事項整理如下，後續（一）至（六）逐層說明。

| 層 | 責任 | 禁止 |
|---|---|---|
| Router（API） | 驗證輸入格式、檢查角色權限、呼叫 Service、將例外轉為統一錯誤格式 | 商業規則、直接查 DB |
| Service | 商業規則、開啟與結束交易、本人資料檢查、協調 Repository 與其他模組 | 組 SQL、回傳 ORM 物件給 Router |
| Repository | 唯一存取 SQL／ORM 的層，只存取自己模組的資料表 | 商業規則判斷 |
| Domain（純函式） | 計價、時段類型、退費計算、R 規則判斷 | 讀 DB、取系統時間 |

### （一）前端層與同源代理

其範圍是架構圖上方的「瀏覽器 → web（React SPA）→ /api 轉送」，詳細內容如下所示：

- 角色與定位

- 所有使用者（訪客、會員、員工）的唯一操作入口。

- 以同源方式把 /api/v1 請求轉送給後端，後端不直接對外暴露其他埠號。

- 負責的任務

- 依登入者的身分與角色顯示對應的選單與頁面；隱藏按鈕只是介面便利，不是安全邊界。

- 所有 API 呼叫經 TanStack Query，型別由 OpenAPI 產生，不手寫重複型別（AD-12）。

- 依錯誤回應的 code 顯示中文訊息，不比對 message 文字。

- 即時在場人數每 5 秒輪詢一次（FR 3.7）。

- 開啟模擬付款畫面時產生一個 Idempotency-Key，防止連點造成重複付款（AD-6）。

- 非功能性需求

- 支援最新版 Chrome 與 Edge 桌面版；會員 QR code 頁面須在手機版 Chrome 正常顯示（NFR-4）。

- 入場或離場後，在場人數在 10 秒內更新（FR 3.7）。

- 不應包含的部分

- 商業規則與權限的最終判斷。

- 金額計算：畫面上的金額一律以後端回傳值為準。

### （二）Router 層（Controller 層）

其範圍是後端應用層的「Router 層」，每個模組一個 router.py，詳細內容如下所示：

- 角色與定位

- 負責 API 請求的接收、欄位驗證與權限檢查。

- 不處理商業邏輯，只把驗證後的資料交給 Service。

- 功能描述

- 解析 HTTP 請求；狀態變更只用 POST、PUT、PATCH、DELETE，GET 不得有副作用。

- 以 Pydantic Schema 驗證請求內容，格式錯誤回 400。

- 以 require(permission) 套用 FR 1.7 權限表；未登入回 401，無權限回 403，且不回傳任何資料。

- 呼叫對應的 Service 方法。

- 由全域例外處理器把 DomainError 轉為統一格式 {"error": {"code", "message", "details"}} 與對應狀態碼（AD-12）。

- 回應中的日期時間一律為 ISO 8601 帶 +08:00。

- 不應包含的部分

- 資料庫查詢與 commit。

- 商業規則。

- 本人資料檢查（在 Service 層執行）。

### （三）Service 層（業務邏輯層）

其範圍是後端應用層的「Service 層」，每個模組一個 service.py，詳細內容如下所示：

- 角色與定位

- 系統商業邏輯的核心，負責交易、鎖定與規則檢查。

- 處理跨資料表與跨模組的流程，例如預約、付款、刷卡入場與報名。

- 功能負責項

- 交易管理：每個公開寫入函式以一個 UnitOfWork 包住全部變更，成功才 commit，有例外即 rollback（AD-2）。

- 資料一致性：以 SELECT … FOR UPDATE 依固定順序鎖定 member → venue／course_session → 來源列，避免死結（AD-3）。

- 依序執行商業規則檢查，例如預約的 8 項檢查清單（AD-15）。

- 本人資料檢查：會員只能存取自己的資料，查他人資源回 404；查詢付款紀錄時指定其他會員回 403。

- 呼叫其他模組的公開 Service（第一個參數傳入自己的 uow，不另開交易）。

- 在同一交易內寫入站內通知（AD-11）。

- 需要「現在」時一律從注入的 Clock 取得，不呼叫系統時間（AD-4）。

- 例外處理：商業規則不符時拋出 DomainError(code, details)，主要錯誤碼如下。

| 錯誤碼 | HTTP | 情境 |
|---|---|---|
| RESERVATION_OVERLAP | 409 | 時段已被他人預約（R1、R8） |
| DAILY_CAP_EXCEEDED | 422 | 超過每日預約上限（R10） |
| OUT_OF_WINDOW | 422 | 使用日不在預約窗口內（R9） |
| SLOT_IN_PAST | 422 | 時段已開始或已過去 |
| OUTSIDE_OPENING_HOURS | 422 | 時段或課程場次超出場地開放時間（FR 2.4、4.2） |
| VENUE_CLOSED | 422 | 場地不在開放時間內、維修中或停用，不能刷卡入場或預約（FR 2.4、3.4）；details.reason 為 outside_hours、maintenance 或 disabled |
| CHECKIN_WINDOW_CLOSED | 422 | 不在可點交時間內（FR 2.6）；details 含 window_start、window_end、reason（too_early 或 too_late） |
| RESERVATION_NOT_CONFIRMED | 422 | 預約不是「已確認」狀態，不能點交（FR 2.6）；details 含 reservation_status |
| VENUE_FULL | 409 | 在場人數已達容量（R4、R14） |
| ALREADY_INSIDE | 409 | 會員已在場內 |
| NO_VALID_TICKET | 422 | 沒有可用於該場地的會員票券（R3） |
| TICKET_VENUE_NOT_ENTRY | 422 | 票種的適用場地不是入場制場地（FR 3.1） |
| PAYMENT_DEADLINE_PASSED | 422 | 已超過繳費期限（R16） |
| ALREADY_PAID | 409 | 同一來源重複付款 |
| SESSION_FULL | 409 | 課程場次已額滿 |
| COURSE_VENUE_NOT_CLASSROOM | 422 | 課程的教室不是課程制場地（FR 4.1） |
| COURSE_SCHEDULE_CONFLICT | 409 | 修改課程的教練或教室後，與其他課程場次時間衝突（FR 4.1） |
| RULE_PARAMETER_OUT_OF_RANGE | 422 | 規則參數值超出合理範圍（FR 6.5） |
| SUSPENDED | 422 | 會員停權中（R7） |

- 跨表流程例子

- 預約場地：鎖 member → 惰性取消已逾期的待繳費預約 → 依序檢查 → 統計當日時數 → 計價 → 建立待繳費預約（EXCLUDE 約束擋重疊）。

- 模擬付款：來源 prepare（鎖來源、算金額）→ apply_paid（改狀態或建立來源）→ 寫入付款紀錄，三步同一交易。

- 刷卡入場：鎖 venue → 檢查是否已在場內 → 計算在場人數 → 選票並鎖 member_ticket → 建立入場紀錄 → 扣次。

- 報名課程：鎖 course_session → 確認名額 → 付款與建立報名同一交易，額滿則回滾、不產生付款紀錄。

### （四）Repository 層（資料存取層）

其範圍是後端應用層的「Repository 層」，每個模組一個 repository.py，詳細內容如下所示：

- 角色與定位

- 唯一存取 SQL／ORM 的層。

- 提供 Service 呼叫的高層方法，例如 lock_member()、count_hours()、find_open_entry()、insert(payment)。

- 注意事項

- 只存取自己模組擁有的資料表；跨模組資料一律經對方的公開 Service（AD-1）。唯一例外是唯讀的 reporting 模組。

- 不處理商業邏輯，也不 commit，交易由 Service 層控制。

- 查詢須有對應索引，例如待繳費逾時掃描只掃 status = 'pending_payment' 的部分索引。

- SQL／ORM 樣式

- 使用 SQLAlchemy 2.1 的 ORM 與 Core。

- 鎖定使用 SELECT … FOR UPDATE；排程取待處理項目使用 FOR UPDATE SKIP LOCKED。

- 資料庫的排他約束違反（ExclusionViolation）在此轉為 RESERVATION_OVERLAP。

- 會員票券的有效條件一律使用資料庫 view member_ticket_effective，不各自重寫（AD-8）。

- 必要的 Repository 模組

| 模組 | Repository |
|---|---|
| identity | MemberRepository、StaffRepository、CategoryRepository、NotificationRepository |
| booking | VenueRepository、PriceRuleRepository、ReservationRepository |
| access | TicketTypeRepository、MemberTicketRepository、EntryRepository |
| courses | CourseRepository、SessionRepository、EnrollmentRepository |
| payments | PaymentRepository |
| compliance | ViolationRepository、SuspensionRepository |

### （五）Domain 純函式層

其範圍是後端應用層的「Domain 純函式」，詳細內容如下所示：

- 角色與定位

- 放置無 I/O 的商業計算，輸入相同則輸出相同，可直接以單元測試驗證。

- 不讀資料庫，也不取系統時間，「現在」由呼叫端傳入。

- 主要函式

- pricing：場地預約與票券、課程的實付金額，先加總再四捨五入一次（R2、R11，AD-7）。

- time_slots：時段類型判定、預約窗口、營業時間內檢查、繳費期限計算（R9、R16）。

- refund：場地預約、計次卡、單次票與月票的退款金額（R3、R6、R13）。

- entry_hours：依入場與離場時間算出計費時數，不滿 1 小時以 1 小時計（R3）。

- 各函式的輸入輸出見 (d) 物件設計文件「貳、八、（四）Domain 純函式」。

### （六）排程與站內通知

其範圍是架構圖中的「Scheduler tick」與 Platform 的 notify，詳細內容如下所示：

- 角色與定位

- 執行所有時間觸發的工作，並在事件發生時送出站內通知。

- 排程在後端同一行程內執行，不另外使用訊息佇列或背景 worker；APScheduler 只負責每 30 秒呼叫一次 run_due_jobs(now)（AD-5）。

- 排程工作

| 工作 | 內容 | 規則 |
|---|---|---|
| expire_pending_reservations | 取消逾期未繳費的場地預約 | R16 |
| complete_finished_reservations | 使用結束時間到，將使用中的場地預約改為已完成 | FR 2.6 |
| auto_exit_at_closing | 閉館時為未離場者補登離場時間並依時數扣次 | R15 |
| mark_no_show | 過了可點交時間（開始後 15 分鐘）仍未點交的預約改為未到場並記點 | R7 |
| cancel_waitlist_at_cutoff | 開始前 2 小時取消未遞補的候補 | R5 |
| expire_pending_enrollments | 取消逾期未繳費的遞補報名，並遞補下一位 | R5 |

- 可觸發的站內通知事件（FR 1.9）

- 課程：候補遞補（含繳費期限）、遞補逾期取消、候補截止取消、課程場次停課。

- 場地：場地停用取消場地預約。

- 違規：記違規點數、停權開始。

- 通訊渠道

- 只有站內通知。Email、簡訊、推播不在本系統範圍內（需求文件「壹、四（二）」）。

- 可靠性設計

- 冪等：每個工作依「資料狀態＋現在時間」判斷是否到期，而不是「某個時刻觸發一次」，因此漏跑可補跑、重複跑無副作用。

- 不重複處理：以 FOR UPDATE SKIP LOCKED 取項目，處理前在鎖內重新檢查狀態；以 PostgreSQL advisory lock 確保同時只有一個 tick 在執行。

- 互不影響：每個待處理項目各開一個交易，單一項目失敗不影響其他項目。

- 通知與業務同交易：交易回滾時通知也不存在，不會出現「通知已送出但操作失敗」。

- 可測試：測試直接呼叫 run_due_jobs(fixed_now)，展示時可經開發用路由快轉時間並手動觸發 tick（僅非正式環境，AD-4）。

## 二、軟體設計架構

[圖片：原文件此處有圖，未轉換]

本系統採用 Python 的 FastAPI 作為核心應用框架，以模組化單體組織後端程式：六個業務模組各自擁有資料表，跨模組只能呼叫對方公開的 Service；每個模組內部再依 Router、Service、Repository 分層，搭配無 I/O 的 Domain 純函式，以及橫切的 platform（時鐘、認證、權限、規則參數、通知、排程）。

選擇此架構的原因在於其明確的模組邊界與分層職責。模組各自擁有資料，避免兩個模組直接改寫同一張表、繞過對方的規則；分層讓商業規則、交易控制與資料存取各有固定位置，Domain 純函式可以獨立做單元測試，Service 層的交易與鎖定可以用真實的 PostgreSQL 做整合與並行測試。四位組員可以依模組分工、平行開發，而所有模組仍在同一個資料庫交易中保證資料一致。

### （一）模組劃分

對應需求文件「壹、四（一）」，共六個模組，加上一個唯讀的報表模組與橫切的 platform。

| 模組 | 對應需求 | 擁有的資料表 | 可依賴的模組 |
|---|---|---|---|
| identity | 1.0 會員與身分管理 | member, staff, category_application, category_discount, notification | platform |
| booking | 2.0 場地預約 | venue, price_rule, reservation | identity, payments, compliance |
| access | 3.0 票券與入場管理 | ticket_type, member_ticket, entry | identity, booking（僅讀 venue）, payments |
| courses | 4.0 團體課程與候補 | course, course_session, enrollment | identity, booking（僅讀 venue）, payments, compliance |
| payments | 5.0 付款與退費 | payment | 無（只認 PayableSource 協定） |
| compliance | 6.0 違規管理 | violation, suspension | identity |
| reporting | 6.0 營運儀表板 | 無（唯讀報表，可讀任何資料表） | 全部（唯讀） |
| platform | 橫切 | rule_parameter, rule_parameter_log；另含 clock、auth、permissions、scheduler，以及 Notifier 協定（由 identity 實作） | 無 |

### （二）模組依賴方向

依賴方向必須無環：

[圖片：原文件此處有圖，未轉換]

### （三）模組內檔案結構

每個模組的檔案相同：router.py、service.py、repository.py、models.py、schemas.py、errors.py。

# 參、容器與部署

[圖片：原文件此處有圖，未轉換]

| 環境 | 用途 | 資料庫 | 開發用路由（/api/dev/*） |
|---|---|---|---|
| dev | 日常開發 | sports_dev | 啟用 |
| test | 自動化測試 | sports_test | 啟用 |
| demo | 課堂展示 | sports_demo（由 seed-demo 植入展示資料） | 啟用（允許 ENABLE_DEV_TOOLS=true），供展示時快轉時間 |
| production | 不實際部署，保留語意 | — | 必須關閉；ENABLE_DEV_TOOLS=true 時拒絕啟動 |

部署假設：單機 docker compose；閉館時間不跨午夜；證明文件存本機磁碟；不使用雲端與 CI/CD。

# 肆、API 清單

後端 API 採 REST＋JSON，所有路徑皆以 /api/v1 為前綴（下表省略前綴），完整規格以後端自動產生的 OpenAPI 文件為準（AD-12）。查詢只用 GET，狀態變更只用 POST、PUT、PATCH；錯誤統一回傳 {"error": {"code", "message", "details"}}。各端點可使用的角色列於「角色」欄，依 (b) 軟體需求分析文件 FR 1.7 權限表，由 Router 層的 require(permission) 檢查；會員只能存取自己的資料。

以下依模組列出各 API 的方法、路徑、用途與對應的功能需求，類別與方法設計見 (d) 物件設計文件。

## 一、會員與身分管理

| 方法 | 路徑 | 用途 | 角色 | 對應 FR |
|---|---|---|---|---|
| POST | /members | 會員註冊（訪客自行註冊，或工作人員代為註冊） | 訪客、工作人員 | FR 1.1 |
| POST | /auth/member/login | 會員登入 | 訪客 | FR 1.2 |
| POST | /auth/staff/login | 員工登入 | 員工 | FR 1.2 |
| POST | /auth/logout | 登出 | 已登入者 | FR 1.2 |
| POST | /auth/change-password | 修改密碼 | 已登入者 | FR 1.2 |
| GET | /members/me | 查詢個人資料與會員 QR code | 會員 | FR 1.3 |
| PATCH | /members/me | 修改個人資料 | 會員 | FR 1.3 |
| GET | /members | 依會員編號、姓名或電話查詢會員 | 工作人員 | FR 1.8 |
| PATCH | /members/{id} | 員工維護會員資料 | 工作人員 | FR 1.8 |
| POST | /category-applications | 提出身分別申請並上傳證明文件 | 會員 | FR 1.4 |
| GET | /category-applications | 查詢審核中的身分別申請 | 工作人員 | FR 1.5 |
| GET | /category-applications/{id}/certificate | 檢視身分別申請的證明文件 | 工作人員 | FR 1.5 |
| POST | /category-applications/{id}/review | 審核身分別申請（通過或駁回） | 工作人員 | FR 1.5 |
| GET | /staff | 查詢員工帳號 | 系統管理員 | FR 1.6 |
| POST | /staff | 新增員工帳號 | 系統管理員 | FR 1.6 |
| PATCH | /staff/{id} | 修改員工角色或停用帳號 | 系統管理員 | FR 1.6 |
| GET | /category-discounts | 查詢身分別折扣 | 營運主管 | FR 2.2 |
| PUT | /category-discounts | 調整身分別折扣 | 營運主管 | FR 2.2 |
| GET | /notifications/me | 查看站內通知 | 會員 | FR 1.9 |

## 二、場地預約

| 方法 | 路徑 | 用途 | 角色 | 對應 FR |
|---|---|---|---|---|
| GET | /venues | 查詢場地列表；系統管理員可帶 include_inactive=true 回全部狀態（開放、維修中、停用），其他人帶此參數回 403 | 已登入者 | FR 2.1、2.3 |
| POST | /venues | 新增場地 | 系統管理員 | FR 2.1 |
| PATCH | /venues/{id} | 修改場地資料與狀態（開放、維修中、停用） | 系統管理員 | FR 2.1、2.8 |
| GET | /price-rules | 查詢價格規則 | 營運主管 | FR 2.2 |
| POST | /price-rules | 新增或調整價格規則 | 營運主管 | FR 2.2 |
| GET | /venues/{id}/slots | 查詢場地空檔；回應含該會員同使用日同類型場地已預約時數（booked_hours）與每日上限時數（cap_hours） | 會員 | FR 2.3 |
| POST | /reservations | 預約場地；回應含 payment_deadline 與 server_now | 會員 | FR 2.4 |
| GET | /reservations/me | 查詢場地預約紀錄；待繳費列含 payment_deadline 與 server_now | 會員 | FR 2.7 |
| POST | /reservations/{id}/check-in | 場地點交 | 工作人員 | FR 2.6 |
| POST | /reservations/{id}/cancel | 取消場地預約並依規則退費 | 會員（本人）、工作人員 | FR 5.3 |
| GET | /counter/members/{member_no}/reservations | 查詢會員未來與進行中預約（代取消用） | 工作人員 | FR 5.3 |
| GET | /counter/checkin-candidates | 查詢會員當日可點交的預約 | 工作人員 | FR 2.6 |

## 三、票券與入場管理

| 方法 | 路徑 | 用途 | 角色 | 對應 FR |
|---|---|---|---|---|
| GET | /ticket-types | 查詢票種 | 會員、工作人員、營運主管 | FR 3.1、3.2 |
| POST | /ticket-types | 新增票種 | 營運主管 | FR 3.1 |
| PATCH | /ticket-types/{id} | 修改票種或停售 | 營運主管 | FR 3.1 |
| POST | /counter/tickets | 櫃台售票 | 工作人員 | FR 3.3 |
| POST | /venues/{id}/entry-scan | 刷卡入場 | 工作人員 | FR 3.4 |
| POST | /venues/{id}/exit-scan | 刷卡離場並依實際時數扣次 | 工作人員 | FR 3.5 |
| GET | /venues/occupancy | 查詢即時在場人數（訪客也可查詢） | 所有人（含訪客） | FR 3.7 |
| GET | /member-tickets/me | 查詢會員票券 | 會員 | FR 3.8 |
| GET | /entries/me | 查詢入場紀錄 | 會員 | FR 3.8 |

## 四、團體課程與候補

| 方法 | 路徑 | 用途 | 角色 | 對應 FR |
|---|---|---|---|---|
| GET | /courses | 查詢課程 | 營運主管 | FR 4.1 |
| POST | /courses | 新增課程 | 營運主管 | FR 4.1 |
| PATCH | /courses/{id} | 修改課程 | 營運主管 | FR 4.1 |
| GET | /coaches | 查詢啟用中教練（id、姓名） | 營運主管 | FR 4.1 |
| POST | /courses/{id}/sessions | 排定課程場次 | 營運主管 | FR 4.2 |
| POST | /sessions/{id}/cancel | 課程場次停課 | 營運主管 | FR 4.2 |
| GET | /sessions | 瀏覽可報名的課程場次 | 會員；營運主管（可帶 status、from、to、course_id 看全部場次與人數） | FR 4.2、4.3 |
| POST | /sessions/{id}/waitlist | 加入候補（不需付款） | 會員 | FR 4.4 |
| GET | /coach/sessions | 查看自己的課程場次 | 教練 | FR 4.7 |
| GET | /sessions/{id}/roster | 教練查詢報名名單；每列含 member_no、name、enrollment_id（出缺席），摘要含已報名人數、名額、候補人數 | 教練 | FR 4.7 |
| POST | /sessions/{id}/roll-call | 課程點名 | 教練 | FR 4.8 |
| POST | /enrollments/{id}/cancel | 取消報名 | 會員 | FR 4.5 |
| GET | /enrollments/me | 查詢報名紀錄；待繳費列含 payment_deadline 與 server_now | 會員 | FR 4.9 |

## 五、付款與退費

| 方法 | 路徑 | 用途 | 角色 | 對應 FR |
|---|---|---|---|---|
| GET | /payments/preview | 付款前試算實付金額 | 會員 | FR 5.1 |
| POST | /payments | 模擬付款（場地預約、會員票券、課程報名） | 會員 | FR 3.2、4.3、5.1 |
| GET | /payments | 查詢付款與退款紀錄（會員指定其他會員時回 403） | 會員（本人）、工作人員、營運主管 | FR 5.2、5.5 |
| POST | /payments/refund | 會員票券退費 | 會員（本人）、工作人員 | FR 5.4 |
| GET | /payments/refund-preview | 退款試算（唯讀、不寫入資料；source_type 為場地預約或會員票券，取消與退費確認對話共用）。權限：預約＝會員 reserve／工作人員 cancel_reservation_for_member；票券＝會員 request_refund／工作人員 refund_ticket_for_member | 會員（本人）、工作人員 | FR 5.3、5.4 |

## 六、違規管理、營運儀表板與規則參數

| 方法 | 路徑 | 用途 | 角色 | 對應 FR |
|---|---|---|---|---|
| GET | /violations | 查詢違規紀錄 | 會員（本人）、工作人員、營運主管 | FR 6.3 |
| POST | /violations/{id}/revoke | 撤銷違規紀錄 | 工作人員、營運主管 | FR 6.3 |
| GET | /members/{id}/suspension | 查詢會員停權狀態 | 工作人員、營運主管 | FR 6.2 |
| GET | /dashboard/occupancy | 儀表板：即時在場人數 | 營運主管 | FR 6.4 |
| GET | /dashboard/utilization | 儀表板：場地使用率 | 營運主管 | FR 6.4 |
| GET | /dashboard/fill-rate | 儀表板：課程滿班率 | 營運主管 | FR 6.4 |
| GET | /dashboard/revenue | 儀表板：營收統計 | 營運主管 | FR 6.4 |
| GET | /rule-parameters | 查詢規則參數 | 營運主管 | FR 6.5 |
| PUT | /rule-parameters/{key} | 修改規則參數 | 營運主管 | FR 6.5 |

# 伍、資料庫約束與索引

本系統共 19 張資料表，各表的欄位、型別與實體關聯圖見 (b) 軟體需求分析文件「參、五、實體關聯圖」。本章說明資料庫層級的約束與索引。

下列約束是並行正確性與資料一致性的根據，必須由 Alembic migration 建立，不能只在應用程式檢查。

| 資料表 | 約束 | 保證 |
|---|---|---|
| reservation | EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status IN ('pending_payment','confirmed','in_use','completed')) | R1 時段不重疊，頭尾相接不算衝突；R8 同一時段只有一人成功；使用中與已完成的預約仍占用時段 |
| reservation | CHECK (end_at > start_at)；CHECK (use_date = (start_at AT TIME ZONE 'Asia/Taipei')::date)；CHECK (status IN (…)) | use_date 與開始時間不會不一致；時段整點與營業時間內由 Service 檢查 |
| course_session | EXCLUDE USING gist (classroom_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE (status = 'open')；同樣一條作用於 coach_id | FR 4.2 同一教室、同一教練的課程場次不重疊；課程改教練或教室時須同步更新其未來場次，有衝突時整筆拒絕；場次須落在教室開閉館時間內由 Service 檢查 |
| payment | partial unique (member_id, idempotency_key) WHERE idempotency_key IS NOT NULL | 雙擊送出不會重複購買會員票券或重複報名 |
| payment | CHECK ((type = 'payment') = (idempotency_key IS NOT NULL)) | 付款必填防重複識別碼，退款為 NULL |
| payment | CHECK (type <> 'payment' OR method <> 'counter' OR staff_id IS NOT NULL) | 櫃台付款必須記錄經手員工（FR 3.3） |
| member_ticket（view） | member_ticket_effective：依 status、remaining_uses、end_date 與傳入日期算出有效／失效／已退費 | 所有 SQL 篩選共用同一套有效條件（AD-8） |
| payment | partial unique (source_type, source_id) WHERE type = 'payment' | 同一來源不可重複付款成功（FR 5.1） |
| payment | trigger 拒絕 UPDATE 與 DELETE；CHECK (amount > 0) | NFR-7 付款紀錄只能新增 |
| rule_parameter_log | trigger 拒絕 UPDATE 與 DELETE | NFR-9 規則參數修改紀錄不可改寫 |
| enrollment | partial unique (member_id, session_id) WHERE status IN ('enrolled','waitlisted','pending_payment') | 同一會員對同一場次只有一筆有效報名（FR 4.3） |
| violation | partial unique (source_type, source_id) WHERE revoked = false | 同一來源同時只有一筆未撤銷的違規紀錄（FR 6.1） |
| violation | CHECK ((revoked AND revoke_reason IS NOT NULL AND revoked_by IS NOT NULL AND revoked_at IS NOT NULL) OR (NOT revoked AND revoke_reason IS NULL AND revoked_by IS NULL AND revoked_at IS NULL)) | 撤銷原因、撤銷員工、撤銷時間與 revoked 一致（FR 6.3） |
| entry | partial unique (member_id, venue_id) WHERE exit_at IS NULL | 已在場內不可重複入場（FR 3.4） |
| member_ticket | CHECK (remaining_uses IS NULL OR remaining_uses >= 0) | 次數不為負 |
| ticket_type | CHECK ((kind = 'punch_card' AND uses IS NOT NULL) OR (kind <> 'punch_card' AND uses IS NULL)) | 只有計次卡記錄次數 |
| category_application | partial unique (member_id) WHERE status = 'pending' | FR 1.4 同時只能有一筆審核中的申請 |
| price_rule | unique (venue_id, time_type, effective_date) | 同場地、同時段類型、同生效日只有一筆 |
| category_discount | unique (category, effective_date) | 同身分別同生效日只有一筆 |
| member、staff | unique email／member_no／username | 帳號與會員編號唯一 |
| 全部列舉欄位 | CHECK (col IN (…))，值見「柒、一致性慣例」 | 狀態值只有一套寫法 |

主要索引（唯一索引已列於上表；以下為效能與排程查詢用）：

| 資料表 | 索引 | 用途 |
|---|---|---|
| reservation | (member_id, use_date) | R10 統計、查詢場地預約紀錄 |
| reservation | (payment_deadline) WHERE status = 'pending_payment' | 逾時取消排程只掃待繳費列 |
| reservation | (venue_id, use_date) | 查詢場地空檔 |
| entry | (venue_id) WHERE exit_at IS NULL | 在場人數、閉館自動離場 |
| member_ticket | (member_id, status) | 刷卡選票、查詢會員票券與入場紀錄 |
| enrollment | (session_id, status, enrolled_at) | 名額計算、候補順位 |
| enrollment | (payment_deadline) WHERE status = 'pending_payment' | 逾期取消排程只掃待繳費列 |
| payment | (member_id, created_at)、(source_type, source_id) | 付款紀錄查詢、退款合計 |

# 陸、架構決策（AD）

下列 14 條決策是跨模組一致性的契約。

## AD-1 — 模組擁有資料，跨模組只走公開 Service

- 適用範圍：全部模組

- 避免的問題：兩個模組各自寫同一張表、繞過規則直接改別人的狀態（例如 courses 直接 UPDATE payment）。

- 規則：每張表只有一個擁有模組，只有該模組的 Repository 可以 INSERT／UPDATE／DELETE。其他模組要改資料，必須呼叫擁有模組 service 的公開函式（模組 __init__.py 匯出者）。唯讀跨模組查詢可走對方的公開查詢函式；僅 reporting 可直接 JOIN 多模組的表。

## AD-2 — 一個請求一個交易，副作用同交易

- 適用範圍：FR 2.4, 3.2, 3.4, 4.3, 5.1, 5.3, 5.4, NFR-1, NFR-9

- 避免的問題：付款成功但來源狀態沒更新；名額已滿卻已扣款；操作成功但沒有留下經手人員。

- 規則：Service 的每個公開寫入函式在單一資料庫交易內完成全部變更，包括：來源狀態、Payment、notification、違規紀錄。Router 與 Repository 不得 commit。排程對每個待處理項目各開一個交易，單一項目失敗不影響其他項目。隔離等級維持 PostgreSQL 預設 READ COMMITTED，正確性靠 AD-3 的顯式鎖與約束，不依賴 SERIALIZABLE。跨模組呼叫規則： 凡是會被其他模組在寫入流程中呼叫的公開 Service 函式，第一個參數一律是呼叫者的 uow，函式內不得自行開新交易；只有直接由 Router 或排程呼叫的入口函式才開交易。這避免同一請求占用兩條連線造成鎖等待死結。

## AD-3 — 並行正確性由資料庫保證（R8／NFR-1）

- 適用範圍：FR 2.4, 3.4, 4.3, 5.1, R1, R8, R10, R4, R14, NFR-1

- 避免的問題：「先查再寫」的競態：重疊預約、超額報名、在場人數超過容量、重複付款。

- 規則：每個競爭點固定使用下列機制，不得改成只在應用程式檢查：

| 競爭點 | 機制 |
|---|---|
| 場地預約時段重疊（R1） | reservation 上的 EXCLUDE 約束（btree_gist）：(venue_id WITH =, tstzrange(start_at, end_at, '[)') WITH &&) WHERE status IN ('pending_payment','confirmed','in_use','completed')（in_use 與 completed 必須納入，否則點交後時段會被重複預約）。違反時轉為 RESERVATION_OVERLAP（409）。 |
| 每日預約上限（R10） | 先 SELECT … FOR UPDATE 鎖定該 member 列，再統計同使用日、同場地類型的待繳費＋已確認＋使用中＋已完成時數，再 INSERT。INSERT reservation 前都必須先鎖定該會員列。 |
| 入場人數上限（R4／R14） | SELECT … FOR UPDATE 鎖定該 venue 列，再計算 exit_at IS NULL 的 entry 數，再 INSERT。 |
| 課程名額（FR 4.3） | 鎖定該 course_session 列，計算已占用名額（已報名、出席、缺席與待繳費），在同一交易內完成「付款＋建立已報名」。額滿時回滾，不產生 Payment。 |
| 會員票券扣次 | 鎖定該 member_ticket 列後再讀剩餘次數並扣除。 |
| 重複付款 | payment 的 partial unique index：(source_type, source_id) WHERE type='payment'。 |
| 同一會員重複報名同場次 | partial unique index：(member_id, session_id) WHERE status IN ('enrolled','waitlisted','pending_payment')。 |

鎖順序（防死結）： 一個交易需要多把鎖時，固定依 member → venue／course_session → 來源列（reservation／member_ticket／enrollment）→ 寫入 payment 的順序取得，不得倒序。

## AD-4 — 時間只經 Clock，業務時區為台北（NFR-8／NFR-10）

- 適用範圍：R5, R7, R9, R15, R16, FR 2.5, 3.6, 4.4, 6.1, NFR-8, NFR-10

- 避免的問題：測試無法固定時間；程式裡混用 UTC、本地時間與 SQL now() 造成跨日錯誤。

- 規則：

- platform/clock.py 提供 Clock.now()，回傳帶 Asia/Taipei 的 aware datetime。Service、Domain、排程不得呼叫 datetime.now()／date.today()／SQL now()／CURRENT_DATE；需要「現在」一律由呼叫端傳入或取自注入的 Clock。

- 資料庫時間欄位一律 timestamptz；「使用日」「到期日」等純日期用 date，其值為台北日期，由 Clock 或 domain 的 taipei_date(dt) 換算。

- 開發用路由 POST /api/dev/clock（set／advance／reset）與 POST /api/dev/scheduler/tick 只在 dev、test、demo 環境啟用，production 必須關閉。關閉機制有三層，缺一不可：

- 不註冊：main.py 組裝時，僅當 Settings.dev_tools_enabled 為真才 include_router(dev_router)；否則路由不存在，請求得到 404。dev_tools_enabled 的值：ENABLE_DEV_TOOLS 有明確設定就依它；沒設定則 APP_ENV in {dev, test, demo} 為真、production 為假。demo 環境供課堂展示時快轉時間，因此開啟，啟動指令見專案 README。

- 啟動即擋：Settings 驗證器在 APP_ENV=production 且 ENABLE_DEV_TOOLS=true 時直接拋錯、拒絕啟動，環境變數無法在正式環境把它打開；APP_ENV=demo 允許 ENABLE_DEV_TOOLS=true。

- 時鐘不可被改：正式環境只實例化唯讀的 SystemClock；可設定的 OffsetClock 類別僅在 dev_tools_enabled 時才被建立，因此即使路由被誤開也沒有可改的時鐘。

- APP_ENV 缺省值為 production（安全預設），開發環境須明確設為 dev。OffsetClock 的狀態存在行程記憶體，因此 dev_tools_enabled 為真時應用只能以單一 worker 啟動，啟動檢查發現多 worker 即拒絕。

- 測試以同一介面注入固定時鐘；必有一個測試以 APP_ENV=production 啟動應用並斷言 /api/dev/* 回 404、ENABLE_DEV_TOOLS=true 時啟動失敗。

## AD-5 — 排程採 tick 模型，job 冪等

- 適用範圍：FR 2.5, 2.6, 3.6, 4.4, 6.1, R5, R7, R15, R16, NFR-10

- 避免的問題：排程漏跑就永遠漏處理；排程與使用者操作同時處理同一筆；測試必須真的等時間。

- 規則：系統只有一個排程入口 run_due_jobs(now)。每個 job 是一個函式 job(now)，依資料狀態與 now 判斷是否到期（例如「狀態為 pending_payment 且 payment_deadline ≤ now」），而不是「在某個時刻觸發一次」，因此補跑安全、重複跑無副作用。取待處理項目時使用 FOR UPDATE SKIP LOCKED，處理前在鎖內重新檢查狀態。APScheduler（3.x）只負責每 30 秒呼叫一次 run_due_jobs(Clock.now())；整合測試直接呼叫 run_due_jobs(fixed_now)。手動觸發的 /api/dev/scheduler/tick 與其受 AD-4 的三層機制同步開關；正式環境只剩 APScheduler 自動計時一條入口。job 清單：expire_pending_reservations（R16）、complete_finished_reservations（FR 2.6）、auto_exit_at_closing（R15）、mark_no_show（R7）、expire_pending_enrollments（R5）、cancel_waitlist_at_cutoff（R5）。排程行程以 PostgreSQL advisory lock 確保同時只有一個實例執行 tick。逾期待繳費的即時釋出（FR 2.5）： tick 有最多 30 秒延遲，而 EXCLUDE 約束不能使用 now()；因此預約建立流程在 INSERT 之前，於同一交易內先取消與目標時段重疊、且 payment_deadline ≤ now 的待繳費預約（惰性逾期），讓時段在期限一到就可被預約。

## AD-6 — 付款：單一 Payment 帳本，來源以協定接入

- 適用範圍：FR 5.1–5.5, 3.2, 3.3, 2.4, 4.3, NFR-7

- 避免的問題：三種服務各自實作付款；付款紀錄被改寫；退款超過付款；payments 與來源模組互相 import 成環。

- 規則：

- payments 是唯一寫入 payment 的模組。來源模組（booking／access／courses）實作 PayableSource 協定（prepare(uow, payer, target) → PreparedPayable、apply_paid(uow, prepared) → source_id、apply_refunded(uow, source_id, payment)），於啟動時註冊到 payments 的 registry；payments 只依賴該協定，不 import 來源模組。

- 付款流程：payments.pay(payer, source_type, target, method) 在同一交易內依序：prepare（鎖定來源或前置列、驗證可付款、算出金額）→ apply_paid（既有來源改為已付款，或建立來源列，回傳 source_id）→ INSERT 付款紀錄。任何一步拋 DomainError 即整筆回滾。

- 會員票券與直接報名在付款成功時才建立（FR 3.2、4.3）：它們的建立動作發生在 apply_paid，與付款紀錄同一交易，不先建立「待付款」列。場地預約與候補遞補則先有 pending_payment 列再付款（FR 2.4、4.6）；加入候補不經過付款（FR 4.4）。

- payment 只新增：資料庫 trigger 拒絕 UPDATE 與 DELETE。退款是 type='refund' 的新列，來源欄位與付款方式都與原付款相同，idempotency_key 為 NULL；payments.refund(...) 在鎖定來源列後確認「該來源退款合計 + 本次 ≤ 付款合計」。

- 付款失敗（使用者選「付款失敗」）不寫入任何列。

- 防重複送出： pay 要求 Idempotency-Key（前端每次開啟付款畫面產生一個 UUID）；payment 以 (member_id, idempotency_key) 唯一，重複送出回傳第一次的結果。這是會員票券與報名「付款時才建立來源」的情況下，唯一能擋雙擊重複購買的機制（來源尚不存在，(source_type, source_id) 約束無從發揮）。

- 退款責任分工： 來源被取消、停課、停用等狀態變更由來源模組的 Service 自己設定；apply_refunded 只處理退款專屬的來源標記（如 member_ticket → refunded）。避免兩邊都改同一個狀態。

## AD-7 — 金額規則集中在一個計價函式

- 適用範圍：R2, R11, FR 2.2, 2.3, 2.4, 3.2, 3.3, 4.3, 5.3, 5.4

- 避免的問題：同一筆交易在預約、購票、報名三處各自四捨五入，結果差 1 元；時段類型判定不一致。

- 規則：

- 金額一律為整數新台幣（INTEGER）；折扣率 NUMERIC(3,2)；程式中不使用浮點數計算金額。

- domain/pricing.py 是唯一的計價入口：reservation_amount(slots, rules, discount)、simple_amount(price, discount)；先把所有項目價格 × 折扣加總，最後只四捨五入一次（FR 2.2）。時段類型判定（週六日＝假日、其餘＝平日，國定假日不特別處理）只在此檔實作。價格規則取「使用日已生效且生效日最晚」一筆；身分別折扣率取「建立交易當天（Clock）已生效且生效日最晚」一筆（修改折扣只影響之後建立的交易，FR 2.2），兩者的基準日不同，不可共用同一個 on_date 參數。

- 計算出的實付金額在建立交易時寫入該列（amount_payable）；之後身分別或折扣變動不改寫既有交易。

- 計次卡退款公式與取整只在 domain/refund.py 實作。

## AD-8 — 派生狀態不落欄位，只有一個計算點

- 適用範圍：FR 3.7, 3.8, 4.4, 4.6, 6.2, 6.3, R4, R12, R7

- 避免的問題：快取欄位與真實資料不一致（人數對不上、停權沒解除、票券過期仍顯示有效）。

- 規則：下列值不存成可更新欄位，一律由單一函式從來源資料算出：

| 值 | 計算點 |
|---|---|
| 在場人數 | access.occupancy(venue_id) ＝ entry 中 exit_at IS NULL 的筆數 |
| 課程候補順位 | 同場次、狀態 waitlisted 的報名依 (enrolled_at, id) 排序的名次 |
| 會員票券是否失效 | member_ticket.effective_status(today)：refunded 為落欄位；其餘依剩餘次數與到期日於讀取時判定（到期日當天仍有效）。SQL 篩選（刷卡選票、會員資料維護的有效票券）一律使用資料庫 view member_ticket_effective，不得各自重寫條件，避免與 Python 函式不一致 |
| 停權中 | compliance.active_suspension(member_id, now)：依 suspension 表（start_date ≤ today ≤ end_date 且未取消） |
| 違規點數 | 最近一次停權開始後、未撤銷的 violation 筆數；計入某次停權門檻點數的紀錄，指該次停權開始前、上一次未取消的停權之後，未撤銷的 violation；Member 表不存停權結束日（刻意偏離需求文件的資料需求，改由 suspension 表為準） |

## AD-9 — 規則參數集中，程式不寫死

- 適用範圍：R1–R16 的可調數值, FR 6.5, NFR-9, NFR-10

- 避免的問題：每日上限、窗口天數、停權天數等數字散落在多處程式碼，測試無法調整。

- 規則：可調數值（預約窗口 14 天、每日上限 2 小時、停權門檻 3 點、停權天數 30、手續費 10%、在場容量由 venue 欄位而非參數、候補截止 2 小時、繳費期限 24 小時（場地預約與候補遞補共用）、點交前後 15 分鐘等）存在 rule_parameter（key／value／型別），預設值由 migration 植入。只能經 RuleParams.get(key) 讀取，寫入前由 Service 檢查範圍（比例介於 0 到 1 之間；天數、小時與點數都是大於 0 的整數），超出時回傳 RULE_PARAMETER_OUT_OF_RANGE；寫入須同交易寫 rule_parameter_log。身分別折扣不是規則參數，存 category_discount。

## AD-10 — 認證與授權

- 適用範圍：FR 1.1–1.8, NFR-3, NFR-5

- 避免的問題：只靠前端隱藏按鈕；會員讀到他人資料；停用的員工帳號仍可操作；員工與會員身分混淆。

- 規則：

- 會員與員工分表（member、staff），登入端點分開；Principal = {kind: member|staff, id, role}。角色固定為 front_desk | coach | ops_manager | sys_admin（會員無角色）。

- 以簽章 token 放在 HttpOnly cookie 傳遞；每個請求都重新查 DB 確認帳號存在；員工另查 staff.status，停用即時失效（FR 1.6）。密碼以 argon2 雜湊（NFR-3），不記錄明文。

- 權限表（FR 1.7）只存在 platform/permissions.py 一處，以 require(permission) 依賴套用在 Router。本人資料檢查在 Service 層（member_id == principal.id），不在 Router。未授權一律回 403 且不帶資料；查他人資源回 404；查詢付款紀錄時指定其他會員回 403。

- Cookie 設 HttpOnly、SameSite=Lax；所有狀態變更只用 POST／PUT／PATCH／DELETE，GET 不得有副作用；前端與 API 以同源方式提供（Vite dev proxy、正式以反向代理），因此不開 CORS。

- 系統第一個系統管理員帳號由 CLI python -m app.cli create-admin 建立（FR 1.6 需要既有管理員才能新增員工），示範資料由 python -m app.cli seed-demo 植入；兩者不是 HTTP 端點。

## AD-11 — 通知與交易同生共死

- 適用範圍：FR 1.9

- 避免的問題：通知寄出但交易回滾。

- 規則：站內通知由事件擁有者的 Service 呼叫 Notifier.notify(uow, member_id, event_type, payload)，同交易寫入。Notifier 是 platform 內的協定，由 identity 的 NotificationService 實作並在啟動時註冊（notification 表仍只由 identity 寫入，platform 不依賴 identity）。

## AD-12 — API 契約與詞彙

- 適用範圍：全部模組

- 避免的問題：前後端欄位、狀態值、錯誤格式各寫各的；中英文狀態混用。

- 規則：

- REST + JSON，前綴 /api/v1，OpenAPI 為契約的唯一來源；前端型別由 OpenAPI 產生，不手寫重複型別。

- 錯誤回傳 {"error": {"code": "UPPER_SNAKE", "message": "<繁中>", "details": {}}}；code 定義在各模組 errors.py，前端依 code 分支，不比對 message。狀態碼：400 格式錯誤、401 未登入、403 無權限、404 不存在、409 衝突（重疊、額滿、重複）、422 違反商業規則。含 payment_deadline 的回應一律附 server_now（台北時間），供前端計算剩餘時間。

- DB、API、程式中的列舉值一律英文 snake_case；中文只出現在前端字典。需求文件術語對應的英文識別碼見「柒、一致性慣例」。

- 日期時間以 ISO 8601 帶 +08:00 輸出；純日期為 YYYY-MM-DD（台北日期）。

## AD-14 — Schema 只經 migration，約束寫在 DB，測試打真 PostgreSQL

- 適用範圍：全部模組, NFR-1, NFR-7

- 避免的問題：各人本機 schema 不同；以 SQLite 測試時漏掉 EXCLUDE／trigger／部分索引，導致並行測試無意義。

- 規則：所有 schema 變更（含 extension、EXCLUDE、trigger、partial index、預設參數資料）只能由 Alembic migration 產生，不使用 create_all。狀態值以 CHECK 約束限制。測試一律連真 PostgreSQL（docker compose 的 test 資料庫），不使用 SQLite。並行測試用多執行緒、各自獨立連線。

## AD-15 — 規則檢查可擴充，資料表欄位一次到位

- 適用範圍：FR 2.4, 2.5, 4.x, 6.x

- 避免的問題：日後新增規則檢查（例如停權）時需要重寫預約流程。

- 規則：預約建立的規則檢查是一條依 FR 2.4 順序（場地開放 → 營業時間內 → 停權 R7 → 窗口 R9 → 時段尚未開始 → 重疊 R1 → 每日上限 R10）執行的 check 清單，第一個失敗者決定回傳的錯誤。「營業時間內」（時段須整點、同一天、落在 venue 開閉館時間內）與「時段尚未開始」（start_at > now）已納入需求文件（FR 2.4 條件 2、5）。新增規則只需在清單中加入 check，不改流程。各資料表（reservation、payment、entry、member_ticket、rule_parameter 等）欄位依需求文件一次到位，包含後續功能才用到的欄位（如 cancel_reason 的 venue_closed），避免日後改欄位型別或 CHECK；課程、違規等功能專用的表可延後建立。

# 柒、一致性慣例

| 項目 | 慣例 |
|---|---|
| 主鍵 | 各表 id BIGINT GENERATED ALWAYS AS IDENTITY；對外識別碼只有 member_no（M + 6 位數字，唯一，QR code 內容） |
| 欄位命名 | snake_case；時間 *_at（timestamptz）、日期 *_date；外鍵 <entity>_id；金額 amount_*（整數元） |
| 表名 | 單數 snake_case（member_ticket、course_session）；ORM 類別 PascalCase；與需求文件的對應：Member→member、Staff→staff、Venue→venue、PriceRule→price_rule、Reservation→reservation、TicketType→ticket_type、MemberTicket→member_ticket、Entry→entry、Course→course、CourseSession→course_session、Enrollment→enrollment、Payment→payment |
| 狀態列舉 | 見下表 |
| 路由 | 資源複數 kebab-case：/reservations、/member-tickets；動作以子資源動詞：POST /reservations/{id}/cancel、POST /payments；路徑不帶角色，權限一律由 require(permission) 檢查；只有同一種資料需要另一個員工視角的集合時，才以角色作前綴：/counter/…（工作人員，例如 /counter/tickets）、/coach/…（教練，例如 /coach/sessions）；/staff 專指員工帳號資源（FR 1.6） |
| 前端 | frontend/src/features/<module>/；與後端模組同名；API 呼叫經 TanStack Query；頁面不直接 fetch |
| 錯誤 | Service 丟 DomainError(code, details)；Router 層統一轉成 AD-12 格式；不吞例外、不回傳 200 帶錯誤 |
| 日誌 | JSON 結構化日誌輸出到 stdout，欄位含 request_id、principal、now（Clock 時間）；不記錄密碼與 token |
| 設定 | 環境變數經單一 Settings（pydantic-settings）；APP_ENV ∈ dev\|test\|demo\|production，缺省 production |
| 場地類型 | venue_type 存入前做 trim 與全形半形正規化，並建立正規化後的唯一性比對；前端新增場地時優先從既有類型選擇，避免打字差異讓 R10 的計算單位分裂 |
| 檔案上傳 | 證明文件存 storage/certificates/，DB 只存相對路徑；僅 JPG／PNG／PDF，≤ 5 MB，檔名以 UUID 命名；不以靜態目錄對外提供，只能經需登入的端點讀取（工作人員可讀全部、會員只能讀自己的） |
| 測試 | tests/unit（domain，純函式）、tests/integration（真 DB＋固定 Clock）、tests/concurrency；規則測試以 R<n> 命名檔或標記 |

狀態列舉（DB／API 值）

| 實體 | 值 |
|---|---|
| reservation.status | pending_payment confirmed in_use completed no_show cancelled；cancel_reason：payment_timeout member_cancelled staff_cancelled venue_closed |
| enrollment.status | enrolled waitlisted pending_payment cancelled attended absent |
| member_ticket.status（落欄位） | active refunded（expired／exhausted 為派生，見 AD-8） |
| venue.status／usage_mode | open maintenance disabled；reservation entry course |
| payment.type／source_type／method | payment refund；reservation member_ticket enrollment；online_sim counter |
| ticket_type.kind | single punch_card monthly |
| time_type | weekday holiday |
| category | general senior disability local_resident |
| role | front_desk coach ops_manager sys_admin |

# 捌、功能與非功能需求對照

## 一、FR 對照表

欄位：模組＝實作所在模組；資料表＝主要讀寫的表；AD＝受哪些決策約束。

| FR | 功能 | 模組 | 主要資料表 | AD |
|---|---|---|---|---|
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
| 3.5 | 刷卡離場 | access | entry, member_ticket | 8 |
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

## 二、NFR 對照表

| NFR | 需求 | 設計對應 | AD |
|---|---|---|---|
| NFR-1 | 並行正確性 | EXCLUDE 約束、列鎖、partial unique index | 3, 14 |
| NFR-2 | 效能 | 單體加索引；派生值即時計算但範圍小；以 hey 工具進行負載測試驗證 | 8 |
| NFR-3 | 安全：密碼 | argon2；Pydantic 驗證密碼格式 | 10 |
| NFR-4 | 相容性 | React SPA；QR 頁面響應式 | — |
| NFR-5 | 安全：權限 | require(permission) ＋ Service 本人檢查 | 10 |
| NFR-7 | 資料一致性 | trigger ＋ 退款合計檢查 | 6 |
| NFR-8 | 時間 | Clock ＋ timestamptz ＋ 台北日期 | 4 |
| NFR-9 | 可稽核性 | 各表記錄經手人員：reviewer_id、staff_id、revoked_by、changed_by | — |
| NFR-10 | 可測試性 | Clock 埠 ＋ tick 排程 ＋ 開發用路由（三層關閉機制） | 4, 5 |

## 三、商業規則落點

| 規則 | 落點 | 規則 | 落點 |
|---|---|---|---|
| R1 | reservation EXCLUDE 約束 | R9 | booking 預約檢查 pipeline ＋ rule_parameter |
| R2 | domain/pricing | R10 | booking：鎖 member 列後統計 |
| R3 | access 入場與離場扣次；domain/refund | R11 | domain/pricing（折扣）；單一入口 |
| R4 | access：鎖 venue 後計數 | R12 | access 票券選用與扣次 |
| R5 | courses 候補截止；scheduler | R13 | domain/refund |
| R6 | domain/refund 與取消流程 | R14 | access：以 venue 容量判斷 |
| R7 | compliance；AD-8 | R15 | scheduler auto_exit_at_closing |
| R8 | AD-3 | R16 | scheduler expire_pending_reservations |
