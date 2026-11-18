---
title: 'Story 8.2 課程場次排定與停課'
type: 'feature'
created: '2026-11-18'
baseline_commit: 'b27d5315c61419746b399b32dd0d9717432bf77a'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-1-課程維護.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 課程有了（8.1）卻沒有場次，營運主管無法排定開課時間，也無法把某場停課。

**Approach:** 在 `courses` 模組新增 `POST /courses/{id}/sessions`（排定）、`GET /sessions`（場次清單，依 E-17 為單一端點，本張只開放 `manage_course`）、`POST /sessions/{id}/cancel`（停課），皆 `manage_course`；新增純函式 `domain/time_slots.within_venue_hours`；前端在 `/s/courses` 每門課加「場次」面板（清單、排定表單、停課確認）。本張的停課**只把場次改為 `cancelled`**，報名、退款、通知待 `enrollment`（8.3）存在後補（見 Never 與決定）。

## Boundaries & Constraints

**Always:**
- 排定（`start_at`、`end_at`）：教室與教練取自課程；先鎖課程列（`FOR UPDATE`，與 8.1 `PATCH /courses` 同序）；`start_at`／`end_at` 為 ISO 時間，無時區視為台北時間；`end_at <= start_at` 回 400 `VALIDATION_ERROR`（欄位 `end_at`，訊息不含輸入值）；`start_at <= uow.now` 回 422 `SLOT_IN_PAST`（沿用 booking 已註冊的碼）。
- `domain/time_slots.within_venue_hours(start, end, open_time, close_time)`：同一台北日期且落在開閉館內（不要求整點，等於邊界可）；否則拋 `OUTSIDE_OPENING_HOURS`，`details` 帶 `open_time`／`close_time`（`HH:MM`，同 booking）。純函式、無 I/O、不取時間，單元測試涵蓋。跨日場次視為超出營業時間。
- 寫入時填 `session_date`＝`start_at` 的台北日期。EXCLUDE 違反（`ex_course_session_classroom`／`ex_course_session_coach`，用 savepoint 以約束名辨識）→ 409 `COURSE_SCHEDULE_CONFLICT`，`details.sessions` 列衝突的場次（id、課程名、開始／結束、`reason` coach／classroom），**不帶 `context`**；頭尾相接不算衝突；已停課場次不參與衝突。回 201，`status=open`。
- 教室容量、開放時間讀 `venues.public.get_venue`；課程下架、教室維修或停用皆不擋排定（8.1 已決定不擋）。
- `GET /sessions`（依 E-17，不另設 `/manager/sessions`）：`require("manage_course")`，本張**不回報名與候補人數**；可選參數 `status`（`open`＝開課且尚未結束、`cancelled`＝停課、`ended`＝`open` 且 `end_at <= uow.now`）、`from`／`to`（`session_date` 含頭尾，ISO 日期）、`course_id`（`Query(ge=1, le=2**63-1)`，超出範圍回 400 `VALIDATION_ERROR`）；不帶參數回全部場次；欄位 `id、course_id、course_name、coach_id、coach_name、classroom_id、classroom_name、session_date、start_at、end_at、status`（DB 值 open／cancelled），依 `start_at, id` 排序；參數格式錯回 400 `VALIDATION_ERROR`（不含輸入值）。會員版本（只回未下架、開課、未開始、不回人數、含剩餘名額與實付金額）與人數留給 8.3，屆時在同一端點擴充；本張會員與其他角色一律 403、訪客 401。
- `POST /sessions/{id}/cancel`：場次 `open` → `cancelled`；場次不存在 404；已 `cancelled` → 409 `SESSION_ALREADY_CANCELLED`；先鎖課程列再鎖場次列（course → session）。回更新後的場次。已開始或已過去的場次本張不擋（記入 deferred-work，待 8.3 有報名後與退款一併決定）。
- 三個端點皆 `require("manage_course")`；`POST` 路徑 id `Path(ge=1, le=2**63-1)`，403 先於參數驗證；訪客 401。新端點進 `test_permission_matrix.py`（皆 `{"ops_manager"}`）。
- 錯誤碼 `SESSION_ALREADY_CANCELLED`（409）註冊於 `courses/errors.py`；前端 `errors.ts` 補 `SESSION_ALREADY_CANCELLED`＝「這個場次已停課」（EXPERIENCE.md 第 279 行，無建議行）；`COURSE_SCHEDULE_CONFLICT` 無 `context` 時建議行維持「請調整場次時間後再儲存。」；`OUTSIDE_OPENING_HOURS`、`SLOT_IN_PAST` 前端已有中文則沿用。
- 前端：課程列加「場次」入口，開啟面板：場次清單（用 `GET /sessions?course_id=`；日期、時間、狀態徽章「開課」success／「停課」danger、`open` 者有「停課」鈕）、排定表單（日期＋開始＋結束，台北時間，送出轉 ISO＋08:00）、409 時列衝突場次、停課確認用 AlertDialog（EXPERIENCE.md 第 308 行）：標題「停課」、`aria-describedby` 指向後果行區塊、執行鈕「確認停課」用 `button-destructive`、放棄鈕「返回」（次要按鈕，預設焦點在「返回」）；本張後果行只寫「停課後無法復原」，不顯示受影響人數與退款總額（待 8.3）；送出被後端拒絕時（第 312 行）對話保持開啟，於對話內以 `role="alert"` 就地顯示錯誤（主要原因＋建議行），焦點移到錯誤訊息，執行鈕恢復可按，不用 Toast、不自動關閉、空清單「尚無資料」＋「新增」；用 `components/ui/`，桌面與手機可用。
- API 改後 `gen:api`、先 `git add schema.d.ts` 再 `check:api`。依賴方向：courses 只 import identity／venues 的 `public`；時間只經 `uow.now`；入口 Service 才 `open_uow`；Router／Repository 不出現 `commit(`；錯誤只拋 `DomainError`。

