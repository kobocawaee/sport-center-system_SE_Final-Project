---
title: 'Story 8.10 課程名額並行正確性（R8）'
type: 'feature'
created: '2026-11-19'
status: 'in-progress'
baseline_commit: '18e60c64d98c3c5bdf96bce2875cafd8c6c3b42b'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-8-課程點名.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 課程報名的名額、候補、取消、停課、點名各有鎖順序與唯一索引，但「100 人搶最後 1 個名額」等 NFR-1 情境沒有端到端並行測試，測試報告也沒有課程部分的成功／失敗／耗時數字。

**Approach:** 只新增 `backend/tests/concurrency/test_enrollment_concurrency.py`，仿 `test_reservation_race.py`（100 位會員各自登入、走完整 `POST /payments`、連線池 200、`Barrier` 同時放行），涵蓋 epics 8.10 五條 AC 與 deferred-work 指給 8.10 的並行情境；結束時印出各情境成功數、失敗數、耗時。

## Boundaries & Constraints

**Always:**
- 本張是純測試：不改任何 `backend/app`、前端、migration。若測試發現正式碼有 bug，停下來回報，由人決定是否修，不自行修。
- 全部標 `pytest.mark.concurrency` 與 `R8`；用 `app.state.engine` 換成 `pool_size=100, max_overflow=100` 的連線池（同 4.11）。不使用 `independent_connections`。
- 報告沿用 4.11 的 `_report`／`record`／fixture 結尾輸出作法（標題「【R8 課程並行測試報告】」），不新增報表檔、不新增套件。
- 每個情境結束都檢查全域不變量（AC5）：無場次占用數（`enrolled`／`pending_payment`／`attended`／`absent`）超過 `seat_limit`；同會員同場次無兩筆有效報名；`payment` 與 `enrolled` 報名一一對應、失敗者無付款列；全部回應無 5xx。
- 時間只經 `FixedClock`；測試資料以 SQL 種入（同 8.6 的 `fill`／`waiters`／`seed`），不經 UI。

**Never:**
- 不用到後面 Story 才有的東西：不碰 9.x 儀表板（滿班率）、不寫報表／文件 B～D 的內容、不加規則參數、不新增權限鍵。
- 不加新套件（需要新套件先問人）；不 commit、不 push。
- 不在課程報名路徑補「鎖課程列」（`deferred-work.md` 第 759 行的下架競態）：決定維持現狀，只用一個測試記錄「下架與報名並行：結果必為成功且報名有效，或 `COURSE_INACTIVE`，不超額、不 5xx」。
- 8.8 已涵蓋的「同一報名並行標缺席」「相反順序標同一批報名」不重寫。

## I/O & Edge-Case Matrix

| Scenario | State | Expected |
|----------|-------|----------|
| AC1 搶最後 1 名 | 名額 2、已 1 位 `enrolled`；100 位不同會員同時付款 | 恰 1 個 200 `paid`，99 個 409 `SESSION_FULL`；`enrolled` 共 2；新增 `payment` 恰 1 列；失敗者無 `enrollment`、無 `payment` |
| AC2 名額 1 | 名額 1、無人報名；100 位同時付款 | 恰 1 成功，其餘 `SESSION_FULL` |
| AC3 同人多 key | 同一會員 10 個不同 `Idempotency-Key` 同時付款 | 恰 1 筆有效報名與 1 筆付款，其餘 409 `ALREADY_ENROLLED`（或同 key 回放不適用） |
| AC4 取消 vs 新報名（嚴格） | 額滿（2 `enrolled`）＋1 候補（候補者距開始 > `waitlist_cutoff_hours`，否則不算有效候補）；其中 1 位取消的同時新會員付款 | 新會員必為 409 `SESSION_FULL`；候補被遞補為 `pending_payment`；占用數 ≤ 名額。epics 所列「新會員成功且候補不被遞補」在 8.6「空位保留給候補」（`is_full`＝占用＋有效候補 ≥ 名額）後不會發生，若出現代表 8.6 退化，照「發現 bug 停下來回報」處理 |
| 同時加入候補 | 額滿場次；N 位不同會員同時 `POST /sessions/{id}/waitlist` | 每人恰一筆 `waitlisted`，順位 1..N 無重複、無跳號（含 `enrolled_at` 同刻排序） |
| 同人連點候補 | 同一會員 10 次同時加入候補 | 恰 1 筆有效報名，其餘 409 `ALREADY_ENROLLED`（`uq_enrollment_active` 後備） |
| 重複取消 | 同一 `enrolled` 報名 10 個請求同時取消 | 恰 1 個 200，其餘 422 `ENROLLMENT_NOT_CANCELLABLE`；`refund` 恰 1 列（400） |
| 取消 vs 停課 | 同場次，會員取消與營運主管停課同時 | 無死結；每位 `enrolled` 恰退款一次；報名最終皆 `cancelled` |
| 點名 vs 取消 | 同一報名，教練標缺席與會員取消同時（窗口內） | 無死結；最終狀態為 `absent`（取消後點名 422，不記點）或 `cancelled`，違規數 ≤ 1，且與狀態一致 |
| 取消 vs 新候補 | 額滿＋1 候補；取消報名與新會員加入候補同時 | 無死結；候補順位無重複、不超額 |
| 課程 PATCH | 同課程兩個 PATCH（改教練）並行；PATCH 與新增場次並行 | 無死結、無 5xx；場次無教練／教室時段重疊（EXCLUDE 為最終防線，衝突者 409） |
| 下架 vs 報名 | 課程下架與會員報名同時 | 成功（報名有效）或 `COURSE_INACTIVE`，不超額 |

