---
title: '7-1 未到場判定與記點'
type: 'feature'
created: '2026-11-16'
baseline_commit: 'd111bf31bf168c07110fd11e91c3a35309a6b4a0'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/deferred-work.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 場地預約過了可點交時間仍未點交，目前沒有任何機制處理：預約永遠停在 `confirmed`、占著時段，也沒有違規紀錄。`reservation.status` 的 `no_show` 與通知 `violation_recorded` 都已存在，但沒有程式使用；違規與停權的資料表、compliance 模組都還不存在。

**Approach:** 新增 migration 0016（`violation`、`suspension`）與新模組 compliance；排程 job `mark_no_show` 依 scheduler 規範（find_due 只取 id、handle 依 member → venue → reservation 上鎖並鎖內重查）把逾時未點交的 `confirmed` 預約改為 `no_show`，同交易呼叫 `compliance.record_violation` 記 1 點並發通知。停權判定留給 Story 7.2。

## Boundaries & Constraints

**Always:**
- **人的決定 D1（偏離 epics 的簽章）**：`record_violation(uow, member_id, source_type, source_id, reason, now, source_name, occurred_at)`，多收 `source_name`、`occurred_at`。原因：compliance 不能引用 booking（會循環引用，依賴方向 booking → compliance → identity），查不到場地名稱與預約時間，但 `violation_recorded` 通知需要；由呼叫端（booking 的 job）傳入。
- **D2（停權判定留空）**：7.1 建 `violation`、`suspension` 兩張表；`record_violation` 呼叫 compliance 內的停權判定函式，7.1 該函式什麼都不做（docstring 註明「Story 7.2 實作」），不得拋 `NotImplementedError`。通知的 `total_points` 先算好放入＝該會員**未撤銷**的違規筆數（含本次）。
- **D3（點交時間已過只有一套判斷）**：截止時間＝`reservation_rules.checkin_window(start_at, minutes)[1]`，條件 `now > 截止時間`（截止那一秒仍可點交，與 `check_in` 一致）。`minutes` 讀 `RuleParams` 的 `checkin_window_minutes`，不寫死；不得另寫「start_at ＋ 分鐘數」。
- **D4（課程缺席預留）**：`violation` CHECK 先納入 `source_type IN ('reservation','enrollment')`、`reason IN ('no_show','absent')`，Epic 8 不必再改 migration；7.1 只實作場地預約的未到場。
- **migration 0016**（手寫，不 autogenerate）：`violation`（`id`、`member_id`、`source_type`、`source_id`、`reason`、`created_at`、`revoked`、`revoke_reason`、`revoked_by`、`revoked_at`；partial unique `(source_type, source_id) WHERE revoked = false`；CHECK 撤銷欄位一致：未撤銷時三欄皆 NULL，已撤銷時皆非 NULL）與 `suspension`（`id`、`member_id`、`start_date`、`end_date`、`cancelled`、`created_at`）。補往返測試。
- **模組邊界**：新模組 `backend/app/modules/compliance/`，跨模組只經 `public.py`；compliance 不得引用 booking、access、venues、payments。`record_violation` 第一參數收 `uow`，不自行開交易、不 commit。
- **`mark_no_show` 寫法**（照 `scheduler.py` 規範與 `booking/jobs.py`）：`find_due` 只取 id、不持鎖；`handle` 先不加鎖讀出 `member_id`、`venue_id`，依 member → venue → reservation 上鎖，鎖內重查「仍是 `confirmed` 且 `now >` 截止時間」，不符（已點交、已取消、已處理、被鎖住）直接返回；符合則改為 `no_show` 並呼叫 `record_violation`，同一個交易。通知失敗不吞，整筆回滾（預約維持 `confirmed`、無違規）。
- **註冊**：在 `app/main.py` 以 `registry.register` 註冊 `mark_no_show`（沒有空殼可 `replace`；需防重複註冊，因 `create_app` 會被多次呼叫）；不改 Epic 1 的 `platform/scheduler.py`。
- 只處理 `confirmed`；`in_use`、`cancelled`、`completed`、`pending_payment`、`no_show` 都不處理。
- R16：逾時取消與 6.4 場地停用取消都不記違規，以資料庫斷言（違規筆數為 0）保護，不只靜態檢查。
- 時間只經 `Clock`／`uow.now`；錯誤只拋 `DomainError`（若有，登記於 `compliance/errors.py` 並在 `main.py` 匯入）；規則數字不寫死。

