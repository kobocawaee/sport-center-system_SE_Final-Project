---
title: 'Story 8.3 瀏覽與報名課程'
type: 'feature'
created: '2026-11-18'
baseline_commit: '71b1141bdc50dec0336934512137025680162af6'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-2-課程場次排定與停課.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 課程與場次已能維護（8.1、8.2），會員卻看不到場次、不能付款報名；停課也還沒連動報名與退款。

**Approach:** 建 `enrollment` 表與 `EnrollmentPayable`（`source_type=enrollment`，沿用 `POST /payments`）；`GET /sessions` 補會員分支與管理端人數；補 8.2 延後的停課連動；前端加 `/m/courses` 場次清單與報名（接 `/pay`）。

## Boundaries & Constraints

**Always:**
- Migration 0019 手寫：`enrollment`（`id`、`member_id`、`session_id`、`status`、`enrolled_at`、`amount_payable` NULL、`payment_deadline` NULL）；`status IN ('enrolled','waitlisted','pending_payment','cancelled','attended','absent')`；partial unique `uq_enrollment_active (member_id, session_id) WHERE status IN ('enrolled','waitlisted','pending_payment')`；索引 `(session_id, status, enrolled_at)`。
- `EnrollmentPayable`（`courses/payable.py`，在 `create_app` 以 `register_source_if_absent` 註冊）：`target`＝場次 id（付款前無來源列）；只接會員（員工 `FORBIDDEN`）。`prepare` 鎖順序：`identity.lock_member` → 鎖 `course_session` 列 → `assert_not_suspended(uow, member_id, taipei_date(uow.now))` → 課程須 `active`（`COURSE_INACTIVE`）→ 場次 `open`（`SESSION_NOT_OPEN`）→ `start_at > now`（`SESSION_STARTED`，剛好開始也算已開始）→ 已有有效報名（`ALREADY_ENROLLED`）→ 占用（`enrolled`＋`attended`＋`absent`＋`pending_payment`）≥ `seat_limit`（`SESSION_FULL`）。金額＝`simple_amount(price, identity.get_discount_rate(身分別, 交易當天))`。`apply_paid` 重跑同樣檢查後 INSERT `enrolled`（`amount_payable`、`enrolled_at=now`）；INSERT 在 savepoint 內，違反 `uq_enrollment_active` 轉 `ALREADY_ENROLLED`。
- `lock_for_refund`（member → session → enrollment）、`apply_refunded`（只確認存在）要實作；`request_refund`、`refund_preview` 拋 `VALIDATION_ERROR`（取消報名由 8.5 做）。`payments/service.py` 的 `pay_online` 把 `ALREADY_ENROLLED` 與 `ALREADY_PAID` 同樣走「重查同 key 回放」，無回放則原樣拋出原錯誤碼（雙擊同 key 只一筆）。
- `GET /sessions` 改為「已登入、依 `allows()` 分流」：具 `manage_course` 走管理分支（參數照 8.2，另附 `enrolled_count`、`waitlist_count`、`pending_count`、`refundable_total`＝`enrolled` 者 `amount_payable` 加總）；具 `enroll`（會員）走會員分支：只回課程 `active`、場次 `open`、`start_at > now`，`status`／`from`／`to`／`course_id` 無效、不回人數，含 `remaining_seats`（≥0）與 `amount_payable`（依身分別，與 prepare 同一函式）；其餘 403、訪客 401。`SessionOut` 新欄位皆可為 null（只在對應分支有值）。`test_permission_matrix` 的該列改列 `SPLIT`。
- 停課連動（8.2 deferred）：`cancel_session` 同交易：鎖順序 member → course → session → enrollment。①無鎖讀受影響報名（`enrolled`／`waitlisted`／`pending_payment`）→ ②依 member_id 升冪鎖會員 → ③鎖課程與場次 → ④鎖住後重讀 → ⑤出現未鎖會員回 409 `SESSION_ENROLLMENT_CHANGED`（details 帶最新人數）→ ⑥逐筆報名改 `cancelled`、`enrolled` 者以 `payments.refund` 全額退款（金額＝`amount_payable`，>0）、每位會員 `uow.notifier.notify(..., "session_cancelled", {course_name, session_start})`。任一步失敗整筆回滾。已開始（`start_at <= now`）的場次不可停課，回 422 `SESSION_STARTED`（避免對已上完的課退款）。
- 錯誤碼註冊於 `courses/errors.py`：`SESSION_FULL`（409）、`ALREADY_ENROLLED`（409）、`SESSION_ENROLLMENT_CHANGED`（409）、`COURSE_INACTIVE`、`SESSION_NOT_OPEN`、`SESSION_STARTED`（422）；`SUSPENDED` 沿用 compliance 的。前端 `errors.ts` 補文案（EXPERIENCE.md 第 217、267、270 行），並另加兩條規則：
  - `SESSION_STARTED` 的全域文案是給會員報名用（第 270 行「這個課程或場次目前無法報名」＋建議行「請改選其他場次」）；停課對話收到此碼時改用專屬文案「場次已開始，無法停課」，不帶建議行（`ConfirmCancelSessionDialog` 自己轉換，不沿用全域訊息）。
  - `SESSION_FULL` 本張只顯示主訊息「這個場次已額滿」，**不帶**第 267 行的建議行「您可以加入候補」（候補按鈕要到 8.4 才有）；8.4 再補建議行。
