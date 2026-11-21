# R1～R16 規則覆蓋對照表

> 本檔由 `python scripts/rule_coverage.py` 產生，請勿手改；要調整請改測試的 `@pytest.mark.rule("Rn")` 標記，或 `backend/tools/rule_boundaries.py` 的邊界案例／NFR 對應，再重新執行。
> 規則編號與內容以 epics.md／(b) 商業規則表為準；一個測試可標多條規則；「測試數」以測試函式計，參數化測試只算 1 個。

## 1. 摘要

| 規則 | 名稱 | (b)「測試方式」 | 測試數 | 單元 | 整合 | 並行 | 狀態 |
|---|---|---|---:|---:|---:|---:|---|
| R1 | 場地時段衝突 | 單元測試：邊界值 | 12 | 0 | 8 | 4 | ✅ |
| R2 | 身分別計價 | 單元測試：等價類別 | 12 | 5 | 7 | 0 | ✅ |
| R3 | 計次卡與月票 | 單元測試：到期日當天、剩 0 次 | 27 | 13 | 14 | 0 | ✅ |
| R4 | 即時人數上限 | 整合＋壓力測試 | 17 | 0 | 8 | 9 | ✅ |
| R5 | 課程候補遞補 | 整合測試＋決策表測試 | 27 | 0 | 17 | 10 | ✅ |
| R6 | 取消退費 | 單元測試：邊界值 | 56 | 7 | 43 | 6 | ✅ |
| R7 | 違規停權 | 決策表測試 | 29 | 0 | 20 | 9 | ✅ |
| R8 | 名額限制（並行） | 壓力測試 | 42 | 0 | 0 | 42 | ✅ |
| R9 | 預約窗口 | 單元測試：第 0、14、15 天 | 6 | 3 | 3 | 0 | ✅ |
| R10 | 每日預約上限 | 單元測試：1、2、3 小時 | 12 | 1 | 9 | 2 | ✅ |
| R11 | 身分別折扣適用範圍 | 單元測試：等價類別 | 9 | 1 | 8 | 0 | ✅ |
| R12 | 月票使用 | 單元測試：到期日當天與隔天 | 5 | 2 | 3 | 0 | ✅ |
| R13 | 單次票與月票退費 | 單元測試：決策表 | 12 | 8 | 4 | 0 | ✅ |
| R14 | 人數上限適用場地 | 整合測試 | 2 | 0 | 1 | 1 | ✅ |
| R15 | 閉館自動離場 | 整合測試：模擬時鐘 | 18 | 0 | 17 | 1 | ✅ |
| R16 | 繳費期限 | 單元測試：期限前後 1 分鐘 | 19 | 4 | 13 | 2 | ✅ |

規則覆蓋：16／16；標記過的測試共 276 個（全部測試 1234 個，其餘為非規則測試）。

## 2. 邊界案例核對（(b)「測試方式」欄）

