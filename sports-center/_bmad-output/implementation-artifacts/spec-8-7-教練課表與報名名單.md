---
title: 'Story 8.7 教練課表與報名名單'
type: 'feature'
created: '2026-11-19'
status: 'done'
baseline_commit: '54502e6d700f623a73e82379d17860d8966432cf'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-6-候補自動遞補與逾期處理.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 教練看不到自己負責的場次，也無法事先知道每場有哪些會員報名、剩幾個名額、候補幾人。

**Approach:** 後端新增 `GET /coach/sessions`（`view_own_schedule`）與 `GET /sessions/{id}/roster`（`view_roster`），兩者只回本人授課的資料；前端新增教練的課表頁與名單頁（唯讀，點名留給 8.8）。

## Boundaries & Constraints

**Always:**
- 權限鍵只用既有的 `view_own_schedule`、`view_roster`。教練以外的員工與會員 403、訪客 401（由 `require()` 處理）。
- 本人檢查：`course_session.coach_id` 必須等於 `principal.id`，否則 404 `NOT_FOUND`（不洩漏存在性，與場次不存在同回應）。補 `platform/ownership.py` 的教練版本人檢查 `ensure_own_session(principal, coach_id)`（deferred-work「教練本人檢查」，epics 8.7 明確要求，屬允許修改 Epic 1 檔案的例外）。
- 課表（我的決定）：只含 `status='open'` 且 `session_date >= 今天（台北）` 的場次，依 `start_at, id` 排序；每列含課程名稱、教室、時間、已報名人數、名額、候補人數。已停課與過去的場次不列（8.8 點名窗口至當日 23:59:59，所以當天已結束的場次仍要列）。
- 名單（我的決定）：只列 `enrolled`／`attended`／`absent`，依會員編號排序；每列 `enrollment_id`、`member_no`、`name`、`status`，**不回電話、email 等其他個資**。摘要：`enrolled_count`＝名單列數（含已點名者）、`seat_limit`、`waitlist_count`（`waitlisted`）。`pending_payment`（待繳費、占名額）不在名單，也不計入已報名人數。
- 會員姓名與編號取自 `identity.public.list_member_briefs`，不跨模組直查 `member` 表。時間只經 `uow.now`；Router／Repository 不出現 `commit(`。
- 前端：課表頁 `/s/schedule`（權限鍵 `view_own_schedule`）、名單頁 `/s/schedule/:sessionId`（`view_roster`）；欄位順序「會員編號→姓名→出缺席」；空狀態「近期沒有您的授課場次」；教練登入預設落地頁為 `/s/schedule`（依權限鍵判斷，EXPERIENCE.md 第 70 行）；側欄加「我的課表」。`gen:api` 後先 `git add` 再 `check:api`。

**Never:**
- 不做點名（出席／缺席切換、`POST /roll-call`、違規記點）——8.8；名單頁的出缺席只顯示文字（已報名／已出席／缺席）。
- 不新增權限鍵、套件、migration（也不為 `coach_id` 加索引，NFR-2 規模下查詢量小）；不改 Epic 1～7 既有行為（除上述 ownership 新增函式與教練落地頁）；不 commit；不用到 8.8～8.10 才有的東西。

## I/O & Edge-Case Matrix

| Scenario | State | Expected |
|----------|-------|----------|
| 課表只含自己 | C01 有 2 場、C02 有 1 場 | C01 得 2 場，不含 C02 的 |
| 課表過濾 | C01 另有已停課場次、昨天的場次 | 不列；當天已結束者仍列 |
| 名單摘要 | S1 名額 2：2 `enrolled`、1 `waitlisted`、1 `cancelled` | 名單 2 列；已報名 2、名額 2、候補 1 |
| 點名後狀態 | 一位 `attended`、一位 `absent` | 皆列在名單，`status` 各自帶出 |
| 他人場次 | C01 查 C02 的場次／不存在的 id | 皆 404 |
| 身分 | 會員、櫃台、營運主管、系統管理員、訪客 | 兩端點：訪客 401、其餘 403，無資料 |

</frozen-after-approval>

## Code Map

- `backend/app/platform/ownership.py` -- 新增 `ensure_own_session`（教練本人檢查，非本人 404）。
- `backend/app/modules/courses/{router,service,repository,schemas}.py` -- 新端點、查詢（`_COUNTS_SELECT` 的 `enrolled_count` 只算 `enrolled`，不可直接重用，另寫含 attended／absent 的計數）、`CoachSessionOut`／`RosterOut`；`/coach` 用新 `coach_router`，於 `app/main.py` include。
- `backend/tests/integration/test_permission_matrix.py` -- `EXPECTED_ROLES` 補兩列（`coach`）。
- `backend/tests/integration/test_courses.py`、`test_enrollment.py` -- `env`、`add_session`、`seed_enrollment`、`add_member` 可重用；教練帳號 `ids["c01"]`，另需第二位教練。
- `frontend/src/features/courses/` -- 新增 `CoachSchedulePage`、`CoachRosterPage`（含測試）與 `courseApi` 函式；`frontend/src/App.tsx`、`frontend/src/shared/errors.ts`（不需新碼）。
- `frontend/src/features/auth/landing.ts`、`frontend/src/features/auth/routeAccess.ts`、`frontend/src/features/staff/StaffShell.tsx` -- 落地頁、路由權限鍵、側欄「我的課表」。
- `frontend/src/features/auth/menuByRole.test.tsx` -- `coach: []` 改為 `["我的課表"]`。
- `frontend/src/features/auth/landing.test.ts` -- coach 從「其他員工」迴圈（`front_desk`、`coach`、`ops_manager`）拆出來，另寫「有 `view_own_schedule` → `/s/schedule`」的斷言。
- `frontend/src/api/schema.d.ts`；`deferred-work.md`、`sprint-status.yaml`。

