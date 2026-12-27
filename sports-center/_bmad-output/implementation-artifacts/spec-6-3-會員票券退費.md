---
title: '6-3 會員票券退費'
type: 'feature'
created: '2026-11-16'
baseline_commit: 'ee9d0166c8d674852a0d4bb57641e05266dd441d'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-6-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員與櫃台無法申請會員票券退費，也看不到可退多少；Story 6.1 的 `refund` 與 `MemberTicketSource.apply_refunded` 尚無票券端的呼叫端，`MemberTicketSource.refund_preview` 仍是 `NotImplementedError`。

**Approach:** 新增純函式 `punch_card_refund`、`single_or_monthly_refund` 與一個共用的「能不能退」判斷；實作 `MemberTicketSource.refund_preview` 與新協定方法 `request_refund`；`GET /payments/refund-preview` 擴充 `member_ticket`，新增 `POST /payments/refund`（只接受 `member_ticket`）；兩個票券清單加 `refundable`；前端加會員端「申請退費」與櫃台「代辦退費」。

## Boundaries & Constraints

**Always:**
- **能不能退只有一套判斷**：`domain/refund.py` 的 `check_refundable(effective_status, kind, in_field, ever_entered)`（拋 `DomainError`）與布林版 `is_refundable`；退費、試算、`GET /member-tickets/me`、`GET /counter/members/{member_no}/tickets` 都用它。依序：① `effective_status != 'active'` → `TICKET_NOT_REFUNDABLE`（過期、用完含已入場的單次票、已退費）；`effective_status` 一律來自 5.2 的 `member_ticket_effective(today)`，不另寫過期／用完條件（AD-8）② 月票且曾入場（有任一 `entry.member_ticket_id` = 該票的紀錄，**含目前在場中**）→ `TICKET_USED_NOT_REFUNDABLE`（入場過的月票永遠不能退，回「已使用的月票不可退費」較準確）③ 在場中（`entry.member_ticket_id` = 該票且 `exit_at IS NULL`；非月票）→ `TICKET_NOT_REFUNDABLE`（**人決定**：退費依當下剩餘次數，離場還會加扣次數，等於退了已使用次數的錢；不新增錯誤碼）。兩碼登記於 `access/errors.py`（HTTP 422，文案「這張票券目前無法退費」「已使用的月票不可退費」）。
- **金額（純函式，用 Decimal）**：`punch_card_refund(paid, remaining, total, fee_rate: Decimal) -> int` ＝ `paid × remaining × (1 − fee_rate) ÷ total`，`ROUND_HALF_UP` 到整數元（不用浮點數、不用內建 `round()`），再與 `paid` 取較小值；分子先乘完再除以 `total`；參數不合理（`total ≤ 0`、`remaining` 不在 0..total、`fee_rate` 不在 0..1）拋 `ValueError`。`single_or_monthly_refund(paid, ever_entered) -> int`：未入場回 `paid`；`ever_entered` 為真拋 `DomainError("TICKET_USED_NOT_REFUNDABLE")`。手續費比例由呼叫端自 `uow.rules.get("punch_card_fee_rate")`（Decimal）讀出傳入（純函式不讀 DB；簽章與 epics 一致，無偏離）。付款金額＝`member_ticket.amount_payable`（比照 6.2 預約，不讀帳本；`refund` 仍以帳本上限把關）。規則數字不寫死。
- **權限依 `source_type` 分流**：路由 dependency（擴充 `require_refund_previewer`，`GET /payments/refund-preview` 與 `POST /payments/refund` 共用）先擋掉 `reserve`、`cancel_reservation_for_member`、`request_refund`、`refund_ticket_for_member` 四鍵皆無者 → 403（先於參數驗證）。`payments.service` 再依 `source_type` 查對應的鍵：`reservation`＝`reserve`／`cancel_reservation_for_member`，`member_ticket`＝`request_refund`／`refund_ticket_for_member`；不符 → 403。會員只能操作自己的票券（他人 404）；教練、營運主管、系統管理員 403；訪客 401。只用既有權限鍵。
- **本人檢查先於能不能退**：`MemberTicketSource.refund_preview(uow, payer, source_id)` 與 `request_refund`：票券不存在，或會員身分且非本人 → `NOT_FOUND`（他人的不鎖、不洩漏狀態），之後才判斷可否退。員工身分不做本人檢查。
- **`GET /payments/refund-preview`**：`source_type` 接受 `reservation`、`member_ticket`（`enrollment` 回 400）；回應 `source_type` 型別放寬，`basis` 增 `punch_card`，並新增可為 null 的 `remaining_uses`、`total_uses`、`fee_rate`（Decimal 字串）供前端顯示「計算方式」；預約的既有回應欄位與值不變。試算對不可退的票券拋同一組錯誤；不鎖列、不寫資料。
- **`POST /payments/refund`**：body `{source_type, target}`，`source_type` 只接受 `member_ticket`（其他值回 400 `VALIDATION_ERROR`，無權者仍先 403）；不需 `Idempotency-Key`。回 `source_type`、`target`、`refund_id`（金額為 0 時為 null）、`refund_amount`。預約退款一律走 6.2 的取消預約。
- **退費流程**（`MemberTicketSource.request_refund`，單一 `open_uow`，新增 `PayableSource.request_refund(uow, payer, source_id) -> RefundResult`，須記入 `spec-3-1` Change Log，三處 FakeSource 補上；`ReservationSource` 實作為拋 `DomainError("VALIDATION_ERROR")`，由 service 保證不會走到）：① 本人檢查（不鎖）② 鎖 member → member_ticket（`lock_for_refund`；呼叫 `refund` 前不持有其他鎖）③ **鎖後另開一個 statement** 讀票券有效狀態、在場中、曾入場（入場與離場也都先鎖 member，故不必另鎖 `entry`）④ `check_refundable` ⑤ 算金額 ⑥ 金額 > 0 才呼叫 `payments.refund`（退款列與 `apply_refunded` 同一 savepoint），金額為 0（例如 1 元票按比例四捨五入為 0）則不寫退款列、直接 `apply_refunded` 作廢票券。員工代辦退款列 `staff_id` 為該員工（NFR-8）。
- **重送防護（W2 的 6.3 部分）**：不加 `Idempotency-Key`；先鎖票券，退費與 `apply_refunded` 同一交易，第二次送出時票券已是 `refunded` → `TICKET_NOT_REFUNDABLE`。
- **W1**：計次卡退剩餘價值扣手續費後整張作廢，是預期行為（依設計不需處理）。
- **`refundable` 欄位**：`GET /member-tickets/me` 與 `GET /counter/members/{member_no}/tickets` 每筆新增 `refundable: bool`（只新增欄位，不改 5.10 既有內容）；清單另查在場中、曾入場旗標後交 `is_refundable`。前端只依它決定按鈕可否按。
- 時間只經 `uow.now`；錯誤只拋 `DomainError`；Router 與 Repository 不得 `commit(`；`payments` 不得 import access。

