---
title: 'Story 8.9 查詢報名紀錄'
type: 'feature'
created: '2026-11-19'
status: 'done'
baseline_commit: '91e2ca2f6af8ef3182b7245fe995a45c2281d1b7'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-8-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-4-10-查詢場地預約紀錄.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員報名後沒有地方看狀態：候補順位、待繳費（含遞補後）沒有付款入口，也無法取消報名；首頁「待繳費」區只有場地預約，付款頁不認 `enrollment_id`。

**Approach:** 依 `epics.md` Story 8.9：`GET /enrollments/me`；「我的紀錄」加「課程報名」分頁（含取消報名）；首頁待繳費區併入課程待繳費；`/pay` 接 `enrollment_id`；處理 deferred-work 中指給 8.9 的前端條目。

## Boundaries & Constraints

**Always:**
- `GET /enrollments/me` 掛既有權限鍵 `enroll`（員工 403、訪客 401）；只回本人；依場次 `start_at`、`id` 由新到舊；不做 `status` 篩選（epics 未要求）。
- 每筆含 `id`、`status`、`amount_payable`、`session{id, course_name, classroom_name, coach_name, session_date, start_at, end_at, status}`、`waitlist_position`（僅 `waitlisted`，即時計算，其餘 `null`）、`payment_deadline`／`server_now`（僅 `pending_payment`，其餘 `null`）、`refundable_amount`（僅 `enrolled`；用 `session_refund` 與規則參數 `session_cancel_refund_hours_before`，其餘 `null`）、`cancellable`（`enrolled`／`waitlisted`／`pending_payment` 且 `start_at > now`）。欄位恆存在，不適用者為 `null`（同 4.10）。不新增 migration、權限鍵、規則參數、套件。
- 取消報名（deferred 8.5）：沿用 `POST /enrollments/{id}/cancel`，不新增端點。確認對話：`enrolled` 且 `refundable_amount>0` 首行「取消後可退回 NT$ X」，`enrolled` 退 0 寫「取消後不退款」，候補／待繳費寫「尚未付款，取消不會產生退款」；成功 Toast 顯示實際 `refund_amount`；`ENROLLMENT_NOT_CANCELLABLE`、`SESSION_STARTED` 對話保持開啟、就地 `role="alert"` 並重新取得清單；`SESSION_STARTED` 在對話內用取消專屬文案「場次已開始，無法取消報名」（不改通用文案）；UNAUTHENTICATED 登出。不能取消時鈕用 `aria-disabled`＋同列可見說明（同 4.10 `CancelAction`）。
- 分頁登記於 `recordTabs.ts`：`value: "courses"`、標籤「課程報名」、`permission: "enroll"`，順序在「票券與入場」之後、「付款紀錄」之前。狀態詞用 `STATUS_LABELS.enrollment`（新增：enrolled 已報名、pending_payment 待繳費、attended 出席、absent 缺席、cancelled 已取消；候補徽章寫「候補順位 N」，warning）；徽章 variant 依 EXPERIENCE.md L172；不只靠顏色。場次 `status=cancelled` 的列於徽章旁加「場次已停課」。空狀態「目前沒有報名紀錄」＋「瀏覽課程」（連 `/m/courses`）。
- 待繳費列：「請於 ‹MM/DD HH:mm› 前完成繳費（剩約 ‹remaining›）」＋「前往付款」→ `/pay?source_type=enrollment&enrollment_id={id}&return_to=/m/records?tab=courses`；`aria-label`＝「前往付款：‹課程名› ‹MM/DD›（‹週›）‹時段›」；剩餘時間以 `server_now` 與取得當下瀏覽器時間之時差計算（同 `useMyReservations`）；已逾期顯示「已逾期」＋小字「系統將取消這筆報名」，以主訊息「已超過繳費期限，無法付款」取代按鈕，並重新取得一次清單（每筆只一次）。把 `reservationRows.tsx` 的 `DeadlineSentence`、`PayAction` 一般化（參數化小字名詞與付款連結），既有預約的輸出與測試不變。
- 首頁待繳費區：併入 `GET /enrollments/me` 的 `pending_payment`（含遞補），與場地預約合併後依期限近→遠排序，最多 3 列＋「查看全部（N）」（N 為合併總數，連到 `/m/records`）；課程列＝「‹課程名› ‹時段›」＋徽章「課程報名」＋期限句＋「前往付款」；列格式其餘不變。
- `/pay` 頁（`PaymentPage`）：接受 `enrollment_id`（`source_type=enrollment` 時與 `target` 二擇一，皆有或皆無視為資料不完整）；`GET /payments/preview`、`POST /payments` 帶 `enrollment_id`（`schema.d.ts` 已有型別）；頁面 key 與 query key 納入 `enrollment_id`。付款失敗建議行：以 `enrollment_id` 付款＝「報名仍保留，請在繳費期限前再次付款。」；以場次 `target` 付款維持「尚未報名，您可以重新報名。」。`PAYMENT_DEADLINE_PASSED`（課程）建議行「名額已釋出，請回課程頁重新報名或加入候補。」；`ENROLLMENT_NOT_PAYABLE` 補建議行「請到「我的紀錄」的課程報名分頁查看目前狀態。」。皆只在 `PaymentPage`／`errors.ts` 的建議行處理，依 `code`，不比對 `message`。
- `MemberCoursesPage`：`ENROLL_RETURN_TO` 改 `/m/records?tab=courses`；`already_enrolled` 的場次顯示「已報名」徽章（success），不顯示「報名」鈕與候補鈕。
- 通知：`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled` 的目標改 `/m/records?tab=courses` 並加入 `AVAILABLE_TARGETS`；更新 `NotificationsPage.test.tsx`。
- 後端：Router／Repository 不出現 `commit(`；時間只經 `uow.now`；`GET` 不上鎖。API 變更後 `gen:api`、先 `git add` 再 `check:api`。`test_permission_matrix.py` 補 `GET /api/v1/enrollments/me`＝`member`。

