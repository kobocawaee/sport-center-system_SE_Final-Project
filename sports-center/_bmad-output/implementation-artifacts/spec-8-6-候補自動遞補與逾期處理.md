---
title: 'Story 8.6 候補自動遞補與逾期處理'
type: 'feature'
created: '2026-11-19'
status: 'done'
baseline_commit: '77efa49a1712cc3fa86639fd1b8f16e6a615ff01'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-5-取消報名.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 名額釋出後候補者不會自動補上；待繳費逾期不會釋出名額；候補者排隊時，新會員仍可搶走空位。

**Approach:** 新增 `promote_waitlist`（遞補、保留名額、限時付款）、付款支援 `enrollment_id`、排程 job `expire_pending_enrollments`；取消報名後呼叫遞補；再以「空位保留給候補」與補掃 job 處理 8.4 留下的兩個情境（調高 `seat_limit`、截止 job 空檔）。

## Boundaries & Constraints

**Always:**
- 遞補規則依 epics 8.6：僅在 `start_at − now > waitlist_cutoff_hours`（同 8.4 截止判斷，剛好等於不遞補）時；有空位且有候補就逐一處理，依 `(enrolled_at, id)`；停權中 → `cancelled`（不記點、不通知）並續下一位；否則 `pending_payment`、`payment_deadline = min(now + payment_deadline_hours, start_at)`、`amount_payable = member_amount(...)`（遞補當下身分別折扣）、通知 `waitlist_promoted`（`deadline`）。
- 鎖順序 member → course_session → enrollment。遞補要鎖候補者會員，故入口先呼叫 `lock_waitlist_members(uow, session_id, extra_ids)`：無鎖讀候補會員，連同 `extra_ids` 依 member_id 升冪鎖定，**之後**才鎖場次（不在持有場次鎖時再鎖會員）。`promote_waitlist(uow, session_id, locked_members)` 遇到未鎖的候補者即停止（座位留給補掃 job）。
- 優先順序（我的決定）：`有效候補數（未到截止）+ 占用數 ≥ seat_limit` 視為額滿——直接付款報名回 `SESSION_FULL`，加入候補照常可排隊；會員場次清單的 `remaining_seats`、`waitlist_open` 同此定義。
- `EnrollmentSource.prepare/apply_paid` 另接 `{"enrollment_id": n}`：他人 404（先於鎖）；`enrolled` → `ALREADY_PAID`；非 `pending_payment` → 422 `ENROLLMENT_NOT_PAYABLE`；`now >= payment_deadline` → 422 `PAYMENT_DEADLINE_PASSED`；金額取 `amount_payable`；`apply_paid` 把原列改 `enrolled`。API：`PaymentRequest` 與 `GET /payments/preview` 增選填 `enrollment_id`，`source_type=enrollment` 時 `target`（場次 id）與 `enrollment_id` 二擇一。
- job `expire_pending_enrollments`：`pending_payment` 且 `payment_deadline <= now` → `cancelled`、通知 `promotion_expired`、不記點，同交易呼叫遞補。job `promote_waitlist_sweep`：補掃「開放、未開始、有候補且有空位」的場次並遞補（涵蓋調高 `seat_limit`、截止空檔）。兩者 handle 皆鎖內重查、冪等，以 `scheduler_registry.register`（未註冊才註冊）。
- `cancel_enrollment` 取消 `enrolled`／`pending_payment` 後同交易遞補（取消 `waitlisted` 不觸發）；其鎖會員改為 `lock_waitlist_members`。
- 人類補充：`request_hash` 格式不變——沒帶 `enrollment_id` 時維持 `f"{source_type}:{target}"`（`payments/service.py:132`），只有帶 `enrollment_id` 才用不同字串，既有冪等重放不得被誤判；`remaining_seats` 最低為 0（占用＋候補可能超過 `seat_limit`，例如調低名額），不得為負；「空位保留給候補」的優先規則須寫入 deferred-work 供文件 B／C／D 同步；`locked_members` 參數是為了 deferred-work 793 行的「不在持有場次鎖時再鎖會員」。
- 新錯誤碼 `ENROLLMENT_NOT_PAYABLE`（422）註冊於 `courses/errors.py`，`errors.ts` 補中文。權限只用 `enroll`。時間只經 `uow.now`；Router／Repository 不出現 `commit(`。API 改後 `gen:api`、先 `git add` 再 `check:api`。

