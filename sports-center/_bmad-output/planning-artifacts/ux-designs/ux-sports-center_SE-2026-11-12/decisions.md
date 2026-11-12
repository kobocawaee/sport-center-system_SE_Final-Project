---
name: 決策歷程（Decisions Log）
status: draft
created: 2026-11-12
purpose: 從 EXPERIENCE.md 與 DESIGN.md 搬出的決策歷程：G-1～G-17 缺口決定、草圖審閱決定（Q1–Q10 等）、已確認小項、付款用詞 O-1、驗證階段決定（D1–D10）與變更日誌。EXPERIENCE.md 只保留現行規格；本檔供追溯「為什麼這樣定」。
sources:
  - ./.memlog.md（逐筆決策原始紀錄，canonical）
  - ./EXPERIENCE.md
  - ./DESIGN.md
  - ./validation-report.md
---

# 決策歷程

> 本檔不是規格。規格以 `EXPERIENCE.md`、`DESIGN.md` 為準；需同步到 epics.md／B／C 文件的項目見 `epics-sync-list.md`。DESIGN.md 內曾標註的 Q2／Q8／Q10 等決策編號，其對應內容在下方「草圖審閱決定」表。

## 變更日誌

- 2026-11-12 審閱：G-1～G-17 全數決定；原 [ASSUMPTION] 標記全數由使用者確認並移除；標 [NOTE FOR UX] 者為來源缺口或矛盾提示（不由 UX 文件擅自補設計）。
- 2026-11-12 草圖審閱：10 項決定（Q1–Q10）及「預約窗口＝今天至第 14 天共 15 個使用日」已套用；彙整見下方「草圖審閱決定」。
- 2026-11-12 後續回覆：點交完整時間窗、G-16、三句主訊息改寫、虛構場地、改選場地行為已套用。
- 2026-11-12 審閱決定（G-1～G-17、[ASSUMPTION] 確認、加分項）全數套用至 spines／mocks／epics-sync-list。
- 2026-11-12 驗證（結構、文字一致性、無障礙、與 A～D／epics 一致性）：產生 `validation-report.md`；使用者回覆 D1～D10 後，所有驗證修正已套用（見「驗證階段決定」）；尚未定稿，待複查與使用者確認。
- 2026-11-12 第二輪驗證修正：P-1～P-31 依使用者決定套用（見「第二輪驗證決定」）；P-30、P-31 與 D4 措辭留待下次 Update（見「下次 Update 待辦」）；仍為草稿、未定稿。
- 2026-11-12 review 低風險項目套用（使用者決定）：用詞統一（螢幕閱讀器、工作人員、主要按鈕、失敗訊息、刷卡結果面板）、NOTE 標記格式統一、重複列刪除（Component『教練名單』；Accessibility Floor 的純指標列）、對比驗算表依用途分組並合併重複配對、示範預設值以 Voice「示範參數」為唯一出處、桌面（≥1024px）只有「主內容＋摘要」型頁面用雙欄（其他會員頁單欄置中）、新增兩張草圖連結（會員查詢卡片、我的紀錄；視覺參考四張→六張）。模擬付款與其他畫面維持只有 spine（使用者決定）；結構性項目留待下次 Update（見下節）。
- 2026-11-12 結構調整：決策歷程、行內溯源標記（如「決策 Q4」「2026-11-12 確認」）自 EXPERIENCE.md／DESIGN.md 移至本檔；失敗訊息文案以 EXPERIENCE.md 錯誤碼表為單一真相，`suggestion-copy-review.md` 只作來源核對紀錄。

## 驗證階段決定（D1–D10）