</frozen-after-approval>

## Code Map

- `backend/tests/concurrency/test_reservation_race.py` -- 照搬：`_report`／`record`／`env`（100 會員、連線池 200）／`login`／`blast`／`assert_no_5xx`。課程版會員表需含 `category`、帳號 `m0..m99@x.com`。
- `backend/tests/integration/test_courses.py` -- `make`、`add_session`、`body`、`client`（營運主管、教練登入）；staff 帳號種子在其 `env`，本檔需自己的 env 同時種入員工與 100 位會員（可於 4.11 的 env 基礎上加 staff 與教室，或呼叫 `test_courses.env` 後再補會員並換連線池）。
- `backend/tests/integration/test_enrollment.py` -- `NOW`、`START`、`pay`、`seed_enrollment`、`rows`、`setup`；`test_promote_waitlist.py` -- `fill`、`waiters`、`seed`、`st`、`notes`、`cancel`。
- `backend/tests/concurrency/test_promote_waitlist_race.py`、`test_roll_call_race.py` -- 鎖順序並行與 `ROUNDS` 迴圈寫法；教練點名走 `courses_service.roll_call`。
- `backend/app/modules/courses/{payable,service,repository}.py` -- 只讀，確認鎖順序 member → course_session → enrollment。
- `_bmad-output/implementation-artifacts/{deferred-work.md,sprint-status.yaml}` -- 標記指給 8.10 的條目已處理（見下）；`sprint-status` 改 `review`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/tests/concurrency/test_enrollment_concurrency.py` -- 新增 env／報告 fixture 與 AC1～AC5 情境 -- epics 8.10
- [x] 同檔 -- 補 deferred 情境：重複取消、取消 vs 停課、點名 vs 取消、取消 vs 新候補、課程 PATCH 並行、下架 vs 報名 -- 7.x／8.x 條目指給 8.10
- [x] `deferred-work.md` -- 於指向 8.10 的條目（約第 725、759、802、817、844 行，以及 8.4 code review 的「`join_waitlist` 併發」條目（約第 788 行））前加「Story 8.10 已處理」；新發現另記
- [x] `sprint-status.yaml` -- `8-10-課程名額並行正確性-r8` 改 `review`

**Acceptance Criteria:**
- Given 乾淨資料庫，when `docker compose exec api pytest tests/concurrency/test_enrollment_concurrency.py -q`，then 全綠且重跑 3 次結果一致，輸出含報告表。
- Given 全部測試，when 執行 `docker compose exec api pytest -q`，then 全綠、既有測試不受影響。

## Implementation Notes

- 直接實作（未派子代理，本環境未獲使用者明確授權）。`test_enrollment_concurrency.py` 共 14 個情境，連跑 3 次全綠。
- `payment` 為 append-only（DELETE 被觸發器擋下），回合間不清付款列，改以新報名 id 隔離；退款數以 `source_id IN (…)` 計。
- PATCH 並行情境需第三位教練（測試內以 SQL 新增 `c03`）才能做出「各自單獨可行、合起來衝突」；場次用 11-09 避開 `setup` 預設的 11-08 韻律教室場次。
- 「下架 vs 報名」實測 PATCH 皆先提交（報名 `COURSE_INACTIVE`），未撞出窗口，僅驗證不超額、不 5xx。

## Verification

**Commands:**
- `docker compose exec api pytest tests/concurrency/test_enrollment_concurrency.py -q -s` -- 全綠並印出報告
- `docker compose exec api pytest -q` -- 全綠
