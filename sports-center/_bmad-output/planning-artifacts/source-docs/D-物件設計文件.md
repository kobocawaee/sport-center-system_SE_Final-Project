> **參考副本**：由 `docs/` 下同名 Word 檔於 2026-11-12 自動轉出，正本以 Word 檔為準。圖片未轉換（標記為「[圖片：…]」），Word 修改後需重新轉換。

[圖片：原文件此處有圖，未轉換]

國　立　中　央　大　學

National Central University

資　訊　管　理　所

115 學年度資訊系統專案設計

物件設計文件

Object Design Document

題　　目：運動中心整合管理系統

指導教授：許智誠　教授

組　　員：李柏翰	115423046

徐啟翔	115423047

楊宜蓁	115423053

施昀彤	115423057

中　華　民　國　1 1 5　年　1 1　月　4　日

目錄

壹、系統簡介	2

一、系統簡介與特色	2

二、軟體架構圖	3

（一）前端客戶端層	4

（二）API 與安全邊界層	4

（三）後端應用層	4

（四）交易、排程與共用平台	5

（五）資料儲存層	6

貳、物件設計	7

一、會員與身分管理模組	8

二、場地預約模組	9

三、票券與入場管理模組	10

四、團體課程與候補模組	11

五、付款與退費模組	12

六、違規管理模組	13

七、營運儀表板與規則參數模組	14

八、共用介面與基礎物件	14

九、整體模組設計	17

# 壹、系統簡介

## 一、系統簡介與特色

本系統為運動中心場地預約、票券入場、團體課程與付款退費的整合管理平台，將原本各自獨立的場地預約、票券入場與課程報名三項服務整合為「一個帳號、一套付款紀錄」，並以系統自動執行時段衝突檢查、身分別折扣計價、每日預約上限、入場人數上限、候補遞補、違規記點與停權等商業規則，減少人工判斷與爭議。

系統採模組化單體（Modular Monolith）加分層架構：一個 FastAPI 後端行程、一個 PostgreSQL 資料庫與一個 React 單頁應用。後端依需求文件切分為會員與身分、場地預約、票券與入場、團體課程與候補、付款與退費、違規管理六大模組，另有唯讀的營運儀表板與橫切的 platform。併發正確性由資料庫的列鎖定、唯一約束與 EXCLUDE 約束保證，同一時段不會重複預約、場館不會超過容量、課程不會超賣；所有時間由可替換的 Clock 提供，使排程與逾時取消都能被測試與展示重現，協助運動中心提升櫃台效率、降低人工錯誤並改善會員使用體驗。

## 二、軟體架構圖

[圖片：原文件此處有圖，未轉換]

圖 1　運動中心整合管理系統軟體架構圖

### （一）前端客戶端層

系統前端以 React + Vite 建置單頁應用，以網頁形式提供會員端與員工後台，會員另可於手機瀏覽器開啟 QR code 頁供櫃台掃描入場。前端只負責介面呈現與操作互動，透過 /api/v1 的 REST + JSON 介面與後端溝通，型別由 OpenAPI 產生，不包含任何商業規則；場館即時人數以每 5 秒輪詢更新。

### （二）API 與安全邊界層

所有請求由 FastAPI 的 Router 進入，負責輸入格式驗證、身分認證與角色權限檢查。登入後以簽章 token 存放於 HttpOnly、SameSite=Lax 的 Cookie，每個請求都重新確認帳號，員工帳號停用即時失效；權限對照表集中於 platform/permissions.py，以 require(permission) 套用在 Router。商業規則不符時 Service 拋出 DomainError(code, details)，由全域例外處理器轉為統一錯誤格式 {"error": {code, message, details}} 與對應 HTTP 狀態碼。

### （三）後端應用層

後端每個模組由四類物件組成，呼叫方向固定為 Router → Service → Repository，Domain 純函式由 Service 呼叫，以達到職責分離。

1. Router 層

命名為 <Module>Router（FastAPI APIRouter），負責解析 Pydantic 請求、以 require(permission) 檢查權限、呼叫 Service 並回傳回應，僅作為請求進入系統之入口；不得撰寫商業規則、SQL 或 commit。

2. Service 層

命名為 <Entity>Service，為系統之核心業務邏輯層，負責開啟 UnitOfWork 交易、套用商業規則、本人資料檢查，並協調 Repository 與其他模組的公開 Service；站內通知也在同一交易內寫入。Service 不直接組 SQL。

3. Repository 層

命名為 <Entity>Repository，集中處理該模組資料表的 CRUD 與鎖定查詢（for_update），只存取自己模組擁有的資料表，不做商業規則判斷、不自行 commit。

4. Domain 純函式

