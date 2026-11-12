# 與需求文件一致性審閱（Source Alignment）

審閱範圍：`EXPERIENCE.md`、`DESIGN.md`（涉及行為處）、`.memlog.md` 全部決策、`epics-sync-list.md`。
權威來源：`source-docs/` A～D（實際用到 B、C；A、D 未發現衝突）、`epics.md`（11/10）。審閱方式：唯讀，grep 對照原文。

## 結論

Spine 與來源整體一致，無 critical／high。業務規則數字（R1～R16、點交窗、點名 30 分鐘、候補截止 2 小時、未到場 15 分鐘、停權 3 點／30 天、繳費期限 24 小時且不晚於開始、15 個使用日、每日上限）全部對得上。FR 1.7 權限表與選單矩陣一致。

需處理 4 項 medium：
1. 「來源逐字」表內「付款失敗」一列並非逐字。
2. Flow 4 的候補人數與 FR 4.4／R5 矛盾。
3. 規則參數值被寫死在文案中，與 Q4（上限不寫死）及 E-13（分鐘數取規則參數）的原則不一致。
4. Flow 2 人數（42→43／60）與 Story 10.2（0→1／60）不符，且未列入同步清單。

同步清單的「目前文字」抽查 25 列，引文與行號皆核實為真（唯一小瑕疵見 S1）。

## 統計

| 分類 | 數量 | 說明 |
|---|---:|---|
| (1) 刻意偏離，已列入同步清單 | 25 項（對應 45 個清單 id 引用） | 全部可在清單中找到列，見表 A |
| (2) 刻意偏離，未列入同步清單 | 3 | X1、X2、X3 |
| (3) 需修正 | 11 | F1～F11（critical 0／high 0／medium 3／low 8） |
| (4) 一致 | 約 110 項 | 錯誤碼約 60、選單矩陣 21 列、狀態字典 11 組、規則數字 16 條等，不逐項列出 |
| 同步清單本身瑕疵 | 2 | S1、S2（皆 low） |

嚴重度總計：critical 0、high 0、medium 4（X1、F1、F2、F3）、low 12（X2、X3、F4～F11、S1、S2）。

## 表 A：偏離總表