- 前端：新增會員頁 `/m/courses`（`enroll` 權限路由，導覽列與手機「更多」補「課程」）：場次卡（課程名、教練、教室、日期時間、「剩 N 名」或「額滿」徽章、實付金額）、「報名」→ `/pay?source_type=enrollment&target=<session_id>&return_to=/m/courses`；空狀態「目前沒有開放報名的場次」；`SESSION_FULL`、`SUSPENDED` 等錯誤於 `/pay` 以既有機制顯示。員工端 `SessionsPanel` 顯示報名與候補人數；`ConfirmCancelSessionDialog` 後果行改為受影響人數與退款總額（EXPERIENCE.md 第 322 行），`SESSION_ENROLLMENT_CHANGED` 時重新載入清單。用 `components/ui/`，桌面與手機可用。
- API 改後 `gen:api`、先 `git add schema.d.ts` 再 `check:api`。依賴方向：courses 只 import identity／venues／compliance／payments 的 `public`／service（付款來源註冊同 access 模式）；時間只經 `uow.now`；Router／Repository 不出現 `commit(`；錯誤只拋 `DomainError`；權限只用 `enroll`、`manage_course`。

**Never:**
- 不做候補（`POST /sessions/{id}/waitlist`、順位、截止 job、`SESSION_NOT_FULL`、`WAITLIST_CLOSED`＝8.4）、取消報名與課程退款判斷（8.5）、遞補與逾期 job（8.6）、教練端（8.7）、點名（8.8）、報名紀錄查詢與首頁待繳費區（8.9）、並行測試（8.10）。前端額滿時只顯示「額滿」與 `SESSION_FULL` 訊息，**不**顯示加入候補（8.4 接上）。此為偏離 epics 8.3 AC「前端詢問是否加入候補」之處，須記入 deferred-work 給 8.4。
- 不新增權限鍵、`require_any`、npm／Python 套件；不改 Epic 1～7 既有行為（例外：`payments/service.py` 的重複判斷、`main.py` 註冊、`permission_matrix`、`errors.ts`）；不 commit；不派審查子代理；`seed-demo` 不新增報名。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 報名成功 | 一般會員、剩 2 名、付款成功 | `enrolled`、`amount_payable=400`；`payment` 一列 400、`source_type=enrollment` | N/A |
| 長者 | 同場次 | 實付 200（400×0.5） | N/A |
| 付款失敗 | outcome=failure | 無 `enrollment`、無 `payment` | N/A |
| 停權中 | 報名 | 422，不扣款 | `SUSPENDED` |
| 重複報名 | 已有 enrolled／waitlisted／pending_payment | 409 | `ALREADY_ENROLLED` |
| 不可報名 | 課程下架／場次停課／已開始 | 422，不扣款 | `COURSE_INACTIVE`／`SESSION_NOT_OPEN`／`SESSION_STARTED` |
| 額滿 | 2 enrolled，第三人報名 | 409，無 `payment`、無 `enrollment` | `SESSION_FULL` |
| 名額計算 | 1 pending_payment＋1 attended＋cancelled 若干 | 占 2，視為額滿；cancelled 不占 | `SESSION_FULL` |
| 雙擊 | 同 key 兩次（含並行） | 一筆報名、一筆付款，第二次回第一次結果 | N/A |
| 員工／訪客報名 | `POST /payments` | 403／401 | `FORBIDDEN`／`UNAUTHENTICATED` |
| 場次清單 | 會員／管理者 | 會員：僅可報名場次含剩餘名額與實付；管理者：全部場次含人數與 `refundable_total` | 其他角色 403 |
| 停課 | 2 enrolled（各 400）、1 waitlisted、1 pending_payment | 4 筆 `cancelled`；2 筆 400 退款；4 則 `session_cancelled` | 失敗全回滾；已開始 422（停課對話顯示「場次已開始，無法停課」）；停課中有新報名者 409 `SESSION_ENROLLMENT_CHANGED` |

</frozen-after-approval>

## Code Map

