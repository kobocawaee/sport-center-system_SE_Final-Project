---
title: '2-9 站內通知'
type: 'feature'
created: '2026-11-13'
baseline_commit: '9176237a286c494b9dfc03de22274ad1e9cc50b0'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 遞補、停課、場地停用、記點與停權等影響會員權益的事件，目前沒有地方存放與查看通知；`platform/notify.py` 只有 no-op 實作。

**Approach:** 建 `notification` 表；identity 的 `NotificationService` 實作 `Notifier` 並於啟動時註冊，依 `event_type`＋`payload` 產生事件當下的文字存入 `content`；提供 `GET /notifications/me` 與前端通知頁 `/m/notifications`。本張不實作任何觸發通知的業務。

## Boundaries & Constraints

**Always:**
- 不改 `Notifier` 協定簽名。`notify` 只在傳入的 `uow` 內寫入，不開交易、不 commit。
- `event_type` 登錄表只含 7 種：`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`、`reservation_venue_closed`、`violation_recorded`、`suspension_started`。未登錄者呼叫 `notify` 拋錯、不寫入；payload 缺必要欄位同樣拋錯。
- 通知內文只寫時間點、不放剩餘時間；`created_at` 取 `uow.now`（Clock）。
- `GET /notifications/me` 只有會員：訪客 401、員工 403，只回本人通知（新到舊，同時間以 id 由大到小）。不新增權限鍵；歸「依身分分流」類（`require_principal`＋會員身分檢查），不掛 `require()`。
- `notification` 的 INSERT 只出現在 identity 模組（守門測試掃原始碼）；`seed.py` 經 `NotificationService` 寫入。
- 測試結束須還原為 `NoopNotifier`（conftest 自動 fixture）。
- 前端：對照表做成常數；「我的紀錄」目標頁尚未建立，該則一律顯示純文字、不可點擊；未知 `event_type` 純文字、不崩潰。無未讀徽章、無已讀欄位；空清單顯示「沒有通知」。入口為頁首純文字連結「通知」。樣式比照個人頁（`page member-theme`）。
- 示範資料以 `@register_seed` 為示範會員加數則不同 `event_type` 的通知，冪等（該會員已有通知就略過）。

**Never:** 實作觸發通知的業務（Epic 4、7、8）；Email、簡訊、推播；新增權限鍵；修改 Epic 1 程式（`notify.py`、`permissions.py`、`uow.py` 不動）；commit；改 .docx。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 交易內通知後業務失敗 | `notify` 後丟 `DomainError` | 回滾，`notification` 無新列 | — |
| 登錄事件 | 7 種之一＋完整 payload | 寫入一列，`content` 為中文內文 | — |
| 未登錄／缺 payload 欄位 | `"x"`／缺 `course_name` | 拋 `ValueError`，不寫入 | 訊息不含使用者輸入值 |
| 會員 A 查詢 | A 有 3 則、B 有 1 則 | 回 A 的 3 則，新到舊，含 `event_type`、`content`、`created_at` | — |
| 訪客／員工 | 呼叫 `GET /notifications/me` | 401／403，本文僅錯誤格式 | — |
| 前端：有目標頁尚未建立 | 已登錄 `event_type` | 純文字顯示 | — |
| 前端：未知 `event_type` | 後端回 `foo` | 純文字顯示，不崩潰 | — |

</frozen-after-approval>

## Code Map

