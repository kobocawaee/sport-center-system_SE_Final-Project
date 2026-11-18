---
title: 'Story 4.9 場地點交'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: '8b10649'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員預約付款後（`confirmed`）到場時，工作人員沒有辦法點交，預約也不會在結束後變為已完成；`complete_finished_reservations` 仍是空殼。

**Approach:** 依 `epics.md` Story 4.9：`GET /counter/checkin-candidates?member_no=` 查會員當日 `confirmed` 預約；`POST /reservations/{id}/check-in` 在「開始前後各 `checkin_window_minutes` 分鐘、兩端含」內改為 `in_use`；真 job `complete_finished_reservations` 於 `end_at <= now` 把 `in_use` 改 `completed`；前端工作人員點交頁 `/s/checkin`。

## Boundaries & Constraints

**Always:**
- 權限鍵只用既有 `venue_checkin`（工作人員）；兩個端點皆掛 `require("venue_checkin")`。
- 時間窗取 `RuleParams` 的 `checkin_window_minutes`，以整筆預約 `start_at` 計算：`start-m <= now <= start+m`（兩端含）。
- 點交檢查順序：預約不存在 404 `NOT_FOUND` → 狀態非 `confirmed` 422 `RESERVATION_NOT_CONFIRMED`（`details.reservation_status`）→ 時間窗外 422 `CHECKIN_WINDOW_CLOSED`（`details.window_start`、`window_end`、`reason`＝`too_early`｜`too_late`）。失敗時狀態不變。
- 鎖順序 member → venue → reservation；job 與點交都在鎖內重查，job 冪等、只處理 `in_use`。
- `in_use`、`completed` 仍占時段（EXCLUDE 約束已涵蓋，不改 migration）。
- 前端點交頁（EXPERIENCE.md L258、259、263、319、353）：`too_late` 不給建議行，只顯示「可點交時間為 ‹window_start›–‹window_end›」；`too_early` 建議「請於 ‹window_start› 起辦理。」；`RESERVATION_NOT_CONFIRMED` 以狀態徽章顯示目前狀態，只有 `pending_payment` 給建議行「請會員先在線上完成付款（櫃台無法代收）。」，其餘狀態不給建議；結果採單一面板（每次提交先清空再寫入，面板本身不設 role）＋兩個常駐、視覺隱藏的 live 容器（`role="status"` 成功、`role="alert"` 拒絕，提交後先清空再整句寫入其一）；成功大字「點交完成」且不放建議行；下方保留最近 5 筆結果；網路失敗顯示「連線失敗，尚未確認是否已完成」並提供「重送」，保留輸入、不自動重送。
- 新錯誤碼 `NO_CHECKIN_CANDIDATE`（404，「查無可點交的場地預約」）、`CHECKIN_WINDOW_CLOSED`、`RESERVATION_NOT_CONFIRMED` 於 `booking/errors.py` 註冊，前端 `errors.ts` 補中文訊息與建議行，依 code＋details 分支，不看 message。
- 候選清單：會員編號不存在 404 `NOT_FOUND`；當日（台北 `use_date`＝今天）無 `confirmed` 預約 404 `NO_CHECKIN_CANDIDATE`；每筆附 `window_start`、`window_end`、`in_window`。