| # | 偏離（spine 位置 → 來源位置） | 分類 | 清單 id | 嚴重度 |
|---|---|---|---|---|
| A1 | 單一登入頁 `/login` 分頁籤（EXP「登入與入口」）→ epics Story 2.2 L573「兩個登入頁」 | (1) | E-1 | info |
| A2 | 通知無未讀徽章、改為可點擊（G-1／G-10）→ epics Story 2.9 L860「導覽列未讀提示」 | (1) | E-2 | info |
| A3 | 維修中同停用流程並發通知（G-7）→ B FR 1.9 L915 只寫「停用」；FR 2.8 L1033 已寫「維修中或停用」 | (1) | E-3、E-4、B-1 | info |
| A4 | `GET /venues?include_inactive`，非管理員回 403（G-5／E-5）→ C L509、L249 | (1) | E-5、C-1 | info |
| A5 | slots API 回傳已預約時數與上限（G-16）→ epics Story 4.4 L1151；C L514 | (1) | E-6、C-6 | info |
| A6 | 成功頁「繼續預約同一天」（Q5）→ Story 4.5 L1197 | (1) | E-7 | info |
| A7 | 回應附 `server_now`（G-15）→ Story 4.5／4.7／4.10／8.6／8.9；C L515、L516、L549 | (1) | E-8、E-11、E-13、E-18、E-20、E-24、E-28、C-7 | info |
| A8 | 預約與入場皆用 `VENUE_CLOSED`，`details.reason`（G-8／G-17）→ Story 4.5 L1221、5.5 L1717；C L300；B UC-12 4a | (1) | E-9、E-14、C-8、B-3 | info |
| A9 | 每日上限文案含使用日、場地類型、上限讀參數（Q4／Q5）→ Story 4.6 L1263 | (1) | E-10 | info |
| A10 | `CHECKIN_WINDOW_CLOSED`／`RESERVATION_NOT_CONFIRMED` 補 details（G-17）→ Story 4.9 | (1) | E-12 | info |
| A11 | 新增 `GET /counter/members/{member_no}/reservations`（G-2）→ Story 6.2 L2047；C 無此列 | (1) | E-15、C-3 | info |
| A12 | 新增 `GET /coaches`（G-4）→ Story 8.1 | (1) | E-16、C-2 | info |
| A13 | 擴充 `GET /sessions` 給營運主管（G-3）→ Story 8.3 L2445；C L543 | (1) | E-17、C-4 | info |
| A14 | 名單欄位 `member_no`、`name`、`enrollment_id`（G-14）→ Story 8.7 L2634；C L546 | (1) | E-19、C-5 | info |
| A15 | 首頁「待繳費」區（G-1 追加）→ epics L46、L68 只在我的紀錄 | (1) | E-21 | info |
| A16 | 櫃台會員卡片內直接發動售票、退費等（G-13）→ Story 2.5 L701 | (1) | E-22 | info |
| A17 | 「失效」副標（G-11）→ Story 5.10 L1921；B 詞彙表 L302 附近（有效／失效／已退費） | (1) | E-23 | info |
| A18 | 預約窗口文案「今天至第 14 天共 15 個使用日」→ epics L297「14 天」；B R9 | (1) | E-25 | info |
| A19 | 三句主訊息改寫（`PAYMENT_DEADLINE_PASSED`、`WAITLIST_CLOSED`、`RESERVATION_NOT_CONFIRMED`）→ Story 4.7／8.4／4.9 | (1) | E-26 | info |
| A20 | 虛構「重量訓練室」不入 seed-demo → Story 1.8 | (1) | E-27 | info |
| A21 | 未到場於開始後 15 分鐘（G-6）→ B UC-33 L2074 寫「結束時間」，L2072 與 FR 6.1 L1391 為 15 分鐘 | (1) | B-2 | info |
| A22 | 點交說明用完整時間窗（FR 2.6）→ Story 4.10 | (1) | E-13 | info |
| A23 | 付款用詞不統一（O-1）→ Story 4.7 L1310 寫「前往付款」，B UC-12 L1694 為「立即付款」 | (1) | O-1、E-7、E-11（偏弱，見 S2） | low |
| A24 | `GET /members/me` 取 `member_no`（G-12）→ Story 2.2／2.3 | (1) | E-1、N-3 | info |
| A25 | 櫃台不做代報名／代取消報名（G-9）→ B FR 1.7 本來就沒給此權限，屬一致 | (1) | N-2 | info |
| X1 | Flow 2 人數 42→43／60（Q7）。Story 10.2 L2890～2915 驗收為入場後「1／60」、離場後「0／60」，滿額另以 seed 預填 59 人。照 Flow 2 演示需要「42 人在場」的 seed，與 Story 10.2 的種子不同；E-27 只處理了重量訓練室與 59→60 | (2) | 無 | medium |
| X2 | 櫃台以輸入會員編號為核心，相機掃碼停用（Foundation／Component Patterns／memlog 工作人員入場決策）。B L255 與 UC-20 主流程步驟 1（L1824）都以「掃描 QR code」為主、輸入為替代；FR 3.4／UC-13 同。輸入編號符合 B L255「掃描或輸入模擬」，實質可接受，但屬刻意偏離，應記錄 | (2) | 無 | low |
| X3 | 示範流程範圍縮減。Flow 2 缺「線上購買計次卡」與閉館自動離場（僅列在快轉點），Flow 3 缺「撤銷違規後解除停權」與「計次卡退費」；Story 10.2／10.3 驗收含這些。Spine 稱 Flow 1～3「對應 Epic 10 三條端到端示範」，EXP 表面閉合表已有 NOTE FOR UX 但未列入清單 | (2) | 無 | low |

## 發現（需修正，分類 3）

### F1　Flow 4 候補人數與 FR 4.4／R5 矛盾（medium）
- Spine：EXP Flow 4 step 2「已報名 12／名額 15、候補 2」，並設定為課前 20 分鐘。
- 來源：B 詞彙表「候補截止」＝開始前 2 小時，此後「仍為候補的報名由系統排程取消」；FR 4.4；epics Story 8.4 L2520～2525（08:00:00 兩位候補皆 `cancelled`）。候補只在額滿時產生，12／15 不可能有候補；課前 20 分鐘也已過截止。
- Fix：改為「已報名 15／名額 15、候補 0」，或不顯示候補數。Flow 4 同步改數字（點完名後出席／缺席合計 15）。

### F2　規則參數值寫死在文案（medium）
- Spine：EXP Voice「點交」說明（L139）寫死「開始前 15 分鐘…開始後 15 分鐘」「1 點」；錯誤字典 `WAITLIST_CLOSED`「距開始 2 小時以內」、`CHECKIN_WINDOW_CLOSED` 文案寫死 15 分鐘；候補確認對話「開始前 2 小時」。
- 來源：epics L297／Story 9.2 把「點交前後 15 分鐘」「候補截止 2 小時」列為可調規則參數（B FR 6.5 亦列候補截止）。Q4 已對每日上限要求「不寫死」，E-13 也寫「分鐘數取規則參數值」，但其他文案未跟進。
- Fix：點交窗文案改用 `window_start`／`window_end` 或參數值；候補截止用參數值（`WAITLIST_CLOSED` 可用 `{cutoff_hours}`）。或明寫「目前預設值，示範不調這些參數」並登記於同步清單。