| 規則 | 邊界案例 | 對應測試 |
|---|---|---|
| R1 | 頭尾相接不算衝突 | `test_reservations.py::test_頭尾相接與已取消可預約`、`test_slots.py::test_EXCLUDE擋下同場地重疊的占時段預約`、`test_reservation_race.py::test_相鄰時段_每時段恰一人成功` |
| R1 | 重疊 1 分鐘（資料庫層；業務層只收整點） | `test_reservations.py::test_資料庫層_重疊1分鐘被擋_頭尾相接不擋` |
| R1 | 重疊整段／部分重疊 | `test_reservations.py::test_重疊回409`、`test_reservation_race.py::test_部分重疊_恰一人成功` |
| R2 | 四種身分別（一般、長者、身障、在地居民） | `test_pricing.py::test_四種身分別折扣_場地計價`、`test_reservations.py::test_四種身分別_場地預約實付`、`test_discount_rate.py::test_預設折扣_各身分別` |
| R3 | 到期日當天仍可入場、隔天被拒 | `test_ticket_status.py::test_到期日當天仍有效_隔天失效`、`test_entry_scan.py::test_到期日隔天被拒_TICKET_EXPIRED` |
| R3 | 剩 0 次 | `test_ticket_status.py::test_剩0次且未過期為次數用完`、`test_entry_scan.py::test_最後一次入場後用完_再刷TICKET_EXHAUSTED` |
| R3 | 離場依時數加扣 | `test_entry_hours.py::test_不滿一小時以一小時計`、`test_exit_scan.py::test_計費邊界_時數與剩餘次數` |
| R3 | 離場加扣時次數不足（扣到 0、不追繳） | `test_exit_scan.py::test_次數不足_扣到0_回報還差小時`、`test_auto_exit.py::test_計次卡依時數加扣_不足扣到0不追繳` |
| R3 | 計次卡未用次數按比例退費、扣手續費 | `test_ticket_refund.py::test_AC1_計次卡付款1000_總10_剩5_手續費10百分比_退450`、`test_ticket_refund.py::test_AC1_計次卡付款1000_總10_剩5_退450_票券refunded` |
| R4 | 差 1 人容量（R4＋R8） | `test_venue_capacity.py::test_差一人時最後一位成功_回報入場後人數與容量`、`test_entry_race.py::test_容量差1人_100人同時入場_恰1人成功` |
| R4 | 離場釋出名額 | `test_venue_capacity.py::test_有人離場就釋出名額_occupancy只算未離場`、`test_exit_scan.py::test_離場釋出名額_另一位可入場` |
| R5 | 遞補條件（取消已報名／待繳費才遞補、候補取消與有空位不遞補） | `test_promote_waitlist.py::test_取消enrolled後遞補第1位_期限與通知_第2位順位前移`、`test_promote_waitlist.py::test_取消pending_payment也遞補_取消waitlisted不遞補`、`test_promote_waitlist.py::test_有空位時取消waitlisted_不觸發遞補`、`test_promote_waitlist.py::test_兩空位三候補_順位1_2遞補_3仍候補_不重複遞補` |
| R5 | 時間邊界：開課前 2 小時停止遞補 | `test_promote_waitlist.py::test_遞補邊界_2h01m遞補_剛好2h不遞補`、`test_promote_waitlist.py::test_job_逾期時距開始不足2小時_名額保持釋出_不遞補` |
| R5 | 時間邊界：保留 24 小時且不晚於開課、逾期由下一位遞補 | `test_promote_waitlist.py::test_期限不晚於場次開始_距開始20小時_deadline為開始時間`、`test_promote_waitlist.py::test_期限邊界_剛好等於期限即逾期`、`test_promote_waitlist.py::test_job_逾期前1秒不動_期限當秒取消_通知_無記點_同交易遞補下一位` |
| R6 | 場地預約：前 1 天全退、當天不退 | `test_reservation_refund.py::test_前一天235959全額`、`test_reservation_refund.py::test_使用日當天000000不退`、`test_reservation_cancel.py::test_使用日前一天結束前取消_全額退款_時段釋出`、`test_reservation_cancel.py::test_使用日當天零點取消_成功但不退款` |
| R6 | 課程：剛好 24 小時全退、差 1 秒不退 | `test_session_refund.py::test_課程退款界線`、`test_cancel_enrollment.py::test_剛好24小時_全額退款`、`test_cancel_enrollment.py::test_差1秒_取消成功但無退款` |
| R7 | 累計 2 點不停權（第 3 點才停權） | `test_suspension.py::test_AC1_第三點建立停權_起訖日與通知_點數歸零`、`test_no_show.py::test_累計點數_第二點與撤銷後不計` |
| R7 | 累計 3 點停權 30 天 | `test_suspension.py::test_AC1_第三點建立停權_起訖日與通知_點數歸零` |
| R7 | 停權中再記點（違規照記、不延長不新增停權） | `test_suspension.py::test_AC4_停權中再記點_違規與通知照常_不延長不新增`、`test_no_show.py::test_記點達門檻會停權_且停權中再記點不新增停權列` |
| R7 | 停權期滿後（結束日當天仍停權、隔天解除、再達門檻開新停權） | `test_suspension.py::test_AC5_結束日當天仍停權_隔天自動解除_再達門檻開新停權` |
| R7 | 停權期間不能預約與報名、可刷票入場 | `test_suspension.py::test_AC2_停權中預約_422_SUSPENDED_含結束日_無新列`、`test_enrollment.py::test_停權中報名_422_不扣款`、`test_entry_scan.py::test_停權中仍可刷卡入場_R7_Story7_2` |
| R8 | 100 人搶最後 1 個場地時段 | `test_reservation_race.py::test_100人搶同一時段_恰一人成功` |
| R8 | 100 人搶最後 1 個課程名額 | `test_enrollment_concurrency.py::test_AC1_名額2已1人_100人同時報名_恰1人成功`、`test_enrollment_concurrency.py::test_AC2_名額1_100人同時報名_恰1人成功` |
| R8 | 100 人搶健身房最後 1 人容量 | `test_entry_race.py::test_容量差1人_100人同時入場_恰1人成功` |
| R9 | 第 0、14、15 天 | `test_reservation_rules.py::test_預約窗口_第0_14_15天`、`test_reservations.py::test_預約窗口_第0_14_15天_建立預約`、`test_slots.py::test_窗口邊界` |
| R9 | 以 1 小時為單位、可連續多個時段 | `test_reservation_rules.py::test_時段檢查通過_回傳結束時間與使用日`、`test_reservation_rules.py::test_時段檢查_各錯誤碼` |
| R10 | 合計 1、2、3 小時 | `test_reservations.py::test_R10_一次預約1_2_3小時`、`test_reservation_rules.py::test_R10每日上限_合計不得超過上限`、`test_reservations.py::test_R10_已有1小時_再1小時成功_再2小時失敗` |
| R11 | 場地預約四種身分別 | `test_reservations.py::test_四種身分別_場地預約實付` |
| R11 | 會員票券四種身分別 | `test_member_ticket_purchase.py::test_身分別折扣` |
| R11 | 課程報名四種身分別 | `test_enrollment.py::test_四種身分別_報名實付` |
| R12 | 到期日當天仍可用、隔天失效 | `test_ticket_status.py::test_月票以到期日判定`、`test_ticket_status.py::test_到期日當天仍有效_隔天失效` |
| R12 | 月票入場不扣次 | `test_entry_scan.py::test_月票入場三次_remaining_uses維持NULL`、`test_exit_scan.py::test_月票_不扣次_不顯示差額` |
| R13 | 單次票／月票 × 未曾入場 → 全額退 | `test_ticket_refund.py::test_AC3_單次票與月票未入場_全額退`、`test_ticket_refund.py::test_AC3_未入場的單次票或月票_全額退` |
| R13 | 月票曾入場 → 不退 | `test_ticket_refund.py::test_AC4_月票曾入場_TICKET_USED_NOT_REFUNDABLE`、`test_ticket_refund.py::test_AC4_已入場過的月票_TICKET_USED_NOT_REFUNDABLE` |
| R13 | 單次票曾入場 → 不退（入場後已用完） | `test_ticket_refund.py::test_AC5_已過期_次數用完含已入場單次票_已退費_TICKET_NOT_REFUNDABLE` |
| R14 | 健身房與泳池各自依容量判斷 | `test_venue_capacity.py::test_R14_各場地依自己的容量_健身房滿不影響泳池`、`test_entry_race.py::test_健身房與泳池各差1人_各100人同時搶_各恰1人成功` |
| R15 | 模擬時鐘：閉館前不動、閉館當下補登離場、人數歸零 | `test_auto_exit.py::test_閉館前不動_閉館當下全部補登_人數歸零`、`test_venue_occupancy.py::test_閉館自動離場後歸零` |
| R15 | 依實際時數扣次（不足扣到 0） | `test_auto_exit.py::test_計次卡依時數加扣_不足扣到0不追繳` |
| R16 | 期限前後 1 分鐘 | `test_reservation_rules.py::test_開始時間晚1分鐘_期限為建立後24小時`、`test_reservation_rules.py::test_開始時間早1分鐘_期限為開始時間` |
| R16 | 剛好到期視為逾期並自動取消 | `test_reservation_payment.py::test_剛好到期視為逾期`、`test_reservation_expiry.py::test_期限前不取消_期限當下與之後取消_且冪等` |

## 3. 各規則測試清單

### R1 場地時段衝突（12）

