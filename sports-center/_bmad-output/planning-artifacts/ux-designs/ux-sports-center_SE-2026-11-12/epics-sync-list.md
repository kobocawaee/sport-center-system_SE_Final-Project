# epics.md／B 文件／C 文件 同步清單

> **使用方式：本清單於所有待確認項目與 G 項審閱完畢後（2026-11-12）整理，供一次套用到 epics.md、B 文件、C 文件。現在尚未修改 epics.md 與 source-docs（唯讀）。**
> 引用的「目前文字」已用 grep 對照 `_bmad-output/planning-artifacts/epics.md` 與 `source-docs/` 核實（行號為核實當日）。status：pending＝已決定、待同步；decided＝已決定、僅需確認或併入其他列；open＝使用者尚未決定，不可同步；no change＝無需修改文件。UX 規格見同資料夾 EXPERIENCE.md／DESIGN.md。

> **同步結果（2026-11-12）**：A～C、E 節 N-1 全數 done（E 30、B 3、C 8、N-1 1）；O-1 維持 decided；N-2、N-3 維持 no change。新增項（D6-5）：`GET /payments/refund-preview` 已寫入 epics Story 6.2、6.3 與 C 文件。

## review-summary（審閱結果摘要）

2026-11-12 審閱完成：G-1～G-17 全數決定、原待確認項目全數確認。下表為本清單各文件的同步項目數（每列為一個可個別追蹤的修改點）。

| 文件 | 列數 | 其中 status＝pending（含「僅確認／註記」） | 備註 |
|---|---:|---:|---|
| epics.md | 30 | 30 | E-1～E-30；含 2 項權限鍵缺漏（E-15 `cancel_reservation`、E-19 `coach_roster`；`cancel_reservation_for_member` 已存在）；E-29（Story 4.7 成功頁用詞）、E-30（`booked_hours` 計算範圍）為驗證階段新增 |
| B 文件（B-軟體需求分析文件） | 3 | 3 | FR 1.9、UC-33 Trigger 需修改；UC-12 4a 僅確認 |
| C 文件（C-軟體設計文件） | 8 | 8 | API 清單（新增 2 列、改 5 列）與錯誤碼表 |
| 已決定的用詞項目 | 1 | 0 | O-1 付款用詞：已決定（依 B 文件不統一）；成功頁用詞的實際修改已寫成 E-29，故 O-1 僅為決定紀錄（status＝decided） |
| 其他註記（PRD／architecture 等） | 3 | 1 | 不回寫；N-2、N-3 無需改文件 |
| 合計 | 45 | 42 | 驗證階段新增 E-29、E-30；驗證建議的 X1（Story 10.2 在場人數 seed）、X2（掃碼停用偏離）已由使用者推翻、不列入（見 `decisions.md` D3、D8）；X3 併入 Flow 補齊，不需同步 |

Gap 對應：G-1→E-2／E-21；G-2→E-15／C-3；G-3→E-17／C-4；G-4→E-16／C-2；G-5→E-5／C-1；G-6→B-2（epics 已一致）；G-7→E-3／E-4／B-1；G-8→E-9／E-14／C-8；G-9→N-2；G-10→E-2／E-18；G-11→E-23；G-12→E-1／N-3；G-13→E-22；G-14→E-19／C-5；G-15→E-8／E-11／E-13／E-18／E-20／E-24／E-28／C-7；G-16→E-6／E-10／C-6；G-17→E-12／E-14／C-8。

## A．epics.md

