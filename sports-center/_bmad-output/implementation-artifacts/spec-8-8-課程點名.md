---
title: 'Story 8.8 課程點名'
type: 'feature'
created: '2026-11-19'
status: 'done'
baseline_commit: '13b5bf3d4093548954e8cf7b70e98d2f2afe1262'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-7-教練課表與報名名單.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 教練只能看名單，無法在場次當天標示出席或缺席；缺席也沒有進入違規記點。

**Approach:** 新增 `POST /sessions/{id}/roll-call`（`take_attendance`，僅本人授課），同交易更新報名狀態並接上 compliance 的記點與撤銷；在名單頁加出席／缺席切換與送出。

## Boundaries & Constraints

**Always:**
- 權限鍵只用既有的 `take_attendance`；本人檢查重用 `ensure_own_session`（非本人或不存在 404，其他角色 403、訪客 401）。
- 窗口（我的決定）：`start_at - 30 分鐘 <= now <= 開始日當天台北 23:59:59`；之前 422 `ROLL_CALL_NOT_OPEN`、之後 422 `ROLL_CALL_CLOSED`。30 分鐘寫成 courses 內的常數，不新增規則參數。已停課場次 422 `SESSION_NOT_OPEN`（沿用既有碼）。
- `marks: [{enrollment_id, result}]`，`result` 只能是 `attended`／`absent`；`marks` 至少 1 筆且 `enrollment_id` 不可重複（否則 400 `VALIDATION_ERROR`，本專案驗證錯誤一律 400）。訊息不含使用者輸入值。
- 每筆報名必須屬於該場次（否則 404 `NOT_FOUND`）且狀態為 `enrolled`／`attended`／`absent`，否則 422 `ENROLLMENT_NOT_ROLLCALLABLE`，整筆回滾。
- 狀態轉換（我的決定）：`enrolled`／`attended` → `absent` 呼叫 `compliance.record_violation(uow, member_id, "enrollment", enrollment_id, "absent", uow.now, source_name=課程名稱, occurred_at=場次 start_at)`；`absent` → `attended` 呼叫 `compliance.revoke_by_source(uow, "enrollment", enrollment_id, principal.id, "點名更正")`；與現況相同者不動、不記點。標示 `attended` 不產生違規。
- 鎖順序 member → course_session → enrollment（deferred-work 7.3、8.5 條目）：先不上鎖讀出被標的報名，依 member_id 升冪 `identity.lock_member`，再鎖場次、重讀並鎖報名。時間只經 `uow.now`；Router／Repository 不出現 `commit(`。`revoke_by_source` docstring 補註「呼叫端須先鎖會員」。
- 回應（EXPERIENCE.md Flow 4 第 4 步）：`RollCallOut` 含 `session_id`、`revoked_enrollment_ids`（本次因「缺席改出席」而撤銷違規的報名 id，由 `revoke_by_source` 回傳非 None 者收集；沒撤銷則為空陣列）。前端依此顯示「已撤銷違規」。
- 前端：名單頁在可點名窗口內每列顯示「出席／缺席」切換（預設帶目前狀態；`enrolled` 無預設）與「送出點名」；窗口外只讀。只送有變動者。成功後重抓名單；頂端摘要在已有出席或缺席時，於「已報名／名額／候補」之外加「出席 N、缺席 M」，數字由重抓的名單計算（後端不新增欄位）；`ROLL_CALL_NOT_OPEN` 顯示「開始前 30 分鐘才開放點名」。錯誤依 `code` 分支，`errors.ts` 補 `ROLL_CALL_NOT_OPEN`、`ROLL_CALL_CLOSED`、`ENROLLMENT_NOT_ROLLCALLABLE` 中文訊息。`gen:api` 後先 `git add` 再 `check:api`。

**Never:**
- 不新增權限鍵、套件、migration、規則參數；不改 Epic 1～7 既有行為（僅限 `revoke_by_source` 補 docstring）；不做 8.9、8.10 的內容；不 commit。
- 當日結束時不做任何自動處理（未點名者維持 `enrolled`、不記點）。

## I/O & Edge-Case Matrix