| 編號 | 決定 | 套用位置 |
|---|---|---|
| D1 | 時段格用 `role="grid"`＋roving tabindex；方向鍵移動、空白或 Enter 切換；選取後焦點留原格、就地更新不重建 DOM；點中間格取消時以 aria-live 播報「只能從兩端取消已選格，以維持連續」 | EXPERIENCE Component Patterns「時段格」；mock-member-venue-booking |
| D2 | Toast：資訊型約 6 秒且 hover／focus 暫停；錯誤型不自動消失、附關閉鈕並同時就地顯示；手機置於底部分頁之上 | Component Patterns「Toast」、Interaction「反饋」 |
| D3（**推翻先前 Q7**） | Flow 2 完全依 epics Story 10.2 的數字與情境：先線上買計次卡（剩 10 次）；入場後 1／60；離場後 0／60；seed 預先填入 59 人→第一位 60／60、第二位「人數已滿」；22:00 tick 後 0／60；櫃台售票變體（長者 NT$ 500、現場付款）。**不修改 Story 10.2、不列入同步清單**（驗證建議的 X1 刪除）。補齊缺少的流程片段（線上購買計次卡、22:00 歸零、退費、缺席→停權→撤銷）並另立 Flow 8，內容一律以 Story 10.2、10.3 為準 | Key Flows（Flow 2、3、8）；staff／home mock 人數 |
| D4 | 新增 `focus-ring-on-dark`（#93C5FD）用於深色側欄；實色成功／拒絕面板用白＋ink 雙層焦點框；更正 Accessibility Floor 原「所有提案配色皆通過」的說法並補對比表 | DESIGN Colors；Accessibility Floor |
| D5 | 剩餘時間 <1 小時採 DESIGN 的 danger 膠囊（`pending-payment-remaining-urgent`）；EXPERIENCE 改引用 token | Voice、State Patterns |
| D6 | 點交窗與候補截止改用佔位符（‹checkin_window_minutes›、‹waitlist_cutoff_hours›），繳費期限 24 小時、停權 30 天等標為示範預設值；規則寫進 Voice | Voice、錯誤碼表、Key Flows |
| D7 | EXPERIENCE 對齊 mock：桌面導覽補「首頁」；首頁補「我的預約」卡（含點交白話說明） | IA 選單、版面框架、會員畫面清單 |
| D8（**推翻驗證建議**） | 櫃台輸入會員編號**不是偏離**：B 文件 FR 3.4 原文「掃描會員 QR code 或輸入會員編號」（B-軟體需求分析文件.md L1095）兩種皆允許。文件註明：符合 FR 3.4；會員編號輸入框支援條碼掃描槍（掃描結果直接輸入並自動送出）；相機掃碼為已規劃的後續功能（介面保留按鈕，停用並標「即將推出」）。**不列入同步清單**（驗證建議的 X2 刪除） | Component Patterns「會員編號輸入欄」 |
| D9 | 在場人數 chip 與彈出清單不設 live region；僅「變已滿／解除已滿」「更新失敗」時以 polite 播報 | Component Patterns「在場人數」、Accessibility Floor |
| D10 | 640px 以上不得整頁橫向捲動（表格內部除外），會員端與員工端皆納入驗收；員工端仍不支援手機版面 | Responsive、Accessibility Floor |
| 其他驗證修正 | 初始密碼對話改用 AlertDialog，以對話內核取方塊「我已將密碼交給會員（員工）」取代第二層確認對話（符合「Dialog 上不疊 Dialog」）；未被引用的 4 個色票（`brand-foreground`、`member-primary-strong`、`member-accent-foreground`、`member-muted`）改為有明確用途（logo 方塊文字、會員按鈕 hover／pressed、萊姆底文字、會員次要文字）；`number-xl` 的員工端 28px 另立 `number-xl-staff`；示範人物會員編號去重（阿杰改 M000388，因 M000208 在 mock 已是張大偉）；繳費期限句統一為整句 400、僅期限時間點粗體 | EXPERIENCE、DESIGN、mocks |

## 缺口決定（G-1～G-17）