**Never:**
- 不新增權限鍵、migration；不改 Epic 1 的 tick 引擎行為；不做未到場 `mark_no_show`（Story 7.1）、不通知、不記違規；不做 4.10 會員預約紀錄頁；不做入場／離場／售票模式；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 時間窗邊界 | 19:00–20:00 `confirmed`；NOW 18:44:59／18:45:00／19:15:00／19:15:01 | 18:45:00、19:15:00 成功變 `in_use`；其餘不變 | 18:44:59 `too_early`、19:15:01 `too_late` |
| 2 小時預約 | 19:00–21:00；NOW 19:16 | 失敗，狀態不變 | `CHECKIN_WINDOW_CLOSED`（以開始時間計） |
| 非 confirmed | `pending_payment`／`cancelled`／`in_use`／`completed`／`no_show` | 狀態不變 | `RESERVATION_NOT_CONFIRMED` |
| 查無候選 | 當日無 `confirmed`（或只有他日） | — | 404 `NO_CHECKIN_CANDIDATE` |
| 會員不存在 | `M999999` | — | 404 `NOT_FOUND` |
| 預約不存在 | `POST /reservations/999999/check-in` | — | 404 `NOT_FOUND` |
| 完成 job | `in_use` 19:00–20:00；NOW 19:59:59／20:00:00 | 前者仍 `in_use`、後者 `completed`；再跑無副作用；`completed` 仍占時段 | N/A |
| job 不碰其他狀態 | `confirmed`、`pending_payment` | 不變 | N/A |
| 並行點交 | 同預約兩個請求同時點交 | 一個成功、另一個 `RESERVATION_NOT_CONFIRMED` | N/A |
| 使用中仍占時段 | 預約已 `in_use`；另一會員預約同場地同時段 | 預約失敗 | 409 `RESERVATION_OVERLAP` |
| 已過可點交時間仍 confirmed | 開始後 15 分鐘仍為 `confirmed`（`mark_no_show` 尚未跑／Story 7.1）；點交 | 狀態維持 `confirmed` | 422 `CHECKIN_WINDOW_CLOSED`（`too_late`） |
| 權限 | 會員、教練、營運主管、系統管理員、訪客 | 一律 401／403，不回資料 | `UNAUTHENTICATED`／`FORBIDDEN` |

</frozen-after-approval>

## Code Map

- `backend/app/domain/reservation_rules.py` -- 純函式；新增 `checkin_window(start, minutes)`（回 `(window_start, window_end)`）與 `check_checkin_window(start, now, minutes)`（擲 `CHECKIN_WINDOW_CLOSED`）。
- `backend/app/modules/booking/{errors,schemas,repository,service,router,jobs}.py` -- 新增錯誤碼、`CheckinCandidates*`／`CheckinOut`、`list_confirmed_on`、`mark_in_use`、`list_finished_in_use_ids`／`lock_finished_in_use`／`complete`、`list_checkin_candidates`／`check_in`、兩個路由、`COMPLETE_JOB`。參考 4.8 的 `jobs.handle` 鎖法與 `get_reservation(for_update)`。
- `backend/app/modules/identity/public.py` -- 用既有 `find_member_by_no_or_qr`、`lock_member`；不改。
- `backend/app/main.py` -- `scheduler_registry.replace(COMPLETE_JOB)`（比照 `EXPIRE_JOB`）。
- `backend/tests/integration/test_reservation_checkin.py`、`test_reservation_complete.py`、`tests/concurrency/test_checkin_race.py` -- 沿用 `test_reservations.py` 的 `env`、`seed_reservation`、`at`；`test_permission_matrix.py` 補兩列 `EXPECTED_ROLES`＝`front_desk`。
- `frontend/src/features/checkin/{CheckinPage.tsx,checkinApi.ts,CheckinPage.test.tsx}` -- 點交頁（會員編號欄＋候選清單＋「點交」鈕＋結果面板）；仿 `MemberLookupPage.tsx`。
- `frontend/src/features/auth/routeAccess.ts`、`App.tsx`、`features/staff/StaffShell.tsx` -- 路由 `/s/checkin`（`venue_checkin`）、側欄「場地點交」。
- `frontend/src/shared/errors.ts` -- 三個新碼的訊息、`messageForError`／`suggestionForError` 依 details 分支。
- `frontend/src/api/schema.d.ts` -- `npm run gen:api` 重新產生。

## Tasks & Acceptance