如 pricing.reservation_amount，為無 I/O 的計算函式（計價、時段類型、退費金額），不讀資料庫、不取系統時間，因此可單獨做單元測試。

### （四）交易、排程與共用平台

platform 提供各模組共用的基礎物件，以一個請求一個交易、副作用同交易為原則：

- UnitOfWork：Service 以 with self._uow_factory() as uow: 開啟交易；離開區塊且無例外時 commit，有例外時 rollback。Repository 透過 uow.session 工作。

- 跨模組呼叫的 uow 規則：會被其他模組在寫入流程中呼叫的公開 Service 函式（例如 MemberService.lock_member、VenueService.get、CategoryService.discount_rate）第一個參數一律是呼叫者的 uow，不自行開交易。本文件類別圖為簡潔省略此參數。

- Principal：登入者，kind 為 member 或 staff，員工另有 role；由 Router 的相依注入取得，作為 Service 方法的第一個參數。

- Scheduler：APScheduler 每 30 秒呼叫 run_due_jobs(now)，執行待繳費逾時取消、使用結束自動完成、閉館自動出場等 job，每個 job 皆為冪等。

- Clock、Notifier、RuleParams：分別提供目前時間、站內通知與規則參數，詳見貳、八。

### （五）資料儲存層

所有交易資料儲存於 PostgreSQL 18，共 19 張資料表，每個模組只擁有自己的資料表；時段不重疊、課程場次不衝突等規則以 EXCLUDE 約束（btree_gist）與部分唯一索引寫在資料庫層，作為併發的最終防線。身分別證明文件存放於本機磁碟 storage/certificates，資料表只記錄相對路徑。

# 貳、物件設計

本章依模組列出類別圖。圖中由左至右為 Router → Service → Repository → 資料實體（«entity»，屬性取自 (b) 軟體需求分析文件「參、五、實體關聯圖」）；只列對外責任的關鍵方法，實作可再拆輔助方法。虛線箭頭表示依賴其他模組的公開 Service，空心三角虛線表示實作協定。類別與方法名稱以 Python 命名（PascalCase 類別、snake_case 方法），實作時以程式碼為準。

## 一、會員與身分管理模組

[圖片：原文件此處有圖，未轉換]

圖 2　會員與身分管理模組（identity）類別圖

會員與身分管理模組負責會員註冊、會員與員工登入、個人資料維護、身分別申請審核、身分別折扣設定與員工帳號管理。AuthService 分別處理會員與員工登入並將 token 解析為 Principal；MemberService 提供 lock_member、find_by_member_no 等公開方法供預約與入場流程使用；CategoryService.discount_rate 依交易當天回傳身分別折扣率；NotificationService 實作 platform 的 Notifier 協定，是唯一寫入 notification 資料表的物件。此模組是其他模組取得會員身分與折扣的基礎。

## 二、場地預約模組

[圖片：原文件此處有圖，未轉換]

圖 3　場地預約模組（booking）類別圖

場地預約模組負責場地與價格維護、可預約時段查詢、場地預約、點交與取消。ReservationService.create 先鎖定會員列，再交由 ReservationChecks 依需求 FR 2.4 的順序檢查：場地開放、營業時間內、會員未停權（R7）、可預約期間（R9）、時段尚未開始、不重疊（R1）、每日上限（R10）。金額由 Domain 的 pricing.reservation_amount 計算，建立的預約為待繳費狀態，逾時由排程呼叫 expire_pending 取消。工作人員以 check_in 點交後預約改為使用中，到了結束時間由排程呼叫 complete_finished 改為已完成。ReservationPayable 實作付款模組的 PayableSource 協定，付款成功時把預約改為已確認。

## 三、票券與入場管理模組

[圖片：原文件此處有圖，未轉換]

圖 4　票券與入場管理模組（access）類別圖

票券與入場管理模組負責票種設定、會員票券查詢、櫃台售票，以及刷卡入場、出場與在場人數統計。EntryService.scan_in 鎖定場館列後計算在場人數，確保同時刷卡也不會超過容量；檢查順序為：找得到會員 → 場地開放且在開放時間內 → 會員不在場內 → 在場人數未達容量 → 有可用的會員票券。MemberTicketService.pick_ticket 依「月票 → 到期日最早的計次卡 → 單次票」挑選可用票券並扣次。單次票與計次卡每次可使用 1 小時，EntryService.scan_out 與 auto_exit_at_closing 依實際停留時數再扣次，次數不足時扣到 0。在場人數不另存欄位，而由 exit_at IS NULL 的入場紀錄即時計算；閉館時由排程呼叫 auto_exit_at_closing 自動出場。MemberTicketPayable 實作 PayableSource，付款成功時建立會員票券。新增或修改票種時，TicketTypeService 檢查適用場地為入場制（usage_mode = entry），否則拋出 TICKET_VENUE_NOT_ENTRY。