| # | 目標 Story／FR／UC／文件 | 目前文字（節錄，已用 grep 對照原文） | 必要修改 | 來源 | status |
|---|---|---|---|---|---|
| E-1 | Story 2.2（epics.md L573） | 「前端：會員登入頁、員工登入頁、登出、依 `me` 的 kind／role 顯示選單、改密碼頁。」 | 改為單一登入頁 `/login`，分頁籤「會員（以 Email）」「員工（以員工帳號）」，登入後依角色導向各自首頁與選單；後端兩個端點（`/auth/member/login`、`/auth/staff/login`）不變；會員登入後另查 `GET /members/me`（TanStack Query 快取，頁首與 QR 頁共用，G-12，`/auth/me` 不改）；dev tools 啟用時登入頁底部顯示可收合的示範帳號清單（只帶入帳號、不帶密碼） | 登入入口決策；G-12；示範帳號提示確認 | done（epics.md Story 2.2 前端） |
| E-2 | Story 2.9（L860；AC L886 不需改） | 「前端：通知列表頁、導覽列未讀提示。」；`notification` 欄位只有 `member_id`、`event_type`、`content`、`created_at` | 刪除「導覽列未讀提示」（不做未讀徽章，入口為純文字）；補「通知列表每則可點擊，前端依 `event_type` 連到對應頁面」並附對照表：`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`→我的紀錄／課程報名；`reservation_venue_closed`→我的紀錄／場地預約；`violation_recorded`、`suspension_started`→我的紀錄／違規；未知 `event_type` 維持純文字。不改後端與資料表 | G-1；G-10 | done（epics.md Story 2.9 前端） |
| E-3 | FR 1.9（epics.md L37 FR 清單；Story 2.9 AC L886 引用） | 「場地：場地停用取消預約」 | 改為「場地維修中或停用取消預約」，通知內文寫明原因（與 B 文件 B-1 一併） | G-7 | done（epics.md FR 1.9 清單） |
| E-4 | Story 6.4（L2146 前端、L2157 AC） | AC：「每位受影響會員各收到一則通知」（epics L2142 標題已寫「改為維修中或停用」） | 通知內文（`reservation_venue_closed` 的 payload／content）須帶原因（維修中或停用）；前端確認對話文案「已確認者全額退款、待繳費者不退款、將通知每位會員」不變；維修中與停用同流程（epics 現況已一致，僅補通知原因） | G-7 | done（epics.md Story 6.4 後端＋AC） |
| E-5 | Story 4.1（L1032）、Story 6.4（L2146） | 「已登入者用的 `GET /api/v1/venues?usage_mode=&venue_type=` 只回 `status=open` 的場地。前端：系統管理員的場地清單與新增／編輯表單……」 | `GET /venues` 加 `include_inactive=true` 參數：僅系統管理員可用、回全部狀態（開放／維修中／停用）；一般已登入者行為不變。非系統管理員帶此參數一律回 403 且不回傳任何資料（已決定；依據 C 文件「未登入回 401，無權限回 403，且不回傳任何資料」）。前端場地維護清單改用此參數。與 C 文件 C-1 一併 | G-5 | done（epics.md Story 4.1 後端／前端） |
| E-6 | Story 4.4 後端與前端（L1151） | 後端：`GET /api/v1/venues/{id}/slots?use_date=`（僅回各小時格狀態與金額）；前端：「空檔頁（日期選擇器只允許窗口內日期、場地×小時格子、狀態與金額、點選格子進入預約流程）。」 | [G-16] slots API 回應一併帶「該會員在該使用日、同類型場地已預約時數」與「每日上限時數」（`GET /rule-parameters` 為營運主管權限，會員拿不到）；前端據此即時警示並停用送出（後端仍為最終裁決）；補：點選另一場地格＝清除原選取並改選（Toast「已改選 {場地名稱}」）、同場地不相連時顯示「一次只能預約連續時段，請先送出這段，再預約下一段」；窗口文案見 E-25 | G-16；改選場地決定；Q5 | done（epics.md Story 4.4 後端＋前端） |
| E-7 | Story 4.5 前端（L1197） | 「建立成功後只顯示『待繳費』狀態與繳費期限（不放『前往付款』按鈕，按鈕於 Story 4.7 加入）」 | 預約成功頁新增按鈕「繼續預約同一天」（回到同一使用日、同場地類型，空檔與已預約時數已刷新）；一筆預約＝一段連續時段，不做多段一次送出。成功頁按鈕用詞見 O-1（前往付款／立即付款） | Q5 | done（epics.md Story 4.5 前端） |
| E-8 | Story 4.5 後端（建立預約回應） | 回應含 `payment_deadline`（AC：「`payment_deadline` 為 2026-11-05 14:00」）；無系統時間 | [G-15] 含 `payment_deadline` 的回應附 `server_now`（Clock.now()，台北時間）；前端算與瀏覽器的時差後本地更新，文案「請於 {deadline} 前完成繳費（剩約 {remaining}）」 | G-15；Q10 | done（epics.md Story 4.5 後端回應） |
| E-9 | Story 4.5 AC（L1221） | 「場地 `maintenance`……分別回 `VENUE_CLOSED`、`INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`、`OUT_OF_WINDOW`、`SLOT_IN_PAST`（皆 422）」 | 預約拒絕 `VENUE_CLOSED` 的 `details.reason` ∈ `outside_hours`｜`maintenance`｜`disabled`（不新增錯誤碼）；前端依 reason 選建議行（維修／停用→改選其他場地；不在開放時間→改選開放時間內時段）；補 `disabled` 情境 AC；另在 AC 明寫「跨出開放時間的時段一律回 `OUTSIDE_OPENING_HOURS`（含 `open_time`／`close_time`），`INVALID_SLOT` 只用於不連續或非整點」，使 UX 文案能帶出開放時間。與 E-14、C-8 合併 | G-8；驗證 S-F7 | done（epics.md Story 4.5 前端、AC 與新增 disabled AC） |
| E-10 | Story 4.6（L1263；AC 無 details） | 「前端：預約確認步驟顯示『今日此類場地已預約 N 小時／上限 2 小時』。」；「錯誤 `DAILY_CAP_EXCEEDED`（422）」 | 改為使用日（非「今日」）、場地類型（R10 同類型合計，非單一場地）、上限讀規則參數：「{MM/DD} {場地類型}已預約 N 小時／上限 {cap_hours} 小時」；補選取時即時警示（已預約、本次選取、合計、上限）並停用送出；422 `details` 含 use_date、venue_type、booked_hours、requested_hours、cap_hours；後端文案含本次時數；資料來源見 E-6 | Q4／Q5；G-16 | done（epics.md Story 4.6 後端 details＋前端） |
| E-11 | Story 4.7 前端（L1310）與 AC（L1320） | 「前端：在預約成功頁加上『前往付款』，帶 `source_type=reservation` 與預約 `id` 進入 Story 3.2 的 `PaymentPage`」；AC：「回 422 `PAYMENT_DEADLINE_PASSED`，無 `payment`，預約維持 `pending_payment`」 | 待繳費期限句與剩餘時間以 `server_now`（E-8）計算；逾期顯示「已超過繳費期限，無法付款」（不聲稱已取消）；按鈕用詞見 O-1 | G-15；主訊息改寫 | done（epics.md Story 4.7 前端） |
| E-12 | Story 4.9（L1393 後端、AC L1399／L1403／L1407／L1419） | AC：「皆回 422 `RESERVATION_NOT_CONFIRMED`，狀態不變」；「回 422 `CHECKIN_WINDOW_CLOSED`」；兩碼無 details 規格，太早與太晚同碼 | `CHECKIN_WINDOW_CLOSED` 的 `details` 帶 `window_start`、`window_end`、`reason`（`too_early`｜`too_late`）；`RESERVATION_NOT_CONFIRMED` 的 `details` 帶 `reservation_status`；前端依 code＋details 選建議行（太早→「請於 ‹window_start› 起辦理」（時間窗兩端含，到點即可辦理）；`pending_payment`→「請會員先在線上完成付款（櫃台無法代收）」），不看 message | G-17 | done（epics.md Story 4.9 後端錯誤 details＋2 條 AC） |
| E-13 | Story 4.10（L1445 前端；AC L1456） | 「前端：查詢場地預約紀錄頁（狀態中文字典、待繳費顯示期限與『前往付款』、空狀態）。」 | 待繳費列：「請於 {deadline} 前完成繳費（剩約 {remaining}）」＋「前往付款」，`GET /reservations/me` 待繳費列附 `server_now`（[G-15]）；已確認列附點交白話說明（開始前 15 分鐘至開始後 15 分鐘，FR 2.6；分鐘數取規則參數值；UX 文案以佔位符 ‹checkin_window_minutes› 表示，鍵名待確認）與未到場副行（開始後 15 分鐘仍未點交→未到場並記 1 點）；`no_show` 於開始後 15 分鐘判定（與 epics Story 7.1 L2201 一致） | G-15；Q6；點交時間窗決定；G-6 | done（epics.md Story 4.10 後端＋前端） |
| E-14 | Story 5.5（L1717–1718 AC）；Story 4.9／5.x 入場點檢 | 「07:59 與 22:00 回 `VENUE_CLOSED` 且 `details` 含 `open_time=08:00`、`close_time=22:00`」；「場地狀態為 `maintenance` 時回 `VENUE_CLOSED`」 | 入場 `VENUE_CLOSED` 的 `details` 增 `reason` ∈ `outside_hours`｜`maintenance`｜`disabled`（保留 open_time／close_time）；補 `disabled` 情境 AC；前端：outside_hours→建議行顯示該場地開放時間（`details.open_time`／`close_time`，Story 5.5 AC 已有）；maintenance／disabled→不放建議行 | G-8；G-17 | done（epics.md Story 5.5 AC，含 disabled 情境） |
| E-15 | Story 6.2（L2047） | 「`POST /api/v1/reservations/{id}/cancel`（會員本人，或工作人員代為取消；權限鍵 `cancel_reservation`、`cancel_reservation_for_member`）」；現有端點只有會員 `GET /reservations/me` 與 `GET /counter/checkin-candidates`（僅當日已確認） | 新增 `GET /api/v1/counter/members/{member_no}/reservations`（工作人員；回該會員未來與進行中預約），供櫃台於會員查詢卡片內代取消（沿用取消確認對話顯示可退金額）。**權限鍵核對**：epics 寫 `cancel_reservation`、`cancel_reservation_for_member`，但 `backend/app/platform/permissions.py` 只有 `cancel_reservation_for_member`（L32，`cancel_reservation` 不存在）——須補鍵或改寫 epics，並替新端點定權限鍵 | G-2 | done（epics.md Story 6.2；權限鍵改寫為 `reserve`／`cancel_reservation_for_member`，未動 permissions.py；新增 counter 預約查詢端點與 `GET /payments/refund-preview`，補 2 組 AC） |
| E-16 | Story 8.1（L2358 前端） | 「前端：課程清單與新增／編輯表單（教練與教室下拉）、下架按鈕。」；員工清單權限為系統管理員 | 新增唯讀 `GET /api/v1/coaches`（營運主管可讀，只回啟用中教練 id 與姓名）供教練下拉；員工清單權限不動 | G-4 | done（epics.md Story 8.1，新增 `GET /coaches`，權限鍵 `manage_course`） |
| E-17 | Story 8.2（L2401 前端）；`GET /sessions` 定義於 Story 8.3（L2445） | L2445：「`GET /api/v1/sessions`（會員；只列課程未下架、狀態 `open`、尚未開始的場次……）」；L2401：「前端：場次排定表單、場次清單與停課確認（顯示受影響人數與退款總額）。」 | 擴充 `GET /sessions`：具權限者（營運主管）可帶 `status`（開課／已停課／已結束）、`from`、`to`、`course_id`，看全部場次（含已停課、已過去）並附報名與候補人數；會員呼叫時參數無效，仍只回未下架、開課、未開始；人數僅在有權限時回傳；不新增 `/manager/sessions`（C 文件 L817「路徑不帶角色」慣例）。與 C-4 一併 | G-3（覆蓋先前 /manager/sessions 提案） | done（epics.md Story 8.3 後端、8.2 前端） |
| E-18 | Story 8.6（L2582 前端） | 「前端：查詢報名紀錄頁的待繳費列顯示期限與『前往付款』。」 | 待繳費列剩餘時間用 `server_now`（E-20）；遞補通知只寫時間點、不放剩餘時間；通知可點擊→我的紀錄／課程報名；遞補後的待繳費同時出現在會員首頁「待繳費」區（E-21） | G-15；G-1；G-10 | done（epics.md Story 8.6 前端） |
| E-19 | Story 8.7（L2634；另 Story 8.8 L2661） | 「`GET /api/v1/sessions/{id}/roster`（本人授課場次；名單含 `enrolled`、`attended`、`absent`，另回已報名人數、名額、候補人數）」；「權限鍵 `coach_roster`」 | 名單每列明確回傳 `member_no`、`name`、`enrollment_id`（點名 marks 用 enrollment_id）；前端欄位順序「會員編號→姓名→出缺席」，不顯示電話等個資。**權限鍵核對**：`coach_roster` 在 `backend/app/platform/permissions.py` 不存在（現有為 `view_own_schedule`、`view_roster`、`take_attendance`）——須補鍵或改寫 epics（8.7、8.8 皆引用） | G-14 | done（epics.md Story 8.7、8.8；權限鍵改寫為 `view_own_schedule`／`view_roster`／`take_attendance`，未動 permissions.py） |
| E-20 | Story 8.9（L2700） | 「前端：查詢報名紀錄頁（狀態中文字典、待繳費顯示期限與『前往付款』按鈕……」；`pending_payment` 另回 `payment_deadline` | `GET /enrollments/me` 待繳費列附 `server_now`（[G-15]）；待繳費列格式同 E-13；票券與入場紀錄的「失效」徽章副標見 E-23 | G-15；Q10 | done（epics.md Story 8.9 後端＋前端） |
| E-21 | 會員首頁「待繳費」區（epics 無對應 Story；建議歸入 Story 4.10／8.9 前端分工，或另列會員首頁前端） | epics L46、L68：「待繳費者顯示繳費期限與『前往付款』」（僅在我的紀錄，無首頁提醒） | 新增首頁待繳費區：涵蓋場地預約與課程報名（含候補遞補 `pending_payment`），取自現有 `GET /reservations/me`、`GET /enrollments/me` 的 `status`＋`payment_deadline`，不新增資料表欄位；依期限由近到遠排序、最多 3 列＋「查看全部（N）」連到我的紀錄；每列＝名稱＋期限＋剩餘時間＋前往付款；無待繳費時不顯示 | G-1 追加要求 | done（改為 Story 4.10＋8.9 分段：4.10 只取場地預約，8.9 併入課程報名並補混合排序 AC；8.6 註明遞補後出現在首頁待繳費區） |
| E-22 | Story 2.5（L701）、5.4（L1646）、6.2／6.3（L2047／L2095）、7.3（L2277）前端 | Story 2.5：「前端：工作人員的會員查詢頁、結果卡片、編輯／重設密碼、代註冊表單與初始密碼提示。」；其餘各自為獨立頁／入口 | 補註：會員查詢卡片內可直接發動售票、代辦退費、撤銷違規、代取消預約；各操作仍走原權限鍵與確認對話，無權限者不顯示按鈕；無新增後端。**另請確認（EXPERIENCE Flow 9 的 [NOTE FOR UX]）**：① 代辦退費的試算：`GET /payments/preview` 是否允許 `refund_ticket_for_member` 持有者呼叫與所需參數；② 代取消後是否通知會員（無對應 `event_type`）；③ 代取消是否需填原因（Story 6.2 未規定）；④ 代註冊完成後是否帶回售票模式（Story 2.5／5.4 未規定）。**使用者建議（待後端確認，不寫進規格）**：①建議允許 `refund_ticket_for_member` 持有者呼叫 preview；②建議代取消後通知會員；③建議不需要原因欄；④留待實作決定。**新增第 5 點（使用者建議：新增唯讀的退款試算端點，待後端確認）**：取消預約、票券退費都適用，直接呼叫既有的 `reservation_refund`／`punch_card_refund`，不寫入任何資料，確認對話維持先顯示可退金額；受影響位置：EXPERIENCE Flow 8 步驟 5、Flow 9 步驟 4／5、會員自行取消預約、取消課程報名（Story 8.5）；備案：後端不做時，確認對話只顯示規則與計算方式，實際金額於取消成功後顯示 | G-13 | done（epics.md Story 2.5 前端主體；D6：①②合併由 `GET /payments/refund-preview` 處理，寫入 Story 6.2、6.3，不開放 `/payments/preview` 給櫃台；②代取消不通知，不新增 event_type；③不需填原因，寫入 Story 6.2 前端；④留給實作決定；⑤refund-preview 已寫入 6.2、6.3。EXPERIENCE.md 的 Flow 8、Flow 9 與確認步驟已改為先呼叫 refund-preview、備案已刪；Story 8.5 維持原樣，不接 refund-preview，課程退款規則不同） |
| E-23 | Story 5.10 前端（L1921） | 「前端：查詢會員票券與入場紀錄頁（票種、剩餘次數／月票『不限』、啟用日、到期日、狀態）……」 | 「失效」徽章加副標（已過期／次數用完），狀態詞維持來源「有效／失效」；副標由前端依 `expires_at` 與剩餘次數判斷，已退費另有狀態；無後端改動 | G-11 | done（epics.md Story 5.10 前端） |
| E-24 | Story 3.2（模擬付款畫面） | 「前端：共用 `features/payments/PaymentPage`（顯示來源類型、項目、實付金額；兩顆按鈕「付款成功」「付款失敗」；每次開啟畫面產生一個 UUID 作為 `Idempotency-Key`；送出中停用按鈕）。」（epics L948 原文；`GET /payments/preview` 回來源類型、項目、金額） | 若付款畫面顯示繳費期限，剩餘時間同樣依 `server_now`（preview 回應是否附 `payment_deadline`／`server_now` 待定） | G-15（連帶） | done（評估後不改，付款頁不顯示期限；epics.md 無修改） |
| E-25 | Story 4.4 前端／Story 9.2（L297 AC） | L297：「預約窗口 14 天」（規則參數）；B 文件 R9：「今天（第 0 天）至第 14 天，共 15 個使用日」 | 前端文案寫「今天至第 14 天（共 15 個使用日）」，避免「14 天內」少算一天；規則參數描述可加註 | 預約窗口確認 | done（Story 4.4 前端；L297 屬 Story 1.2，不改） |
| E-26 | Story 4.7 AC（L1320）、Story 8.4 AC（L2514）、Story 4.9 AC（L1407） | `PAYMENT_DEADLINE_PASSED`、`WAITLIST_CLOSED`（FR 4.4：距開始 2 小時以內含剛好 2 小時）、`RESERVATION_NOT_CONFIRMED` 僅有碼與狀態，無逐字主訊息 | 前端錯誤字典主訊息：「已超過繳費期限，無法付款」「距開始 2 小時以內，已額滿且不開放候補」「這筆預約不是『已確認』狀態，無法點交」；epics 無衝突，是否列入文案由 epics 決定（約 50 句提案文案已採用為暫定基準） | 三句主訊息改寫；提案文案採用 | done（epics.md Story 4.7、4.9、8.4） |
| E-27 | Story 1.8（seed-demo；Epic 1 已實作）／README 示範資料 | seed-demo 無「重量訓練室」 | 無需改 epics；示範資料說明註記：草圖中的「重量訓練室」為虛構場地、不加入 seed-demo；59→60 額滿情境另立一組種子資料 | 示範資料決定 | done（僅註記：README 與 Epic 1 檔案不動，epics.md 無修改） |
| E-28 | Story 1.4（L346；dev 路由） | 「`dev_router`（`POST /api/dev/clock` 的 `set|advance|reset`）」；前端 demo 時間面板 | G-15 決定改為各回應附 `server_now`，**不需**新增非 dev 的唯讀系統時間端點；Story 1.4 無需修改，僅確認 ClockPanel 於 <640px 隱藏、右下角可收合（前端細節，已在 Story 1.4 前端範圍） | G-15；ClockPanel 確認 | done（確認無需改，Story 1.4 不動，epics.md 無修改） |
| E-29 | Story 4.7 前端（epics.md L1310） | 「前端：在預約成功頁加上「前往付款」，帶 `source_type=reservation` 與預約 `id` 進入 Story 3.2 的 `PaymentPage`（「查詢場地預約紀錄」頁列的同名按鈕見 Story 4.10）；付款成功後回到預約列表並顯示「已確認」。」（原文） | 將「在預約成功頁加上「前往付款」」改為「在預約成功頁加上「立即付款」」，以對齊 B 文件 UC-12 延伸點「立即付款」（L1694；L1551）；Story 4.10 與 8.9 待繳費列的「前往付款」不變（FR 2.7 L1029、FR 4.9 L1309、UC-04 L1559）。這是 O-1 決定在 epics 的唯一必要文字修改 | O-1；驗證 C-H3／S-S2 | done（epics.md Story 4.7 前端） |
| E-30 | Story 4.4／4.6 與 B 文件 R10（B 文件 L348） | `booked_hours`（slots API 與 `DAILY_CAP_EXCEEDED` 的 `details`）未明寫計算範圍 | 補註：`booked_hours` 依 R10，合計該會員、該使用日、同場地類型下狀態為 `pending_payment`、`confirmed`、`in_use`、`completed` 的預約時數（與 E-6、E-10 一併） | 驗證 S-F11 | done（epics.md Story 4.4、4.6） |