**Execution:**
- [x] `reservation_rules.py` + 單元測試 -- 時間窗純函式與邊界
- [x] `booking` 後端（errors／schemas／repository／service／router／jobs）、`main.py` 註冊 job
- [x] 後端整合、並行、權限矩陣測試（依矩陣）
- [x] `gen:api` 並更新 `schema.d.ts`
- [x] 前端點交頁、路由、側欄、錯誤字典與元件測試
- [x] `sprint-status.yaml` 4-9 改 `review`

**Acceptance Criteria:**
- Given 全套後端／前端測試，when 執行，then 全綠
- Given 後端 API 已變，when `npm run check:api`，then 無差異

### Review Findings

（2026-11-14，bmad-code-review：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor 四層；審查範圍為未 commit 的工作樹。）

- [x] [Review][Patch] 點交被拒（`RESERVATION_NOT_CONFIRMED`）後候選清單未更新，已非 `confirmed` 的預約仍留著可按的「點交」鈕 [frontend/src/features/checkin/CheckinPage.tsx `submitCheckin`] — 網路失敗後「重送」才發現其實已點交成功時，會顯示拒絕＋「使用中」徽章，同一列仍可再按；收到此錯誤碼時把該筆自清單移除（或重新查詢）。（edge-case-hunter＋blind-hunter；low）
- [x] [Review][Patch] `test_checkin_race.py` 的 docstring 宣稱涵蓋「點交與完成 job 不互相破壞」，檔內只有兩個並行點交 [backend/tests/concurrency/test_checkin_race.py:1] — 把 docstring 改成與實際相符（規格 I/O 矩陣只要求並行點交）。（verification-gap＋blind-hunter＋acceptance-auditor；low）
- [x] [Review][Patch] 候選清單的 `in_window` 在 service 內自己再寫一份 `ws <= now <= we`，測試只驗 18:45 與 10:00 [backend/app/modules/booking/service.py `list_checkin_candidates`、backend/tests/integration/test_reservation_checkin.py `test_候選清單含時間窗與in_window`] — 補 18:44:59（False）、19:15:00（True）、19:15:01（False）的斷言，鎖住與 `check_checkin_window` 的一致。（verification-gap；low）
- [x] [Review][Defer] 點交沒有留下誰、何時點交的紀錄（`mark_in_use` 只改 `status`，無 `checked_in_at`／操作員） [backend/app/modules/booking/repository.py `mark_in_use`] — deferred: epics 4.9 未要求，且規格禁止新增 migration；若要稽核需新欄位，待人決定是否另立 Story。（blind-hunter；未驗證，成立的話為 medium）
- [x] [Review][Defer] 候選清單與 `check_in` 都不檢查會員帳號狀態（停權、待審、停用） [backend/app/modules/booking/service.py `list_checkin_candidates`／`check_in`] — deferred: epics 4.9 未規定；要先確認停權會員已有的 `confirmed` 預約是否仍可點交（Story 7.2 停權規則）才能判斷是缺陷，Story 7.2 完成時再回頭看。（edge-case-hunter＋blind-hunter；未驗證，成立的話為 medium）

#### Rejected