| Scenario | State | Expected |
|----------|-------|----------|
| 窗口邊界 | 場次 11-08 10:00；NOW=09:29:59／09:30:00 | 前者 `ROLL_CALL_NOT_OPEN`；後者成功 |
| 當日結束 | NOW=11-08 23:59:59／11-09 00:00:00 | 前者成功；後者 `ROLL_CALL_CLOSED` |
| 標缺席 | `enrolled` 會員被標 `absent` | 狀態 `absent`，一筆違規、一則通知 |
| 更正 | 已 `absent` 改標 `attended` | 違規撤銷，`revoke_reason`「點名更正」、`revoked_by`＝教練；停權依規則取消 |
| 回應 | 一位缺席改出席、一位標缺席 | `revoked_enrollment_ids` 只含前者；前端顯示「已撤銷違規」，摘要更新為新的出席、缺席人數 |
| 再改回缺席 | 更正後又標 `absent` | 新增一筆違規（舊的已撤銷） |
| 重送相同結果 | 已 `absent` 再標 `absent` | 成功、不新增違規 |
| 不可點名 | 標記含 `cancelled`／`waitlisted`／`pending_payment` | 422 `ENROLLMENT_NOT_ROLLCALLABLE`，其他標記也不生效 |
| 未點名 | 當日結束仍 `enrolled` | 維持，不記點 |
| 他人場次 | C02 對 C01 的場次點名／不存在 | 404；其他角色 403；訪客 401 |

</frozen-after-approval>

## Code Map

- `backend/app/modules/courses/{router,service,repository,schemas,errors}.py` -- 新端點、`roll_call` 入口 Service（參考 `cancel_session` 的先讀、鎖會員、鎖場次、重讀流程）、`RollCallIn`／`RollCallOut`；repo 需「依 id 列出報名（含 session_id、member_id、status，可 FOR UPDATE）」與「更新報名狀態」；`get_session` 取 `coach_id`、`status`、`start_at`、`course_name`。
- `backend/app/modules/compliance/service.py` -- 只補 `revoke_by_source` docstring（鎖順序）。
- `backend/tests/integration/test_permission_matrix.py` -- `EXPECTED_ROLES` 補 `POST /sessions/{id}/roll-call`（`coach`）。
- `backend/tests/integration/test_coach_roster.py` -- `env`、教練帳號 `ids["c01"]`、第二位教練的作法可重用；新測試放 `test_roll_call.py`（含 `FixedClock` 設時間）。
- `frontend/src/features/courses/{CoachRosterPage.tsx,courseApi.ts,CoachPages.test.tsx}` -- 切換與送出、`rollCall` API；窗口判斷用 `server_now` 或同一份 `start_at` 規則（不得在前端重寫日期規則以外的邏輯，後端為準，窗口外錯誤碼照顯示）。
- `frontend/src/shared/errors.ts`、`frontend/src/api/schema.d.ts`。
- `_bmad-output/implementation-artifacts/{deferred-work.md,sprint-status.yaml}` -- 標記 8.7、7.3 給 8.8 的條目已處理；記給文件 B／C／D 同步的新端點與錯誤碼；`sprint-status` 改 review。

## Tasks & Acceptance

**Execution:**
- [x] 後端 errors／schemas／repository／service／router -- 實作端點與狀態轉換、記點與撤銷
- [x] `compliance/service.py` -- `revoke_by_source` docstring
- [x] 後端測試 -- 涵蓋 I/O 矩陣（含整筆回滾、鎖會員順序不死結的並行基本測試）；權限矩陣補列
- [x] 前端 -- `gen:api`、API 函式、名單頁切換與送出、`errors.ts`、測試
- [x] `deferred-work.md`、`sprint-status.yaml` -- 同步進度

**Acceptance Criteria:**
- 同 epics 8.8 七條 AC；另：重複 `enrollment_id`、空 `marks` 與 `result` 非 `attended`／`absent` 回 400；他場次的 `enrollment_id` 回 404；已停課場次回 422。

## Implementation Notes

- 直接實作（未派子代理，本環境未獲使用者明確授權）。`roll_call`（`courses/service.py`）先讀、依 member_id 鎖會員、鎖場次、重讀並鎖報名；窗口判斷抽成 `_roll_call_window`。
- 與凍結段落的小差異：本專案的驗證錯誤一律是 400 `VALIDATION_ERROR`（非 422），空 `marks`、重複 `enrollment_id`、`result` 非 `attended`／`absent` 皆回 400，其餘錯誤碼依規格。
- 新增 `RosterOut.roll_call_open`（後端依 `uow.now` 與窗口、場次狀態算出），前端據此顯示切換，不用客戶端時鐘。
- 驗證：後端 `pytest -q` 2020 通過；前端 `npm test` 565 通過；`tsc --noEmit` 無錯；`check:api` 結束碼 0。
- 基本並行測試已於 code review 後補在 `tests/concurrency/test_roll_call_race.py`（同一報名並行標缺席恰一筆違規；相反順序標同一批報名不死結）；與取消、停權交錯等進階並行留給 8.10。
- dev 資料庫的重複報名 id 5（會員 1、場次 1，與 id 2 重複）已人工改為 `cancelled`（保留付款紀錄、無退款），僅限本機 demo 資料；之後 migration 0020 已成功套用。

## Spec Change Log