**Never:**
- 不做停權判定與停權檢查（7.2）、違規查詢與撤銷（7.3）、個人頁與卡片顯示（7.4）、課程缺席的實際判定（Epic 8）；不做前端；不新增 API 端點、權限鍵、套件、`schema.d.ts` 變更。
- 不改 Epic 1 程式；不 commit；不派審查子代理（之後另跑 `/bmad-code-review`）。
- 不在持有 venue 鎖時再鎖 member；不用 `NotImplementedError` 當停權判定的占位。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 截止當秒 | 19:00–20:00 `confirmed`，tick 於 19:15:00 | 仍 `confirmed`、`processed=0`；仍可點交 | N/A |
| 截止後一秒 | 同上，tick 於 19:15:01 | 改 `no_show`；新增 1 筆違規（`reservation`／`no_show`）與 1 則 `violation_recorded` 通知 | N/A |
| 冪等 | 連跑兩次 tick | 第二次 `processed=0`，無新增違規或通知 | N/A |
| 已有同來源違規 | 未撤銷的同來源違規存在，再 `record_violation` | partial unique 擋下，不重複記點、不重複通知 | 回 `None`，不丟錯 |
| 不處理的狀態 | `in_use`／`cancelled`（含逾時、場地停用）／`completed`／`pending_payment` | 狀態不變、違規 0 筆 | N/A |
| 通知失敗 | `notify` 拋錯 | 整筆回滾：預約仍 `confirmed`、違規 0 筆；該筆計為 `failed` | 例外不吞 |
| 他人預約 | 預約已 `no_show` | 其時段可被他人預約（EXCLUDE 不含 `no_show`） | N/A |
| 並行 | 兩條連線同時處理同一筆到期預約 | 恰 1 筆違規、1 則通知，預約 `no_show` | N/A |
| 點交 vs 判定 | 點交（now＝截止）與 `mark_no_show`（now＝截止＋1 秒）同時 | 要嘛 `in_use`＋違規 0；要嘛 `no_show`＋違規 1＋點交失敗；不可兩者皆發生 | 點交回 `RESERVATION_NOT_CONFIRMED` |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0015_entry.py` -- 最新 migration，格式範本；新增 `0016_violation_suspension.py`（`down_revision = "0015"`）。
- `backend/app/modules/booking/jobs.py` -- 逾時取消 job 的鎖順序與鎖內重查範本；**不修改**（`test_不呼叫compliance` 靜態檢查它不 import compliance，故新 job 放獨立檔）。
- `backend/app/modules/booking/repository.py` -- `get_reservation`、`list_expired_pending_ids`、`lock_expired_pending` 為範本；新增 `list_confirmed_started_ids`／`lock_confirmed_reservation`／`mark_no_show`（SQL 只做粗篩與狀態守衛）。
- `backend/app/domain/reservation_rules.py` -- `checkin_window`、`check_checkin_window`；新增純函式 `is_checkin_expired(start_at, now, minutes)`＝`now > checkin_window(start_at, minutes)[1]`，`find_due` 與 `handle` 共用。
- `backend/app/modules/booking/service.py:244` -- `check_in` 的鎖順序（member → venue → reservation）與窗內判斷；**不修改**。
- `backend/app/platform/scheduler.py` -- `Job` 規範、`registry.register`；**不修改**。
- `backend/app/platform/notify.py`、`backend/app/modules/identity/notification_service.py:96` -- `violation_recorded` 已實作（reason 列舉含 `no_show`／`absent`，payload 見 spec-2-9）；**不修改**。
- `backend/app/modules/identity/public.py:lock_member`、`venues/public.py:get_venue(for_update=True)` -- 上鎖用。
- `backend/app/main.py` -- 匯入並註冊新 job。
- `backend/tests/integration/test_reservation_expiry.py:102`、`test_venue_closure.py` -- 補 R16 資料庫斷言；後者也有「通知失敗整筆回滾」的 `Boom` 寫法可參考。
- `backend/tests/concurrency/test_reservation_expiry_race.py`、`test_checkin_race.py` -- 並行測試範本。
- 新增 `backend/app/modules/compliance/{__init__,public,service,repository}.py`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0016_violation_suspension.py` -- 建 `violation`、`suspension`（約束見上）、索引 `(member_id)`；downgrade 反向刪除 -- 資料表與最後防線
- [x] `backend/tests/integration/test_migrations.py` -- 補 0016 往返與約束測試（partial unique、撤銷欄位 CHECK 兩個方向、source_type／reason CHECK、`revoked_by` FK） -- 約束真的擋得住
- [x] `backend/app/modules/compliance/` -- `repository`（插入含 savepoint 攔 `uq_violation_source_active`、未撤銷筆數）、`service`（`record_violation`、占位 `_evaluate_suspension`）、`public` -- D1、D2
- [x] `backend/app/domain/reservation_rules.py` -- 加 `is_checkin_expired` -- D3 單一判斷
- [x] `backend/app/modules/booking/repository.py`、`backend/app/modules/booking/no_show_job.py` -- `NO_SHOW_JOB`（`find_due`／`handle`） -- 排程規範
- [x] `backend/app/main.py` -- 註冊 `NO_SHOW_JOB`（已存在則略過） -- 不改 scheduler.py
- [x] `backend/tests/integration/test_no_show.py` -- AC1～AC7、D3 邊界、冪等、`violation_recorded` 內文 -- 7 條 AC 各一測試
- [x] `backend/tests/concurrency/test_no_show_race.py` -- 並行 (a)、(b) -- 規範要求
- [x] `backend/tests/integration/test_reservation_expiry.py`、`test_venue_closure.py` -- 補「取消後違規筆數為 0」 -- R16
- [x] 變異驗證（不留在程式裡）-- 拿掉鎖內重查／拿掉鎖／鎖順序反轉（重跑約 20 回）；若被其他條件擋住沒失敗，照實回報並再拿掉該條件；每次還原並確認通過