| # | 缺口 | 決定（2026-11-12） | 後果與同步對象 |
|---|---|---|---|
| G-1 | 通知無已讀／未讀欄位，Story 2.9 卻要求導覽列「未讀提示」 | **已決定（2026-11-12）：選項 a，不做未讀徽章**。追加：會員首頁須顯示「待繳費」區（含繳費期限），涵蓋預約與報名（含候補遞補） | 通知入口為純文字、無徽章；首頁待繳費區用現有 `/reservations/me`、`/enrollments/me`，不新增資料表欄位。epics Story 2.9「導覽列未讀提示」須改寫（見 epics-sync-list） |
| G-2 | 員工無「依會員查預約」端點，無法代取消預約 | **已決定（2026-11-12）：選項 A，新增 `GET /counter/members/{member_no}/reservations`**（該會員未來與進行中預約） | 櫃台於會員卡片內代取消，沿用取消確認對話顯示可退金額；對應 Story 6.2；權限鍵：`cancel_reservation_for_member` 已存在於 permissions.py（L32）；epics 另寫的 `cancel_reservation` 不存在，須補鍵或改寫 epics；符合 C 文件「路徑不帶角色、員工視角前綴 /counter/」慣例 |
| G-3 | 營運主管無含已停課／已過去場次的清單 | **已決定（2026-11-12）：擴充 `GET /sessions`**（取代先前提案的 `/manager/sessions`）：具權限者可帶 `status`、`from`、`to`、`course_id`，看全部場次並附報名與候補人數 | 會員呼叫時參數無效，仍只回未下架、開課、未開始；人數僅在有權限時回傳；對應 Story 8.2；C 文件 API 清單 `GET /sessions` 參數需補註 |
| G-4 | 營運主管取得「啟用中教練」清單的來源 | **已決定（2026-11-12）：選項 A，新增唯讀 `GET /coaches`**（營運主管可讀，只回啟用中教練 id 與姓名） | 員工清單權限（系統管理員）不動；對應 Story 8.1；C 文件 API 清單需補 |
| G-5 | 系統管理員看不到非開放場地 | **已決定（2026-11-12）：選項 A，`GET /venues` 加 `include_inactive` 參數**（僅系統管理員可用，回全部狀態；非管理員帶此參數回 403 且不回資料，依 C 文件 platform 慣例「以 require(permission) 套用 FR 1.7 權限表；未登入回 401，無權限回 403，且不回傳任何資料」） | 對應 Story 4.1／6.4；epics 與 C 文件 API 清單（`GET /venues` 參數說明）都需同步 |
| G-6 | UC-33 Trigger 寫「預約結束時間」，FR 6.1／C 排程表為「開始後 15 分鐘」 | **已決定（2026-11-12）：以 FR 6.1 為準**——開始後 15 分鐘判定「未到場」並通知 | B 文件 UC-33 觸發條件須修正（見 epics-sync-list）；會員端點交副行「開始後 15 分鐘仍未點交…」與此一致 |
| G-7 | 場地「維修中」是否發站內通知 | **已決定（2026-11-12）：維修中與停用同流程**（列出受影響預約、確認、退款、通知），通知內文寫明原因 | Flow 6、場地維護確認對話已反映；B 文件 FR 1.9 須補「維修中」；通知內文需帶原因（Story 6.4） |
| G-8 | UC-12 例外 4a「場地暫停開放」無對應錯誤碼 | **已決定（2026-11-12）：選項 A，沿用 `VENUE_CLOSED`**，預約與入場皆用，`details.reason` ∈ `outside_hours`｜`maintenance`｜`disabled`；不新增錯誤碼 | 建議行依 reason 切換（維修／停用→改選其他場地；不在開放時間→改選開放時間內時段）；與 G-17 合併同步（Story 4.5、5.5） |
| G-9 | 工作人員無代辦課程報名／取消報名 | **已決定（2026-11-12）：選項 A，櫃台不做**（維持會員自行報名；現場可代註冊後由會員自行報名） | 櫃台無課程報名入口；B 文件／epics 可註明刻意不做 |
| G-10 | 通知是否附連結未定 | **已決定（2026-11-12）：選項 B，前端依 `event_type` 對應固定頁面**（7 種事件的對照表見「狀態詞彙表」節後） | 不改後端與 `notification` 資料表，不需改 A～D；Story 2.9 前端補「通知可點擊並依 event_type 連到對應頁面」，與 G-1 刪除未讀提示一併處理 |
| G-11 | 「失效」票券的過期／次數用完區分 | **已決定（2026-11-12）：選項 A，「失效」徽章加副標**（已過期／次數用完），狀態詞維持來源「有效／失效」 | 前端依 `expires_at` 與剩餘次數判斷；「已退費」另有狀態不受影響；不需後端改動 |
| G-12 | `/auth/me` 不含 `member_no` | **已決定（2026-11-12）：選項 A，登入後另查 `GET /members/me`**（TanStack Query 快取，頁首與 QR 頁共用） | `/auth/me` 不改；零後端改動，純前端事項 |
| G-13 | 櫃台「會員卡片」可否直接發動售票／退費／撤銷 | **已決定（2026-11-12）：選項 A，可**（售票、退費、撤銷違規、代取消預約） | 各操作仍走原權限鍵與確認對話，無權限者不顯示按鈕；會員查詢畫面已反映 |
| G-14 | 教練可見的學員欄位未定 | **已決定（2026-11-12）：選項 A，欄位順序「會員編號 → 姓名 → 出缺席」**，不顯示電話等個資（FR 4.7 未要求） | 名單 API 須明確回傳 `member_no`、`name`、`enrollment_id`（點名 marks 用 enrollment_id）；Story 8.7 未明寫學員欄位，須補（見 epics-sync-list） |
| G-15 | 後端須提供系統時間或剩餘繳費時間給前端（決策 Q10） | **已決定（2026-11-12）：選項 A，含 `payment_deadline` 的 API 回應附 `server_now`**；前端算與瀏覽器的時差後本地更新，ClockPanel 快轉後重新查詢校正 | 同步 Story 4.5、4.7、4.10、8.6、8.9（連帶 1.4 不再需新增唯讀時間端點、3.2 若顯示期限）；文案見 Voice「繳費期限句與剩餘時間」 |
| G-16 | 每日上限即時警示所需資料（Q4／Q5 與 epics 的落差） | **已決定（2026-11-12）：由後端補資料**——查詢時段 API（`GET /venues/{id}/slots`）一併回傳「該會員在該使用日、同類型場地已預約時數」與「每日上限時數」 | `DAILY_CAP_EXCEEDED` 的 `details` 含 use_date、venue_type、booked_hours、requested_hours、cap_hours；Story 4.4、4.5、4.6 同步；Story 4.5 成功頁補「繼續預約同一天」 |
| G-17 | 點交與入場建議行所需 details | **已決定（2026-11-12）：選項 A，後端在 `details` 補資料**：`CHECKIN_WINDOW_CLOSED` 帶 `window_start`／`window_end`／`reason`（`too_early`｜`too_late`）；`RESERVATION_NOT_CONFIRMED` 帶 `reservation_status`；入場 `VENUE_CLOSED` 帶 `reason`（併 G-8，含 `disabled`） | 前端依 code＋details 選建議行、不看 message；`ACCOUNT_DISABLED`（#40）不放建議行；`suggestion-copy-review.md` #20b／#30／#31 已更新；Story 4.9、5.5 同步 |

