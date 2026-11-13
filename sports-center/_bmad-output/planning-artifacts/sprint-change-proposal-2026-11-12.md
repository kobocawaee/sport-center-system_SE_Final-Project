# Sprint Change Proposal — UX 定稿後同步 epics／B／C 文件

日期：2026-11-12｜模式：Batch（依 Story／文件分組，逐組核准）｜狀態：**草案，尚未套用任何修改**

## 1. 問題摘要

UX 已定稿（`ux-designs/ux-sports-center_SE-2026-11-12/`）。審閱階段做的決定（G-1～G-17、O-1、驗證新增項）與 `epics.md`、B／C 文件有出入，`epics-sync-list.md` 列出 pending 項目：E 30、C 8、B 3、N 1（N-2、N-3 為 no change）。本提案評估每項並提出舊→新對照。

## 2. 影響分析

- **Epic 1（Story 1.1～1.8，已 done）**：epics 文字**不需修改**。碰到的只有三處，皆需你知道：
  - E-28（Story 1.4 Clock）：確認無需改（採 `server_now` 附在回應，不新增系統時間端點）。
  - E-27（Story 1.8 seed-demo）：只在 README／示範資料說明加註，不改 epics、不改 seed 程式。
  - **E-15／E-19 權限鍵**：`permissions.py` 屬 Story 1.6（已 done）。若選「補鍵」就要改已完成的程式；本提案建議改寫 epics 對齊現有鍵，**不動 Story 1.6**（見決定 D2）。
- Epic 2～10 全為 backlog（sprint-status 確認），尚無 story 檔，改 epics 無返工成本。
- 無 PRD 範圍變動；後端新增 2 個端點、3 個既有端點加參數／欄位、錯誤 `details` 補欄位，無新資料表、無新錯誤碼、無新權限鍵（採 D2 建議時）。
- 範圍分類：**Moderate**（backlog 文字重整，無 Epic 重排）。

## 3. 需要你決定的項目

| 編號 | 問題 | 建議 |
|---|---|---|
| D1 | B／C 要改哪份檔 | 改 `source-docs/` 的 md（sync list 行號對的是這份；它是 Word 的轉出參考副本，正本是 `docs/*.docx`，故需你手動同步 .docx）。`docs/C-軟體設計文件.md` 是 11/01 由架構脊柱整理的**舊草稿**（411 行，無 API 清單表，沒有 `GET /venues` 等列），**不改**。B 文件在 docs/ 只有 .docx |
| D2 | 權限鍵 `cancel_reservation`、`coach_roster` 不存在 | 改寫 epics 對齊現有鍵：6.2 會員本人取消＝`reserve`、員工代取消＝`cancel_reservation_for_member`；8.7 `GET /coach/sessions`＝`view_own_schedule`、`GET /sessions/{id}/roster`＝`view_roster`；8.8 roll-call＝`take_attendance`。新端點用既有鍵：`GET /counter/members/{no}/reservations`＝`cancel_reservation_for_member`；`GET /coaches`、`GET /sessions` 進階參數＝`manage_course`；`include_inactive`＝`manage_venue`。不碰 Story 1.6 |
| D3 | E-21 首頁待繳費區沒有對應 Story | 寫進 Story 4.10 前端分工（並於 8.9 註「資料同源」）。備案：另開 Story |
| D4 | E-24（付款頁是否顯示期限）、E-26（三句主訊息是否寫進 epics） | E-24：**不改**（sync list 自標「待定」）。E-26：寫入 epics AC 的前端備註（約 3 行），因 epics 無衝突且利於實作 |
| D5 | N-1 PRD／architecture 過時 | 不回寫內容；在 `prd.md`、`ARCHITECTURE-SPINE.md` 檔首各加一行「已過時，以 epics.md 為準」 |
| D6 | **E-22 五點使用者建議**（見組 K） | 不寫進規格，由你逐點決定 |

---

## 4. 變更提案（依組）

### 組 A：Story 2.2 登入（epics.md L573）— E-1

OLD：前端：會員登入頁、員工登入頁、登出、依 `me` 的 kind／role 顯示選單、改密碼頁。

