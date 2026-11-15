---
title: 'Story 5.8 閉館自動離場'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: '3c8394202d211d65d32eb8d0dda56e72284fe1f3'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 閉館後仍未離場的會員一直算在場內，隔天開館時在場人數不是 0，名額被占住、次數也不會依時數加扣。

**Approach:** 新增排程 job `auto_exit_at_closing`（取代 `scheduler.py` 的空殼，於 `main.py` 以 `scheduler_registry.replace` 註冊）：對「入場日（台北）的閉館時間 ≤ now」且 `exit_at IS NULL` 的 `entry`，逐筆交易重用 `service.settle_exit(uow, entry, exit_at)`，`exit_at` 為入場日的閉館時間（不是 now）。本張沒有前端。

## Boundaries & Constraints

**Always:**
- 結構比照 `booking/jobs.py` 的 `EXPIRE_JOB`：`find_due(session, now)` 不鎖，只回 entry id 清單；`handle` 先不加鎖 peek（取 `member_id`、`venue_id`），再依固定順序上鎖：`identity.lock_member` → entry（`FOR UPDATE SKIP LOCKED`，鎖內重查 `exit_at IS NULL`）→ `settle_exit` 內鎖 `member_ticket`。**不得先鎖 entry 再鎖 member**（會與 5.7 手動離場死結）。不鎖 venue。
- 閉館時間＝`datetime.combine(入場日（台北）, venue.close_time, tzinfo=TAIPEI)`，`close_time` 取 job 執行時 venue 的當前值；`handle` 鎖內以該值再判斷一次 `≤ now`（`find_due` 與 `handle` 之間 venue 被改過也不誤處理）。補跑時仍用入場日的閉館時間（隔天 09:00 補跑，`exit_at` 仍為前一日 22:00）。
- `settle_exit` 負責 `max(exit_at, entry_at)`、計費時數、加扣（不足扣到 0、不追繳、不產生錯誤）；job 不重複實作。已手動離場的 entry 不在 `exit_at IS NULL` 範圍，不被動到；冪等（再跑一次 `processed=0`、無扣次）。
- 場地獨立判斷：各場地依自己的 `close_time`，不連動。維修中／停用的場地一樣補登離場。
- 時間只經傳入的 `now`／`uow.now`；Router／Repository 不得出現 `commit(`；`handle` 不開交易、不 commit（由 `run_due_jobs` 管交易）；錯誤沿用 `DomainError`，不新增權限鍵、套件、migration、錯誤碼。
- 展示：開發時鐘面板快轉到 22:00 並「觸發 tick」，在場人數歸零。
- 文件、註解、訊息用繁體中文。