- `backend/app/modules/access/payable.py` -- 購票來源範本（`_amount` 折扣、`lock_for_refund`、`_resolve`）；`booking/payable.py` 為 `apply_refunded` 範本。`create_app` 註冊處見 `app/main.py`。
- `backend/app/modules/payments/service.py` -- `pay_online`、`_replay`；`pay` 內 `apply_paid` 在 savepoint 內，INSERT 須自帶 savepoint。`source.py` 協定 6 個方法。
- `backend/app/modules/venues/service.py:update_venue` -- 6.4 先讀、依 member 鎖、重讀、未鎖會員 409 的範本；`_close_reservations` 為退款＋通知範本。
- `backend/app/modules/courses/{service,repository,schemas,router,errors}.py` -- 8.2 已有 `cancel_session`、`list_sessions`、`SessionOut`；`router.py:list_sessions` 現為 `require("manage_course")`。
- `backend/app/modules/compliance/public.py` -- `assert_not_suspended`；`identity/public.py` -- `lock_member`、`get_member_category`、`get_discount_rate`、`list_member_briefs`。
- `backend/app/modules/identity/notification_service.py:69` -- `session_cancelled` 文案，payload 需 `course_name`、`session_start`（datetime）。
- `backend/tests/integration/test_permission_matrix.py:156` -- `GET /api/v1/sessions` 列改 SPLIT；`POST /api/v1/payments` 已有 enrollment 來源參數化可參考。
- `frontend/src/features/courses/{SessionsPanel,ConfirmCancelSessionDialog,courseApi}.tsx`、`features/tickets/TicketShopPage.tsx`（會員清單範本）、`features/payments/PaymentPage.tsx`（已支援 enrollment）、`features/member/MemberShell.tsx`、`App.tsx`、`shared/errors.ts`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0019_enrollment.py` -- 建表、partial unique、索引
- [x] `backend/app/modules/courses/{payable,repository,schemas,service,router,errors}.py`、`payments/service.py`、`main.py` -- 來源、會員／管理分支、停課連動、錯誤碼
- [x] `backend/tests/{unit,integration}/` -- 涵蓋 I/O 矩陣、停權報名（含停權中取消既有報名不在本張）、courses 依賴方向、停課連動與回滾、`GET /sessions` 兩分支、permission matrix SPLIT
- [x] `frontend/src/api/schema.d.ts` -- `gen:api`、`git add`、`check:api`
- [x] `frontend/src/features/courses/`（會員場次頁、員工面板與停課對話）、`App.tsx`、`MemberShell.tsx`、`shared/errors.ts` ＋測試
- [x] `deferred-work.md`、`sprint-status.yaml` -- 標記已處理的 8.3 條目；新增「給 Story 8.4」條目：epics 8.3 AC「額滿時前端詢問是否加入候補」延後到 8.4（含候補確認對話，EXPERIENCE.md 第 311 行），並於 8.4 補回 `SESSION_FULL` 建議行「您可以加入候補」；新增：已開始場次不可停課的決定、`course` 狀態與報名的競態、新端點／表／錯誤碼給文件 B／C／D；狀態更新
- [x] 變異驗證（不留在程式裡）-- 名額計算少算 pending_payment、停課不退款、同 key 不回放，各自對應測試失敗

**Acceptance Criteria:**
- Given 剩 2 名，when 一般會員與長者各自付款報名，then 實付 400／200，`enrollment`、`payment` 各一列。
- Given 額滿、停權、重複報名、不可報名，when 報名，then 依矩陣回對應錯誤碼且無 `payment`。
- Given 4 筆有效報名的場次，when 營運主管停課，then 依矩陣全部連動；任一步失敗全回滾。
- Given 會員與管理者，when `GET /sessions`，then 各得其分支內容；其他角色 403、訪客 401。

## Implementation Notes

- 後端：migration 0019；`courses/payable.py`（`EnrollmentSource`、`member_amount` 供清單與付款共用）；`repository.py` 加報名查詢與管理分支人數；`service.py` 的 `list_sessions` 依 `allows()` 分流、`cancel_session` 連動（member → course → session → enrollment，6.4 風格）；`router.py` 的 `require_session_viewer`；`payments/service.py` 的 `REPLAYABLE_CODES`；`main.py` 註冊來源。
- 前端：`MemberCoursesPage.tsx`（`/m/courses`，`enroll`）、導覽加「課程」、`SessionsPanel` 人數欄、`ConfirmCancelSessionDialog` 人數與退款總額、`SESSION_STARTED` 停課專屬文案、`errors.ts` 文案（`SESSION_FULL` 不帶建議行）。
- 與規格的小差異：會員呼叫 `GET /sessions` 帶越界 `course_id` 仍回 400（參數格式照常驗證）；`test_payment_ledger.py` 的「未註冊來源」測試改為先 `unregister_source("enrollment")`；8.2 的 `test_course_sessions.py` 改為會員可讀清單、管理分支含人數。
- 變異驗證（已還原）：名額計算少算 `pending_payment` → 1 個失敗；停課不退款 → 2 個失敗；同 key 競態不回放（`REPLAYABLE_CODES` 去掉 `ALREADY_ENROLLED`）→ 1 個失敗。
- 驗證：後端全套（含新測試）除 `test_payment_ledger` 一項已修正外全綠；前端 540 passed；`tsc -b` 無錯；`check:api` 通過。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0