NEW：前端：單一登入頁 `/login`，分頁籤「會員（以 Email）」「員工（以員工帳號）」，登入後依角色導向各自首頁與選單；後端兩個端點不變。會員登入後另查 `GET /members/me`（TanStack Query 快取，頁首與 QR 頁共用；`/auth/me` 不改）。dev tools 啟用時，登入頁底部顯示可收合的示範帳號清單（只帶入帳號、不帶密碼）。登出、改密碼頁不變。

### 組 B：Story 2.9 通知（L860）＋FR 1.9（L37）— E-2、E-3

- E-2 OLD：「前端：通知列表頁、導覽列未讀提示。」
  NEW：「前端：通知列表頁（不做未讀徽章）；每則可點擊，前端依 `event_type` 連到對應頁面：`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`→我的紀錄／課程報名；`reservation_venue_closed`→我的紀錄／場地預約；`violation_recorded`、`suspension_started`→我的紀錄／違規；未知 `event_type` 維持純文字。」不改後端與資料表，AC L886 不變。
- E-3 OLD（L37）：「場地：場地停用取消預約」
  NEW：「場地：場地維修中或停用取消預約（通知內文寫明原因）」

### 組 C：Story 3.2（L948）— E-24

**不修改**（D4）。status 改 done 並註明「評估後不改，付款頁不顯示期限」，若你要顯示再開。

### 組 D：Story 4.1／4.4／4.5／4.6（場地預約前段）

- **E-5（4.1 L1032）** OLD：「已登入者用的 `GET /api/v1/venues?usage_mode=&venue_type=` 只回 `status=open` 的場地。」
  NEW：同句後加「另可帶 `include_inactive=true`：僅 `manage_venue`（系統管理員）可用，回全部狀態（開放／維修中／停用）；非系統管理員帶此參數一律 403 且不回傳資料。」前端「場地維護清單」改用此參數。
- **E-6＋E-25＋E-30（4.4 L1151）** 後端 OLD：「`GET /api/v1/venues/{id}/slots?use_date=`」→ NEW 加「回應另帶該會員在該使用日、同場地類型的 `booked_hours` 與 `cap_hours`（每日上限；`GET /rule-parameters` 會員無權限讀取）。`booked_hours` 依 R10，合計該會員、該使用日、同場地類型，狀態為 `pending_payment`、`confirmed`、`in_use`、`completed` 的預約時數」。
  前端 OLD：「空檔頁（日期選擇器只允許窗口內日期、…點選格子進入預約流程）。」→ NEW 增：窗口文案「今天至第 14 天（共 15 個使用日）」；依 `booked_hours`／`cap_hours` 即時警示並停用送出（後端仍為最終裁決）；點選另一場地格＝清除原選取並改選（Toast「已改選 {場地名稱}」）；同場地不相連時顯示「一次只能預約連續時段，請先送出這段，再預約下一段」。
- **E-7＋E-8＋E-9（4.5 L1197、L1221）**
  - 前端 OLD：「建立成功後只顯示『待繳費』狀態與繳費期限（不放『前往付款』按鈕，按鈕於 Story 4.7 加入）」→ NEW 增「成功頁提供『繼續預約同一天』（回到同使用日、同場地類型，空檔與已預約時數已刷新）；一筆預約＝一段連續時段，不做多段一次送出」。（按鈕「立即付款」仍由 4.7 加入）
  - 後端 OLD：回應包含 `id`、`status`、`amount_payable`、`payment_deadline` → NEW 增 `server_now`（Clock.now()，台北時間）；前端算與瀏覽器時差後本地更新，文案「請於 {deadline} 前完成繳費（剩約 {remaining}）」。
  - AC L1221 OLD：「分別回 `VENUE_CLOSED`、`INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`、…（皆 422）」→ NEW：`VENUE_CLOSED` 的 `details.reason` ∈ `outside_hours`｜`maintenance`｜`disabled`（不新增錯誤碼）；跨出開放時間一律回 `OUTSIDE_OPENING_HOURS`（含 `open_time`／`close_time`），`INVALID_SLOT` 只用於不連續或非整點；補一則 `disabled` 場地 AC；前端依 reason 選建議行（維修／停用→改選其他場地）。