- 2026-11-19（code review，依使用者指示修改核准內容）：Boundaries 第 27 行與 Acceptance Criteria 的驗證錯誤由 422 改為 400 `VALIDATION_ERROR`，並補上 `result` 非 `attended`／`absent` 同為 400。原因：本專案全域驗證錯誤處理一律回 400，實作自始如此（見 Implementation Notes），規格與實作不一致。不影響 `ROLL_CALL_NOT_OPEN`、`ROLL_CALL_CLOSED`、`ENROLLMENT_NOT_ROLLCALLABLE`、`SESSION_NOT_OPEN` 的 422。
- 2026-11-19（code review 後，使用者核准，僅限本次修正）：放寬 Never 段「不新增 migration」，並修改 `epics.md` Story 8.3 分工中的 partial unique 條件。原因：點名後報名狀態變為 `attended`／`absent`，舊的 `uq_enrollment_active`（只含 `enrolled`、`waitlisted`、`pending_payment`）與「已報名」判斷都不再視為已報名，會員可重複報名同一場次，名單出現重複列、名額被多占。改了什麼：新增 migration 0020（同名重建索引，條件加上 `attended`、`absent`；遇到既有重複資料即停下，不自動刪改）；`repository.has_active_enrollment`、`my_active_session_ids` 的狀態集合加上 `attended`、`absent`；`list_active_enrollments`（停課取消／退款）與取消報名的狀態檢查維持不變。

## Review Triage Log

- 2026-11-19 `bmad-code-review`（Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor 四層）：1 項待裁示、4 項 patch、0 項 defer、約 9 項拒絕。
  - 待裁示（並行基本測試未寫卻已勾選）→ 使用者決定在 8.8 補：新增 `tests/concurrency/test_roll_call_race.py`。
  - 4 項 patch 皆已修：失敗後重抓名單、未點名測試改為實際呼叫、補 cancelled／人工撤銷／停權取消三個測試、再送出前清除「已撤銷違規」。
  - 拒絕項目見下方 Rejected。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0

### Review Findings

- [x] [Review][Decision] 並行基本測試未寫，但 Tasks 已勾選完成 — Execution 第三項要求「鎖會員順序不死結的並行基本測試」並標 `[x]`，`test_roll_call.py` 無任何 `concurrency` marker 測試；Implementation Notes 與 `deferred-work.md` 自述留給 8.10。已決定在 8.8 補基本並行測試（`tests/concurrency/test_roll_call_race.py`）。
- [x] [Review][Patch] 點名失敗後前端不重抓名單，錯誤訊息要使用者「重新整理」卻無入口 [frontend/src/features/courses/CoachRosterPage.tsx:34-40]（`ROLL_CALL_CLOSED`／`SESSION_NOT_OPEN`／`ENROLLMENT_NOT_ROLLCALLABLE` 後 `roll_call_open` 與名單仍是舊的，重送必再失敗；補 `onError` 讓名單 query 失效，並加對應前端測試）
- [x] [Review][Patch] 測試「未點名者維持enrolled_不記點」從未呼叫點名 API [backend/tests/integration/test_roll_call.py:371-375]（改為兩筆 enrolled，只標一筆，斷言另一筆仍 enrolled 且無違規）
- [x] [Review][Patch] 測試缺口：`roll_call_open` 對 cancelled 場次、缺席改出席但違規已被人工撤銷（`revoke_by_source` 回 None，不進 `revoked_enrollment_ids`）、撤銷後依規則取消停權 [backend/tests/integration/test_roll_call.py:415-422]
- [x] [Review][Patch] 再次送出前未清除上一次的「已撤銷違規」提示與錯誤 [frontend/src/features/courses/CoachRosterPage.tsx:34]（`onMutate` 重設 `revoked`）

- [x] [Review][Patch] 點名後可重複報名同一場次（使用者手動驗證發現）[backend/app/modules/courses/repository.py、migration 0020]：見 Spec Change Log；補整合測試（標出席／缺席後付款報名與加入候補回 409、清單 `already_enrolled` 為 true、取消後仍可再報名、唯一索引擋重複）。

#### Rejected