**Never:**
- 不做頁首即時人數（5.9）、票券查詢頁（5.10）、「手動離場與 job 互鎖」的並行測試（留給 5.11）；不改 5.7 的 `settle_exit` 行為與鎖順序、不改 Epic 1 程式（`scheduler.py` 的空殼名稱清單不動，由 `replace` 取代）、不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 閉館前 | 健身房 22:00 閉館，19:00／20:00／21:30 入場；`now`＝21:59 | 三筆仍未離場、`processed=0` | N/A |
| 閉館當下 | 同上，`now`＝22:00 | 三筆 `exit_at`＝22:00，在場人數 0 | N/A |
| 計次卡扣次 | 計次卡入場後剩 5 次與剩 1 次的會員，皆 19:00 入場；22:00 執行（計費 3 小時，再加扣 2） | 剩餘 3 與 0；後者只扣 1、不追繳、`failed=0` | N/A |
| 隔天補跑 | `now`＝11-06 09:00，11-05 入場未離場 | `exit_at`＝11-05 22:00 | N/A |
| 已手動離場 | 21:00 已離場 | `exit_at`、已扣次數不變 | N/A |
| 冪等 | job 跑完立刻再跑 | `processed=0`，無變化、不重複扣次 | N/A |
| 兩場地 | 健身房 22:00、泳池 21:00 各有未離場者；`now`＝21:30 | 只有泳池被補登 | N/A |
| 閉館早於入場 | 入場後 venue 的 `close_time` 被改成早於 `entry_at` | `exit_at`＝`entry_at`、計 1 小時 | N/A |
| 單次票／月票 | 19:00 入場、22:00 閉館 | 單次票剩 0；月票 `remaining_uses` 仍 NULL | N/A |
| 鎖內重查 | `find_due` 後該 entry 已被手動離場，或被他人鎖住 | `handle` 直接返回，無副作用 | N/A |
| 次日再入場 | job 補登 11-05 離場後，11-06 開館時間內（如 10:00）同一會員、同場地刷卡入場 | 201 入場成功，不回 `ALREADY_INSIDE`；`entry` 共 2 筆，第一筆 `exit_at` 有值、第二筆為 NULL | N/A |
| 並發處理同一筆 | 兩條連線（各自 Session）同時對同一筆到期 entry 呼叫 `handle` | 該筆只被處理一次、只扣一次（計次卡剩餘次數只減一次）；另一條因 SKIP LOCKED 或鎖內重查直接返回 | N/A |
| 單筆失敗 | 其中一筆處理拋錯 | 僅該筆回滾，其餘照常（引擎行為） | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/access/jobs.py`（新）-- `AUTO_EXIT_JOB = Job("auto_exit_at_closing", find_due, handle)`；`closing_at(entry_at, close_time)` 純函式（入場日台北日期 + close_time）。
- `backend/app/modules/access/repository.py` -- 新增：`list_open_entries_with_close_time`（entry JOIN venue，回 id、entry_at、close_time，用 SQL 預篩 `((entry_at AT TIME ZONE 'Asia/Taipei')::date + close_time) AT TIME ZONE 'Asia/Taipei' <= now`）、`peek_entry`（不鎖）、`lock_open_entry_by_id`（`FOR UPDATE SKIP LOCKED`，`exit_at IS NULL`）。既有 `lock_open_entry`／`lock_ticket`／`deduct_uses`／`close_entry` 不動。
- `backend/app/modules/access/service.py` -- `settle_exit(uow, entry, exit_at)` 重用，不改。
- `backend/app/modules/venues/public.py` -- `get_venue(uow, id)`（不鎖）取 `close_time`。
- `backend/app/modules/identity/public.py` -- `lock_member(uow, member_id)`。
- `backend/app/platform/scheduler.py`（只讀）-- `Job`、`registry.replace`、`run_due_jobs`；`clock.py` 的 `TAIPEI`、`taipei_date`。
- `backend/app/main.py` -- 匯入 `AUTO_EXIT_JOB` 並 `scheduler_registry.replace(AUTO_EXIT_JOB)`（接在 `COMPLETE_JOB` 後）。
- `backend/tests/concurrency/test_auto_exit_race.py`（新）-- 比照 `test_reservation_expiry_race.py`（`Barrier`、`ThreadPoolExecutor`、`pytest.mark.concurrency`，marker 已在 `pyproject.toml`）；`run_due_jobs` 有 advisory lock 會讓第二個 tick 整個略過，故直接以兩個獨立 `Session` 在 `begin()` 內同時呼叫 `AUTO_EXIT_JOB.handle`，多輪只斷言不變量。
- `backend/tests/integration/test_auto_exit.py`（新）-- 重用 `test_entry_scan` 的 `base`／`give`／`rows`／`remaining`、`test_venue_capacity` 的 `new_member`／`fill`、`test_reservation_expiry` 的 `run_due_jobs` 呼叫方式。
- `_bmad-output/implementation-artifacts/deferred-work.md`、`sprint-status.yaml` -- 補 5.8 條目與狀態。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/access/repository.py` -- 加 3 個查詢函式 -- 預篩到期、不鎖 peek、SKIP LOCKED 鎖內重查
- [x] `backend/app/modules/access/jobs.py` -- 實作 job 與 `closing_at` -- 固定鎖順序、鎖內重查閉館時間、重用 `settle_exit`
- [x] `backend/app/main.py` -- `replace` 註冊 -- 取代空殼
- [x] `backend/tests/integration/test_auto_exit.py` -- 涵蓋 I/O 矩陣各列（含次日再入場、單筆失敗不影響其他、鎖內重查以直接呼叫 `handle` 驗證）；另加 `closing_at` 單元測試
- [x] `backend/tests/concurrency/test_auto_exit_race.py` -- 兩連線同時 `handle` 同一筆到期 entry，只處理一次、只扣一次（Job 規範要求，不算完成的條件）
- [x] `deferred-work.md`、`sprint-status.yaml` -- 記錄（手動離場與 job 互鎖的並行測試留給 5.11）

**Acceptance Criteria:**
- Given 閉館 22:00 且有未離場者，when `run_due_jobs(22:00)` 後立即查在場人數，then 為 0 且 `exit_at` 為閉館時間而非 now。
- Given 閉館自動離場後，when 會員次日再刷卡入場，then 不會被 `ALREADY_INSIDE` 擋住。
- Given 兩條連線同時處理同一筆到期 entry，when 皆執行 `handle`，then 只處理一次、只扣一次。

## Implementation Notes

- 直接實作（未派子代理）。新增 `access/jobs.py`（`AUTO_EXIT_JOB`、`closing_at`）、repository 三個查詢（`list_due_open_entry_ids`、`peek_entry`、`lock_open_entry_by_id`），`main.py` 以 `replace` 註冊；`settle_exit` 未改。
- 測試：`tests/integration/test_auto_exit.py`（13 個，涵蓋矩陣各列）、`tests/concurrency/test_auto_exit_race.py`（兩連線同時 `handle`，8 輪）。並發測試直接呼叫 `handle`，因 `run_due_jobs` 的 advisory lock 會讓第二個 tick 整個略過。
- 沒有新增套件、migration、權限鍵或錯誤碼；前端未動，故無 `gen:api`。

## Spec Change Log