- [concurrency] `tests/concurrency/test_reservation_overlap_race.py::test_並行預約同一時段恰一筆成功`
- [concurrency] `tests/concurrency/test_reservation_race.py::test_100人搶同一時段_恰一人成功`（另標 R8）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_相鄰時段_每時段恰一人成功`（另標 R8）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_部分重疊_恰一人成功`（另標 R8）
- [integration] `tests/integration/test_reservations.py::test_資料庫層_重疊1分鐘被擋_頭尾相接不擋`
- [integration] `tests/integration/test_reservations.py::test_重疊回409`
- [integration] `tests/integration/test_reservations.py::test_頭尾相接與已取消可預約`
- [integration] `tests/integration/test_slots.py::test_EXCLUDE擋下同場地重疊的占時段預約`
- [integration] `tests/integration/test_slots.py::test_使用中與已完成仍占時段`
- [integration] `tests/integration/test_slots.py::test_多小時預約涵蓋的每個整點都是booked`
- [integration] `tests/integration/test_slots.py::test_已取消的預約不占EXCLUDE`
- [integration] `tests/integration/test_slots.py::test_已取消與未出席不占時段`

### R2 身分別計價（12）

- [integration] `tests/integration/test_discount_rate.py::test_生效日邊界_前一天取舊值_當天取新值`
- [integration] `tests/integration/test_discount_rate.py::test_預設折扣_各身分別`
- [integration] `tests/integration/test_price_rules.py::test_設定折扣新增一筆且之後生效`
- [integration] `tests/integration/test_reservations.py::test_四種身分別_場地預約實付`（另標 R11）
- [integration] `tests/integration/test_reservations.py::test_折扣取建立當天_未來生效的折扣不套用`
- [integration] `tests/integration/test_reservations.py::test_長者折扣`
- [integration] `tests/integration/test_slots.py::test_身分別金額`（另標 R11）
- [unit] `tests/unit/test_pricing.py::test_half_up_不是銀行家捨入`
- [unit] `tests/unit/test_pricing.py::test_simple_amount`
- [unit] `tests/unit/test_pricing.py::test_先加總再捨入一次`
- [unit] `tests/unit/test_pricing.py::test_兩個連續平日時段`
- [unit] `tests/unit/test_pricing.py::test_四種身分別折扣_場地計價`（另標 R11）

### R3 計次卡與月票（27）

- [integration] `tests/integration/test_auto_exit.py::test_計次卡依時數加扣_不足扣到0不追繳`（另標 R15）
- [integration] `tests/integration/test_entry_scan.py::test_到期日隔天被拒_TICKET_EXPIRED`
- [integration] `tests/integration/test_entry_scan.py::test_最後一次入場後用完_再刷TICKET_EXHAUSTED`
- [integration] `tests/integration/test_entry_scan.py::test_計次卡入場_建entry並扣次`
- [integration] `tests/integration/test_exit_scan.py::test_單次票_入場後已0_回報還差小時`
- [integration] `tests/integration/test_exit_scan.py::test_提早離場不退次數`
- [integration] `tests/integration/test_exit_scan.py::test_次數不足_扣到0_回報還差小時`
- [integration] `tests/integration/test_exit_scan.py::test_計費邊界_時數與剩餘次數`
- [integration] `tests/integration/test_exit_scan.py::test_離場加扣用入場時的那張票_不重選`
- [integration] `tests/integration/test_member_ticket.py::test_SQL函式與Python有效狀態逐列一致`（另標 R12）
- [integration] `tests/integration/test_ticket_refund.py::test_AC1_計次卡付款1000_總10_剩5_退450_票券refunded`
- [integration] `tests/integration/test_ticket_refund.py::test_AC2_付款999_總7_剩3_退385`
- [integration] `tests/integration/test_ticket_refund.py::test_手續費比例取自規則參數_不寫死`
- [integration] `tests/integration/test_ticket_refund.py::test_計次卡入場並離場後_可退_依離場後剩餘次數`
- [unit] `tests/unit/test_entry_hours.py::test_不滿一小時以一小時計`
- [unit] `tests/unit/test_entry_hours.py::test_停留分鐘數捨去`
- [unit] `tests/unit/test_entry_hours.py::test_時鐘倒退計一小時_停留為0`
- [unit] `tests/unit/test_entry_hours.py::test_秒數也進位`
- [unit] `tests/unit/test_ticket_refund.py::test_AC1_計次卡付款1000_總10_剩5_手續費10百分比_退450`
- [unit] `tests/unit/test_ticket_refund.py::test_AC2_付款999_總7_剩3_四捨五入到整數且不超過付款`
- [unit] `tests/unit/test_ticket_refund.py::test_剛好_點五_是四捨五入而不是銀行家捨入`
- [unit] `tests/unit/test_ticket_refund.py::test_結果不超過付款金額`
- [unit] `tests/unit/test_ticket_refund.py::test_計次卡曾入場已離場_仍可退`
- [unit] `tests/unit/test_ticket_refund.py::test_費率為0與1_以及剩餘為總數與零`
- [unit] `tests/unit/test_ticket_status.py::test_到期日當天仍有效_隔天失效`（另標 R12）
- [unit] `tests/unit/test_ticket_status.py::test_剩0次且未過期為次數用完`
- [unit] `tests/unit/test_ticket_status.py::test_過期且剩0次為已過期`

### R4 即時人數上限（17）