**Never:**
- 不做 8.10 並行測試；不改 Epic 1～7 與 8.1～8.8 既有行為（除上列 `reservationRows` 一般化、`PaymentPage`、`MemberCoursesPage`、通知對照）；不新增套件、權限鍵、migration；不為取消新增 refund-preview 端點；不顯示未到場／缺席是否已記違規（可能已撤銷）；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 只回本人 | A 有 enrolled、waitlisted（順位 2）、pending_payment、attended、cancelled 各一，B 有 1 筆 | A 得 5 筆；候補列 `waitlist_position=2`；待繳費列有 `payment_deadline`、`server_now`；其餘 `null` | N/A |
| 順位前移 | 候補者前面有人取消 | 重新查詢順位變 1（派生值） | N/A |
| 可退金額 | enrolled，距開始剛好 24 小時／差 1 秒 | `refundable_amount`＝全額／0；候補、待繳費為 `null` | N/A |
| 可否取消 | 場次已開始的 enrolled／已出席／已取消 | `cancellable=false` | N/A |
| 權限 | 員工／訪客 | 403／401 | `FORBIDDEN`／`UNAUTHENTICATED` |
| 待繳費逾期 | now ≥ deadline 仍 `pending_payment` | 「已逾期」＋主訊息、無按鈕；重新取得一次 | N/A |
| 首頁混合 | 預約期限 12:00、課程期限 11:00，另共 4 筆 | 課程在前；合併最多 3 列＋「查看全部（4）」 | N/A |
| 遞補付款 | 點「前往付款」 | `/pay` 以 `enrollment_id` 預覽與付款，成功後回課程報名分頁見「已報名」 | `ENROLLMENT_NOT_PAYABLE`、`PAYMENT_DEADLINE_PASSED` 顯示建議行 |
| 取消 | enrolled 距開始 ≥24 小時 | 對話「可退回 NT$ X」，確認後列變已取消，Toast 顯示退款額 | 失敗碼依 `code` |

