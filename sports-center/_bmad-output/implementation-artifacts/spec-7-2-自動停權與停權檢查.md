---
title: '7-2 自動停權與停權檢查'
type: 'feature'
created: '2026-11-17'
baseline_commit: 'a22b7c6'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/deferred-work.md'
  - '{project-root}/_bmad-output/implementation-artifacts/epic-7-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 7.1 已會記點，但 `_evaluate_suspension` 是空函式：點數再多也不會停權，預約也沒有停權檢查；`points`、`active_suspension` 這類派生值不存在，通知的 `total_points` 只是「未撤銷筆數」。

**Approach:** compliance 新增點數與停權的查詢與 `assert_not_suspended`（皆走 `public.py`），`record_violation` 在會員鎖內判斷門檻並建立停權、發 `suspension_started`；booking 建立預約接上檢查 ③。不新增 migration、不新增端點。

## Boundaries & Constraints

**Always:**
- **D1 點數用時間點**：`points(member_id)`＝未撤銷、且 `created_at` 大於「最近一次未取消停權的 `created_at`」的違規筆數；沒有停權過則計全部。**不可用 `start_date` 比較**（觸發停權的違規同日，會被算進去，停權一開始就變 1 點）。觸發的違規與停權同交易、`created_at` 都是 `uow.now`，用「大於」剛好排除。已知例外：同一會員兩筆預約在同一 tick 被判未到場，第二筆 `created_at` 與停權相同，少算 1 點；罕見，不處理，寫進 deferred-work。
- **D2 防重複停權**：`record_violation` 內先 `identity.lock_member`（與呼叫端重複鎖無妨），鎖內判斷「目前是否停權中」，不是才 INSERT `suspension`。不加 EXCLUDE 約束；`created_at` 由程式傳 `uow.now`。W1 條目註明處理方式。
- **D3 通知**：`violation_recorded` 的 `total_points` 改為 `points(member_id)`；觸發停權的那則仍顯示累計 3 點，接著再發 `suspension_started`（`end_date` 傳 `date`，payload 依 spec-2-9）。點數算法只寫一份，7.3、7.4 沿用。
- **D4 停權中**：
  - 擋：建立預約（4.5 檢查順序 ③）。`assert_not_suspended` 放 compliance `public.py` 供 8.3、8.4；deferred-work 記一條給 8.3、8.4（報名與加入候補要呼叫它，並補 AC2 報名部分測試）。
  - 不擋，各補一個「停權中仍可執行」的測試：刷卡入場、取消既有預約、點交停權前已確認的預約（依 AC6）、付款停權前建立的待繳費預約（依 AC6）、讀 `GET /notifications/me`、購買票券（R7 只限制預約與報名）。deferred-work 第 238、419 行註明此決定。
- **D5 前端**：預約按鈕不停用；按下後依 `SUSPENDED` 顯示「您目前被停權至 ‹結束日›，期間無法預約與報名」，結束日完整年份（`2026/12/16`），建議行「停權期間仍可入場與取消既有預約；停權期滿後即可再預約與報名。」。在 `messageForError` 依 `details.end_date` 組訊息（比照 `DAILY_CAP_EXCEEDED`），`ERROR_MESSAGES`、`ERROR_SUGGESTIONS` 補齊並補前端測試。
- `active_suspension(uow, member_id, today)`：`start_date ≤ today ≤ end_date` 且未取消；`today` 一律 `taipei_date(uow.now)`；期滿自動解除，不靠排程。
- 停權日期：`start_date`＝今天，`end_date`＝今天＋`suspension_days`−1（結束日含當天，與票券到期日算法一致）。門檻、天數讀 `RuleParams`，不寫死。
- 停權中再被記點：違規與通知照常，不延長、不新增停權列。
- `assert_not_suspended` 拋 422 `SUSPENDED`，`details.end_date`（ISO 日期字串）；登記於 `compliance/errors.py`，並在 `main.py` 匯入。
- 預約檢查順序：`check_slot_rules` 拆成兩段（②；④⑤），③ 夾在中間；原 ②④⑤ 行為不變，`check_slot_rules` 保留為兩段的組合供既有單元測試使用。
- 依賴方向 booking → compliance → identity；compliance 不引用 booking、access、venues、payments。時間只經 `uow.now`；鎖順序 member → venue → 其他列（建立預約已先鎖 member，鎖內讀即可）。

