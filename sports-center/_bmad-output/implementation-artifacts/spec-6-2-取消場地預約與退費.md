---
title: '6-2 取消場地預約與退費'
type: 'feature'
created: '2026-11-16'
baseline_commit: '93d7dda8a3ff7699f67455a7bbd56109efdb3b81'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-6-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 預約只能等逾時自動取消；會員與櫃台無法主動取消已付款或待繳費的場地預約，也看不到可退多少。Story 6.1 的 `refund` 尚無呼叫端。

**Approach:** 新增純函式 `reservation_refund`、`POST /reservations/{id}/cancel`、`GET /payments/refund-preview`（經 `PayableSource.refund_preview` 唯讀試算）、`GET /counter/members/{member_no}/reservations`；前端加會員端取消對話與櫃台會員卡片「代取消預約」展開清單。

## Boundaries & Constraints

**Always:**
- **取消流程**（`booking/service.cancel_reservation`，單一 `open_uow`）：① 不鎖地讀預約；不存在，或會員身分者非本人 → `NOT_FOUND`（他人的不鎖）② 鎖 member → venue → reservation（比照 `payable._lock_and_load`，不得先鎖 venue）③ 以鎖內列判定 ④ `pending_payment`：改 `cancelled`，無退款 ⑤ `confirmed`：算可退金額、改 `cancelled`、金額 > 0 才呼叫 `payments.refund`（它在同一交易重鎖同樣的列，無妨）。取消後立即釋出時段。回應含 `id`、`status`、`cancel_reason`、`refund_amount`（無退款為 0）。
- **判定順序**：狀態為 `in_use`、`completed`、`no_show`、`cancelled` → 422 `RESERVATION_NOT_CANCELLABLE`；`pending_payment`／`confirmed` 且 NOW ≥ `start_at` → 422 `CANCEL_AFTER_START`（狀態不變）。兩碼登記於 `booking/errors.py`，繁體中文訊息。取消與 preview 共用同一個判定函式，preview 對不可取消者也拋同樣錯誤。
- **`cancel_reason`**：會員＝`member_cancelled`；員工＝`staff_cancelled` 且退款列 `staff_id` 為該員工；員工代取消不需填原因、不發通知。不檢查停權（Epic 7）。
- **權限**：路由先以 dependency 擋無權者（`reserve` 或 `cancel_reservation_for_member` 皆無 → 403，先於參數驗證），Service 用 `allows()` 分流，不掛 `require()`（一端點不掛多鍵）。會員只能操作自己的（他人 404）；教練、營運主管、系統管理員 403；訪客 401。只用既有權限鍵，不新增。
- **`domain/refund.py`**：`reservation_refund(amount, use_date, now, days_before)` 純函式，不讀 DB、不取時間。`days_before` 由呼叫端自 `uow.rules.get("reservation_cancel_refund_days_before")` 讀出傳入（**偏離 epics 簽章 `(amount, use_date, now)`**，加第 4 參數以免純函式讀 DB）。以台北時區計：`now` < 使用日 00:00 往前推 `days_before − 1` 天的 00:00（＝`refund_deadline`）→ 全額 `amount`，否則 0。另提供 `reservation_refund_deadline(use_date, days_before)` 供說明用。規則數字不寫死。
- **`PayableSource.refund_preview(uow, source_id) -> RefundPreview`**：唯讀，回 `member_id`、`item_name`、`paid_amount`、`refundable_amount`、`basis`（`full`／`after_deadline`／`unpaid`）、`refund_deadline`（可為 None）；不存在拋 `NOT_FOUND`、不寫任何資料。`ReservationSource` 實作；`MemberTicketSource.refund_preview` 先 `raise NotImplementedError("Story 6.3 實作")`。已修改 Story 3.1 協定，須在 `spec-3-1` 的 Spec Change Log 記錄；測試用 FakeSource 一併補上。
- **`GET /payments/refund-preview?source_type=&target=`**（放 payments router）：dependency 先擋無權者 403；Service 層：具 `cancel_reservation_for_member` 者看任何人的，否則會員只能看本人（他人 404）；`source_type` 只接受 `reservation`，其他值（含 `member_ticket`、`enrollment`）回 400 `VALIDATION_ERROR`（權限不足者仍先 403）；6.3 再加入 `member_ticket`。回 `source_type`、`item_name`、`paid_amount`、`refundable_amount`、`basis`、`refund_deadline`。不需 `Idempotency-Key`。
- **`cancellable` 共用判斷（人核准 2026-11-16）**：`GET /reservations/me` 每筆預約新增 `cancellable`（只新增欄位，不改 4.10 既有內容），與櫃台清單共用同一個後端判斷函式。會員端「取消預約」鈕依它決定可不可按，不能取消時用 `aria-disabled="true"`＋可見說明（`in_use`「使用中的預約無法取消」，其餘「已開始，無法取消」），與櫃台一致；該鈕仍只對 `pending_payment`／`confirmed` 列顯示。
- **`GET /counter/members/{member_no}/reservations`**（掛 `require("cancel_reservation_for_member")`，放 booking router，prefix `/counter/members`，於 `main.py` 註冊）：回該會員 `status` ∈ {待繳費（未逾期）、已確認、使用中} 且 `end_at` > NOW 的預約，依開始時間遞增；每筆附後端算好的 `cancellable`（狀態為 `pending_payment`／`confirmed` 且 NOW < `start_at` 為 true，其餘 false）。會員編號不存在 404。
- **重送防護（W2，決定）**：取消預約不另加 `Idempotency-Key`。取消先鎖預約、取消與退款在同一交易，第二次送出時狀態已是 `cancelled`，回 `RESERVATION_NOT_CANCELLABLE`，不會重複退款。前端收到此碼時重新查詢清單。於 `deferred-work.md` 的 W2 條目註明「6.2 部分已處理」（6.3 另決定）。
- **鎖順序（W4，決定）**：member → venue → reservation；不可在鎖 member 前先鎖 venue；呼叫 `refund` 前除此三鎖不持有其他鎖。
- 時間只經 `uow.now`；時間輸出用 `TaipeiDatetime`；錯誤只拋 `DomainError`；Router 與 Repository 不得 `commit(`。
- 前端：`shared/errors.ts` 補兩碼的中文訊息（文案：`CANCEL_AFTER_START`「已開始，無法取消」、`RESERVATION_NOT_CANCELLABLE`「這筆預約目前無法取消」，無建議行）。

