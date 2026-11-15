---
title: 'Story 5.11 入場人數並行正確性（R8）'
type: 'chore'
created: '2026-11-16'
status: 'in-review'
baseline_commit: 'b23f8600885a62f1b6b4ffe4746ebfbac39dcd07'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 容量只差 1 人時的並行入場、離場、閉館 job、櫃台同鍵重送，目前只有循序測試；拿掉 `FOR UPDATE` 或改變鎖順序時現有測試仍全過（deferred-work 5.4～5.8）。

**Approach:** 只新增 `backend/tests/concurrency/test_entry_race.py`（比照 4.11：Barrier 同步起跑、每執行緒獨立請求、加大 engine 連線池、只斷言不變量、印出報告表並寫入 `user_properties`），並在 `pyproject.toml` 登記 `R4` marker。不改產品程式碼；若測試揭露真正的並行問題，停下來告訴人，不自行修。

## Boundaries & Constraints

**Always:** 標記 `concurrency`、`R8`、`R4`；走完整 HTTP 路徑（entry-scan／exit-scan／counter/tickets）；只斷言不變量（成功數、人數 ≤ 容量、剩餘次數、無 5xx）；FixedClock；報告表欄位為情境／成功／失敗／耗時。

**Never:** 不改 `app/`；不新增套件；不碰 5.1 票種並行（留在 deferred-work）；不 commit；不改 Epic 1 程式。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error Handling |
|---|---|---|---|
| 容量差 1 | 容量 60、在場 59、100 人各持剩 5 次計次卡同時入場 | 1×201、99×409 `VENUE_FULL`；在場 60；成功者剩 4、其餘仍 5 | 無 5xx |
| 同會員重複刷 | 同一會員剩 1 次、100 次同時入場 | 1×201、99×409 `ALREADY_INSIDE`；剩 0 | 無負數 |
| 入場＋離場混合 | 容量 60、在場 59；50 人入場＋1 人離場 | 在場 = 59−1+成功入場數，成功入場 ≤ 2。「任何時刻 ≤ 60」的驗證方式：每個 201 回應的 `occupancy`（入場時於 venue 鎖內、插入後現算）都 ≤ 60，結束後再查一次在場人數 ≤ 60 | 其餘 `VENUE_FULL` |
| 兩場地 | 健身房、泳池各差 1 人，各 100 人搶 | 各恰 1 成功（R14） | — |
| 重複 20 回 | 情境 1 重複 | 每回成功 1 | — |
| 同會員同時離場 | 在場中、100 次同時 exit-scan | 1×200、其餘 404 `NO_ENTRY_RECORD`；加扣只一次 | 無 5xx |
| 離場＋再入場 | 同會員在場，exit 與 entry 同時 | exit 恆 200；entry 為 201（剩餘＝原−加扣−1）或 409 `ALREADY_INSIDE`（剩餘＝原−加扣）；扣次不被覆寫 | 無死結 |
| 手動離場 vs 閉館 job | 多位會員 19:00 入場；FixedClock 設在剛好閉館時間 22:00，手動 exit 與 `run_due_jobs(22:00)` 同時處理 | 手動離場的 exit_at 是 now（5.7），job 的是閉館時間；兩者在 22:00 相同，故每筆 exit_at=22:00、只離場一次、只扣一次（3 小時扣 2，5→3）。斷言仍容許兩種結果（job 先：exit_at=閉館時間；手動先：exit_at=now），但每人只離場一次、只扣一次 | 無死結；手動輸家為 404 `NO_ENTRY_RECORD`，贏家 200 |
| 同鍵重送 | 櫃台以同一 Idempotency-Key 同時送 N 次 | 全部 200 且 payment_id 相同；1 張票、1 筆付款 | 無 5xx |

</frozen-after-approval>

## Code Map

- `backend/tests/concurrency/test_reservation_race.py` -- 照寫法：env fixture（`create_app`＋`pool_size` 加大＋`truncate_business_tables`）、`blast`、報告表 fixture、`record`
- `backend/tests/concurrency/test_auto_exit_race.py` -- 已有「兩連線同跑 handle」；本張補手動 vs job，不改它
- `backend/app/modules/access/service.py` -- `entry_scan`（member→venue→member_ticket）、`exit_scan`／`settle_exit`（member→entry→member_ticket）；只讀
- `backend/app/modules/access/jobs.py` -- `AUTO_EXIT_JOB`；`run_due_jobs(now, engine, registry)` 在 `app/platform/scheduler.py`
- `backend/app/modules/payments/service.py` -- `pay_counter` 同鍵並發走 `ALREADY_PAID` → 回放；只讀
- `backend/pyproject.toml` -- 於 markers 登記 `R4`
- `_bmad-output/implementation-artifacts/deferred-work.md` -- 5.4～5.8 並行缺口條目標「已處理」，5.1 保留

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml` -- 登記 `R4` marker -- 避免 unknown marker 警告
- [x] `backend/tests/concurrency/test_entry_race.py` -- 實作上表 9 個情境與報告表 -- 對應 epics 5.11 七條 AC 與 deferred 缺口
- [x] `deferred-work.md` -- 已處理條目標註 -- 使用者指示
- [x] `sprint-status.yaml` -- 5-11 → review

**Acceptance Criteria:**
- Given 容器內執行 `pytest tests/concurrency/test_entry_race.py -q`，then 全數通過並印出報告表

## Verification

**Commands:**
- `docker compose exec api pytest tests/concurrency/test_entry_race.py -q` -- 全過
- `docker compose exec api pytest -q` -- 全過（確認 api 非 demo 模式）