**Never:**
- 不建 `enrollment` 表、不寫停課連動報名取消／退款／`session_cancelled` 通知（`Notifier`、Story 6.1 退款、`PayableSource` 皆不碰）；不做 `GET /sessions` 的會員部分與人數（8.3）、教練端（8.7）、並行測試（8.10）。停課連動以 deferred-work 條目標明「給 Story 8.3」，並附 epics 8.2 對應三條 AC 原文（見 Design Notes）。
- 不新增權限鍵、`require_any`、npm／Python 套件；不改 Epic 1～7 與 8.1 既有行為（只增 `main.py`、`errors.ts`、`statusLabels.ts`、`courseApi`／`CoursesPage` 的場次入口與測試）；不 commit；不派審查子代理。
- `seed-demo` 不新增課程場次。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 排定成功 | 教室 08:00–22:00，2026-11-08 10:00–11:00（NOW=11-05） | 201 `open`，`session_date=2026-11-08` | N/A |
| 超出營業時間 | 07:00–08:00／21:30–22:30／跨日 | 422 | `OUTSIDE_OPENING_HOURS` |
| 時間順序／過去 | `end<=start`／`start<=now` | 400／422 | `VALIDATION_ERROR`／`SLOT_IN_PAST` |
| 同教室重疊 | 已有 10:00–11:00 open；排 10:30–11:30／11:00–12:00 | 409／201 | `COURSE_SCHEDULE_CONFLICT` |
| 同教練他室重疊 | 同教練他教室 10:00–11:00；排 10:30–11:30 | 409，reason 含 coach | `COURSE_SCHEDULE_CONFLICT` |
| 停課時段再排 | 該時段場次已 `cancelled` | 201 | N/A |
| 停課 | open 場次 | 200 `cancelled`；其他場次不變 | N/A |
| 再停課／不存在 | 已 cancelled／id 不存在 | 409／404 | `SESSION_ALREADY_CANCELLED`／`NOT_FOUND` |
| 場次清單 | `GET /sessions`（不帶／`status=cancelled`／`course_id`／`from`,`to`） | 全部／僅停課／僅該課程／日期區間內；不含人數 | 參數格式錯 400 |
| 場次清單 course_id 越界 | `course_id=0`／`2**63` | 400，不回資料 | `VALIDATION_ERROR` |
| 權限 | 工作人員、教練、系統管理員、會員／訪客 | 403／401，不回資料（含 `GET /sessions`） | `FORBIDDEN`／`UNAUTHENTICATED` |

