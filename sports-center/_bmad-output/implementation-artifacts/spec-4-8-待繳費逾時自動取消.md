---
title: 'Story 4.8 待繳費逾時自動取消'
type: 'feature'
created: '2026-11-14'
status: 'in-review'
baseline_commit: '772ec20'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 待繳費預約逾期後只靠「惰性取消」（有人預約同時段才改狀態），沒有排程把它釋出，也沒有標準的逾時取消路徑。

**Approach:** 以真正的 job 取代 scheduler 的空殼 `expire_pending_reservations`：選 `pending_payment AND payment_deadline <= now`，逐筆交易鎖定（member → venue → reservation，`FOR UPDATE SKIP LOCKED`，鎖內重查）改 `cancelled`／`payment_timeout`；不呼叫 compliance、不記違規。前端補「已取消（逾時未繳費）」中文字典。依 `epics.md` Story 4.8。

## Boundaries & Constraints

**Always:**
- 到期判定 `payment_deadline <= now`（剛好等於即到期，與 4.7 `>= deadline` 逾期一致）。
- 鎖順序 member → venue → reservation，與 `create_reservation`、4.7 付款一致（deferred-work 要求）。
- `handle` 鎖內重查狀態與到期；查不到（已處理／被鎖）直接返回；冪等。
- job 名稱維持 `expire_pending_reservations`、順序不變；時間只用傳入的 `now`。

**Never:**
- 不新增權限鍵、路由、migration；不改 Epic 1 的 tick 引擎行為（僅增加 `JobRegistry.replace`）；不做 4.9、4.10 頁面；不通知、不記違規；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 期限前 | now 09:59 < 期限 10:00 | 仍 `pending_payment` | N/A |
| 期限當下／之後 | now 10:00、10:01 | `cancelled`、`payment_timeout`；再跑無副作用 | N/A |
| 取消後他人預約 | 同時段 | 成功 | N/A |
| confirmed／in_use | 任一 | 不受影響 | N/A |
| 3 筆到期、第 2 筆例外 | handle 擲例外 | 第 1、3 取消，第 2 維持 | 逐筆回滾 |
| 與付款並行 | 同預約同時付款與 job | 只會「confirmed＋1 筆 payment」或「cancelled＋0 筆 payment」 | N/A |

## Open Questions

（無）

</frozen-after-approval>

## Code Map

- `backend/app/platform/scheduler.py` -- `Job`、`JobRegistry`（加 `replace`）、`lock_due_rows`；`registry` 預設有三個空殼。
- `backend/app/modules/booking/jobs.py`（新）-- `find_due`、`handle`、`EXPIRE_JOB`。
- `backend/app/modules/booking/repository.py` -- 新增 `list_expired_pending_ids`、`lock_expired_pending`、`cancel_for_timeout`。
- `backend/app/main.py` -- `create_app` 內 `registry.replace(EXPIRE_JOB)`。
- `frontend/src/features/booking/cancelReason.ts`（新）-- 取消原因中文字典；`frontend/src/shared/errors.ts` 不動。
- 測試：`tests/integration/test_reservation_expiry.py`、`tests/concurrency/test_reservation_expiry_race.py`；參考 `test_reservations.py` 的 env fixture。

## Tasks & Acceptance

**Execution:**
- [ ] `scheduler.py` -- `JobRegistry.replace`
- [ ] `booking/repository.py`、`booking/jobs.py`、`main.py` -- job 實作與註冊
- [ ] 後端整合與並行測試（依矩陣；含惰性取消失敗回滾的補測）
- [ ] 前端字典與單元測試
- [ ] `sprint-status.yaml` 4-8 改 `review`

**Acceptance Criteria:**
- Given 全套後端／前端測試，when 執行，then 全綠
- Given API 型別未變，when `npm run check:api`，then 無差異

## Verification

- `docker compose exec api env -u APP_ENV -u ENABLE_DEV_TOOLS pytest -q`
- `docker compose exec web npm test`