- [concurrency] `tests/concurrency/test_entry_race.py::test_健身房與泳池各差1人_各100人同時搶_各恰1人成功`（另標 R14、R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_同一會員剩1次_100次同時入場_恰1次成功`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_同一會員同時刷離場_只成功1次_只加扣1次`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_容量60在場59_50人入場加1人離場_任何時刻不超額`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_容量差1人_100人同時入場_恰1人成功`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_情境1重複20回_每回成功數皆為1`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_手動離場與閉館job同時處理同一批會員_不死結_只離場一次只扣一次`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_櫃台同一Idempotency_Key同時送出_只建1張票1筆付款`（另標 R8）
- [concurrency] `tests/concurrency/test_entry_race.py::test_離場加扣與再入場同時_扣次不互相覆寫`（另標 R8）
- [integration] `tests/integration/test_exit_scan.py::test_離場釋出名額_另一位可入場`
- [integration] `tests/integration/test_venue_capacity.py::test_容量改大後可再入場_不寫死容量`
- [integration] `tests/integration/test_venue_capacity.py::test_容量被調低到少於在場人數_仍拒絕且details照實回報`
- [integration] `tests/integration/test_venue_capacity.py::test_差一人時最後一位成功_回報入場後人數與容量`
- [integration] `tests/integration/test_venue_capacity.py::test_已滿_VENUE_FULL_details_不扣次_不建entry`
- [integration] `tests/integration/test_venue_capacity.py::test_有人離場就釋出名額_occupancy只算未離場`
- [integration] `tests/integration/test_venue_capacity.py::test_滿場拒絕後釋出名額即可入場`
- [integration] `tests/integration/test_venue_occupancy.py::test_入場後立即加一_離場後立即減一`

### R5 課程候補遞補（27）

- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_AC4_取消與新會員報名並行_新會員必SESSION_FULL_候補被遞補`（另標 R8）
- [concurrency] `tests/concurrency/test_promote_waitlist_race.py::test_a_兩連線同時處理同一筆逾期_恰一則通知_下一位恰遞補一次`
- [concurrency] `tests/concurrency/test_promote_waitlist_race.py::test_b2_候補會員列被占住_逾期handle也等待_鎖前置在場次鎖之前`
- [concurrency] `tests/concurrency/test_promote_waitlist_race.py::test_b_member列被占住_逾期handle等待_放開後完成`
- [concurrency] `tests/concurrency/test_promote_waitlist_race.py::test_c_逾期當下付款與job並行_只有已付款或已取消二擇一`
- [concurrency] `tests/concurrency/test_promote_waitlist_race.py::test_d_兩連線同時補掃同一場次_只遞補空位數`
- [concurrency] `tests/concurrency/test_promote_waitlist_race.py::test_e_取消報名遞補與補掃並行_無死結_不超額`
- [concurrency] `tests/concurrency/test_waitlist_cutoff_race.py::test_a_兩連線同時處理同一筆到期候補_恰一則通知`
- [concurrency] `tests/concurrency/test_waitlist_cutoff_race.py::test_b_member列被占住_handle等待_放開後完成`
- [concurrency] `tests/concurrency/test_waitlist_cutoff_race.py::test_c_報名列被占住_handle以SKIP_LOCKED略過_無通知`
- [integration] `tests/integration/test_cancel_enrollment.py::test_候補中取消_無退款_其餘順位前移`
- [integration] `tests/integration/test_promote_waitlist.py::test_job_逾期前1秒不動_期限當秒取消_通知_無記點_同交易遞補下一位`
- [integration] `tests/integration/test_promote_waitlist.py::test_job_逾期時距開始不足2小時_名額保持釋出_不遞補`
- [integration] `tests/integration/test_promote_waitlist.py::test_停權者輪到_cancelled不記點不通知_下一位遞補`
- [integration] `tests/integration/test_promote_waitlist.py::test_兩空位三候補_順位1_2遞補_3仍候補_不重複遞補`
- [integration] `tests/integration/test_promote_waitlist.py::test_取消enrolled後遞補第1位_期限與通知_第2位順位前移`
- [integration] `tests/integration/test_promote_waitlist.py::test_取消pending_payment也遞補_取消waitlisted不遞補`
- [integration] `tests/integration/test_promote_waitlist.py::test_場次已停課或已開始_不遞補`
- [integration] `tests/integration/test_promote_waitlist.py::test_有空位時取消waitlisted_不觸發遞補`
- [integration] `tests/integration/test_promote_waitlist.py::test_期限不晚於場次開始_距開始20小時_deadline為開始時間`
- [integration] `tests/integration/test_promote_waitlist.py::test_期限為now加繳費小時_參數可調`
- [integration] `tests/integration/test_promote_waitlist.py::test_期限邊界_剛好等於期限即逾期`
- [integration] `tests/integration/test_promote_waitlist.py::test_遞補邊界_2h01m遞補_剛好2h不遞補`
- [integration] `tests/integration/test_waitlist.py::test_job_截止前1秒不動_截止當秒全部取消_通知無退款無違規`
- [integration] `tests/integration/test_waitlist.py::test_截止小時為3_邊界隨參數改變`
- [integration] `tests/integration/test_waitlist.py::test_截止邊界_2h01m成功_剛好2h與以內_WAITLIST_CLOSED`
- [integration] `tests/integration/test_waitlist.py::test_額滿加入候補_順位1_無付款`

### R6 取消退費（56）

