---
title: 'Story 8.4 額滿候補與候補截止'
type: 'feature'
created: '2026-11-18'
baseline_commit: '7461e46034267795401b9d08e23db92cb040028e'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-3-瀏覽與報名課程.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 場次額滿時會員只看到「額滿」，無法排候補；候補到了截止時間也沒有人自動取消。8.3 延後的「額滿詢問是否加入候補」與 `SESSION_FULL` 建議行尚未補上。

**Approach:** 新增 `POST /sessions/{id}/waitlist`（不付款、建 `waitlisted` 報名）、順位派生值、排程 job `cancel_waitlist_at_cutoff`；前端補候補確認對話、「加入候補」鈕與順位顯示，並接上 `/pay` 名額被搶時的候補詢問。

## Boundaries & Constraints

**Always:**
- 不需新 migration：`enrollment` 表（0019）已含 `waitlisted` 與 `uq_enrollment_active`。
- `join_waitlist`（`courses/service.py` 入口，`open_uow`）鎖順序 `identity.lock_member` → 鎖 `course_session` 列 → `assert_not_suspended(uow, member_id, taipei_date(uow.now))` → 課程 `active`（`COURSE_INACTIVE`）→ 場次 `open`（`SESSION_NOT_OPEN`）→ `start_at > now`（`SESSION_STARTED`）→ 已有有效報名（`ALREADY_ENROLLED`）→ 占用 < `seat_limit` 則 422 `SESSION_NOT_FULL` → 距開始 ≤ `waitlist_cutoff_hours`（`uow.rules.get`，含剛好）則 422 `WAITLIST_CLOSED`（`details.waitlist_cutoff_hours`）→ INSERT `waitlisted`（`amount_payable` NULL、`enrolled_at=now`，沿用 `repo.insert_enrollment` 的 savepoint；違反 `uq_enrollment_active` 轉 `ALREADY_ENROLLED`）。前段檢查與 `payable._lock_and_check` 共用同一個函式（抽出，不複製）。只接會員（`require("enroll")`，員工 403、訪客 401）。
- 候補順位為派生值：同場次 `waitlisted` 依 `(enrolled_at, id)` 排序的名次，不存欄位（`repository` 以視窗函式或計數查詢）。回應 `WaitlistOut`：`enrollment_id`、`session_id`、`status`、`position`。
- `GET /sessions` 會員分支每筆再附：`waitlist_open`（額滿且距開始 > 截止小時；後端算）、`my_waitlist_position`（本人候補中才有值，否則 null）、`waitlist_cutoff_hours`（供對話文案，不寫死）。管理分支與其他欄位不變；新欄位皆可為 null。
- job `cancel_waitlist_at_cutoff`（`courses/jobs.py`，`WAITLIST_CUTOFF_JOB`）：`find_due` 取 `waitlisted` 且 `start_at - cutoff 小時 ≤ now` 的報名 id（cutoff 讀 `RuleParams`，不寫死）；`handle` 先無鎖讀 member／session，依 member → 場次 → 報名鎖，鎖內重查「仍 `waitlisted` 且已到期」，否則直接返回（冪等）；改 `cancelled`、`uow.notifier.notify(member_id, "waitlist_cancelled", {course_name, session_start})`；不退款、不記違規。在 `create_app` 以「未註冊才註冊」登記（同 `NO_SHOW_JOB`），不改 `platform/scheduler.py`。
- 錯誤碼註冊於 `courses/errors.py`：`SESSION_NOT_FULL`（422）、`WAITLIST_CLOSED`（422）。前端 `errors.ts`：`SESSION_FULL` 補建議行「您可以加入候補，候補不需先付款。」；`SESSION_NOT_FULL` 「還有名額」＋建議行「請直接報名。」；`WAITLIST_CLOSED` 「距開始 ‹N› 小時以內，已額滿且不開放候補」（N 取 `details.waitlist_cutoff_hours`）＋「請改選其他場次。」（EXPERIENCE.md 第 267～269 行）。
- 前端：`MemberCoursesPage` 額滿且 `waitlist_open` → 「加入候補」鈕（`aria-label` 含課程與時間）開 AlertDialog「候補確認」（EXPERIENCE.md 第 311 行：候補不需先付款、遞補後須在繳費期限內付款、開始前 ‹waitlist_cutoff_hours› 小時未遞補自動取消；執行鈕「確認加入候補」、放棄鈕「返回」、預設焦點在「返回」；失敗就地顯示錯誤、對話不關閉）；成功後重取清單並顯示徽章「候補順位 N」（warning）；額滿但 `waitlist_open=false` 顯示 `WAITLIST_CLOSED` 主訊息；已候補者不顯示加入鈕。`/pay` 對 enrollment 遇 `SESSION_FULL`：以 `listOpenSessions` 找該場次，渲染同一個候補詢問元件（可候補則給「加入候補」，否則顯示 `WAITLIST_CLOSED` 說明），並重新載入名額。停權按鈕不停用，由 `SUSPENDED` 回應顯示。用 `components/ui/`，桌面與手機可用。
- API 改後 `gen:api`、先 `git add schema.d.ts` 再 `check:api`。時間只經 `uow.now`；Router／Repository 不出現 `commit(`；錯誤只拋 `DomainError`；權限只用 `enroll`。