**Never:**
- 不做查詢報名紀錄頁、待繳費列「前往付款」、首頁待繳費區、`/pay` 頁接 `enrollment_id`、通知點擊導向（皆 8.9；補記 deferred-work）。不做教練端（8.7）、點名（8.8）、並行測試套件（8.10，但 job 須有自己的並行與冪等測試）。
- 不新增權限鍵、套件、migration（`payment_deadline` 欄位已在 0019）；不改 Epic 1～7 既有行為；不改 `platform/scheduler.py`；不 commit。

## I/O & Edge-Case Matrix

| Scenario | State | Expected |
|----------|-------|----------|
| 取消後遞補 | 額滿、A 候補 1、B 候補 2，X `enrolled` 取消（距開始 3 天） | A `pending_payment`、期限 `min(now+24h, start)`、收通知；B 仍候補、順位 1 |
| 邊界 | 釋出時距開始 2h01m／2h00m | 前者遞補；後者不遞補 |
| 期限不晚於開始 | 距開始 20 小時 | `payment_deadline = start_at` |
| 逾期 | 期限 T，tick 於 T−1s／T | T−1s 仍待繳費；T → `cancelled`、通知，無記點；距開始 >2h 則 B 同交易遞補 |
| 停權者輪到 | A 停權中 | A `cancelled`，B 遞補 |
| 兩空位三候補 | 順位 1、2 遞補，3 仍候補 | 同一人不被遞補兩次 |
| 付款 | A 期限內以 `enrollment_id` 付款 | `enrolled`、一筆 payment、金額＝`amount_payable` |
| 付款異常 | 他人／逾期 | 404／422 `PAYMENT_DEADLINE_PASSED` |
| 優先順序 | 有空位且有未截止候補，新會員直接付款 | 409 `SESSION_FULL` |
| 調高名額 | `seat_limit` 增加，無人取消 | 補掃 job 遞補候補 |
| 並行 | 逾期當下付款 vs job | 只有「已付款且 enrolled」或「已取消且無 payment」 |

</frozen-after-approval>

## Code Map

- `backend/app/modules/courses/{service,repository,payable,jobs,errors}.py` -- `promote_waitlist`、`lock_waitlist_members`、有效候補數、新 job、付款 `enrollment_id`；`service.cancel_enrollment`（docstring 末句、鎖會員處）。
- `backend/app/modules/payments/{schemas,router,service}.py` -- `enrollment_id` 選填；`request_hash` 對 dict 目標需穩定。
- `backend/app/main.py:~87` -- 註冊兩個 job；`tests/integration/test_{scheduler,dev_scheduler}.py` 的 job 名單同步。
- `backend/app/modules/identity/notification_service.py:54` -- `waitlist_promoted`／`promotion_expired` 已存在，照 payload 欄位（`course_name`、`session_start`、`deadline`）。
- 範本：`booking/payable.py`、`booking/jobs.py`、`courses/jobs.py`；測試範本 `tests/integration/test_waitlist.py`、`tests/concurrency/test_waitlist_cutoff_race.py`。
- `frontend/src/shared/errors.ts`、`frontend/src/api/schema.d.ts`；`deferred-work.md`、`sprint-status.yaml`。

## Tasks & Acceptance

**Execution:**
- [x] `courses/*`、`payments/*`、`main.py` -- 實作上述行為
- [x] `backend/tests/` -- 涵蓋 I/O 矩陣（含 2h01m／2h00m、T−1s／T、停權跳過、兩空位三候補、優先順序、調高名額）、8.5 AC5／AC8、job 並行與冪等測試、permission matrix 與 job 名單
- [x] 前端 -- `gen:api`、`errors.ts` 與測試
- [x] `deferred-work.md`、`sprint-status.yaml` -- 標記 8.4／8.5 給 8.6 的條目已處理；新增給 8.9、文件 B／C／D 的條目
- [x] 變異驗證（不留在程式裡）-- 2h 邊界、`min` 期限、停權跳過、鎖前置各自讓測試失敗

**Acceptance Criteria:**
- 同 epics 8.6 十條 AC，另加：有保留名額時直接報名被擋；調高 `seat_limit` 後補掃遞補。

## Spec Change Log

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0

## Review Triage Log