- [concurrency] `tests/concurrency/test_payment_refund_race.py::test_同來源多執行緒各退剩餘全額_恰一個成功`（另標 R8）
- [concurrency] `tests/concurrency/test_payment_refund_race.py::test_同來源多筆部分退款_合計不超過付款`（另標 R8）
- [concurrency] `tests/concurrency/test_reservation_cancel_race.py::test_同一筆已確認預約同時取消_恰一個成功_恰一筆退款`（另標 R8）
- [concurrency] `tests/concurrency/test_reservation_cancel_race.py::test_待繳費預約同時付款與取消_不死結_最終已取消_付款減退款為零`（另標 R8）
- [concurrency] `tests/concurrency/test_venue_closure_race.py::test_停用與多位會員同時預約同一場地_不死結_不留未來有效預約或回409`（另標 R8）
- [concurrency] `tests/concurrency/test_venue_closure_race.py::test_停用與會員同時付款同一筆待繳費預約_不死結_最終已取消_付款減退款為零`（另標 R8）
- [integration] `tests/integration/test_cancel_enrollment.py::test_剛好24小時_全額退款`
- [integration] `tests/integration/test_cancel_enrollment.py::test_參數改48小時_界線隨之改變`
- [integration] `tests/integration/test_cancel_enrollment.py::test_差1秒_取消成功但無退款`
- [integration] `tests/integration/test_reservation_cancel.py::test_不可取消的狀態`
- [integration] `tests/integration/test_reservation_cancel.py::test_使用日前一天結束前取消_全額退款_時段釋出`
- [integration] `tests/integration/test_reservation_cancel.py::test_使用日當天零點取消_成功但不退款`
- [integration] `tests/integration/test_reservation_cancel.py::test_停權不影響取消_沒有停權檢查`
- [integration] `tests/integration/test_reservation_cancel.py::test_員工代取消_staff_cancelled_退款列記員工`
- [integration] `tests/integration/test_reservation_cancel.py::test_員工代取消待繳費_staff_cancelled_無退款`
- [integration] `tests/integration/test_reservation_cancel.py::test_已過繳費期限的待繳費_取消回422_狀態不變_等於期限即逾期`（另標 R16）
- [integration] `tests/integration/test_reservation_cancel.py::test_已過繳費期限的待繳費_我的預約cancellable為false`
- [integration] `tests/integration/test_reservation_cancel.py::test_已過繳費期限的待繳費_試算回422`
- [integration] `tests/integration/test_reservation_cancel.py::test_已達開始時間_422_狀態不變`
- [integration] `tests/integration/test_reservation_cancel.py::test_待繳費取消_無退款_無付款變動_時段立即釋出`
- [integration] `tests/integration/test_reservation_cancel.py::test_我的預約_每筆帶cancellable_與櫃台同一判斷`
- [integration] `tests/integration/test_reservation_cancel.py::test_櫃台清單_只回未來與進行中_cancellable由後端算`
- [integration] `tests/integration/test_reservation_cancel.py::test_櫃台清單_已確認但已開始者cancellable為false`
- [integration] `tests/integration/test_reservation_cancel.py::test_櫃台清單_權限與查無會員`
- [integration] `tests/integration/test_reservation_cancel.py::test_試算_他人的預約一律404_不洩漏狀態`
- [integration] `tests/integration/test_reservation_cancel.py::test_試算_來源類型只接受reservation與member_ticket_其他400_無權者仍先403`
- [integration] `tests/integration/test_reservation_cancel.py::test_試算_前一天全額_當天0_待繳費0_且不寫入`
- [integration] `tests/integration/test_reservation_cancel.py::test_試算_已無法取消者拋取消的錯誤碼`
- [integration] `tests/integration/test_reservation_cancel.py::test_試算_權限`
- [integration] `tests/integration/test_reservation_cancel.py::test_越權_他人404_其他員工403_訪客401`
- [integration] `tests/integration/test_reservation_cancel.py::test_退款失敗_整筆回滾_預約維持已確認`
- [integration] `tests/integration/test_reservation_cancel.py::test_退費期限天數來自規則參數_不寫死`
- [integration] `tests/integration/test_reservation_cancel.py::test_重複送出_第二次422_只有一筆退款`
- [integration] `tests/integration/test_venue_closure.py::test_AC10_同一會員兩筆受影響預約_收到兩則通知`
- [integration] `tests/integration/test_venue_closure.py::test_AC1_未確認_409列出五筆_場地與預約不變`
- [integration] `tests/integration/test_venue_closure.py::test_AC2_確認後五筆取消_三筆全額退款_五位會員各一則通知_無違規`
- [integration] `tests/integration/test_venue_closure.py::test_AC2_通知內容用更新後的場地名稱`
- [integration] `tests/integration/test_venue_closure.py::test_AC3_當天不足一天的已確認預約_仍全額退款`
- [integration] `tests/integration/test_venue_closure.py::test_AC4_已完成_已取消_使用中_已開始_已逾期待繳費_不受影響`
- [integration] `tests/integration/test_venue_closure.py::test_AC5_退款失敗_整筆回滾`
- [integration] `tests/integration/test_venue_closure.py::test_AC5_通知失敗_整筆回滾`
- [integration] `tests/integration/test_venue_closure.py::test_AC6_沒有未來預約_直接成功`
- [integration] `tests/integration/test_venue_closure.py::test_AC7_非系統管理員一律被拒`
- [integration] `tests/integration/test_venue_closure.py::test_AC8_維修中場地_查空檔與建立預約被拒`
- [integration] `tests/integration/test_venue_closure.py::test_AC9_待繳費在確認前被付款_409_重新確認後才取消並退款`
- [integration] `tests/integration/test_venue_closure.py::test_AC9_清單少一筆或多一筆_409新清單_不取消不退款`
- [integration] `tests/integration/test_venue_closure.py::test_AC9_第二步沒鎖到的會員出現_409新清單_不取消`
- [integration] `tests/integration/test_venue_closure.py::test_只帶confirm_沒有任何場地欄位_400`
- [integration] `tests/integration/test_venue_closure.py::test_改名稱或改回開放_不經取消流程`
- [unit] `tests/unit/test_reservation_refund.py::test_使用日當天000000不退`
- [unit] `tests/unit/test_reservation_refund.py::test_兩天前期限_前兩天以前全額_前一天起不退`
- [unit] `tests/unit/test_reservation_refund.py::test_前一天235959全額`
- [unit] `tests/unit/test_reservation_refund.py::test_時區換算_UTC時間仍以台北日界線判定`
- [unit] `tests/unit/test_reservation_refund.py::test_期限時間點`
- [unit] `tests/unit/test_reservation_refund.py::test_當天開始前不退_很早前全額`
- [unit] `tests/unit/test_session_refund.py::test_課程退款界線`

### R7 違規停權（29）