**Acceptance Criteria（與 epics 7.1 的 7 組一一對應；人的決定 D1～D4 另編，見上）：**
- AC1 Given 預約 19:00–20:00 為 `confirmed`，when `run_due_jobs` 於 19:15:00 與 19:15:01 各執行一次，then 19:15:00 仍 `confirmed`；19:15:01 改為 `no_show`，新增一筆違規、一則通知
- AC2 Given `no_show` 的預約，when 查詢場地空檔，then 其時段可被他人預約
- AC3 Given 連續兩次執行 `mark_no_show`，when 第二次執行，then 無新增違規紀錄
- AC4 Given 已有一筆未撤銷的同來源違規紀錄，when 再次對同來源 `record_violation`，then 被 partial unique 擋下，不重複記點
- AC5 Given 因逾時未繳費被取消的預約，when `expire_pending_reservations` 執行，then 不產生違規紀錄
- AC6 Given `record_violation` 後通知寫入失敗，when 交易回滾，then 違規紀錄與預約狀態都不變
- AC7 Given 已點交（`in_use`）或已付款後被取消的預約，when `mark_no_show` 執行，then 不處理

## Implementation Notes

- 新增：`migrations/versions/0016_violation_suspension.py`、`app/modules/compliance/{__init__,repository,service,public}.py`、`app/modules/booking/no_show_job.py`、`tests/integration/test_no_show.py`、`tests/concurrency/test_no_show_race.py`。修改：`reservation_rules.py`（`is_checkin_expired`）、`booking/repository.py`（三個函式）、`main.py`（註冊 job）。
- **改了 Epic 1 的測試（必要的連帶修改）**：`test_scheduler.py::test_default_registry_has_three_placeholder_jobs` 與 `test_dev_scheduler.py::test_dev_tick_returns_job_results` 原本斷言預設 registry 恰為三個空殼；`mark_no_show` 沒有空殼可 `replace`，必須 `register`，故預期清單改為多一個 `mark_no_show`。`scheduler.py` 本身未動。
- `test_reservation_expiry.py::test_已確認與使用中不受影響`：原本的 `confirmed` 預約 9 點開始、tick 於 11:30，現在會被未到場 job 判定為 `no_show`；改為 12 點開始（尚未開始）以維持原測試意圖（驗證逾時取消 job 不動已確認預約）。
- 沒有新增錯誤碼（`compliance/errors.py` 未建立）、API 端點、權限鍵、套件。
- 變異驗證結果見完成回報。

## Design Notes