**Never:**
- 不做場地停用取消預約（6.4）、站內通知、停權檢查（Epic 7）；不新增 migration、權限鍵、npm／Python 套件、shadcn 元件（先確認不增套件）；不改 Epic 1 程式。
- 離場不略過加扣（改以禁止在場中退費處理）；前端不自行判斷能不能退；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 計次卡退費 | 付款 1000、總 10、剩 5、費率 10% | 退款列 450、票券 `refunded` | N/A |
| 四捨五入 | 付款 999、總 7、剩 3；另一例算出 `.5` | 999×3÷7×0.9＝385.33→385；另一例算出 `.5` 進位（非銀行家） | N/A |
| 單次票／月票未入場 | 有效、無入場紀錄 | 全額退款 | N/A |
| 月票曾入場 | 有效、已離場 | — | 422 `TICKET_USED_NOT_REFUNDABLE` |
| 不是有效 | 已過期／次數用完（含已入場單次票）／已退費 | 狀態不變、無退款列 | 422 `TICKET_NOT_REFUNDABLE` |
| 在場中（計次卡） | 有該票的未離場入場紀錄 | 狀態不變、無退款列 | 422 `TICKET_NOT_REFUNDABLE` |
| 在場中（月票） | 月票有未離場入場紀錄 | 狀態不變、無退款列 | 422 `TICKET_USED_NOT_REFUNDABLE`（先於在場中判斷） |
| 退款合計 | 退費成功後查付款帳本 | 該票券退款合計 ≤ 付款合計 | N/A |
| 金額為 0 | 四捨五入後可退 0 元 | 不寫退款列、票券 `refunded`；試算回 `refundable_amount=0`；對話寫明「可退金額 NT$ 0，退費後票券作廢」 | N/A |
| 退費後入場 | 退費成功後同會員刷卡入場 | 入場被拒、票券 `refunded` | `NO_VALID_TICKET` |
| 重送／並行 | 同一票券退費兩次 | 恰一次成功、恰一筆退款列 | 其餘 `TICKET_NOT_REFUNDABLE` |
| 退費 vs 入場並行 | 同一計次卡同時退費與入場 | 不死結；退費成功且入場被拒，或入場成功且退費被拒；不可兩者皆成功 | N/A |
| 員工代辦 | `refund_ticket_for_member` 員工 | 退款列 `staff_id` 為該員工 | N/A |
| 越權 | 會員 A 退／試算 B 的票（含不可退狀態） | 一律 404、不洩漏狀態；教練／營運主管／系統管理員 403；訪客 401 | `NOT_FOUND`／`FORBIDDEN`／`UNAUTHENTICATED` |
| 權限分流 | 會員以 `source_type=reservation` 打 `POST /payments/refund`；員工以 `member_ticket` 打 | 400（有權者）；無任何鍵者先 403 | `VALIDATION_ERROR` |
| 試算 | 各狀態票券 | 回金額與 `basis`；不可退者回上列錯誤；無寫入 | 他人 404 |
| 清單 | 兩個票券清單 | 每筆 `refundable`，與退費判斷一致 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/domain/refund.py` -- 加 `punch_card_refund`、`single_or_monthly_refund`、`check_refundable`、`is_refundable`；仿 `reservation_refund`（不 import clock）。`domain/ticket_status.py` 不改。
- `backend/app/modules/payments/{source,schemas,service,router,errors}.py` -- 協定加 `request_refund` 與 `RefundResult`；`RefundPreview` 增 `remaining_uses`／`total_uses`／`fee_rate`；`RefundPreviewOut` 放寬；`RefundRequestOut`；`service.refund_preview` 依 `source_type` 查鍵、新增 `service.request_refund`；router 擴充 dependency 並新增 `POST /payments/refund`。`payments.refund`／`refund_totals` 不改。
- `backend/app/modules/access/payable.py` -- 實作 `MemberTicketSource.refund_preview`、`request_refund`；`lock_for_refund`、`apply_refunded` 不改。
- `backend/app/modules/access/{repository,service,schemas,errors}.py` -- repository 加「讀單張票券有效狀態＋在場中＋曾入場」並讓 `list_member_tickets` 帶出兩旗標；`MemberTicketOut` 加 `refundable`；兩個清單 service 補算；兩個錯誤碼。
- `backend/app/modules/booking/payable.py`、三處 FakeSource（`tests/` 內）-- 補 `request_refund`。
- `backend/tests/integration/test_permission_matrix.py` -- `SPLIT` 加 `POST /api/v1/payments/refund`、`refund-preview` 加 `member_ticket` 案例；`test_payment_query` 的路由清單守門測試補新端點（6.2 曾因此失敗）。
- `backend/tests/{unit,integration,concurrency}/` -- 見 Tasks；並行範本 `tests/concurrency/test_reservation_cancel_race.py`、`test_payment_refund_race.py`、`test_entry_race.py`。
- `frontend/src/features/tickets/{MyTicketsTab.tsx,memberTicketsApi.ts}`、新 `TicketRefundDialog.tsx`（沿用 `features/booking/CancelReservationDialog.tsx` 結構）；`features/members/MemberTicketsSection.tsx`；`shared/errors.ts`；`api/schema.d.ts`（`gen:api`）。
- `_bmad-output/implementation-artifacts/spec-3-1-付款帳本與-payablesource-協定.md`（Change Log）、`deferred-work.md`（第 145、538、574 行；6.1 審查的 W1、W2、「票券退費 vs 入場／離場」條目註記）。

## Tasks & Acceptance

**Execution:**
- [x] `domain/refund.py` + `tests/unit/test_ticket_refund.py` -- 純函式與判斷：450、999／7／3、`.5` 進位（如付款 50、剩 1、總 10、費率 0.10 → 4.5 → 5，銀行家會得 4）、取較小值、費率 0／1、`check_refundable` 各順序 -- AC1、2、3、4、5
- [x] `payments/*`、`access/payable.py`、`access/repository.py`、`access/errors.py`、booking／測試 FakeSource -- 協定、試算、`POST /payments/refund`、錯誤碼 -- AC1–9
- [x] `access/{service,schemas}.py` -- 兩清單 `refundable`
- [x] `tests/integration/test_ticket_refund.py`（新）、`test_permission_matrix.py`、`test_payment_query` 守門 -- 每條 AC 至少一測（含 AC10 退費後查付款帳本、斷言該票券退款合計 ≤ 付款合計；在場中的計次卡回 `TICKET_NOT_REFUNDABLE`、**在場中的月票回 `TICKET_USED_NOT_REFUNDABLE`**、金額 0、他人不可退狀態一律 404、員工代辦 `staff_id`、退費後入場被拒、兩清單 `refundable`、`POST` 的 `source_type=reservation` 400、權限先 403）
- [x] `tests/concurrency/test_ticket_refund_race.py`（新，Barrier、加大連線池、報告表）-- (a) 同票多執行緒退費：恰一成功、恰一退款列、其餘 `TICKET_NOT_REFUNDABLE`；(b) 同一計次卡同時退費與刷卡入場：不死結，最終要嘛退費成功且入場被拒，要嘛入場成功且退費被拒（在場中），不可兩者皆成功
- [x] 變異驗證（每次還原並確認還原後通過；重複約 20 回；結果寫入 Implementation Notes）-- (a)(b) 各：(1) 拿掉 member／ticket 鎖，若仍通過照實回報原因，(2) 再拿掉擋住的條件（`refunded`／在場中判斷）確認失敗，(3) 鎖順序改為 ticket → member，確認死結
- [x] `frontend` 會員端：`MyTicketsTab` 加「操作」欄與「申請退費」（`refundable=false` 用 `aria-disabled`＋`aria-describedby`「這張票券目前無法退費」）；`TicketRefundDialog`（AlertDialog；開啟先呼叫 refund-preview，顯示「退費後可退回 NT$ ‹金額›」與「計算方式：付款 NT$ ‹paid› × 剩餘 ‹r› ÷ 總次數 ‹t› ×（1 − 手續費 ‹fee›%）」；單次／月票寫「全額退款」；`refundable_amount` 為 0 時改寫「可退金額 NT$ 0，退費後票券作廢」；後端拒絕時保持開啟、`role="alert"` 就地顯示；成功 Toast「已完成退費」）；櫃台 `MemberTicketsSection` 各列尾「代辦退費」（`can(me, "refund_ticket_for_member")` 才顯示；`aria-label` 含票種名稱；`refundable=false` 同樣 `aria-disabled`）；成功後使 `["member-tickets", member_no]`、`["tickets","me"]`、`["payments"]` 失效；`errors.ts` 補兩碼
- [x] 前端測試與變異驗證 -- 斷言三個 key 皆被失效；逐行拿掉失效程式確認測試失敗再還原；另測金額 0 時對話顯示「可退金額 NT$ 0，退費後票券作廢」、停用鈕不送出、後端拒絕留在對話、收到 `TICKET_NOT_REFUNDABLE` 時重新查詢清單
- [x] `npm run gen:api` → `git add frontend/src/api/schema.d.ts` → `npm run check:api` -- 結束碼 0
- [x] `spec-3-1` Change Log、`deferred-work.md` -- 記錄協定變更；第 538 行「6.3 以禁止在場中退費處理，離場不需略過加扣」；W1「依設計，不需處理」；W2「6.3 部分已處理」；第 145、574 行「6.3 已處理」；跨流程並行測試條目「6.3 已處理」
- [x] 完整重跑 `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，回報通過與失敗數

**Acceptance Criteria（AC1～AC10 為 epics 的 10 組 Given/When/Then，依原順序；AC11 為人的決定「在場中不可退」）：**
- AC1 計次卡付款 1000、總 10、剩 5、費率 10% → 退款 450
- AC2 付款 999、總 7、剩 3 → 依公式四捨五入到整數元且不超過付款（單元）
- AC3 未入場的單次票或月票 → 全額退款
- AC4 已入場過的月票 → 422 `TICKET_USED_NOT_REFUNDABLE`
- AC5 已過期、次數用完（含已入場單次票）、已退費 → 422 `TICKET_NOT_REFUNDABLE`
- AC6 退費成功後該會員刷卡入場被拒、票券為 `refunded`
- AC7 同一票券連續或並行送出 → 只有第一次成功，其餘 `TICKET_NOT_REFUNDABLE`
- AC8 員工代辦 → 退款列 `staff_id` 為該員工
- AC9 會員 A 對會員 B 的票券退費或試算 → 404（不洩漏狀態）；教練、營運主管、系統管理員 403；訪客 401
- AC10 退費成功後檢查付款帳本 → 該票券的退款合計 ≤ 付款合計（Story 6.1）
- AC11（人的決定，非 epics）在場中的票券 → 422，狀態不變、無退款列：計次卡與單次票回 `TICKET_NOT_REFUNDABLE`；月票因曾入場回 `TICKET_USED_NOT_REFUNDABLE`
- 完整後端與前端測試全數通過；`test_permission_matrix`、`test_no_direct_time_calls`、`test_payment_guard`、migration 往返不受影響

## Implementation Notes

- 2026-11-16 直接實作（未派子代理；審查由人另跑 `/bmad-code-review`）。
- 偏離/補充：`check_refundable` 的 `details` 帶 `effective_status`/`reason`（只有本人看得到的票）；`MemberTicketSource.request_refund` 先不鎖讀一次做本人檢查、鎖後再讀一次（資格以鎖內為準）；退費時 `_load_refund_state` 以單一 SQL 讀 `member_ticket_effective(today)` 加「在場中/曾入場」兩個 EXISTS，清單與單張共用 `_ENTRY_FLAGS`。6.2 的測試 `test_試算_來源類型只接受reservation…` 因 6.3 起 refund-preview 接受 `member_ticket` 而移除該參數（member_ticket 改在 `test_ticket_refund.py` 覆蓋）。
- 變異驗證（api 容器，`tests/concurrency/test_ticket_refund_race.py`，每次還原後確認通過）：(1) 同時拿掉 member 與 member_ticket 鎖：(a)(b) 皆失敗（3/3；(a) 得 `ok:9` 或 `ok:10`，退款合計 900 仍未超過付款 1000，故 `REFUND_EXCEEDS_PAYMENT` 擋不住；(b) 退費與入場皆成功）；(1b) 只拿掉 member 鎖（留 ticket 鎖）：5/5 `DeadlockDetected`（(b)）；(1c) 只拿掉 ticket 鎖（留 member 鎖）：5/5 通過——所有流程都先鎖 member，member 鎖單獨即足以序列化，ticket 鎖是第二道；(2a) 拿掉在場中判斷（鎖保留）：(b) 失敗、`test_AC11_在場中的計次卡`、清單測試失敗；(2b) 拿掉「不是有效」判斷（鎖保留）：(a) 失敗（`ok:2`＋`REFUND_EXCEEDS_PAYMENT:8`）；(3) 鎖順序改為 member_ticket → member：20 回全部失敗（20 回皆 `DeadlockDetected`）；還原後 20 回全過。
- 前端變異驗證：逐行拿掉 `["tickets","me"]`、`["payments"]`、`["member-tickets", no]` 的失效，各有對應測試失敗；金額 0 文案改回一般句，測試失敗；皆已還原。
- `gen:api` → `git add frontend/src/api/schema.d.ts` → `check:api` 結束碼 0。

## Spec Change Log

## Review Triage Log

### Review Findings

（2026-11-16 `/bmad-code-review`，基準 ee9d016；0 decision-needed、7 patch、2 defer、13 rejected）

- [x] [Review][Patch] 依 source_type 分流的權限檢查無測試：刪掉 `_check_refund_keys` 呼叫或對調對應表，測試仍全過；補只有預約鍵／只有票券鍵的 Principal 測試，試算與退費皆斷言 403，並做變異驗證 [backend/app/modules/payments/service.py:275]
- [x] [Review][Patch] 對話框收到 `TICKET_NOT_REFUNDABLE` 時重查清單未被釘住：`before` 取得過早，刪掉試算錯誤時的 `refreshLists()` 測試仍過；補會員端與櫃台端、試算 422 與 POST 422 的案例（`before` 在初次載入完成後取），確認會員端有斷言「已完成退費」Toast，並做變異驗證 [frontend/src/features/tickets/TicketRefundDialog.tsx:73]
- [x] [Review][Patch] AC11 缺「單次票仍在場中（exit_at 為 NULL）」測試 [backend/tests/integration/test_ticket_refund.py]
- [x] [Review][Patch] permission matrix 缺 `refund-preview` 搭配 `member_ticket` 的案例（spec Code Map 有寫） [backend/tests/integration/test_permission_matrix.py:106]
- [x] [Review][Patch] `_REFUND_KEYS` 在 router 與 service 各寫一份：路由閘門改由 Service 的對應表推導，不新增權限鍵 [backend/app/modules/payments/router.py:104]
- [x] [Review][Patch] `MyTicketsTab` 的 `useQuery` 寫死 `["tickets","me"]`，改用 `MY_TICKETS_KEY` [frontend/src/features/tickets/MyTicketsTab.tsx:50]
- [x] [Review][Patch] `feePercent` 無單元測試（0.125 → 12.5、0.10 → 10） [frontend/src/features/tickets/TicketRefundDialog.tsx:34]
- [x] [Review][Defer] 金額四捨五入為 0 時直接作廢票券，沒有留下操作者與時間 [backend/app/modules/access/payable.py:143] — deferred: 已同意設計的後果，專案尚無稽核機制，待稽核機制成形後補
- [x] [Review][Defer] `punch_card_fee_rate` 超出 0..1 會讓所有計次卡試算與退費回 500 [backend/app/modules/access/payable.py:65] — deferred: 目前只能改資料庫、無編輯端點；Epic 9（規則參數維護）提供編輯端點時須檢查範圍

#### Rejected

- 單次票 active 且曾入場會讓 `single_or_monthly_refund` 拋錯（false）：單次票入場後剩餘次數歸零，會先在「不是有效」被擋，走不到。
- 試算與退費在「沒有付款列／`amount_payable` ≠ 帳本」時不一致（low）：已同意以 `amount_payable` 計算；正常付款流程不會產生此票券；`refund` 以帳本回滾，已有測試。
- 缺 `NO_PAYMENT_TO_REFUND` 前端訊息（false）：`errors.ts` 已有。
- 拒絕後對話仍顯示金額、按鈕可按（low）：錯誤已顯示，修正需加狀態。
- 連點與切換票券時的過時結果（false）：對話為 modal，送出後按鈕停用，後端擋重送。
- `feePercent` 出現 NaN（false）：後端一律送 Decimal 字串。
- `request_refund` 多讀一次、缺索引（false）：先本人檢查再鎖是設計；`ix_entry_member_ticket` 存在。
- `min(…, paid)` 多餘（low）：等價變異，輸入驗證後不會觸發，無害。
- `MyTicketsTab.test.tsx` 整檔重寫（low）：非換行符號，實為縮排。
- 對話框未寫無法復原與款項去向（low）：內容依 spec，已人工操作驗證。
- Toast 與按鈕重複程式、`setTimeout` 移焦點（low）：僅重構。
- import 排序、`ReservationSource.request_refund` 缺型別標註（low）：外觀問題。
- Review Triage Log 空白、瀏覽器驗證未記錄於 deferred-work（low）：修正方式是改 spec；已人工操作驗證。

## Design Notes

- **為何新增 `PayableSource.request_refund`**：`POST /payments/refund` 放在 payments，而 payments 不得 import access；鎖票、讀狀態、算金額都在來源模組，只能經協定。`refund_preview` 與 `request_refund` 共用同一個 `access/payable` 內的載入函式，確保試算與實際退費是同一套判斷。
- **為何「在場中」可不另鎖 `entry`**：入場（`entry_scan`）、離場（`exit_scan`）、閉館 job 都先鎖 member；退費在鎖住 member 後讀 `entry`，看到的在場狀態不會被並行改變。閉館 job 若尚未提交，退費讀到的仍是在場中而被拒，無害。
- **並行驗證的預期**：只拿掉退費的 member 鎖時，入場仍會鎖該票（`lock_member_tickets`）且在鎖內才寫 `entry`，可能仍擋得住，需再拿掉「在場中」或 `refunded` 條件才會失敗，變異驗證要照實回報。
- **金額為 0**：票價低、次數多時四捨五入可得 0；`payments.refund` 拒絕 ≤ 0，故不寫退款列、直接作廢票券（比照 6.2 的「金額 > 0 才呼叫 refund」）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過（api 容器不可是 demo 模式）
- `docker compose exec api pytest -q tests/concurrency/test_ticket_refund_race.py` -- expected: 通過並印出報告表
- `docker compose exec web npm test` -- expected: 全數通過
- `docker compose exec web npm run gen:api`，`git add frontend/src/api/schema.d.ts`，`npm run check:api`（主機 `frontend/`）-- expected: 結束碼 0