- [concurrency] `tests/concurrency/test_no_show_race.py::test_a_兩連線同時處理同一筆到期預約_恰一筆違規一則通知`
- [concurrency] `tests/concurrency/test_no_show_race.py::test_b1_判定先占住交易_點交必須等待_放開後點交失敗`
- [concurrency] `tests/concurrency/test_no_show_race.py::test_b2_點交先占住交易_判定必須等待_放開後不處理`
- [concurrency] `tests/concurrency/test_no_show_race.py::test_c_reservation列被占住_handle以SKIP_LOCKED立刻略過`
- [concurrency] `tests/concurrency/test_no_show_race.py::test_c_占住_member_或_venue_列時_handle被擋住_放開後完成`
- [concurrency] `tests/concurrency/test_roll_call_race.py::test_a_同一筆報名並行標缺席_恰一筆違規一則通知`
- [concurrency] `tests/concurrency/test_roll_call_race.py::test_b_相反順序標同一批報名_不死結_每位會員恰一筆違規`
- [concurrency] `tests/concurrency/test_suspension_race.py::test_a_兩請求同時使會員達門檻_只產生一筆停權`
- [concurrency] `tests/concurrency/test_suspension_race.py::test_b_會員列被占住_建立停權的流程必須等待_放開後完成`
- [integration] `tests/integration/test_enrollment.py::test_停權中報名_422_不扣款`
- [integration] `tests/integration/test_entry_scan.py::test_停權中仍可刷卡入場_R7_Story7_2`
- [integration] `tests/integration/test_member_ticket_purchase.py::test_停權中仍可購買票券_R7_Story7_2`
- [integration] `tests/integration/test_no_show.py::test_AC1_截止當秒仍可點交_下一秒判定未到場`
- [integration] `tests/integration/test_no_show.py::test_AC4_同來源未撤銷違規_不重複記點也不重複通知`
- [integration] `tests/integration/test_no_show.py::test_累計點數_第二點與撤銷後不計`
- [integration] `tests/integration/test_no_show.py::test_記點達門檻會停權_且停權中再記點不新增停權列`
- [integration] `tests/integration/test_roll_call.py::test_標缺席_記違規並通知`
- [integration] `tests/integration/test_roll_call.py::test_缺席改出席_撤銷達門檻的違規_停權依規則取消`
- [integration] `tests/integration/test_suspension.py::test_AC1_第三點建立停權_起訖日與通知_點數歸零`
- [integration] `tests/integration/test_suspension.py::test_AC2_停權中預約_422_SUSPENDED_含結束日_無新列`
- [integration] `tests/integration/test_suspension.py::test_AC4_停權中再記點_違規與通知照常_不延長不新增`
- [integration] `tests/integration/test_suspension.py::test_AC5_結束日當天仍停權_隔天自動解除_再達門檻開新停權`
- [integration] `tests/integration/test_suspension.py::test_AC7_門檻改為2點即停權_程式不改`
- [integration] `tests/integration/test_suspension.py::test_D1_觸發停權的那一筆不算在停權後的點數裡`
- [integration] `tests/integration/test_suspension.py::test_D4_停權中仍可點交停權前已確認的預約`
- [integration] `tests/integration/test_suspension.py::test_停權天數來自規則參數_不寫死`
- [integration] `tests/integration/test_violations.py::test_AC5_撤銷觸發集合內任一筆_停權取消_點數回到停權前的計算`
- [integration] `tests/integration/test_violations.py::test_AC6_停權之後才記的違規被撤銷_停權不取消`
- [integration] `tests/integration/test_waitlist.py::test_停權中加入候補_422_SUSPENDED`

### R8 名額限制（並行）（42）

- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_AC1_名額2已1人_100人同時報名_恰1人成功`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_AC2_名額1_100人同時報名_恰1人成功`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_AC2_重複5回_每回恰1人成功`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_AC3_同一會員10個不同key同時報名_只1筆報名1筆付款`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_AC4_取消與新會員報名並行_新會員必SESSION_FULL_候補被遞補`（另標 R5）
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_N人同時加入候補_順位1到N無重複無跳號`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_PATCH改教練與新增場次並行_恰一個成功_無重疊`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_兩個PATCH同時把不同課程改成同一教練_恰一個成功_無重疊`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_兩門課同時互換教練_兩邊都被擋成COURSE_SCHEDULE_CONFLICT_無500_場次不變`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_取消與停課並行_無死結_每位已報名者恰退款一次`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_取消與新候補加入並行_無死結_不超額`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_同一報名10個請求同時取消_恰退款一次`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_同一會員連點10次加入候補_恰1筆有效報名`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_同一課程兩個PATCH同時改成不同教練_無死結_教練一致無重疊`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_同課程PATCH改教室與新增場次並行_都不假404_場次教室與課程一致`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_排程鎖_新增場次與改教練教室必須先鎖相關教練教室列`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_課程下架與報名並行_成功或COURSE_INACTIVE_不超額`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_點名標缺席與停課並行_無死結_結果自洽`
- [concurrency] `tests/concurrency/test_enrollment_concurrency.py::test_點名標缺席與取消報名並行_結果自洽_無死結`
- [concurrency] `tests/concurrency/test_entry_race.py::test_健身房與泳池各差1人_各100人同時搶_各恰1人成功`（另標 R14、R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_同一會員剩1次_100次同時入場_恰1次成功`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_同一會員同時刷離場_只成功1次_只加扣1次`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_容量60在場59_50人入場加1人離場_任何時刻不超額`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_容量差1人_100人同時入場_恰1人成功`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_情境1重複20回_每回成功數皆為1`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_手動離場與閉館job同時處理同一批會員_不死結_只離場一次只扣一次`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_櫃台同一Idempotency_Key同時送出_只建1張票1筆付款`（另標 R4）
- [concurrency] `tests/concurrency/test_entry_race.py::test_離場加扣與再入場同時_扣次不互相覆寫`（另標 R4）
- [concurrency] `tests/concurrency/test_payment_refund_race.py::test_同來源多執行緒各退剩餘全額_恰一個成功`（另標 R6）
- [concurrency] `tests/concurrency/test_payment_refund_race.py::test_同來源多筆部分退款_合計不超過付款`（另標 R6）
- [concurrency] `tests/concurrency/test_reservation_cancel_race.py::test_同一筆已確認預約同時取消_恰一個成功_恰一筆退款`（另標 R6）
- [concurrency] `tests/concurrency/test_reservation_cancel_race.py::test_待繳費預約同時付款與取消_不死結_最終已取消_付款減退款為零`（另標 R6）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_100人搶同一時段_恰一人成功`（另標 R1）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_R10_同會員100個不同場地_恰2個成功`（另標 R10）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_付款_逾時job_他人預約_三方競爭_狀態自洽`（另標 R16）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_相鄰時段_每時段恰一人成功`（另標 R1）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_部分重疊_恰一人成功`（另標 R1）
- [concurrency] `tests/concurrency/test_reservation_race.py::test_重複20回_每回恰一人成功`
- [concurrency] `tests/concurrency/test_ticket_refund_race.py::test_同一張票同時退費_恰一個成功_恰一筆退款列`
- [concurrency] `tests/concurrency/test_ticket_refund_race.py::test_同一張計次卡同時退費與入場_不死結_兩者不可皆成功`
- [concurrency] `tests/concurrency/test_venue_closure_race.py::test_停用與多位會員同時預約同一場地_不死結_不留未來有效預約或回409`（另標 R6）
- [concurrency] `tests/concurrency/test_venue_closure_race.py::test_停用與會員同時付款同一筆待繳費預約_不死結_最終已取消_付款減退款為零`（另標 R6）

