# Epic 5 Context: 票券與入場（access）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

營運主管維護票種；會員線上購票、工作人員櫃台售票，都依身分別折扣計價；工作人員在櫃台工作台刷卡入場與離場，系統驗證票券、扣次並控管各場地在場人數；閉館時自動離場讓人數歸零；任何人（含訪客）都能看到即時在場人數；容量只差 1 人時並行刷卡也不會超額。本 Epic 建立 `access` 模組，依賴 Epic 1～3 與 Story 4.1（入場制場地在 `venue` 表，`usage_mode=entry`）。

## Stories

- Story 5.1: 票種維護
- Story 5.2: 會員票券與有效狀態判定
- Story 5.3: 線上購買會員票券
- Story 5.4: 櫃台售票
- Story 5.5: 刷卡入場（票券驗證與扣次）
- Story 5.6: 在場人數上限（R4／R14）
- Story 5.7: 刷卡離場
- Story 5.8: 閉館自動離場
- Story 5.9: 即時在場人數查詢
- Story 5.10: 查詢會員票券與入場紀錄
- Story 5.11: 入場人數並行正確性（R8）

## Requirements & Constraints

- 票種有三種：單次票、計次卡、月票。只有計次卡有次數（≥1），單次票與月票不帶次數；有效天數與價格都 ≥1；適用場地只能是入場制場地。下架或改價都不影響已售出的票券，已售出的票照樣能入場。
- 實付金額＝票種價格×身分別折扣（折扣取交易當天已生效的最晚一筆），四捨五入一次；線上與櫃台兩條路徑算出的金額必須相同。付款成功才建立會員票券，到期日＝啟用日（購買日，台北日期）＋有效天數−1；購買後折扣再改，已記錄的實付金額不變。
- 票券有效狀態在讀取時判定，不靠排程：到期日當天仍有效、隔天失效；剩 0 次為次數用完；已退費一律視為已退費。
- 入場檢查順序固定：找得到會員 → 場地開放且在開放時間內 → 不在場內 → 容量 → 票券。選票順序為月票 → 到期日最早的計次卡 → 單次票，且只看適用該場地的票。入場時計次卡與單次票扣 1 次，月票不扣。停權中的會員仍可入場。任何拒絕都整筆回滾，不建立入場紀錄、不扣次。
- 離場計費：不滿 1 小時以 1 小時計；入場時已扣 1 次，離場再加扣「時數−1」次，月票不扣；次數不足時扣到 0，回應帶還差幾小時（由櫃台現場補票），但不影響離場；提早離場也不退次數。
- 容量依各場地自己的 `capacity` 判斷（健身房、泳池互不影響），不寫死數字；在場人數達容量就拒絕，有人離場就釋出名額。
- 閉館自動離場：離場時間補登為「入場日（台北）的閉館時間」，不是 job 執行時間；若閉館時間早於入場時間，就取入場時間。依時數扣次但不追繳；job 必須冪等。
- 即時在場人數為公開端點，只列狀態為開放的入場制場地，不設快取，數值須在 10 秒內反映變動。
- 會員只能看自己的票券與入場紀錄；工作人員查詢會員時只列有效票券。

## Technical Decisions