**我（AI）自行決定、請核對的項目：**
1. `record_violation` 遇同來源未撤銷違規時**回 `None`、不丟錯、不通知**（冪等語意；AC4 只要求不重複記點）。若改丟 `DomainError`，job 會因整筆回滾而每個 tick 重試失敗，故不採用。
2. `violation.revoked_by` 設為 `staff.id` 的外鍵（7.3 員工撤銷、8.8 教練撤銷皆為 staff 列）。
3. `find_due` 取「`confirmed` 且 `start_at < now`」的 `id, start_at`，再於 Python 以 `is_checkin_expired` 精確過濾，讓窗內預約不計入 `processed`（AC1 的 19:15:00 為 0）；`handle` 鎖內以同一函式重查。
4. `mark_no_show` 放獨立檔 `booking/no_show_job.py`，使 `jobs.py` 維持不 import compliance。
5. 通知 `occurred_at`＝預約 `start_at`、`source_name`＝場地名稱；不新增通知原因（`no_show` 既有，deferred-work 第 244 行無需動）。
6. `violation.source_id` 不設 FK（`source_type` 多型）；`member_id` 為 `member.id` 外鍵，會員不存在由 FK 擋下（deferred-work 第 241 行）。

停權相關的 deferred-work（第 238、418 行）屬 7.2，本張不處理。

## Verification

**Commands:**
- `docker compose exec api alembic upgrade head` 後 `alembic current` -- expected: `0016 (head)`
- `docker compose exec api pytest -q` -- expected: 全部通過（回報通過／失敗數）
- 變異驗證各情境 -- expected: 拿掉保護後對應測試失敗，還原後通過

### Review Findings

（code review，2026-11-16；基準 d111bf3；四層審查：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

- [x] [Review][Decision] 櫃台代訂的預約是否計入未到場 — 決定：不處理、不補測試。系統沒有櫃台代訂預約的功能（spec-4-4 第 23 行：員工不能代預約，員工呼叫預約端點一律 403，為最終行為），所有預約都是會員自己訂的，此情況不會發生。
- [x] [Review][Patch] 並行測試無法偵測鎖被拿掉：`mark_no_show`／`mark_in_use` 皆為條件式 UPDATE，結果不變式與鎖無關。補「占住 member／venue／reservation 列」的確定性測試（背景執行緒＋逾時，try/finally rollback）；(b) 改為順序確定、去掉隨機延遲 [backend/tests/concurrency/test_no_show_race.py]
- [x] [Review][Patch] `total_points` 只驗第 1 點：補第 2 點與「撤銷後不計」的累計測試 [backend/tests/integration/test_no_show.py]
- [x] [Review][Patch] `ck_violation_revoke_consistent` 兩個方向只測部分欄位，且 `insert_violation` 重新拋出其他 IntegrityError 的分支沒有測試 [backend/tests/integration/test_migrations.py、test_no_show.py]
- [x] [Review][Patch] deferred-work.md 第 412 行（R16）更新為 7.1 已補資料庫斷言；第 241 行（通知對象會員不存在）補註 [_bmad-output/implementation-artifacts/deferred-work.md]
- [x] [Review][Defer] suspension 無「同會員停權期間不重疊」約束、`created_at` 無預設值 — deferred：屬 Story 7.2 設計，已寫入 deferred-work.md

**Rejected：**
- Registry 測試依賴執行順序（false）：`main.py:130` 有 `app = create_app()`，匯入即註冊；兩個測試單獨執行皆通過。
- venue 為 None 靜默返回、`lock_member` 回傳值被忽略（false）：`reservation.member_id`／`venue_id` 皆有外鍵（0012），不可達。
- `record_violation` 拋 `ValueError` 而非 `DomainError`（low）：內部不變式防呆、訊息不含使用者輸入；改法需新增錯誤碼，與「不新增錯誤碼」衝突，成本高於收益。
- `list_confirmed_started` 無 LIMIT（low）：與既有 `find_due` 相同，deferred-work 已有同類條目。
- `record_violation` 回 None 時預約已翻成 `no_show` 無訊號：屬已同意的行為。
- 孤兒帳斷言被放寬（false）：該查詢從 payment 出發 LEFT JOIN，「no_show 沒帳」本就不是它檢查的範圍，放寬未蓋住新問題。
- 停權／停用會員仍被記點：Story 7.2 範圍，已同意。
- `test_AC1` 用裸 UPDATE 還原、已付款後取消測試無 payment 列、索引形狀與 spec 略有出入（超集）、`violation` 無 points 欄位（D2 定每筆 1 點）、變異驗證結果不在 diff 內、既有測試被改動（已同意）、`create_app` 重複呼叫無專門測試：皆為 low，不值得改。