## 草圖審閱決定（2026-11-12，使用者決策；原 [ASSUMPTION] 或草稿設計因此作廢／確認）

（原 Q7「Flow 2 人數 42→43／60」已被驗證決定 D3 推翻，不再列出；現行 Flow 2 依 Story 10.2。）

| 決策 | 內容 | 套用位置 | 原狀 |
|---|---|---|---|
| Q1 | 手機「更多」清單含課程、購買票券（及通知、個人頁）；首頁入口卡保留 | IA 版面框架、Responsive | 原 [ASSUMPTION]：課程／購票只能經首頁卡或更多 → 確認並補明 |
| Q2 | 在場人數徽章 18–20px（取 20px，新增 `number-lg`）；桌面頁首前 2 個場地＋「+N」彈出清單；手機單一「在場人數」按鈕；員工端相同 | DESIGN Typography／Components；Component Patterns | 原：頁首縮 18／20px 且「多場地時只顯示一個」（mock 註記的缺口）→ 已解 |
| Q3 | 關閉時段格＝虛線外框＋「未開放」或「—」 | DESIGN Components／Do's；Component／State Patterns | 原：米底淡字（與頁面同色，辨識不足）→ 已改 |
| Q4／Q5 | 每日上限文案、即時警示並停用送出、後端 `DAILY_CAP_EXCEEDED` 文案含本次時數、非連續提示、成功頁「繼續預約同一天」、一筆預約＝一段連續時段 | 錯誤碼節、Component／State Patterns、Flow 1 | 原 [ASSUMPTION]「選取達上限時即時提示」→ 確認；上限不寫死、場地類型為 R10 單位 |
| Q6 | 一律「點交」，會員端白話說明 | Voice、Component Patterns | A–D 與 epics 無「報到」 |
| Q8 | 失敗訊息保留建議行（較淡、小一號）；逐句核對 | DESIGN Typography；錯誤碼節；`suggestion-copy-review.md` | 核對結果原有 4 項 ⚠；#20b／#30／#31 已由 G-17／G-8 解決，僅 #40 維持不放建議行 |
| Q9 | 首頁三張入口卡：預約場地、購買票券、課程 | IA、畫面清單 | 原畫面清單只列兩張 → 已改 |
| Q10 | 繳費期限句＋剩餘時間（系統 Clock） | Voice、Component／State Patterns、ClockPanel、G-15 | 原 [ASSUMPTION]「期限倒數不做」→ 改為並列剩餘時間（仍不做逐秒動畫） |
| 窗口 | 今天至第 14 天共 15 個使用日（R9） | 全文 | 已確認 |
| 2026-11-12 後續 | 後端同步：epics.md 將於所有待確認項目與 G 項討論完後一次同步（清單見 `epics-sync-list.md`），現在不改 | epics-sync-list.md | — |
| 主訊息改寫 1 | `PAYMENT_DEADLINE_PASSED`：主訊息改為「已超過繳費期限，無法付款」（不聲稱已取消；對照 Story 4.7） | 錯誤碼節 | 原稿「預約已取消」與 Story 4.7 不符 → 作廢 |
| 主訊息改寫 2 | `WAITLIST_CLOSED`：「距開始 2 小時以內，已額滿且不開放候補」（對照 FR 4.4） | 錯誤碼節 | 已接受 |
| 主訊息改寫 3 | `RESERVATION_NOT_CONFIRMED`：「這筆預約不是『已確認』狀態，無法點交」（對照 Story 4.9） | 錯誤碼節 | 已接受；建議行已由 G-17 決定（依 `reservation_status` 選取） |
| 點交時間窗 | 會員端點交說明採完整時間窗：開始前 15 分鐘至開始後 15 分鐘（FR 2.6） | Voice、Component Patterns、錯誤碼 | 原使用者範例僅寫「開始前 15 分鐘」 → 以完整窗取代 |
| G-16 | 後端於查詢時段 API 一併回傳會員「該使用日、同類型場地已預約時數」與「每日上限時數」 | 缺口 G-16、每日上限文案、時段格 | 原為開放缺口 → 已決定（epics 同步待辦） |
| 虛構場地 | 「重量訓練室」為草圖專用虛構場地，不得加入 seed-demo；59→60 額滿情境另立一組範例 | Component Patterns（在場人數）、mocks | 已確認 |
| 改選場地 | 點另一場地格：清除原選取、改選新格、Toast「已改選 {場地名稱}」；「不連續」提示只用於同一場地不相連 | Component／State Patterns、Flow 1 | 原 [ASSUMPTION]「另一場地視為不相連」→ 移除 |
| G-1（2026-11-12） | 不做通知未讀徽章；首頁須有「待繳費」區（預約＋報名含遞補，依期限排序、最多 3 項＋查看全部） | IA（選單、版面、畫面清單）、Component／State Patterns、mock-member-home | 原：Story 2.9 要求未讀提示、資料表無已讀欄位 |
| G-2（2026-11-12） | 新增 `GET /counter/members/{member_no}/reservations`；櫃台會員卡片代取消預約 | 員工畫面清單、Component Patterns、表面閉合 | 原：員工無依會員查預約端點 |
| G-3（2026-11-12，覆蓋先前 `/manager/sessions`） | 擴充 `GET /sessions`（status／from／to／course_id；人數僅有權限者可見） | 員工畫面清單（課程與場次）、表面閉合 | 原：會員用 `GET /sessions` 不含已停課／已過去 |
| G-4（2026-11-12） | 新增唯讀 `GET /coaches`（營運主管可讀） | 員工畫面清單、表面閉合 | 原：員工清單為系統管理員權限 |
| G-5（2026-11-12） | `GET /venues?include_inactive=true`（僅系統管理員） | 員工畫面清單（場地維護） | 原：只回開放場地 |
| G-6（2026-11-12） | 未到場於開始後 15 分鐘判定（FR 6.1）；B 文件 UC-33 Trigger 須修正 | 點交白話說明、epics-sync-list | 原：UC-33 寫預約結束時間 |
| G-7（2026-11-12） | 維修中＝停用同流程並發通知，內文寫明原因 | Flow 6、場地維護、通知對照表 | 原：FR 1.9 只寫停用 |
| G-8（2026-11-12） | 沿用 `VENUE_CLOSED`，`details.reason` ∈ outside_hours｜maintenance｜disabled，不新增錯誤碼 | 錯誤碼節、review #20a／#20b | 原：UC-12 4a 無對應碼 |
| G-9（2026-11-12） | 櫃台不做代報名／代取消課程報名 | 員工畫面清單 | 原：來源未寫現場報名 |
| G-10（2026-11-12） | 通知可點擊，前端依 event_type 對應固定頁面（7 種事件對照表） | 狀態詞彙表節後、畫面清單、State Patterns | 原：通知不附連結 |
| G-11（2026-11-12） | 票券「失效」徽章加副標（已過期／次數用完），狀態詞維持有效／失效 | 狀態詞彙表 | 原 [ASSUMPTION] 副標 → 確認 |
| G-12（2026-11-12） | 登入後另查 `GET /members/me`（快取，頁首與 QR 頁共用）；`/auth/me` 不改 | 缺口表（純前端） | 原：`/auth/me` 無 member_no |
| G-13（2026-11-12） | 櫃台會員卡片內直接發動售票、退費、撤銷違規、代取消預約；走原權限鍵與確認對話 | 員工畫面清單、Component Patterns | 原：入口未規定 |
| G-14（2026-11-12） | 教練名單欄位「會員編號 → 姓名 → 出缺席」；API 須回傳 member_no、name、enrollment_id | 員工畫面清單、Flow 4、Component Patterns（Component Patterns 該列已於 2026-11-12 review 時刪除） | 原：欄位未定 |
| G-15（2026-11-12） | 含 `payment_deadline` 的回應附 `server_now`；前端算時差、本地更新；ClockPanel 快轉後重新查詢 | Voice、ClockPanel 節、Component／State Patterns | 原：待後端擇一方案 |
| G-17（2026-11-12） | 後端補 details：CHECKIN_WINDOW_CLOSED（window_start／window_end／reason）、RESERVATION_NOT_CONFIRMED（reservation_status）、VENUE_CLOSED（reason）；建議行依 code＋details 選取；ACCOUNT_DISABLED 不放建議行 | 錯誤碼節、`suggestion-copy-review.md` | 原：#20b／#30／#31 為 ⚠ 暫不顯示 |
| 選單矩陣與落地頁（2026-11-12） | 確認；營運主管選單保留付款紀錄與違規查詢 | IA | 原 [ASSUMPTION] |
| ClockPanel 位置（2026-11-12） | 右下角可收合、所有頁面（會員殼＋員工殼）、僅 dev tools 啟用、收合「開發用 12:34」；<640px 隱藏 | ClockPanel 節 | 原 [ASSUMPTION] |
| 示範帳號提示（2026-11-12） | 僅 dev tools 啟用時於登入頁底部顯示可收合清單；只帶入帳號、不帶密碼 | ClockPanel 節 | 原 [ASSUMPTION]＋[NOTE FOR UX] |
| 我的紀錄（2026-11-12） | 單頁五分頁（場地預約／票券與入場／課程報名／付款／違規）；付款成功回該項目分頁 | IA、Component Patterns | 原 [ASSUMPTION] |
| 剩餘時間規則（2026-11-12） | ≥1 小時「剩約 N 小時」（捨去）；<1 小時「剩約 N 分鐘」；<1 分鐘「即將逾期」；已逾期「已逾期」；<1 小時徽章警示色；不做逐秒倒數；不需「天」 | Voice、State Patterns | 原 [ASSUMPTION] |
| 停權中按鈕（2026-11-12） | 預約／報名／候補按鈕不停用，點擊後依 SUSPENDED 顯示含結束日訊息；個人頁常駐停權至 {日期} | State Patterns | 原 [ASSUMPTION] |
| 手機範圍分級（2026-11-12） | QR／登入／註冊完整保證；其他會員頁不破版可操作；員工端不支援；640–1023px 不特別優化 | Foundation、Responsive | 原 [ASSUMPTION] |
| 約 50 句提案文案（2026-11-12） | 錯誤碼主訊息＋建議行整批採用為基準（暫定、可個別修改） | 錯誤碼節、`suggestion-copy-review.md` | 原 [ASSUMPTION] |
| 其餘細節（2026-11-12） | 語氣（會員用「您」、員工簡潔）、櫃台結果面板保留最近 5 筆、初始密碼只顯示一次＋複製＋關閉二次確認、證明預覽（圖片內嵌／PDF 新分頁）、儀表板（卡片＋數字＋表格＋CSS 長條，無圖表庫，預設本月）、不做暗色模式、WCAG 2.2 AA 務實子集 | Voice、Component Patterns、Accessibility | 原 [ASSUMPTION] |
| DESIGN.md 視覺（2026-11-12） | 品牌青綠 #0F766E、logo 文字標＋青綠圓角方塊佔位（可替換）、會員端暖米／橘／萊姆綠、員工端冷灰／深色側欄／青綠、Noto Sans TC＋Inter、圓角 4/8/16/24＋膠囊、斷點 640/1024、陰影僅會員卡片、兩端語意狀態色相同 | DESIGN.md | 原 [ASSUMPTION] |
| 付款用詞 O-1（2026-11-12） | 依 B 文件不統一：成功頁「立即付款」；紀錄待繳費列與首頁待繳費區「前往付款」 | Voice、Flow 1、`epics-sync-list.md` O-1 | 原：待決用詞 |
| E-5 非管理員帶 include_inactive（2026-11-12） | 回 403，不回資料（C 文件：無權限回 403 且不回傳任何資料） | 場地維護、G-5、`epics-sync-list.md` E-5／C-1 | 原：403 或忽略待定 |
| #20b VENUE_CLOSED 入場（2026-11-12） | 維修中／停用不放建議行；不在開放時間建議行顯示該場地開放時間（`details.open_time`／`close_time`） | 錯誤碼節、`suggestion-copy-review.md` | 原：請洽櫃台確認／改至其他場地 |
| 待繳費提醒區 token（2026-11-12） | DESIGN.md 新增 `pending-payment-*` 元件 token；首頁草圖改用對應 class | DESIGN.md Components、`mock-member-home.html` | 原：臨時 CSS |
| 加分項（2026-11-12） | 會員預約流程（查空檔／時段格）手機最佳化為加分項，不在目前範圍，NFR-4 不修改；相機掃碼為選配預留 | 「加分項／未來工作」節 | — |