### F3　「來源逐字」表中「付款失敗」一列非逐字（medium）
- Spine：EXP 錯誤碼節「來源逐字（12 條）」最後一列「付款未完成，沒有扣款。」。
- 來源：B UC-19 4a-1（L1793）只寫「提示可以重新購買」；UC-25 4a-1（L1933）寫「不建立報名，流程結束」；FR 5.1 L1323 只寫不建立付款紀錄。「付款未完成，沒有扣款」是提案文案。
- 驗證結果：12 條中 11 條逐字屬實（帳號或密碼錯誤 B L813；僅開放今天至第 14 天的使用日 L1700；時段已被預約 L1716；查無可點交的場地預約 L1021；查無可用的會員 L1844；會員已在場內 L1848；人數已滿 L1854；已報名或候補 L1921；查無在場紀錄 L1131；已使用的月票不可退費 L2041；允許入場 L1834）。
- Fix：把該列移到「提案文案」表，或標註「僅『可以重新購買』為來源逐字」。

### F4　Foundation 原則與 G-11／Q5 自相矛盾（low）
- Spine：EXP Foundation L24「票券有效狀態…一律以後端回傳為準，畫面不自行推算」；但 G-11 要求前端依 `expires_at` 與剩餘次數推導副標，Q5 由前端以已預約＋選取計算合計。
- 來源：B 詞彙表：「失效」＝剩餘次數為 0 或已過到期日，本身是後端狀態。
- Fix：Foundation 加註「純顯示用的輔助判斷（副標、即時警示）例外，最終以後端為準」。

### F5　儀表板四區塊遺漏必要統計（low）
- Spine：EXP 員工畫面清單「儀表板」寫在場人數／使用率／滿班率／營收。
- 來源：B FR 6.4 L1435～：入場制場地要「入場人次與尖峰在場人數」，營收要「三種服務各自與總營收」。
- Fix：補上這兩項。

### F6　Flow 6 按鈕文字「確認停用」用於維修中（low）
- Spine：EXP Flow 6 step 3 與 Component「受影響清單對話」。
- 來源：B FR 2.8 L1033、epics Story 6.4 已是「維修中或停用」。
- Fix：改為依目標狀態「確認改為維修中／確認停用」或統一「確認變更」。

### F7　`INVALID_SLOT` 文案未帶開放時間（low）
- Spine：EXP 錯誤字典 `INVALID_SLOT`「所選時段不是連續的整點時段」。
- 來源：B UC-12 4f（L1722）：時段不是整點、跨日或超出開放時間時，「顯示場地的開放時間」；epics Story 4.5 L1221 把跨出閉館映射到 `INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`。
- Fix：跨出閉館情境一律走 `OUTSIDE_OPENING_HOURS`（已帶 open_time／close_time），並在 E-9 AC 明確；否則 `INVALID_SLOT` 也要帶開放時間。

### F8　錯誤對照表缺 HTTP 狀態與 401 分流（low）
- Spine：EXP 錯誤碼節沒有 HTTP 狀態欄；State「工作階段過期（401）→ 導回 `/login`」。
- 來源：C L787：400／401／403／404／409／422；epics Story 2.2 L583：登入失敗也是 401 `INVALID_CREDENTIALS`；ACCOUNT_DISABLED 是 403（L587）。
- 風險：全域 401 處理若不區分 `UNAUTHENTICATED` 與 `INVALID_CREDENTIALS`，登入失敗會被導回登入頁而吃掉訊息。
- Fix：補註「導回登入僅限 `UNAUTHENTICATED`」，並於錯誤表加 HTTP 欄（至少 `VENUE_FULL` 409、`RESERVATION_OVERLAP` 409、`SESSION_FULL` 409、`DAILY_CAP_EXCEEDED` 422、`CHECKIN_WINDOW_CLOSED` 422）。

### F9　（併入 S2，見下）

### F10　逾期後的列表行為假設即時取消（low）
- Spine：EXP State「繳費期限逼近／逾期」：已逾期顯示「已逾期」並重新取得清單，預約變「已取消（逾時未繳費）」。
- 來源：epics Story 4.7 L1320：逾期付款回 422，預約維持 `pending_payment`；取消由排程或惰性取消（Story 4.5）執行，列表可能仍顯示待繳費。
- Fix：文案改「已逾期，系統將取消此預約」，列表狀態不保證立即變已取消。

### F11　`booked_hours` 的計算範圍未明寫（low）
- Spine：EXP 每日上限「已預約 N 小時」；E-6／E-10 未指定範圍。
- 來源：B R10 L348：待繳費、已確認、使用中、已完成四種狀態合計（epics Story 4.6 L1263 同）。
- Fix：E-6／E-10 與 C-6 補「依 R10 四種狀態合計」。