**Never:**
- 違規查詢與撤銷（7.3；撤銷後是否取消停權也屬 7.3）、個人頁與卡片顯示點數與停權（7.4）、課程報名的停權檢查（Epic 8）。
- 新增 migration（若認為需要先停下問人）、新增權限鍵、新增套件；改 Epic 1 程式；commit；派審查子代理。
- 不用 `start_date` 或 `<=`／`>=` 近似點數歸零；不在持有 venue 鎖時再鎖 member。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 觸發停權 | 已有 2 點，再記 1 點（今天 11/20） | 停權 `start`＝11/20、`end`＝12/19；`total_points`＝3；另發 `suspension_started`；之後 `points`＝0 | N/A |
| 停權中記點 | 已停權，再記 3 點 | 違規 3 筆、通知照發；停權仍 1 列、`end_date` 不變 | N/A |
| 停權中預約 | 停權至 12/19，預約 | 422 `SUSPENDED`，`details.end_date`＝`2026-12-19` | 無新列 |
| 結束日當天／隔天 | 12/19 預約／12/20 預約 | 12/19 仍 `SUSPENDED`；12/20 成功 | N/A |
| 期滿後再達門檻 | 12/20 後再累積 3 點 | 開新停權（共 2 列） | N/A |
| 檢查順序 | 停權且同時：場地關閉／不整點／窗口外／已開始／超每日上限 | 場地關閉→`VENUE_CLOSED`；不整點→`INVALID_SLOT`；窗口外、已開始、超上限→`SUSPENDED` | 第一個失敗者決定 |
| 並行達門檻 | 兩請求同時使同一會員達 3 點 | 恰 1 列停權 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/compliance/service.py`、`repository.py`、`public.py` -- 現有 `record_violation`、`_evaluate_suspension`（空）、`count_active_violations`（改為 `points`）；新增停權查詢／INSERT、`active_suspension`、`assert_not_suspended`。
- `backend/app/modules/compliance/errors.py`（新增）、`backend/app/main.py` -- 登記 `SUSPENDED` 並匯入。
- `backend/app/domain/reservation_rules.py:20` -- `check_slot_rules` 拆成 ②、④⑤ 兩段純函式，原函式組合兩者。
- `backend/app/modules/booking/service.py:169` -- `create_reservation` 的 ③ 註解處，改呼叫兩段與 `compliance.assert_not_suspended(uow, member_id, today)`；**不改** 其他檢查。
- `backend/app/modules/identity/public.py:lock_member` -- 鎖會員列。
- `frontend/src/shared/errors.ts`（`ERROR_MESSAGES`、`messageForError`、`ERROR_SUGGESTIONS`）、`errors.test.ts` -- 補 `SUSPENDED`；`VenueBookingPage.tsx:126` 已走 `messageForError`，預期不需改。
- `backend/tests/integration/test_no_show.py`、`test_reservation_expiry.py`（`env`、`seed_reservation` 範本）、`tests/concurrency/test_no_show_race.py`（並行與鎖測試範本）。
- `_bmad-output/implementation-artifacts/deferred-work.md` -- 第 226（通知規則，僅確認）、238、419、636 行與新條目。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/compliance/{repository,service,public}.py`、`errors.py`、`app/main.py` -- `points`、`active_suspension`、`assert_not_suspended`、鎖內判斷建立停權、`suspension_started` 通知、`total_points` 改用 `points`、註冊 `SUSPENDED` -- D1～D3
- [x] `backend/app/domain/reservation_rules.py`、`booking/service.py` -- 拆兩段、接 ③ -- 檢查順序
- [x] `backend/tests/unit/test_reservation_rules.py` -- 補拆分後兩段的單元測試 -- 行為不變
- [x] `backend/tests/integration/test_suspension.py` -- AC1～AC7、D1 邊界、D3 通知、D4 六個「仍可執行」、檢查順序 -- 逐條對應
- [x] `backend/tests/concurrency/test_suspension_race.py` -- AC8 並行＋確定性鎖測試（另一條連線佔住會員列，建立停權流程須被擋住；等待設逾時，佔鎖連線 try/finally rollback）-- 照 `test_no_show_race.py`
- [x] `frontend/src/shared/errors.ts`、`errors.test.ts`（必要時 `VenueBookingPage.test.tsx`）-- D5
- [x] `deferred-work.md` -- 第 238、419 行註明決定；W1（第 636 行）註明處理方式；新增 D1 已知例外、給 8.3／8.4 的條目 -- 交接
- [x] 變異驗證（不留在程式裡）-- 拿掉會員鎖、拿掉「目前是否停權中」判斷、點數改用 `start_date` 比較、「大於」改「大於等於」、`end_date` 少減 1；各自對應測試失敗，還原後通過，結果寫進回報

**Acceptance Criteria（與 epics 7.2 的 8 組一一對應；人的決定 D1～D5 另編）：**
- AC1 Given 會員已有 2 點，when 再被 `record_violation` 記 1 點，then 建立停權（`start_date`＝今天、`end_date`＝今天＋天數−1），`suspension_started` 通知含結束日，且點數歸零（只計停權開始後）
- AC2 Given 停權中的會員，when 預約場地（報名課程與候補由 Epic 8 接 `assert_not_suspended`），then 422 `SUSPENDED`，details 含結束日
- AC3 Given 停權中的會員，when 刷卡入場、取消既有預約（報名取消屬 Epic 8），then 皆可正常執行
- AC4 Given 停權中再被記點，when `record_violation`，then 違規照常建立，但不延長停權、不新增停權列
- AC5 Given 停權結束日的隔天（Clock 快轉），when 會員預約，then 成功（不靠排程）；此時若再被記點使點數達 3，開始新的停權
- AC6 Given 停權前已建立的 `confirmed` 預約（與已報名，報名屬 Epic 8），when 停權開始，then 維持有效，不被取消
- AC7 Given 門檻改為 2 點（`RuleParams`，測試於 finally 還原），when 記第 2 點，then 即停權，程式未改動
- AC8 Given 兩個請求同時使該會員達 3 點，when 並行執行，then 只產生一筆停權

