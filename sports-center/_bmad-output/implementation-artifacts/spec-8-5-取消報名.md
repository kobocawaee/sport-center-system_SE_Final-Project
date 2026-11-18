---
title: 'Story 8.5 取消報名'
type: 'feature'
created: '2026-11-19'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-8-4-額滿候補與候補截止.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員報名後無法在場次開始前自行取消；名額與款項無法釋出。

**Approach:** 新增 `POST /enrollments/{id}/cancel`（本人）；`domain/refund.py` 新增課程退款純函式；`enrolled` 取消後呼叫 6.1 退款；補 `EnrollmentSource.apply_refunded` 的「須已 `cancelled`」防線（8.3 留給本張的 deferred）。

## Boundaries & Constraints

**Always:**
- `cancel_enrollment`（`courses/service.py` 入口，`open_uow`）：先無鎖讀報名 → `ensure_self`（他人 404，先於任何鎖）→ 鎖順序 `identity.lock_member` → 鎖 `course_session` 列 → 鎖報名列 → 狀態不是 `enrolled`／`waitlisted`／`pending_payment` 回 422 `ENROLLMENT_NOT_CANCELLABLE` → `start_at <= now`（含剛好）回 422 `SESSION_STARTED` → 改 `cancelled` → `enrolled` 且 `amount_payable > 0` 且可退金額 > 0 時 `payments.refund(uow, principal, "enrollment", id, 可退金額)`。狀態檢查先於「已開始」檢查（`attended`／`absent` 必然已開始，要回 `ENROLLMENT_NOT_CANCELLABLE`）。停權中仍可取消（不呼叫 `assert_not_suspended`）。
- 課程退款判斷在 `domain/refund.py`：`session_refund(amount, start_at, now, hours_before)`＝開始前 ≥ `hours_before` 小時（含剛好）全額，否則 0；`hours_before` 讀 `RuleParams` 的 `session_cancel_refund_hours_before`（預設 24），純函式不讀資料庫、不取時間。
- 回應 `CancelEnrollmentOut`：`id`、`status`（`cancelled`）、`refund_amount`（int，無退款為 0）。只接會員（`require("enroll")`，員工 403、訪客 401）。不需 Idempotency-Key：重送時狀態已是 `cancelled`，回 `ENROLLMENT_NOT_CANCELLABLE`，不會重複退款。
- 取消 `waitlisted` 不退款；`pending_payment` 無退款；取消 `waitlisted` 後順位由派生值自然前移。
- `EnrollmentSource.apply_refunded` 加防線：報名不存在回 `NOT_FOUND`、狀態不是 `cancelled` 回 `ENROLLMENT_NOT_CANCELLABLE`（停課路徑已先改狀態，行為不變）。
- 錯誤碼註冊於 `courses/errors.py`：`ENROLLMENT_NOT_CANCELLABLE`（422）。前端 `errors.ts` 補中文訊息。權限只用 `enroll`。時間只經 `uow.now`；Router／Repository 不出現 `commit(`；錯誤只拋 `DomainError`。
- API 改後 `gen:api`、先 `git add schema.d.ts` 再 `check:api`。

**Never:**
- **不做遞補**：`promote_waitlist` 屬 Story 8.6，目前不存在，本張不呼叫、不建立、不寫佔位呼叫。取消 `enrolled`／`pending_payment` 後的遞補（epics 8.5 AC5、AC8）與「有空位時候補者與直接報名的優先順序」留給 8.6，已記入 deferred-work。
- **不做前端取消畫面**：「查詢報名紀錄頁」要到 8.9 才建立，沒有地方放「取消報名」鈕與確認對話（顯示可退金額）；留給 8.9，已記入 deferred-work。本張前端只補 `errors.ts` 與 `gen:api`。
- 不做報名紀錄查詢、教練端（8.7）、點名（8.8）、並行測試（8.10）。不新增權限鍵、npm／Python 套件、migration；不改 Epic 1～7 既有行為；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 剛好 24 小時 | `enrolled` 已付 400，開始 11-08 10:00，NOW=11-07 10:00:00 | 200，退款 400，`cancelled` | N/A |
| 差 1 秒 | NOW=11-07 10:00:01 | 200，`refund_amount=0`，無退款列，`cancelled` | N/A |
| 已開始 | NOW ≥ 開始 | 422，狀態不變 | `SESSION_STARTED` |
| 候補中 | `waitlisted` | 200，無退款，其餘候補順位前移 | N/A |
| 待繳費 | `pending_payment` | 200，無退款 | N/A |
| 不可取消 | `cancelled`／`attended`／`absent` | 422 | `ENROLLMENT_NOT_CANCELLABLE` |
| 他人／員工／訪客 | A 取消 B 的報名／員工／訪客 | 404／403／401 | N/A |
| 停權中 | 停權中取消 `enrolled` | 200（照常退款） | N/A |
| 參數可調 | `session_cancel_refund_hours_before`＝48 | 全額退費界線隨之改變 | N/A |
| 重送 | 取消成功後再送 | 422，無第二筆退款 | `ENROLLMENT_NOT_CANCELLABLE` |