## 四、團體課程與候補模組

[圖片：原文件此處有圖，未轉換]

圖 5　團體課程與候補模組（courses）類別圖

團體課程與候補模組負責課程與場次排程、報名、候補遞補、教練點名與停課退款。新增或修改課程時，CourseService 檢查教室須為課程制場地，否則拋出 COURSE_VENUE_NOT_CLASSROOM；修改教練或教室時一併更新未來場次，有衝突則拋出 COURSE_SCHEDULE_CONFLICT。排定場次時，SessionService.schedule 檢查場次時間落在教室的開閉館時間內，否則拋出 OUTSIDE_OPENING_HOURS。有名額時，報名與付款在同一交易內完成：EnrollmentPayable.prepare 鎖定場次列並檢查名額與停權，apply_paid 建立已報名的報名紀錄。額滿時由 EnrollmentService.join_waitlist 建立候補報名，不需付款。候補順位不存欄位，依 (enrolled_at, id) 推算；有人取消時 EnrollmentService.promote_waitlist 將第一位改為待繳費並保留名額，繳費期限為 24 小時且不晚於開課；逾期由 expire_pending 取消並遞補下一位；開課前兩小時由 cancel_waitlist_at_cutoff 取消剩餘候補。點名缺席時呼叫違規模組記點。

## 五、付款與退費模組

[圖片：原文件此處有圖，未轉換]

圖 6　付款與退費模組（payments）類別圖

付款與退費模組以單一 payment 帳本記錄所有付款與退款，並只認 PayableSource 協定、不 import 來源模組。booking、access、courses 各實作一份 PayableSource 並於啟動時以 register 註冊。PaymentService.pay 的順序固定：以 (member_id, idempotency_key) 查是否已處理過，有就直接回傳第一次的結果 → outcome == 'failed' 直接回傳失敗、不寫任何列 → prepare → apply_paid → 寫入 payment；後三步在同一個 UnitOfWork 內，避免重複扣款或付款成功卻沒有建立來源資料。PaymentService.refund 新增的退款列沿用原付款的 method，idempotency_key 為 NULL。

## 六、違規管理模組

[圖片：原文件此處有圖，未轉換]

圖 7　違規管理模組（compliance）類別圖

違規管理模組負責記錄場地預約未到場、課程缺席等違規點數，並依門檻自動停權。record_violation 在同一交易內完成：寫入違規紀錄 → 重新計算點數 → 點數達門檻且目前不在停權中時寫入停權紀錄 → 發送通知。員工可透過 revoke 撤銷違規，系統依 FR 6.3 重算點數，被撤銷的紀錄計入目前停權的門檻點數時取消停權；revoke_by_source 供教練更正點名（缺席改出席）時由課程模組呼叫，操作者為該教練，不經過員工撤銷權限。停權狀態只以 suspension 資料表為唯一來源，預約與報名流程透過 assert_not_suspended 檢查。

## 七、營運儀表板與規則參數模組

[圖片：原文件此處有圖，未轉換]

圖 8　營運儀表板（reporting）與規則參數（platform）類別圖

營運儀表板模組提供即時在場人數、場地使用率、課程滿班率與營收統計。DashboardQueries 是全系統唯一可直接 JOIN 多個模組資料表的類別，且只做唯讀查詢。規則參數由 platform 的 RuleParams 集中管理（如每日預約上限、停權門檻、計次卡手續費比例），預設值由 migration 植入，修改時先檢查參數範圍，超出時拋出 RULE_PARAMETER_OUT_OF_RANGE，並寫入 rule_parameter_log 留下修改紀錄，程式中不寫死任何規則數值。

## 八、共用介面與基礎物件

### （一）Clock 時鐘埠

所有「現在」都來自 Clock。Service 在建構時注入 Clock，排程的 run_due_jobs(now) 以參數接收；Domain 內唯一的日期換算入口為 taipei_date(moment)，業務時區為 Asia/Taipei。

| 類別 | 方法 | 說明 |
|---|---|---|
| Clock（Protocol） | now() -> datetime | 目前時間，timezone-aware，時區為 Asia/Taipei |
| SystemClock | now() | 正式與一般環境使用，讀系統時間；唯讀，沒有任何修改方法 |
| OffsetClock | now()、set(moment)、advance(delta)、reset() | 僅在 dev_tools_enabled 時建立；以「真實時間加偏移」運作，設定後時間仍會往前走，供展示時快轉 |
| FixedClock | now()、set(moment) | 單元與整合測試使用，時間固定不動，由測試手動調整 |