## 已確認的原 [ASSUMPTION] 小項（歷史記錄）

下列 4 項原標 [ASSUMPTION]，使用者已全數採用，標記已移除；目前文件內已無未確認的假設標記：

1. 時段格「不開放」原因（已過去／開放時間外／維修／無價格）不細分顯示（Component Patterns「時段格」）。
2. 空狀態文案：「目前沒有報名紀錄」「沒有違規紀錄」「沒有通知」「近期沒有您的授課場次」（State Patterns）。
3. 不另定全域快捷鍵（Interaction Primitives）。
4. 手機 QR 頁選用小字「請調高亮度」（Responsive & Platform）。

## 付款用詞（O-1，已決定）

依 B 文件，不統一：預約成功頁（剛建立預約後）用「立即付款」（B 文件 UC-12 延伸點「立即付款」、第 4 章 UC-12 後置說明「建立場地預約，並立即付款或在繳費期限內付款」）；預約紀錄、報名紀錄的待繳費項目與首頁待繳費提醒區用「前往付款」（B 文件 FR 2.7、FR 4.9、UC-04「前往付款」）。epics.md 4.7／4.10／8.9 用「前往付款」，成功頁用詞見 `epics-sync-list.md` O-1。

## 加分項／未來工作

以下不列入目前範圍，僅記錄方向，避免日後重複討論：

