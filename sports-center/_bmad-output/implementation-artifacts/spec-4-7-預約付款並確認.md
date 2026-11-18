---
title: 'Story 4.7 預約付款並確認'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: '287ee432c285d7b6b5fbe48d078e4ea9c18bfae9'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 預約建立後停在 `pending_payment`，沒有任何路徑能付款並確認；場地預約也還不是 `PayableSource`。

**Approach:** booking 實作 `PayableSource(source_type=reservation)`，在 `create_app` 註冊；沿用 Story 3.2 的 `POST /payments`／`PaymentPage`，不新增 API 路由。預約成功卡加「立即付款」。依 `epics.md` Story 4.7。

## Boundaries & Constraints

**Always:**
- `prepare`（唯讀語意）：取預約→會員本人才可（他人 404，且不鎖他人的列）→依序鎖 member → venue → reservation（FOR UPDATE，**鎖順序不可顛倒**，見 deferred-work 與 4.6）→重驗狀態。金額取列上 `amount_payable`，`item_name`＝「場地名 MM/DD HH:MM–HH:MM」（台北時間）。
- 狀態判定：`confirmed`／`in_use`／`completed`／`no_show`→`ALREADY_PAID`（409，符合 3.2 待辦：已付款來源的 prepare 拋 ALREADY_PAID）；`cancelled`→`RESERVATION_NOT_PAYABLE`（422）；`pending_payment` 且 `now >= payment_deadline`→`PAYMENT_DEADLINE_PASSED`（422，剛好等於期限即逾期）。查無→404。
- `apply_paid`：鎖內以 `UPDATE … WHERE status='pending_payment' AND payment_deadline > now` 改 `confirmed`，回傳預約 id；0 列則重驗後拋對應錯誤。付款失敗（outcome=failure）不改任何資料。
- 錯誤碼於 `booking/errors.py` 註冊；前端 `shared/errors.ts` 補中文：`PAYMENT_DEADLINE_PASSED`＝「已超過繳費期限，無法付款」（不聲稱已取消）、`RESERVATION_NOT_PAYABLE`。
- 時間只用 `uow.now`；`payments` 不得 import `booking`（守門測試）。
- 前端：成功卡加「立即付款」連結 → `/pay?source_type=reservation&target={id}&return_to=…`；已逾期（以 server_now 校正的剩餘時間）改顯示「已超過繳費期限，無法付款」並隱藏鈕。`PaymentPage` 對預約付款成功多顯示「預約已確認」。

**Never:**
- 不新增權限鍵、路由、migration；不改 Epic 1 程式、`payments` 的 `pay`／`pay_online` 邏輯；不做 4.8 排程取消、4.10 預約紀錄頁、櫃台代付路由；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 期限前付款 | 本人 pending，NOW 09:59 < 期限 10:00 | `confirmed`；`payment` 一列（金額＝`amount_payable`、`source_type=reservation`、`source_id`＝預約 id） | N/A |
| 剛好到期 | NOW＝期限 | 422 `PAYMENT_DEADLINE_PASSED`；無 `payment`；維持 pending | 回滾 |
| 付款失敗 | outcome=failure | 無 `payment`，維持 pending，可再付 | N/A |
| 已確認再付 | confirmed | 409 `ALREADY_PAID` | 無新列 |
| 已取消 | cancelled | 422 `RESERVATION_NOT_PAYABLE` | 無新列 |
| 他人預約 | 會員 B 付 A 的 | 404 | N/A |
| 折扣事後調整 | 建立後改折扣 | 仍收建立時 `amount_payable` | N/A |

## Open Questions

（無）

</frozen-after-approval>

## Code Map