開發用路由 DevRouter（/api/dev/clock、/api/dev/scheduler/tick）只在 Settings.dev_tools_enabled 為真時由 main.py 註冊；為假時建立 SystemClock 且不註冊。APP_ENV 缺省為 production，此時若 ENABLE_DEV_TOOLS=true 則拒絕啟動；dev、test、demo 環境預設啟用開發用路由。

### （二）PayableSource 可付款來源協定

PreparedPayable 為不可變資料類別，欄位為 source_type（reservation／member_ticket／enrollment）、member_id、amount（整數元，由 domain.pricing 算出）與 context（來源在 apply_paid 需要的資料）。協定方法如下：

| 方法 | 呼叫時機 | 說明 |
|---|---|---|
| prepare(uow, payer, target) | 付款紀錄寫入前 | 鎖定必要的列、驗證可以付款並回傳應付金額。reservation：target 為 reservation_id，須為本人、待繳費且未逾期；member_ticket：target 為 ticket_type_id；enrollment：target 為 session_id（直接報名）或 enrollment_id（遞補，須為本人、待繳費且未逾期）。不符規則時拋 DomainError，此時尚未寫入任何付款紀錄。 |
| apply_paid(uow, prepared) | 付款紀錄寫入前 | 既有來源改為已付款狀態或建立來源列，回傳 source_id。reservation：pending_payment → confirmed；member_ticket：建立 active 票券；enrollment：建立 enrolled 報名，或將既有的 pending_payment 改為 enrolled。 |
| apply_refunded(uow, source_id, payment) | 退款紀錄寫入後 | 只處理退款專屬的來源標記（如 member_ticket → refunded）；來源因取消、停課改成 cancelled 由來源模組自行設定。 |

### （三）其他共用物件

| 物件 | 位置 | 說明 |
|---|---|---|
| Principal | platform/auth | kind、id、role |
| UnitOfWork | platform/db | 交易範圍，提供 session 與 lock_row(model, id) |
| RuleParams | platform/rule_params | get(key) 回傳 int／Decimal／str；預設值由 migration 植入 |
| Notifier | platform/notify（協定）；實作在 identity 的 NotificationService | notify(uow, member_id, event_type, payload)；啟動時註冊，platform 不依賴 identity |
| DomainError | platform/errors | code、details；各模組 errors.py 定義錯誤碼常數 |
| Permission | platform/permissions | 權限對照表（FR 1.7）與 require(permission) 相依 |
| Scheduler | platform/scheduler | run_due_jobs(now)；內含各 job；APScheduler 每 30 秒呼叫 |

### （四）Domain 純函式

| 函式 | 輸入 → 輸出 | 規則 |
|---|---|---|
| time_slots.time_type(start_at) | 時段起點 → weekday／holiday | FR 2.2 |
| pricing.reservation_amount(slots, price_rules, discount_rate) | → 整數元（最後只四捨五入一次） | R2、R11 |
| pricing.simple_amount(price, discount_rate) | → 整數元 | R11 |
| CategoryService.discount_rate(uow, category, on_date) | on_date 為建立交易當天，不是使用日 | FR 2.2 |
| time_slots.payment_deadline(created_at, start_at) | → min(created_at + 24h, start_at) | R16 |
| time_slots.in_booking_window(use_date, today) | → bool（今天至第 14 天） | R9 |
| time_slots.within_opening_hours(start_at, end_at, open_time, close_time) | → bool（整點、同一天、落在營業時間內） | FR 2.4 |
| time_slots.within_venue_hours(start_at, end_at, open_time, close_time) | → bool（同一天、落在開閉館時間內，不要求整點） | FR 4.2 |
| refund.reservation_refund(amount, use_date, now) | → 退款金額 | R6 |
| refund.punch_card_refund(paid, remaining, total, fee_rate) | → 退款金額 | R3 |
| entry_hours.billable_hours(entry_at, exit_at) | → 計費時數（不滿 1 小時以 1 小時計） | R3 |
| refund.single_or_monthly_refund(paid, ever_entered) | → 退款金額 | R13 |

## 九、整體模組設計

[圖片：原文件此處有圖，未轉換]

圖 9　全系統資料實體關聯圖（外鍵關聯，屬性見圖 2～圖 8）

本系統以六大核心模組建構運動中心的整體作業流程，包括會員與身分、場地預約、票券與入場、團體課程與候補、付款與退費以及違規管理，並以營運儀表板提供唯讀統計。各模組皆以 Router、Service、Repository 分層設計，擁有自己的資料表，跨模組只透過公開 Service 或協定互動，依賴方向無環。預約模組以會員列鎖與 EXCLUDE 約束避免重複預約；入場模組以場館列鎖控制容量；課程模組以場次列鎖防止超賣；付款模組以單一帳本與冪等鍵避免重複扣款；違規模組統一管理記點與停權。整合後形成一套可擴充、可測試且交易一致的運動中心管理系統。