**Never:**
- 不做取消報名（8.5）、遞補與逾期處理（8.6）、教練端（8.7）、點名（8.8）、報名紀錄查詢與首頁待繳費區（8.9）、並行測試（8.10）。不做候補遞補排序以外的「有空位時候補者優先」：8.3 的直接付款報名在有空位時仍可插隊，留給 8.6 決定。
- 不新增權限鍵、`require_any`、npm／Python 套件、migration；不改 Epic 1～7 既有行為（例外：`main.py` 登記 job、`permission_matrix`、`errors.ts`）；`seed-demo` 不新增候補；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 加入候補 | 額滿、距開始 3 天 | 200，`waitlisted`、`position=1`、無 `payment` | N/A |
| 順位 | 兩人先後加入 | 先者 1、後者 2（`GET /sessions` 各自 `my_waitlist_position`） | N/A |
| 尚有名額 | 占用 < 名額 | 422，無列 | `SESSION_NOT_FULL` |
| 截止邊界 | 額滿，開始前 2h01m／2h00m | 前者成功；後者 422 | `WAITLIST_CLOSED` |
| 停權 | 停權中加入 | 422 | `SUSPENDED` |
| 重複 | 已有 enrolled／waitlisted／pending_payment | 409 | `ALREADY_ENROLLED` |
| 不可報名 | 下架／停課／已開始 | 422 | `COURSE_INACTIVE`／`SESSION_NOT_OPEN`／`SESSION_STARTED` |
| 員工／訪客 | `POST /sessions/{id}/waitlist` | 403／401 | `FORBIDDEN`／`UNAUTHENTICATED` |
| 截止 job | 2 位候補，場次 10:00；07:59:59／08:00:00 | 前者仍 `waitlisted`；後者兩者 `cancelled`、各 1 則 `waitlist_cancelled`、無退款、無違規 | N/A |
| job 冪等 | 取消後再跑 | `processed=0`、無新通知 | N/A |
| 參數可調 | `waitlist_cutoff_hours`＝3 | 截止點隨之改變（不寫死） | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/courses/payable.py:_lock_and_check` -- 抽出前段共用檢查（到 `ALREADY_ENROLLED` 為止）供候補與付款共用；`member_amount`、`EnrollmentSource` 不動行為。
- `backend/app/modules/courses/repository.py` -- 已有 `get_session_for_enroll`、`count_occupied`、`has_active_enrollment`、`insert_enrollment`（savepoint）、`get_enrollment`、`list_open_sessions_for_member`；新增候補順位、到期候補查詢、鎖內重查、改 `cancelled` 的查詢。
- `backend/app/modules/courses/{service,router,schemas,errors}.py` -- 加 `join_waitlist`、`POST /sessions/{id}/waitlist`、`WaitlistOut`、`SessionOut` 會員欄位、兩個錯誤碼。
- `backend/app/modules/booking/no_show_job.py`、`booking/jobs.py:handle` -- job 與「無鎖 peek → 依序鎖 → 鎖內重查」範本；`platform/scheduler.py` 的 `Job` 規範（須有鎖內重查、並發與冪等測試）。`main.py:81` 為登記範本。
- `backend/app/modules/identity/notification_service.py:65` -- `waitlist_cancelled` 文案，payload `course_name`、`session_start`（datetime）。
- `backend/migrations/versions/0001_baseline.py:26` -- `waitlist_cutoff_hours`（預設 2）。
- `backend/tests/integration/test_enrollment.py`、`test_no_show.py`（`run_due_jobs` 測法）、`test_permission_matrix.py:159` -- 測試範本；新端點加一列（`enroll`＝會員）。
- `frontend/src/features/courses/{MemberCoursesPage,courseApi}.tsx|ts`、`features/payments/PaymentPage.tsx`、`shared/errors.ts`、`components/ui/`（AlertDialog 範本見 `ConfirmCancelSessionDialog.tsx`）。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/courses/{payable,repository,schemas,service,router,errors,jobs}.py`、`main.py` -- 共用檢查、候補端點、順位、會員清單新欄位、job 與登記
- [x] `backend/tests/{unit,integration}/` -- 涵蓋 I/O 矩陣（含邊界 2h01m／2h00m、07:59:59／08:00:00）、job 冪等與「鎖內重查」並發（兩連線同時處理同一到期項只處理一次）、permission matrix 新列、停權補測（epics 7.2 AC2 候補部分；停權前已候補維持有效的候補部分）
- [x] `frontend/src/api/schema.d.ts` -- `gen:api`、`git add`、`check:api`
- [x] `frontend/src/features/courses/`（候補對話元件、`MemberCoursesPage`）、`features/payments/PaymentPage.tsx`、`shared/errors.ts` ＋測試
- [x] `_bmad-output/implementation-artifacts/deferred-work.md`、`sprint-status.yaml` -- 標記 8.3 留給 8.4 的條目（候補詢問、`SESSION_FULL` 建議行、停權候補）已處理；新增給 8.6（有空位時候補者與直接報名的優先順序；條目須列出兩個觸發情境：①營運主管調高 `seat_limit` 後出現空位、②截止 job 執行前的空檔——已過截止點但 job 尚未跑，此時候補者仍為 `waitlisted`，取消報名觸發的遞補須與截止判斷一致）、文件 B／C／D（新端點、錯誤碼、job、`GET /sessions` 新欄位）；狀態更新
- [x] 變異驗證（不留在程式裡）-- 截止判斷改 `<`、`SESSION_NOT_FULL` 檢查移除、job 不鎖內重查，各自對應測試失敗