### R9 預約窗口（6）

- [integration] `tests/integration/test_reservations.py::test_規則違反_回對應錯誤且無新列`
- [integration] `tests/integration/test_reservations.py::test_預約窗口_第0_14_15天_建立預約`
- [integration] `tests/integration/test_slots.py::test_窗口邊界`
- [unit] `tests/unit/test_reservation_rules.py::test_時段檢查_各錯誤碼`
- [unit] `tests/unit/test_reservation_rules.py::test_時段檢查通過_回傳結束時間與使用日`
- [unit] `tests/unit/test_reservation_rules.py::test_預約窗口_第0_14_15天`

### R10 每日預約上限（12）

- [concurrency] `tests/concurrency/test_reservation_overlap_race.py::test_R10_同會員並行預約不同場地_合計不超過上限`
- [concurrency] `tests/concurrency/test_reservation_race.py::test_R10_同會員100個不同場地_恰2個成功`（另標 R8）
- [integration] `tests/integration/test_reservations.py::test_R10_一次預約1_2_3小時`
- [integration] `tests/integration/test_reservations.py::test_R10_不同類型_不同使用日_分別計算`
- [integration] `tests/integration/test_reservations.py::test_R10_他人的預約不計入`
- [integration] `tests/integration/test_reservations.py::test_R10_各占用狀態都計入`
- [integration] `tests/integration/test_reservations.py::test_R10_同類型不同場地合計`
- [integration] `tests/integration/test_reservations.py::test_R10_已取消與逾期待繳費不計入`
- [integration] `tests/integration/test_reservations.py::test_R10_已有1小時_再1小時成功_再2小時失敗`
- [integration] `tests/integration/test_reservations.py::test_R10_規則參數上限改為3_第3小時成功`
- [integration] `tests/integration/test_slots.py::test_booked_hours依會員使用日同類型合計`
- [unit] `tests/unit/test_reservation_rules.py::test_R10每日上限_合計不得超過上限`

### R11 身分別折扣適用範圍（9）

- [integration] `tests/integration/test_counter_ticket_sale.py::test_quote_櫃台與線上實付三者一致`
- [integration] `tests/integration/test_enrollment.py::test_四種身分別_報名實付`
- [integration] `tests/integration/test_enrollment.py::test_會員場次清單_長者金額折扣`
- [integration] `tests/integration/test_enrollment.py::test_長者實付200`
- [integration] `tests/integration/test_member_ticket_purchase.py::test_身分別折扣`
- [integration] `tests/integration/test_promote_waitlist.py::test_遞補金額依遞補當下身分別折扣`
- [integration] `tests/integration/test_reservations.py::test_四種身分別_場地預約實付`（另標 R2）
- [integration] `tests/integration/test_slots.py::test_身分別金額`（另標 R2）
- [unit] `tests/unit/test_pricing.py::test_四種身分別折扣_場地計價`（另標 R2）

### R12 月票使用（5）

- [integration] `tests/integration/test_entry_scan.py::test_月票入場三次_remaining_uses維持NULL`
- [integration] `tests/integration/test_exit_scan.py::test_月票_不扣次_不顯示差額`
- [integration] `tests/integration/test_member_ticket.py::test_SQL函式與Python有效狀態逐列一致`（另標 R3）
- [unit] `tests/unit/test_ticket_status.py::test_到期日當天仍有效_隔天失效`（另標 R3）
- [unit] `tests/unit/test_ticket_status.py::test_月票以到期日判定`

### R13 單次票與月票退費（12）

- [integration] `tests/integration/test_ticket_refund.py::test_AC11_在場中的月票_TICKET_USED_NOT_REFUNDABLE`
- [integration] `tests/integration/test_ticket_refund.py::test_AC3_未入場的單次票或月票_全額退`
- [integration] `tests/integration/test_ticket_refund.py::test_AC4_已入場過的月票_TICKET_USED_NOT_REFUNDABLE`
- [integration] `tests/integration/test_ticket_refund.py::test_AC5_已過期_次數用完含已入場單次票_已退費_TICKET_NOT_REFUNDABLE`
- [unit] `tests/unit/test_ticket_refund.py::test_AC11_月票在場中_回TICKET_USED_NOT_REFUNDABLE_先於在場中判斷`
- [unit] `tests/unit/test_ticket_refund.py::test_AC11_計次卡在場中_TICKET_NOT_REFUNDABLE`
- [unit] `tests/unit/test_ticket_refund.py::test_AC3_單次票與月票未入場_全額退`
- [unit] `tests/unit/test_ticket_refund.py::test_AC4_月票曾入場_TICKET_USED_NOT_REFUNDABLE`
- [unit] `tests/unit/test_ticket_refund.py::test_AC5_不是有效_TICKET_NOT_REFUNDABLE`
- [unit] `tests/unit/test_ticket_refund.py::test_不是有效的月票優先於曾入場_回TICKET_NOT_REFUNDABLE`
- [unit] `tests/unit/test_ticket_refund.py::test_曾入場_拋TICKET_USED_NOT_REFUNDABLE`
- [unit] `tests/unit/test_ticket_refund.py::test_有效且未入場_可退`

### R14 人數上限適用場地（2）

- [concurrency] `tests/concurrency/test_entry_race.py::test_健身房與泳池各差1人_各100人同時搶_各恰1人成功`（另標 R4、R8）
- [integration] `tests/integration/test_venue_capacity.py::test_R14_各場地依自己的容量_健身房滿不影響泳池`

### R15 閉館自動離場（18）