## B．B 文件（source-docs/B-軟體需求分析文件.md）

| # | 目標 Story／FR／UC／文件 | 目前文字（節錄，已用 grep 對照原文） | 必要修改 | 來源 | status |
|---|---|---|---|---|---|
| B-1 | B 文件 FR 1.9（B-軟體需求分析文件.md L915） | 「- 場地：場地停用取消場地預約」 | 改為「場地維修中或停用取消場地預約」，並註明通知內文寫明原因（FR 2.1／2.8 已寫維修中；與 epics E-3 一致） | G-7 | done（source-docs/B-軟體需求分析文件.md FR 1.9；docx 待手動同步） |
| B-2 | B 文件 UC-33（L2074 Trigger；前置條件 L2072 已寫「開始後 15 分鐘」） | 「觸發事件（Trigger）：系統排程在場地預約的結束時間執行檢查，或教練送出點名結果。」 | 改為「系統排程在場地預約開始後 15 分鐘（可點交時間結束）執行檢查，或教練送出點名結果」，與 FR 6.1、C 文件排程表一致（epics Story 7.1 L2201 已是 19:15:01） | G-6 | done（source-docs/B-軟體需求分析文件.md UC-33 Trigger；docx 待手動同步） |
| B-3 | B 文件 UC-12 例外 4a-1（L1704）；FR 3.4 | 「4a-1. 系統拒絕預約，並提示場地暫停開放。」 | B 文件不列錯誤碼，**無需修改**；僅確認「場地暫停開放」對應 `VENUE_CLOSED`＋`details.reason`（C-8、E-9） | G-8 | done（確認無需改文，B 文件無修改） |

