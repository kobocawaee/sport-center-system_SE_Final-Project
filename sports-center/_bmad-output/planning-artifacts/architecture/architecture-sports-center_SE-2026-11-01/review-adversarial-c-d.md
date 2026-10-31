# Adversarial 審查：(c) 軟體設計文件、(d) 物件設計文件

審查日期 2026-11-01。對象：`docs/C-軟體設計文件.md`、`docs/D-物件設計文件.md`，並對照脊柱與 PRD。共 25 項發現，其中 22 項已修正、3 項是 PRD 未規範的缺口，已寫入預設行為，全組於 2026-11-01 同意並納入 PRD（(c) 玖 G1～G3，PRD §10 Q11～Q13）。

| # | 位置 | 問題 | 修正 | 狀態 |
| --- | --- | --- | --- | --- |
| 1 | 脊柱 AD-3；(c) 肆.四 | reservation 的 EXCLUDE 只涵蓋待繳費與已確認，點交成「已使用」後時段不再受保護，他人可重複預約同一時段 | WHERE 加入 `used` | 已修 |
| 2 | (d) 肆.四 抽籤；AD-3 | 開獎與備取遞補寫入 reservation 時沒有先鎖會員列，與一般預約競爭時可繞過 R11 每日上限，也違反鎖順序 | AD-3 規定所有寫入 reservation 的路徑都先鎖會員（開獎時依 member_id 遞增順序鎖，防死結）；循序圖補上 | 已修 |
| 3 | AD-5；FR 2.5 | 排程每 30 秒才跑，但 EXCLUDE 不能用 `now()`，期限一到時段仍被占用最多 30 秒，違反「時段立即可被他人預約」 | 預約建立前於同交易先取消重疊且已逾期的待繳費預約（惰性逾期） | 已修 |
| 4 | AD-6；(d) 貳.二 | 會員票券與報名在付款時才建立來源，雙擊會產生兩張票與兩筆付款，`(source_type, source_id)` 唯一索引擋不住 | `pay` 加 `Idempotency-Key`，`payment` 加欄位與 `(member_id, idempotency_key)` 唯一約束 | 已修 |
| 5 | (d) 貳.二 apply_refunded | 來源狀態（cancelled）由誰改沒說清楚，來源與 payments 可能各改一次或都不改 | 來源 Service 負責狀態，`apply_refunded` 只處理退款專屬標記 | 已修 |
| 6 | 脊柱 AD-11；(d) Notifier | platform 的 Notifier 寫入 identity 擁有的 notification 表，違反 AD-1 與「platform 不依賴任何模組」 | Notifier 改為協定，由 identity 實作並於啟動時註冊 | 已修 |
| 7 | AD-2；(d) 類別圖 | 跨模組呼叫如 `find_by_member_no(member_no)` 沒有 uow，會在持有鎖時另開連線，可能死結並耗盡連線池 | 規定被跨模組呼叫的函式第一參數為 `uow`，不自行開交易 | 已修 |
| 8 | AD-8 | 會員票券有效條件同時存在於 Python 與各處 SQL，容易不一致 | 建 `member_ticket_effective` view，SQL 篩選一律使用 | 已修 |
| 9 | AD-7；(d) pricing | 身分別折扣應取「建立交易當天」生效者，價格規則取「使用日」生效者，兩者共用 `on_date` 會讓折扣依使用日套用，違反 FR 2.2 | AD-7 與 (d) 明確區分兩個基準日 | 已修 |
| 10 | (c) 肆.四；FR 4.2 | 課程場次的教室與教練不重疊只寫在 PRD，資料庫沒有約束，且 course_session 沒有這兩個欄位 | course_session 增加 `classroom_id`、`coach_id`，加兩條 EXCLUDE；課程改教練時須同步未來場次 | 已修 |
| 11 | (d) 類別圖 compliance；FR 4.8、6.3 | 教練更正點名時要自動撤銷違規，但 `revoke` 只有員工撤銷權限，教練無權 | 新增 `revoke_by_source`，由 courses 呼叫 | 已修 |
| 12 | (c) FR 對照 6.1 | 把未到場 job 歸在 compliance，但 reservation 是 booking 擁有、enrollment 是 courses 擁有，compliance 不能改它們 | 改為 booking／courses 的 job 呼叫 compliance | 已修 |
| 13 | AD-4 | 沒有規定 `APP_ENV` 缺省值，部署時漏設環境變數會預設成開發環境而開啟 dev 路由 | 缺省值為 `production` | 已修 |
| 14 | AD-4；OffsetClock | 時鐘偏移存在單一行程記憶體，多 worker 時只改到其中一個 | dev 工具啟用時只允許單 worker，啟動檢查 | 已修 |
| 15 | AD-10 | 用 HttpOnly cookie 但沒談 CSRF 與 CORS | `SameSite=Lax`、GET 無副作用、同源提供，不開 CORS | 已修 |
| 16 | AD-10；FR 1.6 | 新增員工需要既有系統管理員，第一個管理員從哪來沒說；SM-2 示範還需要示範資料 | 新增 CLI `create-admin`、`seed-demo`，目錄樹補 `cli.py` | 已修 |
| 17 | 脊柱 Conventions | 證明文件若以靜態目錄提供，任何知道檔名者都能讀 | 只能經需登入端點讀取，會員只能讀自己的 | 已修 |
| 18 | 脊柱 Conventions；R11、R12 | `venue_type` 是自由輸入字串，一個空白或全形差異就讓上限與抽籤唯一性的計算單位分裂 | 存入前正規化，前端優先選既有類型 | 已修 |
| 19 | (c) 肆.四 | reservation 的 `use_date` 與 `start_at` 可能不一致 | CHECK `use_date = (start_at AT TIME ZONE 'Asia/Taipei')::date` | 已修 |
| 20 | (c) 肆.四 | 沒有索引設計，逾時取消與在場人數每次掃整張表，影響 NFR-2 | 新增索引表 | 已修 |
| 21 | (d) 肆.四 抽籤 | 抽籤時段是由規則展開的，沒有時段表；沒人登記的時段不會有 lottery_draw，永遠不會轉成一般時段 | `find_due_slots` 由規則展開；無人登記也建立 lottery_draw 並 `released = true`；lottery_draw 增加 `released` 欄位 | 已修 |
| 22 | (d) 類別圖 | 沒標期中與期末，組員無法分工 | 類別圖標「期末」，新增分工標記一節與 `refund` 介面預留 | 已修 |
| 23 | FR 2.4（PRD 缺口） | 沒說已開始或已過去的時段能否預約 | 預設拒絕，`SLOT_IN_PAST` | 已確認 |
| 24 | FR 2.4（PRD 缺口） | 沒說時段是否須在場地開放時間內 | 預設拒絕，`OUTSIDE_OPENING_HOURS` | 已確認 |
| 25 | FR 3.4、3.6（PRD 缺口） | 沒說閉館後能否刷卡入場；若可，閉館自動離場會補出早於入場時間的離場時間 | 預設拒絕，`VENUE_CLOSED` | 已確認 |

## 檢查過但不成立的疑慮

- 資料表數與屬性數：23 張、179 個屬性，平均 7.8，由產生程式直接計算，與 (c) 表格一致。
- 26 個 mermaid 圖以 mermaid 11 解析器驗證，全部通過語法檢查（未實際轉成圖片）。
- `pay` 與排程取消的期限邊界：付款要求 `now < payment_deadline`，排程取消條件 `payment_deadline ≤ now`，兩者互補，沒有空隙。