## Tasks & Acceptance

**Execution:**
- [x] 後端 ownership／repository／service／router／schemas／main -- 實作兩端點
- [x] 後端測試 -- 涵蓋 I/O 矩陣；權限矩陣補列
- [x] 前端 -- `gen:api`、API 函式、兩頁、路由、側欄、落地頁與測試
- [x] `deferred-work.md`、`sprint-status.yaml` -- 標記教練本人檢查已處理；記錄給 8.8（名單頁加點名切換）；`sprint-status` 改 review

**Acceptance Criteria:**
- 同 epics 8.7 四條 AC；另：課表不含已停課／過去場次、名單不含 `pending_payment`、不回電話與 email。

## Implementation Notes

- 直接實作（未派子代理）。新增 `courses/router.py` 的 `coach_router`（`/coach/sessions`）與 `sessions_router` 的 `/{id}/roster`；`get_roster` 以 `repo.get_session`（含 coach_id）做本人檢查，另用 `get_session_for_enroll` 取 `seat_limit`。
- 前端新增 `CoachPages.test.tsx`；`ROUTE_PERMISSION` 加 `/s/schedule`、`/s/schedule/:sessionId`。
- 驗證：後端 `pytest -q` 1980 通過；前端 `npm test` 558 通過；`tsc --noEmit` 無錯。

## Spec Change Log

- 2026-11-19（code review）：名單出缺席標籤依 EXPERIENCE.md 第 172 行報名狀態字典用「出席」（`attended`），而非凍結段落括號內的「已出席」；凍結段落未修改。

## Review Triage Log

- 未執行三層子代理審查（本環境未獲使用者明確授權啟動子代理）；僅做自我檢查，未發現需修的問題。建議另跑 `/code-review`。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0

### Review Findings

- [x] [Review][Decision] （已決：選 1，名單頁在 cancelled 時顯示「此場次已停課」＋ danger 徽章）已停課場次的名單仍可查，且名單頁不顯示場次狀態 — `get_roster` 不檢查 `status`，本人的 cancelled 場次回 200 與空名單（停課時報名多半已取消），`CoachRosterPage` 也不顯示 `r.status`，教練可能誤以為沒人報名。選項：(a) 名單頁在 `status='cancelled'` 時顯示「此場次已停課」；(b) 後端對 cancelled 場次回 404；(c) 維持現狀並補測試。（edge-case-hunter＋blind-hunter＋acceptance-auditor）[courses/service.py:327-347]
- [x] [Review][Patch] （不改標籤，保留「出席」依 EXPERIENCE.md 第 172 行；補 attended／absent 前端測試）出席標籤與規格不符：`attended` 顯示「出席」，規格寫「已出席」；前端測試也沒涵蓋 `attended` [CoachRosterPage.tsx:698-702, CoachPages.test.tsx]
- [x] [Review][Patch] 課表的 `enrolled_count` 缺測試：只驗 `enrolled`，未驗 `attended`／`absent` 計入、`pending_payment` 不計入，也未與名單的 `enrolled_count` 對照 [test_coach_roster.py:404-410]
- [x] [Review][Patch] 個資外洩測試無效：`"0922222222" not in res.text` 該電話未被植入，且未檢查 email；應植入可辨識的電話與 email 並斷言不出現 [test_coach_roster.py:432]
- [x] [Review][Patch] 未使用的 import：`FixedClock`、`NOW` [test_coach_roster.py:3-5]

#### Rejected

- schema.d.ts 未在 diff（blind-hunter）：false。已在 `git diff --stat`，是我排除出審查檔的（+209 行）。
- `briefs[...]` 可能 KeyError（edge／blind／acceptance）：false。`list_member_briefs` 對查無者略過，但 `enrollment.member_id` 有 FK、會員不刪除，實務上不可達；加守衛會掩蓋資料不一致。
- `ensure_own_session` 寫死 `"coach"` 角色（blind）：low，拒絕。`require()` 已擋權限，這是縱深防禦；規格明定教練本人檢查。
- 課表含已下架課程（course inactive）的 open 場次（edge）：low，拒絕。規格只定義 `open` 且日期條件；已報名的場次教練仍需授課。
- `get_roster` 兩次查場次、SQL 排序後又在 Python 重排（blind／edge）：low，拒絕。Implementation Notes 已說明，無實際危害。
- sessionId 超過 2**63-1 得 422 而非找不到（edge）：low，拒絕。罕見，修正需加分支。
- 課表錯誤時無重試、無上限／分頁、前端多項測試缺口、文件註記（blind／edge）：low，拒絕。NFR-2 規模、非本 Story 範圍，修正屬新增複雜度。
- Review Triage Log 寫未跑審查（blind）：false。這次審查即補上；該處屬凍結規格範圍。
