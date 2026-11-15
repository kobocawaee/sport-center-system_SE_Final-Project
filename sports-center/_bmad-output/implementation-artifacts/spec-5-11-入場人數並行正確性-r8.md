---
title: 'Story 5.11 入場人數並行正確性（R8）'
type: 'chore'
created: '2026-11-16'
status: 'done'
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

### Review Findings

- [x] [Review][Decision] 情境 7（離場 vs 再入場）與情境 8（手動離場 vs 閉館 job）沒有斷言兩條路徑都發生 — 已由人補做變異驗證，結論：維持現狀、不改測試。(1) 拿掉 exit_scan 的 lock_member 與 lock_open_entry 的 FOR UPDATE（兩道都拿掉；只拿一道仍會被另一道序列化）：情境 6「同會員 100 次同時離場」有 43 次成功，測試失敗；情境 7 仍通過，離場鎖由情境 6 守住。(2) 把閉館 job 的鎖順序反轉為 entry → member：情境 8 連跑 3 次皆死結（failed=1），測試失敗。(3) 兩次都已還原，test_entry_race.py 仍 9 passed。deferred-work 的 5.7、5.8 條目維持「已處理」。
- [x] [Review][Patch] 情境 4 兩場地請求改為交錯排列，並補泳池票的剩餘次數斷言（Semaphore 不動）[test_entry_race.py 情境 4]
- [x] [Review][Patch] 容量 60／40 改用 `CAPACITY` 常數；deferred-work.md 5.5 條目的情境編號寫法已修正 [test_entry_race.py；deferred-work.md:505]

#### Rejected

- 沒有變異驗證紀錄（Blind、Verification Gap）：使用者已另行完成並列為已知事項。
- `record()` 寫死成功／失敗數：寫入前已有等號斷言，兩者必然相同，無實害。
- `blast` 內 `res.json()` 遇非 JSON 5xx 會丟 JSONDecodeError：測試仍會失敗，只是訊息較差；TestClient 預設也會重拋伺服器例外。
- 100 個請求不設閘門、連線池餘裕為零：docstring 界定每請求最多 2 條連線且剛好用滿，三次連跑與完整 pytest 皆過，沒有看到失敗情境。
- 情境 3 的 `occupancy <= 60` 近乎恆真：結尾另有實查在場人數，兩者互補。
- 缺少月票者、不同入場時長、閉館時刻以外的 job 競爭、同鍵不同內容：超出 spec 的 AC 範圍。
- 5.4 缺 deferred 標記（Edge Case）：5.4 本無並行缺口條目，Acceptance Auditor 已核對。
- 情境 8 的 exit_at 恆為 22:00、5.1 票種並行、spec 的 `in-review` 狀態與 sprint-status：使用者已知或屬流程。