| 項目 | 說明 | 備註 |
|---|---|---|
| 會員預約流程手機最佳化（加分項） | 查空檔日期選擇器、場地×小時時段格、預約確認 Sheet 在手機（<640px）的專屬版面與觸控優化 | **不在目前範圍**；**NFR-4 不修改**（仍只要求 QR 頁在手機 Chrome 約 390px 正常顯示）；目前這些畫面僅需「不破版、可操作」 |
| 相機掃碼（選配預留） | 櫃台會員編號輸入欄右側的「相機掃碼」按鈕，v1 停用並標「即將推出」；未來接 QR 掃描 | 以手動輸入會員編號為核心（使用者決策）；來源為選配 |
| 員工端平板／手機版 | 員工側欄、資料表格的小螢幕版面 | 來源不要求；員工端不支援手機 |
| 暗色模式 | 兩端主題的暗色版本 | 使用者決定目前不做 |
| 圖表函式庫 | 儀表板由 CSS 長條升級為互動圖表 | v1 以卡片＋數字＋表格＋CSS 長條 |
| 640–1023px 平板版面 | 會員導覽與員工側欄的專屬優化 | 目前不特別優化 |
| 通知已讀／未讀 | 後端補已讀欄位與標已讀端點，再回頭做未讀徽章 | G-1 決定目前不做 |
| 櫃台代辦課程報名／取消報名 | 工作人員現場代會員報名課程 | G-9 決定目前不做 |