- **E-10＋E-30（4.6 L1263）** OLD：「前端預約確認步驟顯示『今日此類場地已預約 N 小時／上限 2 小時』」
  NEW：「{MM/DD} {場地類型}已預約 N 小時／上限 {cap_hours} 小時」（使用日、同類型合計、上限讀規則參數）；選取時即時警示（已預約、本次選取、合計、上限）並停用送出；`DAILY_CAP_EXCEEDED` 422 的 `details` 含 `use_date`、`venue_type`、`booked_hours`、`requested_hours`、`cap_hours`，後端文案含本次時數。

### 組 E：Story 4.7／4.9／4.10（付款、點交、紀錄）

- **E-29＋E-11＋E-26（4.7 L1310、AC L1320）** OLD：「在預約成功頁加上『前往付款』」→ NEW「『立即付款』」（對齊 B 文件 UC-12；4.10／8.9 的「前往付款」不變）。待繳費期限句與剩餘時間以 `server_now` 計；逾期顯示「已超過繳費期限，無法付款」（不聲稱已取消）。
- **E-12＋E-26（4.9 L1393／AC L1399、1403、1407、1419）**
  `CHECKIN_WINDOW_CLOSED` 的 `details` 帶 `window_start`、`window_end`、`reason`（`too_early`｜`too_late`）；`RESERVATION_NOT_CONFIRMED` 的 `details` 帶 `reservation_status`。前端依 code＋details 選建議行（太早→「請於 ‹window_start› 起辦理」，時間窗兩端含；`pending_payment`→「請會員先在線上完成付款（櫃台無法代收）」），不看 message。主訊息：「這筆預約不是『已確認』狀態，無法點交」。
- **E-13（4.10 L1445、L1456）** 前端 OLD：「待繳費顯示期限與『前往付款』」→ NEW：待繳費列「請於 {deadline} 前完成繳費（剩約 {remaining}）」＋「前往付款」，`GET /reservations/me` 待繳費列附 `server_now`；已確認列附點交說明（開始前 15 分鐘至開始後 15 分鐘，分鐘數取規則參數）與未到場副行（開始後 15 分鐘仍未點交→未到場並記 1 點）。
- **E-21（4.10 前端，D3）** 新增一段：會員首頁「待繳費」區，涵蓋場地預約與課程報名（含候補遞補），取自 `GET /reservations/me`、`GET /enrollments/me` 的 `status`＋`payment_deadline`，不新增欄位；依期限由近到遠、最多 3 列＋「查看全部（N）」；每列＝名稱＋期限＋剩餘時間＋前往付款；無待繳費時不顯示。

### 組 F：Story 5.5／5.10

- **E-14（5.5 L1717–1718）** 入場 `VENUE_CLOSED` 的 `details` 增 `reason` ∈ `outside_hours`｜`maintenance`｜`disabled`（保留 `open_time`／`close_time`）；補 `disabled` 情境 AC；前端：outside_hours→建議行顯示開放時間；maintenance／disabled→不放建議行。
- **E-23（5.10 L1921）** 前端：「失效」徽章加副標（已過期／次數用完），狀態詞維持「有效／失效」，由前端依 `expires_at` 與剩餘次數判斷；已退費另有狀態；無後端改動。

### 組 G：Story 6.2／6.4（Epic 6）

- **E-15（6.2 L2047）** OLD：「權限鍵 `cancel_reservation`、`cancel_reservation_for_member`」
  NEW（D2）：「權限鍵：會員本人 `reserve`、工作人員代取消 `cancel_reservation_for_member`」；新增 `GET /api/v1/counter/members/{member_no}/reservations`（權限鍵 `cancel_reservation_for_member`，回該會員未來與進行中預約），供櫃台於會員查詢卡片內代取消；取消確認對話沿用顯示可退金額。
- **E-4（6.4 L2146、AC L2157）** `reservation_venue_closed` 的 payload／content 須帶原因（維修中或停用）；AC 補「通知內容載明維修中或停用」；確認對話文案與流程不變。

### 組 H：Story 8.1／8.2／8.4／8.6／8.7／8.8／8.9