</frozen-after-approval>

## Code Map

- `backend/app/domain/refund.py` -- 新增 `session_refund`。
- `backend/app/modules/courses/{service,router,schemas,errors,payable}.py` -- `cancel_enrollment`、`POST /enrollments/{id}/cancel`、`CancelEnrollmentOut`、錯誤碼、`apply_refunded` 防線。
- `backend/app/modules/booking/service.py:296` -- 取消預約範本（本人檢查先於鎖、同交易退款）。
- `backend/tests/{unit,integration}/`、`test_permission_matrix.py:161` -- 測試與矩陣新列（`member`）。
- `frontend/src/shared/errors.ts`、`frontend/src/api/schema.d.ts`。

## Tasks & Acceptance

**Execution:**
- [ ] `backend/app/domain/refund.py`、`courses/{payable,schemas,errors,service,router}.py` -- 實作
- [ ] `backend/tests/` -- 涵蓋 I/O 矩陣（含 24h 邊界 ±1 秒、參數 48、停權、他人／員工／訪客、重送、`apply_refunded` 防線）、`test_permission_matrix` 新列
- [ ] `frontend/src/api/schema.d.ts`、`shared/errors.ts` ＋測試 -- `gen:api`、`git add`、`check:api`、錯誤訊息
- [ ] `deferred-work.md`、`sprint-status.yaml` -- 標記 8.3 的 `apply_refunded` 防線已處理；新增給 8.6（取消後遞補、優先順序）、8.9（取消報名畫面）、文件 B／C／D 同步；狀態更新
- [ ] 變異驗證（不留在程式裡）-- 邊界 `>=` 改 `>`、移除狀態檢查、移除 `ensure_self`，各自對應測試失敗

**Acceptance Criteria:**
- Given `enrolled` 已付 400，when 開始前剛好 24 小時取消，then 退款 400、`cancelled`；差 1 秒則成功但無退款。
- Given 場次已開始，when 取消，then 422 `SESSION_STARTED`、狀態不變。
- Given 候補／待繳費報名，when 取消，then 無退款、`cancelled`。
- Given `cancelled`／`attended`／`absent`，when 取消，then 422 `ENROLLMENT_NOT_CANCELLABLE`。
- Given 他人／員工／訪客，when 呼叫，then 404／403／401。

## Spec Change Log

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠
- `docker compose exec web npm test` -- 全綠
- `npm run check:api`（主機 `frontend/`，先 `git add` schema）-- 結束碼 0

### Review Findings

- [x] [Review][Patch] 補測試：`enrolled` 且 `amount_payable` 為 0／NULL 取消，應回 200、`refund_amount == 0`、不新增 refund 列 [backend/tests/integration/test_cancel_enrollment.py]
- [x] [Review][Defer] 取消與停課／兩次取消的並行測試（鎖順序、只退一次）— deferred: 已記在 deferred-work.md 的 8.8／8.10 條目，不重複新增
- [x] [Review][Defer] `SESSION_STARTED` 在 `errors.ts` 的文案是「無法報名」，取消情境語意不符 [frontend/src/shared/errors.ts:73] — deferred: 已記在 deferred-work.md，8.9 做畫面時寫取消專屬文案

#### Rejected

- 退款金額取自 `amount_payable` 而非付款帳：`payments.refund` 內已以 `refund_totals` 檢查 `REFUND_EXCEEDS_PAYMENT`，且與 `cancel_session` 既有寫法一致（false）。
- `enrolled` 有金額卻無付款列而卡 422：`enrolled` 只由付款成功轉入，正常資料不會出現（false）。
- 場次已 `cancelled` 仍有有效報名：停課會同交易取消全部有效報名，不可能出現（false）。
- 規則參數缺值使 `int()` 失敗：uow 例外會整筆回滾，狀態不會殘留；該參數為既有種子規則（false）。
- 取消後未遞補候補：規格明訂屬 Story 8.6，已記在 deferred-work（依規格不處理）。
- `apply_refunded` 沿用 `ENROLLMENT_NOT_CANCELLABLE`：僅內部防線路徑的訊息不精確，使用者不會遇到（low，不值得改）。
- 時間為 naive 會 TypeError：`start_at`、`uow.now` 皆為 aware（false）。
- 規格 status／checkbox 未更新、docstring 寫死 24 小時、import 順序、測試雜訊、deferred-work 格式、path 邊界測試、refund 列欄位斷言、稽核通知：改規格不採納；其餘為純外觀或規格範圍外（low，不值得改）。