| 發現 | 判定 | 路由 | 證據 |
|---|---|---|---|
| 「取消 waitlisted 不遞補」測試在額滿下空轉 | medium | patch（已修） | 新增 `test_有空位時取消waitlisted_不觸發遞補`，守衛拿掉即失敗 |
| `enrollment_id` 付款不檢查停權 | low | defer | 規格未定；停權前已遞補者是否可付款屬需求決定 |
| `PAYMENT_DEADLINE_PASSED` 建議文案「請重新預約」不適用課程 | low | defer | `errors.ts:181`；畫面在 8.9 |
| 下架課程仍遞補／付款 | false | 不處理 | epics：下架不影響既有報名 |
| 已停課／已開始場次仍可付款 | false | 不處理 | 停課取消全部有效報名；期限 ≤ 開始 |
| 遞補迴圈可能不收斂 | false | 不處理 | `cancel_enrollment` 必改狀態，`first_waitlisted` 隨之前進 |
| 與 `cancel_session` 死結 | false | 不處理 | 皆先依 member_id 升冪鎖會員再鎖場次 |
| 停權候補者暫占保留名額 | low | 不處理 | 補掃下一輪即取消，無使用者可見後果 |
| 新加入候補者使遞補延後一個 tick | low | 不處理 | 已記 deferred-work 給 8.10 |
| 失敗的遞補使逾期重試、缺索引、未使用 import、重放測試等 | low／false | 不處理 | 外觀或需加複雜度而影響微小 |

### Review Findings

（code review 2026-11-19；reviewer：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

- [x] [Review][Patch] 測試 `test_遞補邊界_…` 內 `f"f0@x.com"` 為無佔位符的 f-string，且 `xm` 只用來當 assert 訊息 [backend/tests/integration/test_promote_waitlist.py:146-149]
- [x] [Review][Defer] 以 `enrollment_id` 付款不檢查停權 [backend/app/modules/courses/payable.py:71] — deferred: 已記錄於 deferred-work.md（8.6 條目「以 `enrollment_id` 付款…不檢查停權」），需求未定，不重複新增
- [x] [Review][Defer] `PAYMENT_DEADLINE_PASSED` 建議行「請重新預約。」不適用課程待繳費 [frontend/src/shared/errors.ts:181] — deferred: 已記錄於 deferred-work.md（給 Story 8.9），`ENROLLMENT_NOT_PAYABLE` 同由 8.9 畫面處理

#### Rejected

- false：候補者停權取消後迴圈無窮 — `repo.cancel_enrollment` 把狀態改為 `cancelled`，`first_waitlisted` 下一輪取下一位，迴圈必收斂。
- false：首位候補者未鎖即 break 造成佇列卡死 — 設計如此（座位留給補掃 job）；`lock_member` 只有會員列不存在才回 False，而 enrollment 有 FK，實務不會發生。
- false：逾期通知用於已停課場次 — `cancel_session` 已先把該場次所有有效報名（含 pending）取消，`handle_expired` 的 `status != pending_payment` 早退。
- false：以 `enrollment_id` 付款不驗場次狀態／已開始 — `payment_deadline = min(…, start_at)` 且 `>=` 即逾期，已涵蓋已開始；停課會把 pending 取消，`ENROLLMENT_NOT_PAYABLE` 擋下。
- false：spec `status: done` 與 sprint-status `review` 矛盾 — 這是 build 完成、待 review 的正常狀態，review 結束後才同步。
- false：counter_pay 以 dict target 越權 — `_lock_and_check_pending` 開頭 `payer.kind != "member"` 即 `FORBIDDEN`。
- false：改動 8.4 測試違反「不改既有行為」 — 屬 8.6 補掃 job 的預期後果（調高名額列），斷言邏輯未放寬。
- false：停權候補者靜默取消未記錄 — deferred-work.md 的「給文件 B／C／D 同步」已寫明（不記點、不通知）。
- low 不修：每次取消都鎖整個候補名單（含取消 waitlisted）、停權候補者在補掃前仍計入 `is_full`（最長一個 tick）、`PaymentRequest.target` 變選填使 schema.d.ts 型別較鬆、`promote_waitlist` 未斷言鎖前置、30 秒 job 查詢無索引（NFR-2 規模與規格禁 migration）、並行測試 `join(1.0)` 時序依賴、`seat_limit` 測試未還原、deferred-work 多一個空行 — 影響小或日常不會遇到，修法需新增分支／參數／結構。