- `backend/app/modules/payments/source.py` -- `PayableSource`／`Prepared`／`register_source`；不改。
- `backend/app/modules/payments/service.py` -- `pay`（先 `prepare` 再 `apply_paid`，同 savepoint）、`pay_online`（冪等、failure 只 `prepare`）；不改。`_replay` 對已付款來源的 `prepare` 拋錯會讓 item_name 為空字串（3.2 既知，轉記 deferred）。
- `backend/app/modules/booking/payable.py`（新）-- `ReservationSource`；依賴 `identity.public.lock_member`、`venues.public.get_venue(for_update=True)`；SQL 放 `repository.py`（新增 `get_reservation`、`lock_reservation`、`confirm_reservation`）。
- `backend/app/modules/booking/errors.py` -- 加兩個錯誤碼。
- `backend/app/main.py` -- `create_app` 內 `register_source("reservation", ReservationSource())`（測試會 `unregister` 再註冊 FakeSource，故不放 import 期）。
- `frontend/src/features/booking/VenueBookingPage.tsx` -- 成功卡（`done`）加連結；`features/payments/PaymentPage.tsx` -- 預約成功文案；`shared/errors.ts` -- 訊息與建議行。
- 測試參考：`tests/integration/test_reservations.py`（env fixture、FixedClock）、`test_payment_api.py`、`tests/concurrency/test_payment_race.py`、`tests/unit/test_payment_guard.py`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/booking/repository.py` -- 新增三個 SQL 函式 -- 無 commit
- [x] `backend/app/modules/booking/payable.py`、`errors.py`、`app/main.py` -- 來源實作、錯誤碼、啟動註冊
- [x] `backend/tests/integration/test_reservation_payment.py` -- 依 I/O 矩陣，經 `POST /payments`；含 DB 狀態、`payment` 列、他人 404、preview 唯讀
- [x] `backend/tests/concurrency/test_reservation_payment_race.py` -- 同預約並行付款（不同 key）恰一成功、另一 `ALREADY_PAID`；同會員並行「付款＋新預約」皆成功、無死結（鎖順序）
- [x] `frontend`：成功卡、`PaymentPage`、`errors.ts` 及對應測試（`VenueBookingPage.test.tsx`、`PaymentPage.test.tsx`、`errors.test.ts`）
- [x] `_bmad-output/implementation-artifacts/sprint-status.yaml` -- 4-7 改 `review`；`deferred-work.md` 補：4.10 完成後付款返回改指預約分頁；replay item_name

**Acceptance Criteria:**
- Given 預約付款成功，when 查 DB，then `payment` 與預約狀態在同一交易（失敗不留半套）
- Given API 型別未變，when `npm run check:api`，then 無差異
- Given 全套後端／前端測試，when 執行，then 全綠

## Implementation Notes

## Spec Change Log

- 2026-11-14（code review，人決定保留）：新增 `payments/source.py` 的 `register_source_if_absent`，`main.py` 的 `create_app` 改用它而非 `register_source`。原因：test_payment_api.py 在 create_app 前就註冊 FakeSource，直接 register_source 會覆蓋它。

## Review Triage Log

## Design Notes

- 付款返回位置：預約列表（4.10）尚不存在，暫以 `return_to=/m/records?tab=payments`，4.10 再改指預約分頁（已列 deferred）。
- 鎖 venue 的理由：與 `create_reservation` 的惰性取消（鎖 venue 後改 reservation）序列化，避免付款與惰性取消同列競爭；順序固定 member → venue → reservation。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠
- `npm run check:api`（在 `frontend/`） -- expected: 無差異

## Implementation Notes（補）

- 後端：`booking/payable.py`（`ReservationSource`）、`repository.py` 三個 SQL 函式、`errors.py` 兩個錯誤碼、`main.py` 於 `create_app` 註冊。`apply_paid` 在 savepoint 內重鎖並重驗，`UPDATE … AND payment_deadline > now` 為最後防線。
- 前端：成功卡「立即付款」（逾期改顯示「已超過繳費期限，無法付款」）、`PaymentPage` 顯示「預約已確認」、`errors.ts` 訊息與建議行。
- 測試：整合 8 項、並行 2 項、前端 3 組新增；前端 305 全綠。後端單元／整合測試需在無 `APP_ENV=demo` 的環境跑（容器預設 demo 會讓設定類測試失敗，與本 Story 無關）。
- 無 migration、API 型別未變。未 commit；獨立 `bmad-code-review` 尚待進行（同 4.5／4.6 慣例，本次未在 session 內啟動審查子代理）。

### Review Findings

（code review 2026-11-14；層：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor；全部層皆完成）

- [x] [Review][Decision] （已決：保留並補記 Spec Change Log）`register_source_if_absent` 偏離 spec 的「`payments/source.py` 不改」與「`create_app` 內 `register_source`」 — `main.py` 改用新增的 `setdefault` 版本，Spec Change Log 無記載。選項：(A) 保留並補記 Spec Change Log；(B) 還原 `source.py`，`main.py` 改回 `register_source`（測試皆於 app 建立後才 `register_source` 覆蓋，不受影響）。[backend/app/modules/payments/source.py:29、backend/app/main.py:55]
- [x] [Review][Patch] （已套用：`git rm --cached`＋.gitignore 加 `~$*`）Word 鎖檔 `docs/~$B文件修正.docx`（162 bytes）被誤提交 — 應 `git rm --cached` 移出索引，並考慮於 .gitignore 加 `~$*`。[docs/~$B文件修正.docx]
- [x] [Review][Patch] （已套用：`test_已使用或完成的預約再付_409`，3 參數化）補整合測試：`in_use`／`completed`／`no_show` 預約付款應回 `ALREADY_PAID`（目前只測 `confirmed`）。[backend/tests/integration/test_reservation_payment.py]
- [x] [Review][Defer] （已驗證：`env -u APP_ENV -u ENABLE_DEV_TOOLS pytest -q` 942 通過、6 skipped；`check:api` 僅換行字元差異）後端「全綠」與 `check:api` 無差異未見驗證證據 — deferred: 需在無 `APP_ENV=demo` 環境跑 `docker compose exec api pytest -q` 與 `npm run check:api`；結果出來才能判定（若失敗則為 high/medium）。
- [x] [Review][Defer] Story 4.10 須補「待繳費列的前往付款／逾期訊息」尚未寫入 epics.md／sprint 規格 — deferred: 修正需改 epics.md（規格檔），目前僅在 deferred-work，4.10 開工前必須讀到。

#### Rejected

- `apply_refunded` 拋 `NotImplementedError` 會 500（edge-case）：false — 目前全專案無任何呼叫端（`payments.service.refund` 自身也是 `NotImplementedError`，屬 Story 6.1）。
- 非會員／其他 payer kind 繞過本人檢查（blind、edge、auditor、verification-gap）：false — `payments.service.pay` 對 `online_sim` 以 `ensure_self` 擋，`counter` 僅限 `staff`；Principal 只有 member／staff，櫃台代付路由本 Story 明列不做。
- 付款與預約未同交易缺測（verification-gap、blind）：false — `pay` 以 savepoint 包 `apply_paid` ＋ 帳本寫入，Story 3.2 `test_payment_ledger.py` 的 `WritingSource` 已涵蓋回滾。
- `payment_deadline` 為 NULL 報逾期：low — `pending_payment` 建立時必帶期限，現有資料到不了；修法需加分支。
- `apply_paid` UPDATE 0 列未重驗（auditor）：low — 同鎖同交易下不可達，固定拋 `RESERVATION_NOT_PAYABLE` 已安全。
- 成功卡逾期不會自動重繪（blind、edge）：low — 伺服器仍會以 `PAYMENT_DEADLINE_PASSED` 擋並顯示訊息，加 timer 為額外複雜度。
- `return_to` 指向 payments 分頁、回放 `item_name` 為空：已記錄於 deferred-work（Story 4.10），不重複。
- 回放不顯示「預約已確認」、錯誤建議措辭、雙次 `get_reservation`、他人預約「不鎖」無測試、staff payer 無測試、並行測試日期脆弱、`ALREADY_PAID` 以外之 SQL 防線無測試：low — 無具體傷害或屬 Story 範圍外，修法為額外護欄。
- spec 檔雜項（重複 Implementation Notes 標題、status 值）：修法為編輯受審 spec，不採用。