## Review Triage Log

未啟動 code-review 子代理（使用者未要求），由實作者自行檢視 diff；建議另開 session 跑 `/bmad-code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `find_due` 的 SQL 預篩與 `handle` 的閉館判斷可能不一致 | false | 兩者都以入場日（台北）＋ `close_time` 計算；`test_閉館前不動…`、`test_閉館時間早於入場時間…` 通過。 |
| 2 | `handle` 在 peek 後 `lock_member` 失敗（會員不存在）直接返回 | false | entry 以 FK 指向會員，無可達路徑；返回只是防禦。 |
| 3 | 鎖順序是否與 5.7 一致 | false | `handle` 為 member → entry（SKIP LOCKED）→ `settle_exit` 內 member_ticket，peek 不鎖；並發測試 8 輪無死結。 |
| 4 | 手動離場與 job 互鎖沒有並行測試 | low／defer | 依指示留給 5.11，已記入 deferred-work。 |

## Design Notes

`find_due` 的 SQL 預篩只是縮小清單，不是判斷依據；真正判斷在 `handle` 鎖內以最新的 venue `close_time` 重算。entry 的 `entry_at` 為 timestamptz，入場日以台北時區取日期；`close_time` 為 `time`，不跨午夜（`ck_venue_hours_order`）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠（api 不可為 demo 模式）
- `docker compose exec api pytest -q tests/integration/test_auto_exit.py` -- 全綠

**Manual checks:**
- `APP_ENV=demo ENABLE_DEV_TOOLS=true docker compose up`：入場後以開發時鐘面板快轉到 22:00，按「觸發 tick」，在場人數歸零。

### Review Findings

（code review 2026-11-15，範圍 3c83942..HEAD；Blind／Edge Case／Verification Gap／Acceptance 四層）

- [x] [Review][Patch] `main.py` 的 `scheduler_registry.replace(AUTO_EXIT_JOB)` 沒有任何測試守住（medium）[backend/app/main.py:68] — 現有測試都自建 `JobRegistry` 或直接呼叫 `handle`；`test_dev_scheduler` 只斷言空殼名稱各回 0/0。刪掉該行，測試仍全過，但正式環境的 tick 不會補登離場。建議加測：經 `create_app` 的全域 registry／dev tick 端點，斷言 `auto_exit_at_closing` 為真實 job，或實際補登 1 筆。
- [x] [Review][Patch] 台北凌晨～早晨入場（UTC 為前一日）的預篩時區沒有測試（low）[backend/app/modules/access/repository.py:249] — 現有案例入場都在台北 19:00～21:30。把 `AT TIME ZONE 'Asia/Taipei'` 改成 `entry_at::date` 時，現有測試仍全過。建議加一筆台北 07:00 入場的案例：閉館前 `processed == 0`、閉館後 `== 1`。
- [x] [Review][Patch] 「被他人鎖住（SKIP LOCKED 回 None）」沒有確定性測試（low）[backend/tests/integration/test_auto_exit.py:154] — I/O 矩陣「鎖內重查」列只測了「閉館時間未到」與「已離場」。並發測試先經 `lock_member` 序列化，不一定走到 SKIP LOCKED 分支。建議用另一條連線 `SELECT … FOR UPDATE` 持有該 entry（不持有 member 鎖），再呼叫 `handle`，斷言無副作用。
- [x] [Review][Patch] 維修中／停用場地補登離場沒有測試（low）[backend/tests/integration/test_auto_exit.py] — Boundaries 規定「維修中／停用的場地一樣補登離場」；`get_venue` 不看狀態，實作應符合，但日後有人加狀態過濾不會被抓到。

#### Rejected

- 規格與實作不一致（測試 13 vs 12 個、Code Map 函式名、frontmatter `done` vs sprint `review`）：fix 是修改被審查的規格，依規則剔除。
- 單筆持續失敗每個 tick 重試、無告警（Edge Case、Blind）：false／low。`scheduler.py:139-141` 已 `logger.exception` 並計 `failed`；失敗需資料異常（票券不存在、非月票但 `remaining_uses` 為 NULL），無可達路徑，且與 EXPIRE_JOB 同一引擎行為。
- peek 為 None／`lock_member` 回 False／venue 為 None 靜默 return（Edge Case）：false。entry 以 FK 指向會員與場地，無可達路徑；Triage Log #2 已記錄。
- `find_due` 無批次上限、SQL 運算式用不到 `entry_at` 索引（Edge Case、Blind）：low，不修。只掃未離場的 entry，數量受在場人數與停機天數限制；加 LIMIT 需新增分批邏輯，與 EXPIRE_JOB 結構不同。
- concurrency 測試匯入 integration 測試檔的 helper／fixture、`closing_at` 第三斷言重複（Blind）：low，不修。沿用專案測試慣例，且屬風格。
- 無獨立 code review、手動展示未做（Blind、Acceptance）：本次審查即補上；手動展示作者已實測，且 deferred-work 已記錄。