## 第二輪驗證決定（P-1～P-31，2026-11-12；使用者決策優先於報告建議）

| 項目 | 決定 | 套用位置 |
|---|---|---|
| P-1 | 確認對話放棄鈕一律叫「返回」；執行鈕＝「確認」＋動作（確認取消預約、確認取消報名、確認退費、確認撤銷違規、確認停課、確認停用）；AlertDialog 預設焦點落「返回」 | Component Patterns「確認步驟」「焦點規則」、Voice、Flow 3／6／9、DESIGN 按鈕 |
| P-2、P-3、P-19～P-21 | 使用者先前已決定：第 5 項 NOTE 與 E-22 擴充；新增員工初始密碼自行輸入；會員自行取消預約與營運主管 CRUD、員工帳號 CRUD 不新增獨立 Flow（本輪補上表面閉合表、我的紀錄入口規則、票種／價格規則欄位規則） | Surface Coverage、IA、員工畫面清單 |
| P-7 | 預約清單中進行中（`in_use`）預約仍列出，但「取消預約」鈕停用並標示「使用中」（`aria-disabled`＋原因文字）；`RESERVATION_NOT_CANCELLABLE`、`CANCEL_AFTER_START` 失敗分支保留，用於對話開著時狀態改變；補元件、狀態、焦點規則與 DESIGN token（`member-lookup-card`、`reservation-list-row`、`reservation-list-row-disabled`） | Component Patterns、State Patterns、Flow 9、DESIGN Components |
| P-11 | Flow 9 退費分支只寫「已入場過的月票」→ `TICKET_USED_NOT_REFUNDABLE`「已使用的月票不可退費」，主文不擴寫；已入場單次票屬非有效票券（Story 6.3）；櫃台卡片只列有效票券，刪除卡片上「非有效票券」分支（`TICKET_NOT_REFUNDABLE` 留在字典）；會員「我的紀錄」非有效票券列的「申請退費」鈕停用並顯示狀態 | Flow 9、IA、Component Patterns「停用的操作按鈕」 |
| P-16 | Toast 改淺色（白底＋ink 字＋`border-input` 邊線，錯誤型邊線 `danger`），焦點框沿用 `focus-ring`；資訊型 polite、錯誤型 assertive；「聚焦暫停」改為「資訊型 hover 暫停」；mock 同步 | DESIGN `toast`／`toast-error`、Component Patterns、mock-member-venue-booking |
| P-18 | 帶著 5 項 NOTE FOR UX 定稿，缺口由 E-22 追蹤；其餘文字修正（通知對照引用、前言、標題補 5.4、步驟 4 補日後可見原因）照建議 | Flow 9 |
| P-26 | 以來源既有內容補 Flow 2／3／8 銜接小缺口（訪客首頁 1／60、取消報名一步、大偉為 S1 已報名者且持有效票券、撤銷後再預約成功、S1＝11/07 10:00） | Flow 2、3、8 |
| P-29 | Flow 9、登入頁、營運儀表板、員工資料表格註明「無草圖，依 Component Patterns 實作」 | IA「視覺參考」段、DESIGN Components |
| 其餘「否」項 | P-4、P-5、P-6、P-8、P-9、P-10、P-12、P-13、P-14、P-15、P-17、P-22～P-25、P-27、P-28 照報告建議套用 | EXPERIENCE、DESIGN、mockups |