</frozen-after-approval>

## Code Map

- `backend/app/modules/courses/{schemas,repository,service,router}.py` -- 新增 `MyEnrollmentOut`、`list_member_enrollments`（JOIN course_session／course／staff／venue，`WHERE member_id`）、`list_my_enrollments`、`enrollments_router` 的 `GET /me`；順位用既有 `my_waitlist_positions`（依場次分組）；`session_refund`（`app/domain/refund.py`）、規則參數讀取仿 `list_sessions`／`cancel_enrollment`。仿 `booking/service.py` `list_my_reservations`。
- `backend/tests/integration/test_my_enrollments.py`（新）、`test_permission_matrix.py` -- 重用 `test_enrollment.py` 的 `setup`、`seed_enrollment`、`login`。
- `frontend/src/features/courses/{courseApi.ts,MyEnrollmentsTab.tsx,CancelEnrollmentDialog.tsx,enrollmentRows.tsx}` + 測試 -- API、分頁、取消對話、`useMyEnrollments`（仿 `useMyReservations`）；`cancelEnrollment` 呼叫 `POST /api/v1/enrollments/{id}/cancel`。
- `frontend/src/features/booking/{reservationRows.tsx,PendingPaymentPanel.tsx}` -- 一般化共用句／按鈕；面板合併兩種來源。既有 `PendingPaymentPanel` 相關測試需補課程請求的 mock。
- `frontend/src/features/payments/PaymentPage.tsx` -- `enrollment_id` 支援；`shared/errors.ts` 補 `ENROLLMENT_NOT_PAYABLE` 建議行；`shared/statusLabels.ts` 補 `enrollment`。
- `frontend/src/features/records/recordTabs.ts`、`features/courses/MemberCoursesPage.tsx`、`features/notifications/{notificationTargets.ts,NotificationsPage.test.tsx}`。
- `frontend/src/api/schema.d.ts` -- `docker compose exec web npm run gen:api`。

## Tasks & Acceptance

**Execution:**
- [x] 後端 `courses` 的 schemas／repository／service／router -- `GET /enrollments/me`
- [x] 後端整合測試與權限矩陣列
- [x] `gen:api` 更新 `schema.d.ts`
- [x] `reservationRows.tsx` 一般化、`enrollmentRows.tsx`、`MyEnrollmentsTab`、`CancelEnrollmentDialog`、`recordTabs`、`statusLabels`
- [x] `PendingPaymentPanel` 併入課程待繳費
- [x] `PaymentPage` 支援 `enrollment_id`、`errors.ts` 建議行
- [x] `MemberCoursesPage`（return_to、已報名徽章）、通知目標與測試
- [x] 前端元件測試（各狀態列、候補順位、待繳費／逾期、取消對話含各錯誤碼、空狀態、首頁混合排序與 3 列上限、`/pay` 帶 `enrollment_id`）
- [x] `sprint-status.yaml` 8-9 改 `review`；於 `deferred-work.md` 標註已處理的條目

**Acceptance Criteria:**
- Given 全套後端與前端測試，when 執行，then 全綠
- Given 後端 API 已變，when `npm run check:api`，then 無差異
- Given `test_no_direct_time_calls` 等結構測試，when 執行，then 通過

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠
- `npm run check:api`（主機 `frontend/`）-- expected: 無差異

### Review Findings