**Never:**
- 不做票券退費與 `MemberTicketSource.refund_preview`（6.3）、場地停用取消（6.4）、站內通知、停權檢查（Epic 7）。
- 不新增 migration、套件、權限鍵、shadcn 元件（先確認不增 npm 套件）；不改 Epic 1 程式；`payments` 不得 import booking。
- 前端不自行判斷「是否已開始」；只依後端 `cancellable`（會員端與櫃台）。
- 不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 全額退 | `confirmed`（使用日 11/07，實付 200），NOW=11/06 23:59:59，會員取消 | `cancelled`／`member_cancelled`、退款列 200、時段可被他人預約 | N/A |
| 當天不退 | 同上，NOW=11/07 00:00:00 | 取消成功、無退款列、`refund_amount=0` | N/A |
| 已開始 | `confirmed`／`pending_payment`，NOW ≥ 開始 | 狀態不變、無退款 | 422 `CANCEL_AFTER_START` |
| 待繳費 | `pending_payment`，開始前 | 取消、無退款、`payment` 無變動、時段立即釋出 | N/A |
| 不可取消 | `in_use`／`completed`／`no_show`／`cancelled` | 狀態不變 | 422 `RESERVATION_NOT_CANCELLABLE` |
| 員工代取消 | 員工取消有退款的預約 | `staff_cancelled`、退款列 `staff_id`＝員工 | N/A |
| 越權 | 會員 A 取消 B 的預約；教練／營運主管／系統管理員；訪客 | 404／403／401，不回資料 | `NOT_FOUND`／`FORBIDDEN`／`UNAUTHENTICATED` |
| 重送 | 同一預約取消兩次（含並行） | 恰一次成功、恰一筆退款列 | 其餘 `RESERVATION_NOT_CANCELLABLE` |
| 付款與取消並行 | `pending_payment` 同時付款與取消（NOW 在全額期限內） | 不死結；最終 `cancelled`，付款合計 − 退款合計 = 0 | 輸家得 `RESERVATION_NOT_PAYABLE` 或取消成功 |
| 試算 | 11/06 23:59:59／11/07 00:00:00／`pending_payment` | 200／0／0；預約與 `payment` 無變動 | 他人 404；員工用 `cancel_reservation_for_member`；其他 403；訪客 401 |
| 櫃台清單 | 會員 M000001 | 只回未來與進行中；`cancellable` 依後端；`in_use` 為 false | 無權 403；查無會員 404 |
| 試算來源類型 | `source_type=member_ticket`／`enrollment`（有權者） | 400 `VALIDATION_ERROR`，不呼叫來源、不 500 | 無權者仍先 403 |
| 會員端可否取消 | `GET /reservations/me` | 每筆帶 `cancellable`，規則同櫃台清單 | N/A |
| 單元（`days_before`） | 前一天 23:59:59／當天 00:00:00；`days_before=2`（前兩天 23:59:59 全額、前一天 00:00:00 起 0 的邊界） | 全額／0 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/domain/refund.py`（新）-- `reservation_refund`、`reservation_refund_deadline`；仿 `domain/reservation_rules.py`（`_TAIPEI`、不 import clock）。
- `backend/app/modules/payments/source.py` -- 加 `RefundPreview` dataclass 與協定方法 `refund_preview`。
- `backend/app/modules/payments/{router,service,schemas}.py` -- 新增 `GET /payments/refund-preview`（`require_payment_viewer` 為範本，新 dependency 檢查 `reserve`／`cancel_reservation_for_member`）、`service.refund_preview`、`RefundPreviewOut`。
- `backend/app/modules/booking/payable.py` -- `ReservationSource.refund_preview`；`_lock_and_load` 的鎖法可抽小函式共用（不改既有行為）。
- `backend/app/modules/access/payable.py` -- `MemberTicketSource.refund_preview` 先 `NotImplementedError("Story 6.3 實作")`。
- `backend/app/modules/booking/{service,repository,router,schemas,errors}.py` -- `cancel_reservation`、`list_member_reservations_for_counter`；repository 加「條件式 cancel」「櫃台清單」；兩個錯誤碼；`main.py` 匯入並註冊 counter 路由（現有 `counter_members_tickets_router` 同 prefix，另名匯入）。
- `backend/app/platform/permissions.py` -- 不改。`backend/tests/integration/test_permission_matrix.py` -- `EXPECTED_ROLES` 加 counter 清單；`SPLIT` 加 `POST /api/v1/reservations/{reservation_id}/cancel` 與 `GET /api/v1/payments/refund-preview`；`test_依身分分流` 補 refund-preview 的 `params`。
- `backend/tests/{unit,integration,concurrency}/` -- 見 Tasks；並行範本 `tests/concurrency/test_payment_refund_race.py`；`pyproject.toml` markers 若需新增則登記。
- `frontend/src/features/booking/{bookingApi.ts,MyReservationsTab.tsx}`、新 `CancelReservationDialog.tsx`（會員端與櫃台共用，AlertDialog 範本 `ConfirmResetDialog.tsx`；Toast 範本 `VenueBookingPage.tsx`）。
- `frontend/src/features/members/{MemberCard.tsx,MemberLookupPage.tsx}`、新 `MemberReservationsSection.tsx`（仿 `MemberTicketsSection.tsx`；`can(me, "cancel_reservation_for_member")` 才顯示展開鈕）。
- `frontend/src/shared/errors.ts`、`frontend/src/api/schema.d.ts`（`gen:api` 產生）。
- `_bmad-output/implementation-artifacts/spec-3-1-付款帳本與-payablesource-協定.md`（Spec Change Log）、`deferred-work.md`（W2、第 145／577 行條目註記）。

## Tasks & Acceptance

**Execution:**
- [x] `domain/refund.py` + `tests/unit/test_reservation_refund.py` -- 純函式與邊界（23:59:59、00:00:00、`days_before=2`、時區轉換）-- AC 11
- [x] `payments/{source,schemas,service,router}.py`、`booking/payable.py`、`access/payable.py`、三處 FakeSource -- 協定新增與 refund-preview 端點 -- AC 9
- [x] `booking/{errors,repository,service,router,schemas}.py`、`main.py` -- 取消、櫃台清單端點 -- AC 1–8、10
- [x] `tests/integration/test_reservation_cancel.py`（新）、`test_permission_matrix.py` -- 11 條 AC 各至少一測；矩陣 3 個端點
- [x] `tests/concurrency/test_reservation_cancel_race.py`（新）-- (a) 同一筆 `confirmed` 被多執行緒同時取消：恰一成功、恰一筆退款列；(b) 同一筆 `pending_payment` 同時付款與取消（FixedClock 在全額期限內）：不死結、最終 `cancelled`、付款合計 − 退款合計 = 0；Barrier、加大連線池、報告表
- [x] 變異驗證（每次驗證後都還原並確認還原後通過）-- (1) 拿掉取消流程的鎖，照實回報是否失敗；若沒失敗，(2) 再拿掉「只在狀態仍為 `confirmed`／`pending_payment` 時才更新」的條件，確認測試失敗；(3) 鎖順序改為 venue → member，死結不一定每次發生，比照 5.11 重複跑約 20 回並回報結果
- [x] 前端 `bookingApi.ts`、`CancelReservationDialog.tsx`、`MyReservationsTab.tsx`、`MemberReservationsSection.tsx`、`MemberCard.tsx`、`errors.ts` + vitest -- 會員端：僅 `pending_payment`／`confirmed` 列顯示「取消預約：‹場地› ‹MM/DD› ‹時段›」；對話開啟先呼叫 refund-preview，後果行用 EXPERIENCE 四式句式；後端拒絕時對話保持開啟、`role="alert"` 就地顯示；成功顯示 Toast「已取消預約」並使 `["reservations","me"]`（含首頁待繳費區）、`["payments"]`、`["booking","slots"]`、`["member-reservations", memberNo]` 失效；收到 `RESERVATION_NOT_CANCELLABLE`／`CANCEL_AFTER_START` 時重新查詢。櫃台：「代取消預約」展開鈕（`aria-expanded`／`aria-controls`），載入用 Skeleton、失敗「預約清單載入失敗」＋「重試」、空「這位會員目前沒有可取消的預約」；`cancellable=false` 的鈕用 `aria-disabled="true"`＋`aria-describedby` 說明（`in_use` 顯示「使用中的預約無法取消」，其餘「已開始，無法取消」）；成功後焦點移到卡片標題
- [x] `npm run gen:api` → `git add frontend/src/api/schema.d.ts` → `npm run check:api`，確認結束碼 0
- [x] `spec-3-1`、`deferred-work.md` -- 記錄協定變更與 W2 已處理
- [x] 完整重跑 `docker compose exec api pytest -q` 與 `docker compose exec web npm test`，回報通過與失敗數

**Acceptance Criteria（對應 epics 11 條）：**
- AC1 全額：使用日 11/07 的 `confirmed`（實付 200），NOW=11/06 23:59:59 取消 → 退款 200、`cancelled`／`member_cancelled`，時段可被他人預約
- AC2 NOW=11/07 00:00:00 取消 → 成功、無退款列
- AC3 NOW ≥ 開始時間 → 422 `CANCEL_AFTER_START`、狀態不變
- AC4 `pending_payment` 取消 → 無退款、無 `payment` 變動、時段立即釋出
- AC5 `in_use`／`completed`／`no_show`／`cancelled` → 422 `RESERVATION_NOT_CANCELLABLE`
- AC6 員工代取消有退款者 → `staff_cancelled`、退款列 `staff_id`＝員工
- AC7 會員 A 取消 B 的 → 404；教練／營運主管／系統管理員 403；訪客 401，皆不回資料
- AC8 取消後另一會員立即預約同時段 → 成功
- AC9 refund-preview（另：`source_type=member_ticket` 回 400、無權者先 403；`GET /reservations/me` 帶 `cancellable`）：NOW=11/06 23:59:59 回 200、11/07 00:00:00 回 0、`pending_payment` 回 0，預約狀態與 `payment` 皆無變動；會員取他人 404；員工用 `cancel_reservation_for_member`；其他角色 403、訪客 401
- AC10 `GET /counter/members/M000001/reservations` 只回該會員未來與進行中預約；無 `cancel_reservation_for_member` 者 403
- AC11 單元：`reservation_refund` 前一天 23:59:59 全額、當天 00:00:00 為 0（另測 `days_before=2`）
- 完整後端與前端測試全數通過；`test_permission_matrix`、`test_no_direct_time_calls`、`test_payment_guard`、migration 往返不受影響

## Implementation Notes

- 2026-11-16 直接實作（未派子代理；審查由人另跑 `/bmad-code-review`）。完整 `pytest -q`：1394 通過、1 失敗（`test_payment_query` 的路由清單守門測試沒有列新端點）；補上 `refund-preview` 後該檔 29 項全過（未再重跑整套）。前端 `npm test`：44 檔 439 項全過；`gen:api`→`git add`→`check:api` 結束碼 0。
- 偏離／補充：`reservation_refund(amount, use_date, now, days_before)` 多一個參數；`get_reservation` 的 SELECT 加 `use_date`；`check_cancellable`／`is_cancellable` 放在 `domain/reservation_rules.py`，取消、試算、兩個清單共用；`cancel_refund` 在 `booking/payable.py`。退款相關錯誤碼 `NO_PAYMENT_TO_REFUND`／`REFUND_EXCEEDS_PAYMENT` 前端也補了中文。
- 測試踩雷：`rule_parameter` 不會被 truncate，改規則參數的測試必須在 finally 還原。
- 變異驗證：(1) 只拿掉取消流程三道鎖：(a) 仍通過（`cancel_by_request` 的狀態條件與 `refund` 上限擋住）、(b) 失敗；(2) 再拿掉狀態條件：(a)(b) 皆失敗（(a) 得 `REFUND_EXCEEDS_PAYMENT` 而非 `RESERVATION_NOT_CANCELLABLE`）；(3) 鎖順序改 venue → member：20 回全失敗（`DeadlockDetected`）。每次皆還原，還原後 (a)(b) 通過，並重跑 20 回全過。
- `GET /payments/refund-preview?source_type=member_ticket` 回 400，`MemberTicketSource.refund_preview` 保留 `NotImplementedError`（6.3）。

## Spec Change Log

## Review Triage Log

## Design Notes

- **為何 `refund_preview` 放在 `PayableSource`**：`payments` 不得 import booking，而試算要讀預約的使用日與金額；6.3 的票券試算以同一協定接上，不必再改端點。
- **preview 對不可取消者也拋錯**：與取消共用判定函式，對話開啟時若狀態已變，就地顯示 `RESERVATION_NOT_CANCELLABLE`／`CANCEL_AFTER_START`，執行鈕停用。
- **全額退款期限**：`refund_deadline` ＝ 使用日往前 `days_before − 1` 天的台北 00:00。`days_before=1` → 使用日 00:00；`days_before=2` → 前一天 00:00。
- **櫃台清單排除已逾期但尚未被排程取消的待繳費**（`payment_deadline ≤ NOW`），與惰性逾期（AD-5）一致。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全數通過（api 容器不可是 demo 模式）
- `docker compose exec api pytest -q tests/concurrency/test_reservation_cancel_race.py` -- expected: 通過並印出報告表
- `docker compose exec web npm test` -- expected: 全數通過
- `docker compose exec web npm run gen:api`，`git add frontend/src/api/schema.d.ts`，`npm run check:api`（主機 `frontend/`）-- expected: 結束碼 0

### Review Findings

（code review 2026-11-16；基準 commit 93d7dda）

- [x] [Review][Decision] 已過繳費期限但排程尚未取消的待繳費預約 — 人決定選 B：`check_cancellable` 加入 `payment_deadline`（now ≥ 期限即不可取消，與付款一致），取消與試算回 422 `RESERVATION_NOT_CANCELLABLE`，兩個清單的 `cancellable` 為 false；會員端停用鈕說明「已超過繳費期限，系統將自動取消」。已修並補測試與變異驗證。
- [x] [Review][Patch] 試算洩漏他人預約狀態（AC9）[`booking/payable.py` `refund_preview`] — `PayableSource.refund_preview` 改收 `payer`，會員查他人一律 404 且先於取消資格判斷；補 4 種狀態的測試並做變異驗證。
- [x] [Review][Patch] 缺「員工取消待繳費預約」測試 [`tests/integration/test_reservation_cancel.py`] — 已補，變異驗證（員工原因固定 `member_cancelled`）會失敗。
- [x] [Review][Patch] 缺快取失效測試 [`CancelReservation.test.tsx`、`MemberReservationsSection.test.tsx`] — 已補，逐行拿掉 `["payments"]`、`["booking","slots"]`、櫃台 key 皆會失敗。
- [x] [Review][Patch] 待繳費預約的取消對話標「實付金額」[`CancelReservationDialog.tsx`] — 待繳費改標「應付金額」；已補測試與變異驗證。
- [x] [Review][Defer] 員工取消無退款列時不留取消者 — deferred: NFR-8 只要求退款列記 `staff_id`；若需取消稽核，要加欄位與 migration（見 deferred-work.md）。
- [x] [Review][Defer] 可退金額用 `amount_payable`、不讀帳本淨額 — deferred: 目前不變式成立；標給 Story 6.4 重看（見 deferred-work.md）。

#### Rejected

- 鎖順序有死結風險／停用場地取消不了（false）：取消、付款、點交、逾時排程、建立預約皆 member → venue → reservation；`get_venue` 不看場地狀態。
- 會員端 `in_use` 提示寫死（false）：會員端取消鈕只對待繳費、已確認的列顯示，`in_use` 到不了。
- 重開對話殘留舊錯誤（false）：對話關閉時 `target` 變 null，effect 會重設。
- 時間用 `slice(11,16)`（false）：`TaipeiDatetime` 一律輸出 +08:00 格式。
- 會員端對話框沒有前端測試（false）：`CancelReservation.test.tsx` 已有案例。
- 櫃台清單出現已開始的已確認預約（false）：設計如此，`cancellable=false` 並說明。
- Toast 不顯示退款金額、員工取消不通知會員（low）：spec 指定文案「已取消預約」；通知已明確排除。
- `CANCEL_AFTER_START` 前後端訊息不同（low）：前端依 `code`，使用者看不到後端訊息。
- `NO_PAYMENT_TO_REFUND` 缺訊息測試、`days_before` 無下限檢查、金額 0 的預約顯示「超過期限」（low）：不太會遇到，修法要加防護。
- 取消失敗後確認鈕仍可再按（low）：再按只得到同一個 422，無害。
- 重複的 `require_*` dependency／前端元件（low）：純重構。
- 測試寫死 7 到 16 點、並行測試為機率性（low）：沿用 5.11 既有做法，變異驗證已證實抓得到。
- spec 狀態與 Change Log 未更新、最後未重跑完整 pytest（low）：修法是改 spec；完整測試已於本次 review 修完後重跑。