- **E-16（8.1 L2358）** 後端增：新增唯讀 `GET /api/v1/coaches`（權限鍵 `manage_course`，只回啟用中教練 id 與姓名）供教練下拉；員工清單權限不動。
- **E-17（8.3 L2445 定義、8.2 L2401 前端）** `GET /sessions` OLD：「（會員；只列課程未下架、狀態 `open`、尚未開始的場次…）」→ NEW：具 `manage_course` 者可帶 `status`（開課／已停課／已結束）、`from`、`to`、`course_id` 看全部場次並附報名與候補人數；會員呼叫時參數無效、仍只回未下架、開課、未開始，且不回人數。不新增 `/manager/sessions`。8.2 前端的場次清單改用此參數。
- **E-26（8.4 AC L2514）** 前端主訊息：「距開始 2 小時以內，已額滿且不開放候補」。
- **E-18（8.6 L2582）** 待繳費列剩餘時間用 `server_now`；遞補通知只寫時間點、不放剩餘時間；通知可點→我的紀錄／課程報名；遞補後的待繳費同時出現在首頁待繳費區（E-21）。
- **E-19（8.7 L2634；8.8 L2661）** 權限鍵（D2）：`coach/sessions`＝`view_own_schedule`、`roster`＝`view_roster`、`roll-call`＝`take_attendance`。名單每列明確回傳 `member_no`、`name`、`enrollment_id`；前端欄位順序「會員編號→姓名→出缺席」，不顯示電話等個資。
- **E-20（8.9 L2700）** `GET /enrollments/me` 待繳費列附 `server_now`；待繳費列格式同 E-13；票券與入場紀錄的「失效」副標見 E-23。

### 組 I：E-25（已更正）

只改 Story 4.4 前端文案「今天至第 14 天（共 15 個使用日）」。epics.md L297 屬已完成的 Story 1.2 AC，**不改**（R9 在 L96 已寫明 15 個使用日）。

### 組 J：Epic 1（已完成，不改 epics）— E-27、E-28

- E-27：不改 epics。在 `README.md` 示範資料段加註：「草圖中的『重量訓練室』為虛構場地，不加入 seed-demo；59→60 額滿情境另立一組種子資料」。（README 是否要改請你確認；若不想動，我只在 sync list 記「僅註記」。）
- E-28：Story 1.4 不改，僅確認；sync list 記 done（無需改）。

### 組 K：E-22（Story 2.5／5.4／6.2／6.3／7.3 前端）— 部分暫緩

- **可套用的主體（不涉及後端）**：Story 2.5 前端 OLD：「…代註冊表單與初始密碼提示。」→ NEW 增「會員查詢卡片內可直接發動售票、代辦退費、撤銷違規、代取消預約；各操作走原權限鍵與確認對話，無權限者不顯示按鈕；無新增後端」。
- **暫緩，請你逐點決定（不寫入規格）**：
  1. 代辦退費的試算：建議允許 `refund_ticket_for_member` 持有者呼叫 `GET /payments/preview`（所需參數待後端確認）。
  2. 代取消後通知會員：建議通知（目前無對應 `event_type`，需新增登錄項）。
  3. 代取消是否填原因：建議不需要。
  4. 代註冊後是否帶回售票模式：留待實作決定。
  5. 新增唯讀退款試算端點（取消預約、票券退費共用，直接呼叫既有 `reservation_refund`／`punch_card_refund`，不寫資料，確認對話先顯示可退金額）；備案：不做時，確認對話只顯示規則與計算方式，成功後才顯示實際金額。影響 EXPERIENCE Flow 8 步驟 5、Flow 9 步驟 4／5、會員自行取消預約、Story 8.5。

  這 5 點在 sync list 的 E-22 列保持 pending，並註明「主體已套用、1～5 待你決定」。

### 組 L：B 文件（`source-docs/B-軟體需求分析文件.md`）— B-1、B-2、B-3

- B-1（L915）OLD：「- 場地：場地停用取消場地預約」→ NEW：「- 場地：場地維修中或停用取消場地預約（通知內文寫明原因）」。
- B-2（L2074）OLD：「系統排程在場地預約的結束時間執行檢查，或教練送出點名結果。」→ NEW：「系統排程在場地預約開始後 15 分鐘（可點交時間結束）執行檢查，或教練送出點名結果。」
- B-3（L1704）不改，僅確認，status 記 done（無需改文）。
- **需手動同步到 `docs/B-軟體需求分析文件-運動中心整合管理系統.docx`**：B-1（FR 1.9 該列）、B-2（UC-33 觸發事件）。

### 組 M：C 文件（`source-docs/C-軟體設計文件.md`）— C-1～C-8