## 下次 Update 待辦（本輪刻意不做）

- **P-30**：14 個 DESIGN token 未以名稱出現在 EXPERIENCE（`logo-mark`、`highlight-number`、`member-secondary-text`、`card-member`、`card-staff` 等）；`pending-payment-*` 7 個 token 可折疊為 panel／row／urgent 三個；「我的紀錄」待繳費列與首頁 `pending-payment-row` 的區分。
- **D4 措辭**：EXPERIENCE.md Accessibility Floor「DESIGN.md.Colors 對比表所列配色皆通過」與對比表內有一列禁用組合「不通過」不一致；建議改為「對比表所列『採用』組合皆通過；禁用組合已標示」。
- **P-31**：無障礙小項 9 則（AC-09～AC-13、AC-15～AC-17）：640–1023px 圖示導覽的 `aria-label`／鍵盤可見提示、全站 24×24 目標底線（`occupancy-more`、`pending-payment-view-all` 補高度）、mock-member-home 待繳費 `h2` 早於 `h1`、對比表雙層焦點框列配對與實際位置不符、時段格 `aria-multiselectable` 與名稱含可見字、ClockPanel Esc 範圍、兩張會員 mock 缺常駐 polite 區、登入／改密碼欄位不得禁止貼上並帶 `autocomplete`。

## 下次 Update 待辦（review 結構性項目）

2026-11-12 review 的結構性項目，使用者決定本輪不做，留待下次 Update。低風險項目已於本輪套用（見變更日誌）。P-30、P-31 與 D4 措辭已記於上節「下次 Update 待辦（本輪刻意不做）」，此處不重複。

**EXPERIENCE.md**

- Voice 拆出獨立 H2「Copy & Vocabulary Reference」。
- 錯誤碼表異質列另立「成功／提示面板文案」小表；`VENUE_HAS_FUTURE_RESERVATIONS` 不是錯誤，移至「受影響清單對話」元件列。
- 5～6 個超長儲存格（`occupancy-chip`、時段格、確認步驟、受影響清單、會員卡片）改 H3＋條列。
- ClockPanel 節移到 Key Flows 之後。
- 跨章節重複合併為單一出處（其餘處改一句指標）：繳費期限句（5 處）、待繳費區、會員查詢、通知無未讀徽章、「更多」清單、失敗訊息兩層、時段格行為。
- 非規格內容移出：權限鍵現況、API 參數、seed 註記、B 文件 L1095 的辯護，移到 `epics-sync-list.md` 或本檔。

**DESIGN.md**

- Typography「失敗訊息的層次」改為單一出處。
- 待繳費提醒區 bullet 縮寫（細節已在 `pending-payment-*` token）。
- Components 依共用／會員端／員工端分組，並統一格式。
- Brand & Style 開頭先寫策略結論。
- Do's and Don'ts 保留（使用者決定）。

**跨文件**

- DESIGN.md Components 內的行為與文案規則，是否搬到 EXPERIENCE.md（待決）。
- 模擬付款與其他畫面維持只有 spine、不補草圖（使用者決定）。

**來自草圖的待決項（2026-11-12 定稿時記入，使用者接受帶著這些項目定稿）**

- 會員卡片動作鈕的樣式（次要按鈕）未在 DESIGN.md／EXPERIENCE.md 定義。來源：`mockups/mock-staff-member-lookup.html` 檔頭「仍待決定」第 1 項。
- 待繳費預約的取消對話是否隱藏「實付金額」（未付款，spine 未定義該情境的金額欄位）；草圖暫不顯示。來源：`mockups/mock-staff-member-lookup.html` 檔頭「仍待決定」第 2 項。
- 待繳費列同時有「前往付款」與「取消預約」時的按鈕先後順序（spine 只規定兩者都會出現）；草圖順序為提案。來源：`mockups/mock-member-records.html` 檔頭「仍待決定」第 1 項。
- 退費確認對話內，預約／票券內容列（票種、剩餘次數）的欄位排版；草圖為提案。來源：`mockups/mock-member-records.html` 檔頭「仍待決定」第 2 項。