## C．C 文件（source-docs/C-軟體設計文件.md）

| # | 目標 Story／FR／UC／文件 | 目前文字（節錄，已用 grep 對照原文） | 必要修改 | 來源 | status |
|---|---|---|---|---|---|
| C-1 | C 文件 API 清單（L509）；慣例 L817 | 「| GET | /venues | 查詢場地列表 | 已登入者 | FR 2.1、2.3 |」 | 說明欄補參數 `include_inactive`（僅系統管理員可用，回全部狀態）；慣例 L817 的「路徑不帶角色」即以此為依據（同一端點、以權限控管）；非管理員帶 `include_inactive` 回 403（可引用 C 文件錯誤慣例 L249，無權限回 403 且不回傳任何資料） | G-5 | done（source-docs/C-軟體設計文件.md `GET /venues` 說明；docx 待手動同步） |
| C-2 | C 文件 API 清單（新增列） | 清單無 `GET /coaches` | 新增「| GET | /coaches | 查詢啟用中教練（id、姓名） | 營運主管 | FR 4.1 |」 | G-4 | done（C 文件新增 `GET /coaches` 列；docx 待手動同步） |
| C-3 | C 文件 API 清單（新增列；L527 `POST /counter/tickets` 附近） | 清單無依會員查預約端點（`/counter/checkin-candidates` 亦未列入 C 表，僅在 epics Story 4.9） | 新增「| GET | /counter/members/{member_no}/reservations | 查詢會員未來與進行中預約（代取消用） | 工作人員 | FR 5.3 |」；順帶補列 `GET /counter/checkin-candidates` | G-2 | done（C 文件場地預約表新增 `/counter/members/{member_no}/reservations`、`/counter/checkin-candidates` 兩列；docx 待手動同步） |
| C-4 | C 文件 API 清單（L543） | 「| GET | /sessions | 瀏覽可報名的課程場次 | 會員 | FR 4.3 |」 | 角色欄補「營運主管（可帶 status、from、to、course_id 看全部場次與人數）」；FR 補 4.2 | G-3 | done（C 文件 `GET /sessions` 列；docx 待手動同步） |
| C-5 | C 文件 API 清單（L546） | 「| GET | /sessions/{id}/roster | 教練查詢報名名單 | 教練 | FR 4.7 |」 | 補註回應欄位：`member_no`、`name`、`enrollment_id`（出缺席；摘要含已報名人數、名額、候補人數） | G-14 | done（C 文件 `roster` 列；docx 待手動同步） |
| C-6 | C 文件 API 清單（L514） | 「| GET | /venues/{id}/slots | 查詢場地空檔 | 會員 | FR 2.3 |」 | 補註回應含該會員同使用日同類型場地已預約時數與每日上限時數 | G-16 | done（C 文件 `slots` 列；docx 待手動同步） |
| C-7 | C 文件 API 清單（L515 `POST /reservations`、L516 `GET /reservations/me`、L549 `GET /enrollments/me`） | 三列皆只標用途與角色 | 補註：含 `payment_deadline` 的回應附 `server_now`（亦可寫入 API 回應慣例 L787 附近） | G-15 | done（C 文件三列與 API 慣例 server_now 句；docx 待手動同步） |
| C-8 | C 文件主要錯誤碼表（L300） | 「| VENUE_CLOSED | 422 | 場地不在開放時間內，不能刷卡入場（FR 3.4） |」 | 情境改為「場地不在開放時間內、維修中或停用，不能刷卡入場或預約；`details.reason` ∈ outside_hours｜maintenance｜disabled」；表內另可補 `CHECKIN_WINDOW_CLOSED`（details：window_start、window_end、reason）、`RESERVATION_NOT_CONFIRMED`（details：reservation_status） | G-8；G-17 | done（C 文件錯誤碼表：改 `VENUE_CLOSED`、新增 `CHECKIN_WINDOW_CLOSED`、`RESERVATION_NOT_CONFIRMED`；docx 待手動同步） |