| # | 位置 | OLD → NEW |
|---|---|---|
| C-1 | L509 `GET /venues` | 說明欄「查詢場地列表」→「查詢場地列表；系統管理員可帶 `include_inactive=true` 回全部狀態，其他人帶此參數回 403」 |
| C-2 | 新增列（L527 附近） | 新增 `GET /coaches｜查詢啟用中教練（id、姓名）｜營運主管｜FR 4.1` |
| C-3 | L527 附近 | 新增 `GET /counter/members/{member_no}/reservations｜查詢會員未來與進行中預約（代取消用）｜工作人員｜FR 5.3`；補列 `GET /counter/checkin-candidates｜查詢會員當日可點交預約｜工作人員｜FR 2.6` |
| C-4 | L543 `GET /sessions` | 角色「會員」→「會員；營運主管（可帶 status、from、to、course_id 看全部場次與人數）」；FR「4.3」→「4.2、4.3」 |
| C-5 | L546 `GET /sessions/{id}/roster` | 說明補「名單每列含 member_no、name、enrollment_id（出缺席）；摘要含已報名人數、名額、候補人數」 |
| C-6 | L514 `GET /venues/{id}/slots` | 說明補「回應含該會員同使用日同類型場地已預約時數（booked_hours）與每日上限時數（cap_hours）」 |
| C-7 | L515、L516、L549；慣例 L787 | 三列各補「含 payment_deadline 的回應附 server_now」；L787 加一句同樣慣例 |
| C-8 | L300 `VENUE_CLOSED` | 「場地不在開放時間內，不能刷卡入場（FR 3.4）」→「場地不在開放時間內、維修中或停用，不能刷卡入場或預約（FR 2.4、3.4）；`details.reason` ∈ outside_hours｜maintenance｜disabled」；另新增兩列：`CHECKIN_WINDOW_CLOSED｜422｜不在可點交時間內（details：window_start、window_end、reason）`、`RESERVATION_NOT_CONFIRMED｜422｜預約不是「已確認」狀態，不能點交（details：reservation_status）` |

**需手動同步到 `docs/C-軟體設計文件.docx`**：上表 C-1～C-8 全部（API 清單 5 處改列＋3 列新增［`/coaches`、`/counter/members/{member_no}/reservations`、`/counter/checkin-candidates`］、慣例 L787 一句、錯誤碼表 1 列改＋2 列新增）。

### 組 N：其他註記 — N-1（N-2、N-3 no change）

依 D5：`prds/.../prd.md` 與 `architecture/.../ARCHITECTURE-SPINE.md` 檔首加一行「已過時，部分決定以 `epics.md` 為準（見 ux-designs/.../epics-sync-list.md）」，內容不回寫。

---

## 5. 實作交接

- 範圍：Moderate；由 Developer agent（Amelia）／PO 套用文件修改，不需 PM／Architect 重規劃。
- 成功條件：核准的組全部套用；`epics-sync-list.md` 對應列 status 改 done 並註明修改處；Epic 1 的 story 檔與程式零變動；手動同步清單交你處理。
- 套用完成後請**重跑 `/bmad-sprint-planning`**（epics 結構有變）。本流程不 commit。

---

## 6. D6 實際決定（E-22 五點，2026-11-12）

| # | 內容 | 結果 |
|---|---|---|
| 1 | 代辦退費的試算權限 | **採用**，但由第 5 點的新端點處理；不開放 `GET /payments/preview` 給櫃台 |
| 2 | 代取消後通知會員 | **不採用**：櫃台代取消時會員本人在場，不另發通知，不新增 `event_type` |
| 3 | 代取消是否填原因 | **同意不需要**；已寫入 Story 6.2 前端 |
| 4 | 代註冊後是否帶回售票模式 | **留給實作決定**，不寫進規格 |
| 5 | 新增唯讀退款試算端點 | **採用**：`GET /api/v1/payments/refund-preview?source_type=&target=`，取消預約與票券退費共用，不寫資料。權限：會員本人 `reserve`／`request_refund`，櫃台 `cancel_reservation_for_member`／`refund_ticket_for_member`。已寫入 epics Story 6.2、6.3、C 文件 API 清單、EXPERIENCE Flow 8／9 與確認步驟。Story 8.5（取消課程報名）**不接**，維持原樣 |

C 文件 docx 手動同步清單已含 `GET /payments/refund-preview`。