### F12　NFR-4 引用不精確（low）
- Spine：EXP Foundation／Responsive 寫「QR 頁約 390px（NFR-4）」。
- 來源：B NFR-4（L2455）只寫「手機版 Chrome 正常顯示」；「約 390px」出自 epics Story 2.3 L646。
- Fix：引用改「NFR-4；390px 見 Story 2.3」。

（F 編號 F1～F8、F10～F12 共 11 項。）

## 同步清單本身的問題

- **S1（low）** E-24「目前文字」引文為「顯示來源類型、項目、實付金額、兩顆按鈕」，原文（Story 3.2 L948）是「顯示來源類型、項目、實付金額；兩顆按鈕「付款成功」「付款失敗」」，屬節錄改寫。語意不變，但清單宣稱「已用 grep 對照原文」。
- **S2（low）** O-1 與 E-7／E-11 只說「確認」。epics Story 4.7 L1310 的「在預約成功頁加上『前往付款』」與 spine 的成功頁「立即付款」實質不同，應在 E-11 明列修改為「立即付款」，否則同步時會漏。

## 清單抽查結果（共 25 列，全數與原文相符）

E-1（L573）、E-2（L860）、E-3（L37）、E-4（L2157）、E-5（L1032）、E-6（L1151）、E-7（L1197 引文「不放『前往付款』按鈕」屬實）、E-8（4.5 AC「2026-11-05 14:00」）、E-10（L1263）、E-11（L1310、L1320）、E-12（L1399、L1403、L1407、L1419）、E-13（L2201）、E-14（L1717～1718）、E-15（L2047；`backend/app/platform/permissions.py` 確實只有 `cancel_reservation_for_member`）、E-16（L2358）、E-17（L2445、L2401）、E-19（L2634；確認 `coach_roster` 不存在，現有 `view_own_schedule`／`view_roster`／`take_attendance`）、E-20（L2700）、E-22（L701）、E-23（L1921）、E-25（L297）、E-26（L1320、L2514）、B-1（L915）、B-2（L2074／L2072）、B-3（L1704）、C-1（L509）、C-4（L543）、C-5（L546）、C-6（L514）、C-7（L515、L516、L549）、C-8（L300）、O-1（B L1694、L1029、L1309、L1559）。

引用 id 驗證：Story／FR／UC 編號皆存在；摘要表列數 28＋3＋8＋1＋3＝43、pending 40 的算術正確；G 對應表與正文一致。

## memlog 全條目對照

- 「G-15 之前」決策（來源優先序、五角色、風格、技術棧、登入入口、導覽、Q1～Q10、窗口 15 日、點交完整窗、三句主訊息、重量訓練室、改選場地）：除 Q7（X1）、入場輸入編號（X2）外，皆為來源一致或已列清單。
- G-15 之後：G-17／G-1／G-6／G-7／G-8／G-2／G-3／G-4／G-5（含 G-3 改決定與路由慣例核對 C L817 屬實）／G-12／G-9／G-13／G-14／G-10／G-11 均已列清單或屬一致；G-9、G-13 沒有超出 FR 1.7 的工作人員權限。
- 其後 [ASSUMPTION]、O-1、E-5（C L249 屬實）、#20b、DESIGN token：無來源衝突；O-1 見 S2。
- 加分項（手機預約流程最佳化、不改 NFR-4）：與 NFR-4 一致。
- 「前端依 code 不看 message」：與 C L787 一致。

## 其他一致性確認（摘要）

- 角色／選單矩陣對 FR 1.7：全部一致。付款紀錄（會員本人、工作人員與營運主管全部）、違規撤銷（工作人員與營運主管）、教練僅課表／名單／點名、系統管理員僅場地與員工帳號。
- 狀態字典：場地預約六態與四種取消原因（epics L21）、報名六態、票券有效／失效／已退費（B 詞彙表）、身分別申請審核中／通過／駁回均對上。
- 錯誤碼：spine 引用的所有碼除 `UNAUTHENTICATED`／`FORBIDDEN`（後端 `errors.py` 已有）外，皆存在於 epics。
- 7 個通知 `event_type` 名稱與 epics L860 登錄表一致。
- 示範帳號（demo_front_desk／demo_coach／demo_ops／demo_admin、demo.member@example.com）與 README 一致。
- Flow 1／Flow 3 數字：預約期限 11/06 10:00（R16）、長者折後 NT$ 100、11/06 為週五平日、長者票價 500 均符合 Story 10.1／10.2。
- 輪詢 5 秒比 FR 3.7 的 10 秒更嚴，無衝突。
