---
title: 'Story 4.11 預約並行正確性（R8）'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: '80b7dfff011f549000a839a0d39f8adb427259d7'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 「不重複預約」目前只有 2～4 執行緒的並行測試；epics 4.11 要以 100 個同時請求證明它由資料庫保證，並產出成功數／失敗數／耗時供測試報告引用。

**Approach:** 新增 `tests/concurrency/test_reservation_race.py`（標記 `R8`），6 個情境照 epics 4.11；測試用的 API 連線池總容量 ≥200，並將 db 的 `max_connections` 調高到 300。不改 booking／payments 業務程式（若測出缺陷，停下來回報，不自行修）。

## Boundaries & Constraints

**Always:** 測試連真 PostgreSQL（`sports_test`）；執行緒以 `Barrier` 同步起跑；時間只用 `FixedClock`；鎖順序 member → venue → reservation 不變（deferred 4.5／4.6）；每個情境結束清表；斷言只認不變量（誰先到鎖不固定）；測試用 `app.state.engine` 換成 `pool_size=100、max_overflow=100`（總容量 ≥200）的 engine；每個請求最多同時占 2 條連線（`get_session` 驗證＋`open_uow`）。測試函式同時標 `concurrency` 與 `R8`。

**Never:** 不新增套件（不用 `hey` 等，NFR-1 的 `hey` 量測屬其他 Story）；不用後面 Story 才有的東西（違規／停權 Epic 7、場地改狀態取消預約 6.4、票券／課程 5.x／8.x）；不新增 migration；不新增權限鍵；不改 Epic 1 程式，唯一例外是 `docker-compose.yml` 的 db 啟動參數（已獲人同意）；不 commit、不 push；只新增測試檔，不修改任何既有測試檔的內容或行為（含 `test_reservation_overlap_race.py` 的 R10 測試）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 100 搶同時段 | 100 會員、同場地 19:00–20:00 | 1 個 201、99 個 409 `RESERVATION_OVERLAP`；reservation 1 筆有效、payment 0 列 | 無 5xx |
| 部分重疊 | 50 人 19–21、50 人 20–22 | 恰 1 個 201，其餘 409 | 無 5xx |
| 相鄰時段 | 19／20／21 點各 33、33、34 人 | 恰 3 個 201 | 其餘 409 |
| 重複 20 回 | 情境 1 重複 | 每回成功數皆 1 | 同上 |
| 三方競爭 | 期限已到的待繳費：付款＋job＋他人同時段預約 | 有 payment ⇔ `confirmed`；同時段有效預約 ≤ 1 | 其餘依狀態回 422／409 |
| R10 | 同會員 100 個不同場地、同日各 1 小時 | 恰 2 個 201，其餘 422 `DAILY_CAP_EXCEEDED` | 無 5xx |

</frozen-after-approval>

## Code Map

- `backend/tests/concurrency/test_reservation_overlap_race.py` -- 既有 2 人並行與 R10 測試；沿用其建 app、`FixedClock`、`Barrier` 的寫法。
- `backend/tests/concurrency/test_reservation_expiry_race.py`、`test_reservation_payment_race.py` -- 三方競爭情境照其做法（付款用 app 時鐘、job 用較晚 `run_due_jobs(now, engine)`）。
- `backend/tests/integration/test_reservations.py` -- `at`、`seed_reservation`、`client` 輔助。
- `backend/tests/conftest.py` -- `truncate_business_tables`；`independent_connections` 註解已預告需調高 `max_connections`。
- `backend/pyproject.toml` -- 註冊 `R8` marker。
- `docker-compose.yml` -- db 服務加 `command: postgres -c max_connections=300`。
- 錯誤：`RESERVATION_OVERLAP` 409、`DAILY_CAP_EXCEEDED` 422（`booking/errors.py`）。

## Tasks & Acceptance

**Execution:**
- [x] `docker-compose.yml` -- db 加 `command: ["postgres", "-c", "max_connections=300"]`，然後重啟 db -- 200 條峰值連線放得下
- [x] `backend/pyproject.toml` -- markers 新增 `R8`
- [x] `backend/tests/concurrency/test_reservation_race.py` -- 6 個情境＋報告輸出（每情境印出成功數、失敗數、耗時，並以 `record_property` 記錄）
- [x] 在非 demo 環境跑 `docker compose exec api pytest -q`，全綠（deferred：APP_ENV=demo 會使 12 個測試失敗）

**Acceptance Criteria:**
- Given epics 4.11 的 6 個情境，when 執行 `pytest -m R8`，then 全數通過且輸出各情境成功／失敗／耗時。
- Given 全部測試，when 跑完，then 沒有任何 5xx、死結錯誤，且 `reservation`／`payment` 表資料自洽。

## Implementation Notes

- 不用 `independent_connections`：該 fixture 只給裸 DB 連線，繞過 HTTP 與 `open_uow`，測不到 `POST /reservations` 的完整路徑（驗證、鎖順序、錯誤對應）。故沿用既有並行測試做法，建 app 後替換 `app.state.engine` 為大容量連線池，由 TestClient 真的打 API。
- 連線數估算：100 請求 × 2 條（驗證＋uow）＝200 條峰值，故池總容量 ≥200、db `max_connections=300`（含 api 開發伺服器等既有連線）。