- 派生值不落欄位：在場人數只由 `access.occupancy(venue_id)` 計算（未離場的 `entry` 筆數），有守門測試檢查沒有任何存人數的欄位或快取；票券有效狀態由 SQL view `member_ticket_effective` 與 Python 純函式 `effective_status(ticket, today)` 判定，兩者須以同一組資料逐列比對結果一致，`today` 由呼叫端依 Clock 取台北日期傳入。
- 並行由資料庫保證，鎖順序固定為 member → venue → 來源列（`member_ticket`）→ payment：入場時先 `FOR UPDATE` 鎖 `venue` 列再算人數，之後才鎖 `member_ticket` 扣次；離場加扣也要鎖 `member_ticket`。`entry` 以 partial unique `(member_id, venue_id) WHERE exit_at IS NULL` 擋重複在場；`remaining_uses` 有 CHECK ≥0。
- 會員票券是 `PayableSource`（`source_type=member_ticket`）：`prepare` 驗證票種上架並算金額，`apply_paid` 才建立票券；因為付款前沒有來源列，重複購買靠 `Idempotency-Key` 擋。櫃台售票走 `payments.pay(method="counter")` 並記錄 `staff_id`（稽核用）；路由必須自己 `require("sell_ticket")`，`pay` 內判斷付款者是員工只是備援，不是權限檢查。
- 計價只用 `domain/pricing.py`（票券用 `simple_amount`）；離場時數用純函式 `domain/entry_hours.billable_hours`。
- 閉館 job `auto_exit_at_closing(now)` 掛在 tick 模型上：`FOR UPDATE SKIP LOCKED`，鎖內重查，逐筆處理。
- 權限鍵只用既有的：`manage_ticket_type`（營運主管）、`buy_ticket`（會員）、`sell_ticket`、`entry_scan`（入場與離場共用，工作人員）；`view_occupancy` 為公開功能，路由不掛 require。
- 錯誤碼：`TICKET_VENUE_NOT_ENTRY`、`TICKET_TYPE_UNAVAILABLE`、`VENUE_CLOSED`（入場與預約共用；`details.reason` ∈ `outside_hours`｜`maintenance`｜`disabled`，另含 `open_time`／`close_time`）、`ALREADY_INSIDE`、`VENUE_FULL`（`details` 含 `current`／`capacity`）、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED`（全部票都失效時，以最近失效的一張決定原因；已退費的票視同不存在）、`NO_ENTRY_RECORD`。
- 資料表各在第一個需要它的 Story 建立：`ticket_type`（5.1）、`member_ticket`（5.2）、`entry`（5.5）。`seed-demo` 追加健身房（容量 60）、泳池（容量 40）與單次票、10 次計次卡、30 天月票三種票種。

## UX & Interaction Patterns

- **櫃台工作台**（工作人員的落地頁）：頂端先選「目前服務場地」（記住上次選擇，未選時輸入欄停用）；會員編號輸入欄自動聚焦，格式為 M＋6 碼，Enter 或掃描槍送出，格式不符就不送出並顯示行內錯誤；模式用 Tabs 切換入場／離場／點交／售票，切換後焦點回到輸入欄。
- **結果面板**：同一塊面板，每次提交先清空再寫入；綠色（允許入場／離場完成／已收款）或紅色大字，加上原因、票券、剩餘次數、「目前 N／M」。播報用兩個常駐的 live 容器（status、alert）。網路失敗時顯示「連線失敗，尚未確認是否已完成」並提供重送，不自動重送。各錯誤碼的訊息與建議行以 EXPERIENCE 的錯誤碼對照表為準（例如 `NO_VALID_TICKET` 建議切到售票模式、`VENUE_CLOSED` 只有 `outside_hours` 時才放開放時間的建議行）。
- **在場人數元件**：格式「42／60」，每 5 秒輪詢；頁首並列前 2 個場地，其餘收進「+N」；已滿時另外顯示「已滿」字樣；輪詢失敗時保留最後值並標示「更新失敗」。用在訪客首頁、所有角色的頁首與入場結果。
- **會員端**：票券商店 `/m/tickets` 顯示上架票種與折後價，沒有票種時顯示「目前沒有上架的票券」；購票後經模擬付款導回「我的紀錄」的票券與入場分頁（加進 `recordTabs.ts`）。月票的剩餘次數顯示「不限」；狀態徽章只用「有效／失效」，失效時由前端依到期日與剩餘次數加副標「已過期／次數用完」，已退費另有自己的狀態。沒有票券時顯示「還沒有票券」並附「購買票券」連結。新頁面要把入口加進會員殼。
- **營運主管的票種表單**：依票種類型動態顯示欄位（只有計次卡顯示次數），適用場地只能選入場制場地。
- **會員卡片**（櫃台會員查詢）：加上「有效票券」區塊與「售票」按鈕（`sell_ticket`），依權限鍵決定是否顯示；售票時找不到會員要提示「請先代為註冊」並附連結。

## Cross-Story Dependencies

- 5.2 的 view 與 `effective_status` 由 5.5（選票）、5.10（狀態顯示）及 Epic 6 票券退費共用。5.3 與 5.4 共用同一個 `PayableSource` 與計價。
- 5.6 的容量檢查嵌在 5.5 的入場流程中；5.7 的離場扣次邏輯由 5.8 的閉館 job 重用；5.11 驗證 5.5～5.7 的鎖順序。
- 5.9 的在場人數元件之後也用於 Epic 9 的儀表板；5.10 要擴充 Story 2.5 的工作人員會員查詢回應（追加有效票券）。
- 工作人員的落地頁目前依 `manage_staff` 導向，櫃台工作台建立後要重新決定（見 deferred-work）。代註冊完成後是否自動回到售票模式，在 5.4 開工時決定。
- Epic 6（Story 6.3 票券退費）會依賴本 Epic 的 `member_ticket` 與入場紀錄（用來判斷是否曾入場）。