- [concurrency] `tests/concurrency/test_auto_exit_race.py::test_兩連線同時處理同一筆_只處理一次只扣一次`
- [integration] `tests/integration/test_auto_exit.py::test_closing_at_入場日台北日期加閉館時間`
- [integration] `tests/integration/test_auto_exit.py::test_main註冊的是真實job_不是空殼`
- [integration] `tests/integration/test_auto_exit.py::test_兩場地各依自己的閉館時間`
- [integration] `tests/integration/test_auto_exit.py::test_冪等_再跑一次無變化`
- [integration] `tests/integration/test_auto_exit.py::test_台北清晨入場_預篩依台北日期_閉館前不處理_閉館後補登`
- [integration] `tests/integration/test_auto_exit.py::test_單次票與月票`
- [integration] `tests/integration/test_auto_exit.py::test_已手動離場的不變`
- [integration] `tests/integration/test_auto_exit.py::test_維修中或停用的場地一樣補登離場`
- [integration] `tests/integration/test_auto_exit.py::test_計次卡依時數加扣_不足扣到0不追繳`（另標 R3）
- [integration] `tests/integration/test_auto_exit.py::test_逐筆交易_一筆失敗不影響其他`
- [integration] `tests/integration/test_auto_exit.py::test_鎖內重查_entry被他人鎖住_SKIP_LOCKED直接返回`
- [integration] `tests/integration/test_auto_exit.py::test_鎖內重查_閉館時間未到或已離場_handle直接返回`
- [integration] `tests/integration/test_auto_exit.py::test_閉館前不動_閉館當下全部補登_人數歸零`
- [integration] `tests/integration/test_auto_exit.py::test_閉館後次日再入場不被ALREADY_INSIDE擋住`
- [integration] `tests/integration/test_auto_exit.py::test_閉館時間早於入場時間_exit_at取entry_at_計1小時`
- [integration] `tests/integration/test_auto_exit.py::test_隔天補跑_exit_at仍為入場日閉館時間`
- [integration] `tests/integration/test_venue_occupancy.py::test_閉館自動離場後歸零`

### R16 繳費期限（19）

- [concurrency] `tests/concurrency/test_reservation_expiry_race.py::test_job與付款並行_不會取消卻有帳`
- [concurrency] `tests/concurrency/test_reservation_race.py::test_付款_逾時job_他人預約_三方競爭_狀態自洽`（另標 R8）
- [integration] `tests/integration/test_reservation_cancel.py::test_已過繳費期限的待繳費_取消回422_狀態不變_等於期限即逾期`（另標 R6）
- [integration] `tests/integration/test_reservation_expiry.py::test_不呼叫compliance`
- [integration] `tests/integration/test_reservation_expiry.py::test_取消後不產生付款帳本`
- [integration] `tests/integration/test_reservation_expiry.py::test_取消後他人可預約同時段`
- [integration] `tests/integration/test_reservation_expiry.py::test_已確認與使用中不受影響`
- [integration] `tests/integration/test_reservation_expiry.py::test_惰性取消後續失敗_整個交易回滾_舊待繳費不被取消`
- [integration] `tests/integration/test_reservation_expiry.py::test_期限前不取消_期限當下與之後取消_且冪等`
- [integration] `tests/integration/test_reservation_expiry.py::test_逐筆交易_第二筆例外不影響其他`
- [integration] `tests/integration/test_reservation_expiry.py::test_逾時取消後違規筆數為0`
- [integration] `tests/integration/test_reservation_payment.py::test_剛好到期視為逾期`
- [integration] `tests/integration/test_reservations.py::test_假日預約_期限24小時_假日價`
- [integration] `tests/integration/test_reservations.py::test_平日預約_期限取較早者`
- [integration] `tests/integration/test_slots.py::test_待繳費逾期視為available_未逾期仍booked`
- [unit] `tests/unit/test_reservation_rules.py::test_剛好24小時_期限為開始時間`
- [unit] `tests/unit/test_reservation_rules.py::test_期限小時數可由規則參數調整`
- [unit] `tests/unit/test_reservation_rules.py::test_開始時間早1分鐘_期限為開始時間`
- [unit] `tests/unit/test_reservation_rules.py::test_開始時間晚1分鐘_期限為建立後24小時`

## 4. NFR 對應

| NFR | 內容 | 對應測試檔 |
|---|---|---|
| NFR-1 | 並行正確性（場地時段、課程名額、入場人數差 1 人，100 並行只 1 成功） | `tests/concurrency/test_reservation_race.py`、`tests/concurrency/test_enrollment_concurrency.py`、`tests/concurrency/test_entry_race.py` |
| NFR-2 | 效能：300 人同時使用（以 backend/tools/load_test.py 量測，不屬 pytest） | **手動／非 pytest**：負載測試（見 docs/test/test-report.md） |
| NFR-3 | 密碼 ≥8 碼、含英文與數字、不得明文儲存 | `tests/unit/test_password_policy.py`、`tests/unit/test_auth.py`、`tests/integration/test_login_password.py` |
| NFR-4 | 相容性：Chrome、Edge 桌面版；手機 Chrome 會員 QR 頁 | **手動／非 pytest**：手動驗收（見 docs/test/manual-acceptance.md） |
| NFR-5 | 權限：伺服器端檢查、會員只能存取自己的資料 | `tests/integration/test_permission_matrix.py`、`tests/unit/test_permissions.py` |
| NFR-7 | 付款紀錄只能新增、退款合計不超過付款合計 | `tests/unit/test_payment_guard.py`、`tests/integration/test_payment_ledger.py`、`tests/integration/test_ticket_refund.py`、`tests/concurrency/test_payment_refund_race.py` |
| NFR-8 | 時間以台北時間為準 | `tests/unit/test_clock.py`、`tests/integration/test_datetime_format.py`、`tests/unit/test_no_direct_time_calls.py` |
| NFR-9 | 可稽核性：審核、櫃台售票、代辦退費、違規撤銷、規則參數修改都記錄經手人員與時間 | `tests/integration/test_category_review.py`、`tests/integration/test_counter_ticket_sale.py`、`tests/integration/test_ticket_refund.py`、`tests/integration/test_violations.py`、`tests/integration/test_rule_parameters.py` |
| NFR-10 | 可測試性：可模擬系統時間、規則參數集中管理 | `tests/unit/test_clock.py`、`tests/integration/test_dev_clock.py`、`tests/integration/test_rule_params.py`、`tests/integration/test_rule_parameter_defaults.py` |

## 5. 缺口

目前沒有缺口：R1～R16 皆有測試，(b) 列出的邊界案例皆有對應測試。