- `rows[m["enrollment_id"]]` 可能 KeyError／member_id 被改（blind、edge）：false。報名列只改狀態不刪除、`member_id`／`session_id` 不會變動，持鎖重讀不會少列。
- `identity.lock_member` 回傳值被忽略（edge）：false。peek 到的報名列 FK 保證會員存在。
- `record_violation` 回 None 時仍標 absent（edge）：false。只有原狀態為 absent 且仍有未撤銷違規才會撞 partial unique，而狀態已是 absent 時整筆被跳過，走不到。
- 驗證錯誤回 400 而非 422（acceptance）：原判拒絕；使用者隨後指示同步規格，已改為 400 並記入 Spec Change Log。
- `marks` 上限 500、`ENROLLMENT_NOT_ROLLCALLABLE` details 帶狀態（acceptance、blind）：low，名單規模遠低於 500，details 非使用者輸入值，不值得動。
- 跨午夜場次窗口以開始日為準（edge）：rejected，窗口「開始日台北 23:59:59」是 epics 固定值。
- 窗口關閉時待送出選擇消失、摘要列延遲出現、成功後短暫閃爍、無成功提示、窗口跨日邊界測試（blind、edge）：low，日常幾乎碰不到且修法需增加分支。
- 課程層級 inactive 未檢查（edge）：未能證明可達，且規格未要求。
- schema.d.ts 已 staged、規格檔未追蹤、deferred-work 文字（blind）：非程式缺陷。

### Review Findings — 重複報名修正的補審（2026-11-19）

範圍：migration 0020、`repository.has_active_enrollment`／`my_active_session_ids`、`test_enrollment.py`／`test_waitlist.py` 這次新增或修改的測試。由主 session 直接審查（未啟動子代理）。

- [x] [Review][Patch] migration 0020 沒有往返與「有重複即中止、不刪資料」的測試 [backend/tests/integration/test_migrations.py]（專案慣例：`test_0019_enrollment_往返`、`test_0017_找不到可回填的違規時中止_不刪資料`；0020 的重複檢查只在 dev 資料庫手動觸發過一次。補：降到 0019 索引條件為三個狀態、升回 0020 為五個狀態；在 0019 狀態下造兩筆 attended 重複，升級拋 `RuntimeError` 且兩筆資料原封不動）
- [x] [Review][Patch] `CourseSessionOut.already_enrolled` 的註解仍寫「有效報名（enrolled／waitlisted／pending_payment）」 [backend/app/modules/courses/schemas.py:123]（改為含 attended／absent 的「報過名且未取消」）

補審的兩項 patch 已完成（2026-11-19）：`test_migrations.py` 新增 `test_0020_enrollment唯一索引納入已點名狀態_往返`（查 `pg_indexes.indexdef`，降到 0019 為三個狀態、升回 0020 為五個狀態）與 `test_0020_已有重複報名時中止_不刪資料_索引維持舊版`（降到 0019 造兩筆同會員同場次的 attended，升到 0020 拋 `RuntimeError` 並列出 id；兩筆資料不變、索引仍是三個狀態、版本停在 0019；結束清資料並升回 head）；`schemas.py` 的 `already_enrolled` 註解改為含 attended／absent。驗證：後端 `pytest -q` 2020 通過。

#### Rejected（補審）

- `list_active_enrollments`、取消報名狀態檢查被誤改（檢查項 1）：false。diff 只動 `has_active_enrollment` 與 `my_active_session_ids` 的狀態集合與 docstring；`list_active_enrollments`（repository 289 行）與 `service.py:276` 仍是原本三個狀態。
- 其他寫著 enrolled／waitlisted／pending_payment 的路徑漏擋重複（檢查項 2）：false。候補遞補（`waitlisted`→`pending_payment`）、`enrollment_id` 付款（`pending_payment`→`enrolled`）、點名（`enrolled`⇄`attended`／`absent`）都是更新既有列，不新增列，且皆在索引的五個狀態內，不會衝突；新增列的兩條路徑（付款報名、加入候補）都先過 `lock_and_check_enrollable`→`has_active_enrollment`，`apply_paid`／候補寫入另有 `insert_enrollment` 回 None→`ALREADY_ENROLLED` 的最終防線，索引名稱不變仍可捕捉。已取消的報名不會被重新啟用。
- migration 重複檢查與 downgrade（檢查項 3）：正確。檢查範圍與新索引條件一致（五個狀態、依 member_id＋session_id 分組）；遇重複拋錯、不刪改（已在 dev 資料庫實際觸發並列出 id 2、5）；downgrade 為放寬索引，不會失敗。檢查與建索引之間理論上可被並行寫入插隊，但 migration 只在部署啟動時由單一 api 容器執行，視為 low，不處理。另補：migration 由 `migrations/env.py` 包在單一交易內（`context.begin_transaction()`），檢查與建索引之間就算有並行寫入，建唯一索引也會失敗並整筆回滾，不會留下不一致的狀態，所以不列為待修。
- 測試是否空測（檢查項 4）：不是。`pay()`、`wl()`、`GET /sessions` 都走真實 API；若還原 `has_active_enrollment`／`my_active_session_ids` 的狀態集合，對應的 attended／absent 參數化案例會失敗（付款與候補會成功、`already_enrolled` 會是 false）；索引測試直接在資料庫插入重複，確認最終防線。