</frozen-after-approval>

## Code Map

- `backend/app/modules/courses/{router,service,repository,schemas,errors}.py` -- 8.1 已有；加場次函式。`repository.find_conflicts` 是「改課程」用，排定要另寫「新場次 vs 其他 open 場次」的衝突查詢；`get_course(for_update=True)` 可重用。
- `backend/app/modules/venues/public.py` -- `get_venue` 回 `open_time`、`close_time`；不改。
- `backend/app/domain/reservation_rules.py:22` -- `check_slot_format` 的營業時間檢查與 `OUTSIDE_OPENING_HOURS` details 寫法；新 `time_slots.py` 仿之但不整點、不依賴 booking。
- `backend/app/modules/booking/errors.py` -- `OUTSIDE_OPENING_HOURS`、`SLOT_IN_PAST` 已註冊，courses 不重註冊。
- `backend/migrations/versions/0018_course.py` -- `course_session` 欄位與兩條 EXCLUDE；本張不需新 migration。
- `backend/app/main.py`／`tests/integration/test_courses.py`、`test_permission_matrix.py` -- 掛載（courses router 已掛，`/sessions` 需另一 router（含 `GET`、`POST /{id}/cancel`））與測試範本。
- `frontend/src/features/courses/`、`shared/errors.ts`、`shared/statusLabels.ts` -- 面板與文案。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/domain/time_slots.py`＋`tests/unit/test_time_slots.py` -- `within_venue_hours`，涵蓋邊界、跨日、07:00／21:30
- [x] `backend/app/modules/courses/{schemas,repository,service,router,errors}.py`、`main.py` -- 排定、清單、停課與 `/sessions` router、`SESSION_ALREADY_CANCELLED`
- [x] `backend/tests/integration/test_course_sessions.py` -- 涵蓋 I/O 矩陣（含 EXCLUDE 衝突時無殘留列、停課後同時段可再排）
- [x] `backend/tests/integration/test_permission_matrix.py` -- 三個新端點（`POST /courses/{id}/sessions`、`GET /sessions`、`POST /sessions/{id}/cancel`）
- [x] `frontend/src/api/schema.d.ts` -- `gen:api`、`git add`、`check:api`
- [x] `frontend/src/features/courses/` 場次面板、排定表單、停課 AlertDialog（含失敗時對話保持開啟）＋測試；`errors.ts`（`SESSION_ALREADY_CANCELLED`）、`statusLabels.ts`（開課／停課徽章）補文案與測試
- [x] `_bmad-output/implementation-artifacts/deferred-work.md`、`sprint-status.yaml` -- 記錄停課連動待補（標明「給 Story 8.3」，附三條 AC 原文）、`GET /sessions` 會員版與人數待 8.3、已過去場次可停課、新端點／錯誤碼給文件 B／C／D；狀態更新
- [x] 變異驗證（不留在程式裡）-- 拿掉營業時間檢查、拿掉 savepoint 衝突轉換、停課不檢查已停課，各自對應測試失敗，還原後通過

**Acceptance Criteria:**
- Given 教室 08:00–22:00，when 排 07:00–08:00／21:30–22:30／跨日，then 皆 422 `OUTSIDE_OPENING_HOURS`；10:00–11:00 成功。
- Given 同教室已有 10:00–11:00 open 場次，when 排 10:30–11:30／11:00–12:00，then 409／成功。
- Given 同教練在他室有 10:00–11:00 場次，when 排 10:30–11:30，then 409 `COURSE_SCHEDULE_CONFLICT`。
- Given 該時段場次已 cancelled，when 另一場次排同教室同時段，then 成功。
- Given open 場次，when 停課，then `cancelled`；再停課 409 `SESSION_ALREADY_CANCELLED`。
- Given 工作人員、教練、系統管理員、會員、訪客，when 呼叫排定、`GET /sessions`、停課端點，then 訪客 401，其餘 403。

## Implementation Notes

- 後端：`domain/time_slots.py`、`modules/courses/{schemas,repository,service,router,errors}.py`（新 `sessions_router`，於 `main.py` 以 `course_sessions_router` 掛載）；排定在 `begin_nested()` 內 INSERT，以約束名辨識 EXCLUDE 後回 None，Service 再用 `find_overlaps` 組 `details.sessions`；外層交易隨 `DomainError` 回滾。停課鎖順序 course → session。
- 前端：`SessionsPanel.tsx`、`ConfirmCancelSessionDialog.tsx`；`CoursesPage` 每列加「場次」鈕；`courseRules` 加 `validateSession`／`toTaipeiIso`／`sessionServerError`；`errors.ts`（`SESSION_ALREADY_CANCELLED`）、`statusLabels.ts`（`course_session`）。排定的營業時間錯誤不帶「整點」建議行（見 deferred-work）。
- 測試：`tests/unit/test_time_slots.py`、`tests/integration/test_course_sessions.py`（33 個含參數化）、permission matrix 三列、前端 `SessionsPanel.test.tsx`、`courseRules.test.ts`、`errors.test.ts`。
- 變異驗證（已還原）：拿掉營業時間檢查 → 1 個失敗；EXCLUDE 違反不轉 409 → 1 個失敗；停課不檢查已停課 → 1 個失敗；排定不擋過去時間 → 1 個失敗；`ended` 篩選漏掉 `status='open'` → 原本沒人發現，補「已停課且已過去」測試後失敗，還原後通過。
- 驗證：後端全套 1799 passed；前端 528 passed；`tsc -b` 無錯；`check:api` 通過。
- 與 spec 的小差異：`GET /sessions` 回傳另含 `course_name`、`coach_name`、`classroom_name`；排定衝突的 `details.sessions` 含 `course_id`；PATCH 以外新增「同課程自己的場次重疊也是 409」與「下架課程、維修教室仍可排定」測試。

## Spec Change Log

## Review Triage Log

## Design Notes

- **範圍決定（人委派、本張定案）**：epics 8.2 的停課連動（取消報名、退款、通知）依賴 8.3 才建立的 `enrollment`，本張不做，避免提前建表。epics 8.2 中對應的三條 AC（4 筆報名皆取消與退款、4 則通知、回滾無退款列）因此延後到 8.3 之後補（記入 deferred-work），不在本張驗收。
- `GET /sessions` 依 E-17（sprint-change-proposal-2026-11-12）：同一端點，權限分流；本張只實作 `manage_course` 分支且不回人數，8.3 補會員分支與人數，不得改成 `/manager/sessions` 或 `/courses/{id}/sessions`。
- **deferred-work 條目（實作時照寫，`source_spec` 為本檔，標題「給 Story 8.3」）**：停課連動（取消報名、退款、通知、確認對話顯示受影響人數與退款總額）待 `enrollment` 存在後補。epics 8.2 原文三條 AC：
  1. Given 場次有 2 位 `enrolled`（各付 400）、1 位 `waitlisted`、1 位 `pending_payment`／When 營運主管停課／Then 4 筆報名皆 `cancelled`；2 位 `enrolled` 各有一筆 400 的退款；候補與待繳費者無退款
  2. And 4 位會員各收到一則 `session_cancelled` 通知
  3. Given 停課過程中任一步失敗／When 交易回滾／Then 場次與報名維持原狀，無退款列
  （①②同屬一個 Given；`session_cancelled` 通知 payload 依 spec-2-9。）
- 排定時 `start_at <= now` 回 `SLOT_IN_PAST`：epics 未寫，視為合理防呆；若 8.3 測試需要過去場次，直接以 SQL 插入。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠（api 非 demo 模式）
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0

**Manual checks:**
- 以 `demo_ops` 登入 `/s/courses`：為課程排定場次、衝突時顯示衝突清單、停課；桌面與手機寬度。

### Review Findings

- [x] [Review][Patch] 開始與結束時間一方有時區、一方無時區時，`end_at <= start_at` 檢查被略過，反向區間會打到 `ck_course_session_time_order` 回 500 [backend/app/modules/courses/schemas.py:95、service.py:124-133]（修法：`create_session` 在 `to_taipei` 後再檢查 `end <= start`，拋 `VALIDATION_ERROR` field `end_at`；補「naive 開始＋`Z` 結束」與非 +08:00 時區跨日的測試）
- [x] [Review][Patch] 停課對話框 `AlertDialogDescription asChild` 的子元素自帶 `id="cancel-session-consequence"`，蓋掉 Radix 產生的 id，Content 的 `aria-describedby` 指到不存在的元素 [frontend/src/features/courses/ConfirmCancelSessionDialog.tsx:59-66]（修法：拿掉自訂 id）
- [x] [Review][Defer] 已開始或已結束的 `open` 場次仍可停課，面板無「已結束」標示與按鈕限制；8.3 連動退款會對已上完的課退款 [service.py:152-166、SessionsPanel.tsx] — deferred: 規格已接受過去場次可停課，8.3 引入報名與退款時一併決定規則
- [x] [Review][Defer] 停課沒有記錄 `cancelled_at`／`cancelled_by` [migrations/versions/0018_course.py] — deferred: 8.3 退款與通知若需要再加欄位（unverified medium）
- [x] [Review][Defer] 場次面板關閉後焦點是否回到「場次：{name}」觸發鈕，且面板開啟時是否捲入視野 [SessionsPanel.tsx、CoursesPage.tsx:177] — deferred: 未驗證（unverified medium）；需實測 EXPERIENCE.md 的焦點規則
- [x] [Review][Defer] 測試以 import 時的 `datetime.now()` ＋ 3 天、SQL `now()` 組時間，22–24 時執行可能跨午夜影響 `session_date` 與 from／to 篩選 [tests/integration/test_course_sessions.py] — deferred: 未驗證（unverified medium）；需在 22:00 後實跑確認

#### Rejected

- `schema.d.ts`、`sprint-status.yaml` 不在 diff（false）：兩檔皆在提交 af40cf0，是審查 diff 排除了它們。
- `insert_session` 重拋非 EXCLUDE 的 IntegrityError（low）：課程列已鎖，FK 不會違反，除了第一項的反向區間，無可達路徑。
- 極端年份造成 `to_taipei` OverflowError（low）：實務不會遇到，修法要加例外分支。
- 教室 `close_time` 為 00:00 或早於開館（low）：教室設定本身的問題，不在 8.2 範圍。
- 409 的 `details.sessions` 因併發停課為空（low）：極窄競態，後果只是清單為空。
- `from` 晚於 `to` 回空清單（low）：呼叫端自己的錯，修法要新增驗證。
- 面板開著時課程被編輯，教室與教練顯示舊值（low）：面板開啟時列表不可操作，影響極小。
- 停課對話框遇 NOT_FOUND／ALREADY_CANCELLED 仍可重按（low）：每次只重複同一錯誤，無副作用。
- 先查營業時間還是先查已過去的順序（low）：兩者皆為 4xx，規格未規定先後。
- `GET /sessions` 無分頁（low）：管理端資料量小。
- Spec Change Log 為空、deferred-work 交叉參考不完整（low）：修法是改規格／文件，不處理。
- 測試斷言偏弱、重新取得清單未被斷言、import 順序、`within_venue_hours` 未驗證前置條件（low）：純風格或只影響測試強度。