- `backend/app/platform/notify.py`、`uow.py` -- 協定／註冊點／`uow.notifier`（不動）
- `backend/migrations/versions/0006_category_discount.py` -- 前一版；新增 `0007_notification.py`（`down_revision="0006"`；`member_id` FK、`event_type`、`content`、`created_at`；索引 `(member_id, created_at)`）
- `backend/app/modules/identity/`：新增 `notification_service.py`（`NotificationService`、登錄表、文字模板）、`notification_repository.py`、`notification_router.py`（`GET /notifications/me`，由 `router.py` include）；`schemas.py` 加 `NotificationOut`（`TaipeiDatetime`）
- `backend/app/main.py` -- `create_app` 內 `register_notifier(NotificationService())`
- `backend/app/cli/seed.py` -- 新增 seed `demo-notifications`
- `backend/tests/conftest.py` -- 自動 fixture 前後 `reset_notifier()`
- `backend/tests/integration/test_permission_matrix.py` -- `SPLIT` 加一列；路由數下限不動
- `frontend/src/features/auth/routeAccess.ts`、`App.tsx` -- `/m/notifications` 路由與頁首連結；`menuByRole.test.tsx` 會員連結清單同步
- `frontend/src/features/notifications/`：`NotificationsPage.tsx`、`notificationTargets.ts`、測試；`api/schema.d.ts` 以 `npm run gen:api` 重產

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0007_notification.py` -- 建表（手寫） -- 資料層
- [x] identity 通知模組＋`schemas.py`＋`router.py` include -- 服務、查詢端點 -- FR 1.9
- [x] `backend/app/main.py`、`tests/conftest.py` -- 啟動註冊／測試還原 -- 協定接線
- [x] `backend/app/cli/seed.py` -- 示範通知 seed -- 手動展示
- [x] 後端測試：`tests/integration/test_notification.py`（同生共死、排序、隔離、事件登錄與錯誤、seed 冪等）、`tests/unit/test_notification_guard.py`（INSERT 只在 identity、登錄表恰為 7 種、無 Email／簡訊／推播實作）、matrix 資料列
- [x] 前端通知頁、對照常數、頁首入口、`gen:api`、測試 -- 畫面與純文字規則
- [x] `deferred-work.md` -- 記各 Story 建立我的紀錄分頁後把對應 `event_type` 改為可點擊，及其他延後事項

**Acceptance Criteria:**
- Given 某 Service 在交易內 `notify` 後丟 `DomainError`，when 回滾，then `notification` 無新列
- Given 會員 A 有 3 則通知，when 呼叫 `GET /notifications/me`，then 3 則、新到舊，且看不到 B 的
- Given 訪客／員工，when 呼叫，then 401／403 不回資料
- Given 原始碼，when 掃描，then `notification` 的 INSERT 只在 identity
- Given `event_type` 登錄表，when 檢查，then 恰為 FR 1.9 的 7 種

## Design Notes

**payload 欄位表（後續 Story 觸發通知時以此為準）。** 時間一律傳 aware `datetime`、日期傳 `date`（`NotificationService` 轉台北時區、格式 `YYYY/MM/DD HH:MM`／`YYYY/MM/DD`）；內文只寫時間點。欄位缺漏、型別不符或值不在列舉內，一律拋 `ValueError`、不寫入。

| event_type | 觸發 Story | payload 欄位（皆必填，除標註） | 內文範例 |
|---|---|---|---|
| `waitlist_promoted` | 8.6 | `course_name: str`、`session_start: datetime`、`deadline: datetime`（＝`payment_deadline`） | 您候補的「瑜伽」（2026/11/20 10:00 開始）已有名額，請於 2026/11/19 10:00 前完成繳費，逾期將取消並由下一位遞補。 |
| `promotion_expired` | 8.6 | `course_name`、`session_start` | 您遞補的「瑜伽」（2026/11/20 10:00 開始）因逾期未繳費，已取消。 |
| `waitlist_cancelled` | 8.4 | `course_name`、`session_start` | 「瑜伽」（2026/11/20 10:00 開始）已截止候補，您未取得名額，候補已取消。 |
| `session_cancelled` | 8.2 | `course_name`、`session_start` | 「瑜伽」2026/11/20 10:00 的場次已停課，您的報名已取消；已付款者將全額退款。 |
| `reservation_venue_closed` | 6.4 | `venue_name: str`、`reservation_start: datetime`、`reason: "maintenance"｜"disabled"` | 羽球場B因維修中，您 2026/11/20 19:00 的預約已取消；已付款者將全額退款。（reason 為 disabled 時寫「停用」） |
| `violation_recorded` | 7.1 | `reason: "no_show"｜"absent"`、`source_name: str`（場地或課程名稱）、`occurred_at: datetime`（預約或場次開始）、`total_points: int`（選填：記點後累計點數） | 您因未到場（羽球場B，2026/11/20 19:00）被記違規 1 點，目前累計 2 點。（absent 寫「缺席」） |
| `suspension_started` | 7.2 | `end_date: date`（停權結束日，含當天） | 您的違規點數已達停權門檻，帳號自即日起停權至 2026/12/19（含當天）。停權期間不能預約場地或報名課程，仍可刷卡入場與取消既有預約或報名。 |

列表上限：`GET /notifications/me` 暫回最新 200 則。

## Verification

**Commands:**
- `docker compose exec api pytest -q`、`docker compose exec web npm test`、`npm run typecheck`、`npm run build`（frontend）、`npm run check:api` -- 全過

## Review Findings

審查日期 2026-11-13，範圍為工作樹（尚未 commit）。四層審查（Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）。使用者已決定如下，patch 全部處理，defer 已寫入 deferred-work。

### patch（已修）

| # | 嚴重度 | 問題 | 處理 |
|---|---|---|---|
| 1 | 中 | 200 則上限沒有測試 | 已修：`test_超過上限只回最新_200_則`（插入 201 則，回 200 則、含最新、不含最舊） |
| 2 | 中 | 「員工不呼叫通知 API」測試的否定斷言在 `waitFor` 內，第一次檢查就通過 | 已修：先等一個 tick 再斷言呼叫路徑不含 `/notifications/me` |
| 3 | 中 | `/m/notifications` 沒有經真實路由測過 | 已修：`App.test.tsx` 新增會員看到通知頁、訪客導向 `/login` |
| 4 | 低 | `hour12: false` 在部分瀏覽器午夜顯示 24:05 | 已修：改 `hourCycle: "h23"`，並加午夜測試 |
| 5 | 低 | `payload` 不是 dict 時拋 `TypeError`，不是 `ValueError` | 已修：`notify` 先檢查，並加測試 |
| 6 | 低 | `UNAUTHENTICATED` 分支沒有測試 | 已修：新增測試（不顯示錯誤、呼叫登出） |

### defer（見 deferred-work.md）

停權中的會員須仍能讀通知（給 Epic 7）、`member_id` 不存在的錯誤、事件原因列舉的耦合、索引含 `id DESC`、守門測試盲點與通知頁小缺口。

### 駁回（false）

換人登入會看到上一位的快取（`AuthProvider` 已在換人或登出時清除身分以外的快取）；`routeAccess.ts` 漏改（本張路由不需權限鍵）。已知並同意者（200 則上限無提示、暫定路徑、示範通知同時間）不再列。

### 其他

- 順帶修正 Story 2.4 不穩定測試 `test_staff_last_admin_race.py::test_兩位admin同時對停用或降級對方_恰一個成功`：輸的一方可為 401／403／422（422 須為 `LAST_ADMIN`），並確認最後啟用中的 sys_admin 恰為 1；重跑 20 次全過。