## D．已決定的用詞項目（僅決定紀錄；實際修改見 E-29）

| # | 目標 Story／FR／UC／文件 | 目前文字（節錄，已用 grep 對照原文） | 必要修改 | 來源 | status |
|---|---|---|---|---|---|
| O-1 | 前往付款 vs 立即付款 用詞 | Story 4.7（L1310）、4.10（L1445／L1456）、8.9（L2700）寫「前往付款」；UX 預約成功頁草圖寫「立即付款」 | **已決定（2026-11-12），依 B 文件不統一**：預約成功頁（剛建立後）＝「立即付款」（B 文件 UC-12 延伸點「立即付款」，L1694；L1551）；預約／報名紀錄待繳費項目與首頁待繳費區＝「前往付款」（FR 2.7 L1029、FR 4.9 L1309、UC-04 L1559）。epics 4.10／8.9 的「前往付款」與此一致、無需改；Story 4.7 前端寫的「前往付款」為預約成功頁按鈕，須改（ epics Story 4.7 前端（L1310）：成功頁「前往付款」→「立即付款」），已寫成 E-29；E-7／E-11 只引用本決定 | Story 4.5／4.7 對照 | decided（實際修改見 E-29） |

## E．其他註記（PRD／architecture 過時說明、無需修改文件的決定）