## Spec Change Log

## Review Triage Log

審查由實作者自行逐項檢視（未啟動 subagent 審查層）：
| 項目 | 判定 | 證據 |
|---|---|---|
| 三方競爭情境只斷言不變量，兩種結果是否都出現 | low／不處理 | 8 輪實測 confirmed 4／cancelled 4，皆自洽；誰先搶到鎖不固定，故不強制 |
| 報告只在 `-s` 下可見 | low／不處理 | 同時寫入 `user_properties`（junitxml 可見） |

## Verification

**Commands:**
- `docker compose exec api pytest tests/concurrency/test_reservation_race.py -q -s` -- expected: 6 passed、顯示報告
- `docker compose exec api pytest -q` -- expected: 全綠（非 demo 環境）

### Review Findings

- [x] [Review][Patch] 用 `pytest -m R8` 時看不到成功／失敗／耗時報告：`_print_report` 在 module fixture teardown 用裸 `print`，被 pytest 擷取，要加 `-s` 才看得到，與 AC 1 字面不符。改用 terminalreporter 寫出 [backend/tests/concurrency/test_reservation_race.py:37-43]
- [x] [Review][Patch] 「重複 20 回」只斷言成功數為 1，沒檢查另外 99 個是否都是 409 `RESERVATION_OVERLAP`。若 harness 出錯（401／422）也會通過，且 `record` 的失敗數 `20*(N-1)` 是算出來的，不是量到的。每回改用與情境 1 相同的 Counter 斷言 [backend/tests/concurrency/test_reservation_race.py:165-180]
- [x] [Review][Patch] 三方競爭的 `cancelled` 分支只斷言 pay 回 422，沒檢查他人預約的狀態碼。job 先取消後，他人可能 201，也可能 409；其他狀態碼不應通過。補上 `b.status_code in (201, 409)` [backend/tests/concurrency/test_reservation_race.py:235-238]

#### Rejected

- Blind／Edge「Barrier 沒有 timeout 會永久卡住」— false：`go`／`pay`／`job`／`book` 都以 `barrier.wait()` 為第一個動作，barrier 前沒有可失敗的程式；登入在 blast 之前循序完成。
- Edge「連線池恰為 2N 會飢餓」— false：100 請求 × 最多 2 條連線 = 200，等於池容量（100+100），不會超過；登入在 blast 前完成，TestClient 未進 lifespan。
- Blind「`perf_counter` 可能被 `test_no_direct_time_calls` 擋下」— false：該守門只掃 `backend/app`，不掃 `tests/`。
- Blind「他人預約的 409 可能因預約提前天數限制變成 422」— false：`backend/app` 內查無提前天數上限規則。
- Edge「每回 `DELETE FROM reservation` 會碰到相依資料表 FK」— false：該情境不建 payment（每回已斷言 payment 為 0），沒有相依列。
- Edge「100 個 client 同時登入同一會員」— false：登入是循序執行，不是並行；若 session 互相失效，Counter 斷言會失敗，而不是悄悄通過。
- Edge「`res.json()` 遇非 JSON 會遮蔽真正狀態碼」— low、不處理：遇到時測試仍會失敗，只是訊息較不清楚；修正要加 try/except。
- Edge「失敗的情境不會進報告」— low、不處理：失敗時 pytest 本身就會顯示，修正要加 try/finally。
- Blind／Auditor／Edge「三方競爭沒斷言兩種結果都出現」— 不處理：spec 明訂「斷言只認不變量（誰先到鎖不固定）」，硬斷言會造成不穩定。要改只能改 spec。
- Auditor「付款用 app 時鐘（期限前），不是 epics 字面的『期限已到』」— 不處理：spec Code Map 明確採此做法，並在測試註解說明；要改只能改 spec。
- Auditor「自建連線池而非 Story 1.2 獨立連線工廠」— 不處理：spec Implementation Notes 已說明理由（獨立連線只給裸連線，測不到完整 API 路徑）。
- Auditor「spec status 為 `done`、sprint 為 `review`」— 不處理：處理要編輯 spec；此步驟結束後會依審查結果更新。
- Blind／Edge／Auditor「`max_connections=300` 沒有前置檢查或餘裕不足」— low、不處理：200 峰值加其他連線仍低於 300；環境不符時測試會直接失敗而不是悄悄通過，加 skip 判斷是額外複雜度。
- Auditor「只有情境 1 檢查 payment 為 0／資料自洽不完整」— low、不處理：情境 2～4、R10 不呼叫付款，沒有 payment 的來源；情境 4 每回已檢查 payment。
- Blind「登入／建會員太慢」「缺正向對照、取消後釋出時段等額外覆蓋」「沒有文件說明如何只跑 R8」「`_report` 是全域狀態」— low／超出 spec 範圍、不處理。