## Implementation Notes

- 新增：`compliance/errors.py`、`tests/integration/test_suspension.py`（24 個）、`tests/concurrency/test_suspension_race.py`（2 個）。修改：`compliance/{repository,service,public}.py`、`reservation_rules.py`（`check_slot_format`、`check_slot_timing`，`check_slot_rules` 保留為組合）、`booking/service.py`（③）、`main.py`、`frontend/src/shared/errors.ts`、`deferred-work.md`、`sprint-status.yaml`。
- **改了 7.1 的測試**：`test_no_show.py::test_停權判定占位不拋錯_且不建立停權` 斷言「4 點也不停權」，7.2 起不成立，改為「達門檻會停權、停權中再記點不新增停權列」。
- 「仍可執行」的入場與購票測試放在各自 `env` 所在的 `test_entry_scan.py`、`test_member_ticket_purchase.py`；其餘在 `test_suspension.py`。
- 鎖測試用 `FOR NO KEY UPDATE` 占住會員列：只擋 `lock_member` 的 `FOR UPDATE`，不擋違規插入的外鍵檢查（`FOR KEY SHARE`），否則拿掉 `lock_member` 時流程仍會被外鍵擋住、測不出差異。
- 沒有新增 migration、端點、權限鍵、套件；`gen:api` 產生的 `schema.d.ts` 與已提交版本內容相同，`check:api` 通過。
- 驗證：後端 1558 通過 0 失敗；前端 470 通過 0 失敗。變異驗證五項皆使對應測試失敗、還原後通過（結果見完成回報）。

## Design Notes

- **epics 7.2 AC 實為 8 組**（已逐組數過）；AC2、AC3、AC6 含課程報名的部分，7.2 只能測預約，報名部分留給 8.3、8.4（deferred-work 條目）。
- **我（AI）自行決定、請核對：**
  1. 停權查詢取「最近一次未取消停權」＝`ORDER BY created_at DESC, id DESC LIMIT 1`；「目前是否停權中」＝存在 `cancelled = false AND start_date ≤ 今天 ≤ end_date` 的列。
  2. 停權期滿後、沒有新違規前不會自動再停權：`points` 在停權期間累積的違規（例如停權中又被記 3 點）仍計入，期滿後下一次記點時 `points ≥ 門檻` 即開新停權（符合 AC5「再被記點使點數達 3」）。
  3. `SUSPENDED` 的 `details.end_date` 為 `YYYY-MM-DD`；前端轉成 `YYYY/MM/DD`，格式不符時退回 `ERROR_MESSAGES.SUSPENDED` 的固定文案（不含結束日）。
  4. `record_violation` 忽略 `lock_member` 的回傳值（會員不存在由 `violation` 外鍵擋下，與 7.1 一致）。
  5. 不改 `schema.d.ts`（無端點變動）；仍跑 `check:api` 確認。
- 因為 D1 的「大於」依賴 `uow.now` 嚴格遞增，測試記點時須讓 Clock 前進（`FixedClock` 至少差 1 秒）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過（回報通過／失敗數）
- `docker compose exec web npm test` -- expected: 全部通過（回報通過／失敗數）
- `npm run check:api`（主機 `frontend/`，必要時先 `gen:api` 並 `git add` schema.d.ts）-- expected: 無差異
- 五項變異驗證 -- expected: 拿掉保護後對應測試失敗，還原後通過

### Review Findings

（code review，2026-11-17；基準 a22b7c6；四層審查：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

- [x] [Review][Patch] `record_violation` 違規 created_at 用參數 `now`、停權 created_at 用 `uow.now`，點數歸零靠兩者相同：開頭檢查 `now != uow.now` 就拋 ValueError，docstring 寫明規定 [backend/app/modules/compliance/service.py]
- [x] [Review][Patch] 補「`now` ≠ `uow.now` 拋錯且不寫入違規」測試；變異驗證：把檢查改成 `if False` 後測試失敗（DID NOT RAISE），還原後通過 [backend/tests/integration/test_suspension.py]
- [x] [Review][Defer] 同一 tick 多筆違規少算點數（實際情境補充，建議 7.3 改以違規 id 為基準）、規則參數範圍檢查（給 Epic 9，與 6.3 punch_card_fee_rate 同處）、停權重疊時判定不一致、`active_suspension` 回傳型別、停權檢查測試缺口、`record_violation` 鎖順序約定 — 已寫入 deferred-work.md
- 已駁回：`err.details` 缺漏（ApiError 預設 `{}`，有測試）、櫃台代預約（無建立入口）、`lock_member` 回傳值（呼叫端已鎖、有外鍵）、停權期間違規期滿仍計入（已同意）、補 OUTSIDE_OPENING_HOURS 等單元測試、race 測試 helper 整潔、deferred-work 格式、變異驗證結果未入 diff（屬 spec 文件）