| # | 目標 Story／FR／UC／文件 | 目前文字（節錄，已用 grep 對照原文） | 必要修改 | 來源 | status |
|---|---|---|---|---|---|
| N-1 | PRD（`prds/prd-sports-center_SE-2026-10-30/prd.md`，如 FR 1.9 L320）／addendum／ARCHITECTURE（`architecture/architecture-sports-center_SE-2026-11-01`） | 背景文件，日期早於 epics（11/10）與本次審閱決定 | 本次決定（單一登入頁、通知無未讀徽章且可點擊、新增端點 `GET /coaches`／`/counter/members/{member_no}/reservations`、`GET /venues` 與 `GET /sessions` 新參數、回應附 `server_now`／slots 補欄位、details 補欄位、維修中通知）**不回寫 PRD／architecture**：它們只是背景，衝突時以 A～D 與 epics 為準（memlog 來源優先序）；若日後要以 PRD／architecture 為交付物，需另行同步，否則在文件首頁註明「已過時，以 epics.md 為準」 | 來源優先序決策 | done（僅在 prd.md、ARCHITECTURE-SPINE.md 檔首加過時註記，內容不回寫） |
| N-2 | G-9：櫃台不做課程報名／取消報名 | B 文件 FR 1.7 權限表與 epics 皆未寫現場課程報名 | **不需修改文件**；若要明寫，可在 B 文件 FR 4.3 加註「現場報名由會員自行報名，工作人員僅可代註冊」 | G-9 | no change（可選註記） |
| N-3 | G-12：`/auth/me` 不含 `member_no` | epics Story 2.2 L573「`GET /api/v1/auth/me`（供前端依 kind／role 顯示選單）」；Story 2.3 `GET /members/me` | 後端零改動，純前端（見 E-1） | G-12 | no change |