- [x] [Review][Patch] （原 Decision，已選 B）「已報名」徽章依狀態顯示：後端課程場次清單多回本人報名狀態（候補／待繳費／已報名），前端候補顯示「候補中」、待繳費顯示「待繳費」並連到 `/m/records?tab=courses`，只有 enrolled／attended／absent 才顯示「已報名」；需重跑 `gen:api` [MemberCoursesPage.tsx:54、courses/schemas.py、service.py:180]
- [x] [Review][Patch] （原 Decision，已選 B）首頁待繳費「查看全部」：只有課程待繳費時帶 `?tab=courses`，否則維持預約分頁；同步更新測試 [PendingPaymentPanel.tsx:46]
- [x] [Review][Patch] 補測試：`already_enrolled:true` 且有剩餘名額時，有「已報名」徽章、沒有「報名」連結（目前唯一的案例是額滿，改回 `!full` 也不會失敗） [MemberCoursesPage.test.tsx:104]
- [x] [Review][Patch] `enrollment_id` 格式不合（如 `abc`）又帶有效 `target` 時被當成有效網址，應視為資料不完整；改以 `params.get("enrollment_id") !== null` 判斷 [PaymentPage.tsx:valid]
- [x] [Review][Patch] 補測試：取消報名時回 `UNAUTHENTICATED` 會登出（spec 要求「含各錯誤碼」） [MyEnrollmentsTab.test.tsx]
- [x] [Review][Patch] 於 `deferred-work.md` 標註 8.9 已處理的原條目（287、293、768、774、796、802、814、827 行附近仍寫待處理；spec 最後一項任務） [deferred-work.md]
- [x] [Review][Patch] `ALREADY_ENROLLED` 建議行寫「報名分頁」，新分頁名稱是「課程報名」，與同檔 `ENROLLMENT_NOT_PAYABLE` 不一致 [errors.ts:178]
- [x] [Review][Defer] 首頁待繳費區：課程或預約任一查詢失敗時，該來源靜默當成沒有資料，也沒有測試鎖住「另一來源仍顯示」 [PendingPaymentPanel.tsx:9-25] — deferred: 目前優雅降級、非本次造成的退化；之後補一個「課程 API 失敗、預約仍顯示」的測試

#### Rejected

- `cancellable` 對已停課／逾期待繳費列為 true（Edge Case Hunter）：`false`。停課時同交易已取消有效報名，不會有停課場次上的有效報名；`cancel_enrollment` 對逾期的待繳費也允許取消，前後端一致。
- `waitlist_position` 可能為 null（Edge Case Hunter）：`false`。順位與列表用同一組 `session_id` 查詢，候補中的列必有順位。
- 首頁與分頁各自重新取得逾期列而重複（Blind Hunter）：`false`。兩者在不同路由，不會同時掛載。
- 取消對話送出中目標改變（Edge Case Hunter）：`false`。送出中 `onOpenChange` 被擋，無法關閉或換目標。
- 首頁面板對無 `enroll` 者多打一次請求（三個審查者）：`false`。`reserve` 與 `enroll` 都只有會員（`permissions.py:19,21`），面板只對 `reserve` 顯示。
- 取消對話在狀態過期後仍可再按、內容不更新（Edge Case Hunter、Blind Hunter）：`low`，只在競態下發生，修正要加狀態同步邏輯，不值得。
- `EnrollPayAction` 與 `PayAction` 重複未泛化（Acceptance Auditor）：`low`，行為一致，重構量大於收益。
- 待繳費列 `payment_deadline` 為 null（Edge Case Hunter）：`low`，後端待繳費必有期限，沒有可達路徑。
- `GET /enrollments/me` 無分頁、對所有場次算順位（Blind Hunter）：`low`，單一會員的報名量小。
- 後端／前端其他測試缺口（absent 列、金額 null、逾期 `setTimeout` 等待、`已逾期` 文字斷言）（Blind Hunter、Acceptance Auditor）：`low`，邏輯已由程式碼本身保證，補測試收益低。
- 失敗建議行「報名仍保留…」之外的 `PaymentPage` 文案與 `idParams` 的 `target!`（Blind Hunter）：`low`，`valid` 為 false 時不會送出請求。
- 文件同步缺口與 spec 缺 Change Log（Blind Hunter）：修正方式是改 spec，依規則不採。