**Acceptance Criteria:**
- Given 額滿的場次，when 兩位會員先後加入候補，then 順位 1、2，且無 `payment`。
- Given 額滿且距開始剛好截止小時數，when 加入候補，then 422 `WAITLIST_CLOSED`；多 1 分鐘則成功。
- Given 候補到期，when `run_due_jobs` 於截止時刻執行，then 全部 `cancelled`、各收通知、無退款與違規；重跑無副作用。
- Given 額滿的場次，when 會員在 `/m/courses` 或 `/pay`（名額被搶）操作，then 看到候補確認、確認後顯示「候補順位 N」。

## Implementation Notes

- 後端：`payable.lock_and_check_enrollable` 抽出共用；`service.join_waitlist`；`jobs.py` 的 `WAITLIST_CUTOFF_JOB`（member → 場次 → 報名，鎖內重查，`SKIP LOCKED`）；順位以視窗函式派生。無 migration。
- 變異驗證（已還原）：截止判斷改 `<` → 1 個失敗；移除 `SESSION_NOT_FULL` → 1 個失敗；job 不鎖內重查 → 2 個失敗。
- 驗證：後端全套 1878 passed；前端 545 passed；`check:api` 通過。審查 patch 後重跑：後端 1881 passed、前端 548 passed、tsc 無錯、check:api 通過。

## Spec Change Log

- 2026-11-18 code review：`GET /sessions` 會員分支 `waitlist_open` 回到本 spec 定義（額滿且距開始 > 截止小時），不再含「本人已有報名」；新增 `already_enrolled`（本人在該場次已有 enrolled／waitlisted／pending_payment）。前端 `WaitlistAction` 於 `already_enrolled` 為 true（且無候補順位）時不顯示候補區；不顯示「已報名」徽章、不改報名鈕（8.9）。

## Review Triage Log

code review（2026-11-18，branch diff vs main；blind-hunter、edge-case-hunter、verification-gap、acceptance-auditor）：1 decision-needed、1 patch、1 defer、19 rejected。
- [x] [Review][Decision→Patch] 已報名／待付款者在額滿場次看到「不開放候補」 — 選「加 `already_enrolled`、`waitlist_open` 回到 spec 定義」，已修並補後端、前端測試。
- [x] [Review][Patch] `PaymentPage` 已加入候補後付款鈕仍可按 — 已候補時停用「付款成功／付款失敗」，已補測試。
- [x] [Review][Defer] job 的 course_session 鎖序與 `join_waitlist` 併發無測試 — deferred：影響小，已記入 deferred-work。
- Rejected：`remaining_seats` 可能為負（SQL 已 `GREATEST(…,0)`）；`get_session_for_enroll` 回 None（FK 保證存在）；`waitlist_position` 回 None（同交易剛插入）；`find_due` 無 LIMIT／含已開始場次、`waitlist_cutoff_hours` 為 null、stale 錯誤後確認鈕仍可按、`PaymentPage` 查詢失敗無提示、`onUnauthenticated` 未接、`/pay` 雙訊息、deferred-work 缺項、測試風格等（low，修法需加分支或無具體傷害）；spec status 與 sprint 不一致（修法要改 spec）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0