- 「too_late 沒有 `no_show` job，過期預約永遠停在 `confirmed`」（blind-hunter、edge-case-hunter、verification-gap）— false：epics 4.9 與 Story 7.1 明訂由 `mark_no_show` 處理，規格「Never」也排除；前端「預約將由排程改為未到場」來自 EXPERIENCE.md L258 原文。
- 「候選清單看不到跨午夜（次日 00:00–00:15 開始）的預約」（edge-case-hunter、blind-hunter）— low、不值得修：規格與 EXPERIENCE.md L213 都明定「僅今天的預約」，場地不會在午夜開始；要修需加跨日查詢分支。
- 「點交時未檢查場地狀態」（edge-case-hunter）— false：場地改為維護／停用時，Story 4.x 已在同一交易把未來預約全改為 `cancelled`，`confirmed` 不會留在非開放場地。
- 「鎖定後未比對 member_id／venue_id 是否與先前讀到的一致」（edge-case-hunter）— false：預約的 `member_id`、`venue_id` 建立後不可改，且預約不會被刪除。
- 「完成 job 只鎖 reservation，未依 member → venue → reservation 加鎖」（acceptance-auditor、verification-gap）— false（無實害）：job 只持有單一列鎖並用 `SKIP LOCKED`，不可能與 `check_in` 形成死結；行為由整合測試覆蓋。
- 「缺 `test_reservation_complete.py`」（acceptance-auditor）— 不是缺陷：三條 job AC 已在 `test_reservation_checkin.py` 以兩個測試涵蓋，只是檔名與 Code Map 不同。
- 「`too_late` 面板多了『不在可點交時間內』前綴」「網路失敗多了一行建議」（acceptance-auditor）— false：前者是 EXPERIENCE.md L258「訊息」欄的原文，建議行確實為空；後者依 L353，僅把「入場」換成「點交」。
- 「改編號後舊清單仍在」（edge-case-hunter）— low、不修：清單標題顯示會員姓名與編號，櫃台看得到是誰的預約。
- 「`hhmm()` 回 null 會顯示 null–null」（edge-case-hunter、blind-hunter）— false：後端一律送 `+08:00` ISO 字串，沒有可達的輸入。
- 「`/s/checkin` 路由沒有 App 層測試」「`submitCheckin` 無 seq 防護」「完成 job 無批次上限」「缺 `mark_in_use` 回 False／維護中場地／403 前端測試」「`CheckinOut.status` 應為 Literal」「`pending_payment` 用詞不一」「import 排序、型別註記」等（blind-hunter、verification-gap）— low、不值得修：影響極小或與 4.8 同型的既有慣例，修法需新增分支或擴大範圍；後端 403 已由權限矩陣守住。
- 「點交時窗口大於預約時長會在結束後點交」（blind-hunter）— false：窗口預設 15 分鐘、預約最短 1 小時，且完成 job 會立刻處理；無可達情境。
- 「新增 `COMPLETE_JOB` 可能讓既有測試翻轉」（edge-case-hunter）— false：已檢查，唯一受影響的 `test_reservation_expiry.py` 已調整；其餘 `in_use` 測試不跑 job，`test_scheduler.py` 的預設 registry 測試資料庫無 `in_use` 列。

## Implementation Notes

- 後端、前端依規格完成；`schema.d.ts` 已重新產生（`check:api` 無差異）。測試：後端 984 通過（含新增 `test_reservation_checkin.py`、`test_checkin_race.py`、權限矩陣兩列）、前端 315 通過。
- 動到 Story 4.8 的測試 `test_reservation_expiry.py::test_已確認與使用中不受影響`：原本 now=20:00，使用中預約（11–12 點）現在會被 4.9 的完成 job 改為已完成，故把 now 改為 11:30；斷言意圖不變。
- `statusLabels.ts` 補 `reservation` 狀態字典（供徽章；4.10 可共用）；`menuByRole.test.tsx` 補側欄「場地點交」。
- 未執行 step-04 獨立審查；待另開對話 `/bmad-code-review`。

## Spec Change Log

## Review Triage Log

## Design Notes

- 候選清單的 `in_window` 只供畫面提示（太早／已逾時仍列出，讓櫃台看到原因）；點交端點仍是最終裁決。
- `window_start`／`window_end` 於 `details` 以台北時間 ISO 字串（`+08:00`）傳遞；前端只取 `HH:mm` 顯示。
- 點交頁為「櫃台工作台」的點交模式的最小版本（單一模式、路徑 `/s/checkin`）；入場／離場／售票 Story 5.x 再合併成 Tabs 工作台。

## Verification

**Commands:**
- `docker compose exec api env -u APP_ENV -u ENABLE_DEV_TOOLS pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠
- `docker compose exec web npm run gen:api`、`npm run check:api`（主機 `frontend/`）-- expected: 無差異
