---
title: 'Story 10.2 流程 B 驗收（購買計次卡 → 刷卡入場 → 刷卡離場）'
type: 'feature'
created: '2026-11-21'
baseline_commit: '47edba46442af75eee96ffbc9a389171806a5328'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-10-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 流程 B（買 10 次卡、刷卡入場／離場、滿場、閉館自動離場、櫃台售票）沒有端到端自動化測試與示範腳本；「健身房已有 59 人在場」沒有 seed（deferred-work 第 521 行），展示滿場得自己建資料；10.1 code review 留下的「守門不擋 ORM 寫法」尚未處理。

**Approach:** 新增獨立 CLI `seed-full-gym`、`seed-demo` 補一位長者示範會員、`tests/e2e/test_flow_b.py`（測試步驟只經 HTTP 與 dev 時鐘）、`docs/demo/flow-b.md`（含 Chrome／Edge 空白檢核表），並把 e2e 守門改為「禁止匯入 sqlalchemy」（可行的話）。不改任何業務邏輯。

## Boundaries & Constraints

**Always:**
- epics.md Story 10.2 共 **7 組 Given/When/Then**，下方 AC 一一對應，不合併、不新增、不把決定補成 AC。
- 數字與 seed 一致：10 次卡 1000、有效 90 天（到期日＝購買日＋90−1）；長者櫃台售票 500、付款方式 `counter`；健身房容量 60、06:00–22:00 開放、22:00 閉館。
- **`seed-full-gym`**（獨立 CLI，不放進 seed-demo）：依目前 dev 時鐘建立 59 位示範會員、各自有效票券與在場中的入場紀錄，使健身房在場人數為 59；可重複執行，已有人在場時只補到 59、不超過；目前時間不在健身房開放時間內，回明確錯誤（exit 1、stderr）且不寫入。production 拒絕（比照 seed-demo）。e2e 前置可呼叫它，步驟本身只經 HTTP 與 dev 時鐘。
- **`seed-demo` 新增長者會員**（`demo.senior@example.com`、`senior`、密碼 `Demo1234`）：只新增、可重複執行、不改既有示範資料；因此 `test_cli.py` 中「member 筆數 1」的斷言須改為 2（唯一對既有測試的修改）。
- **守門**：評估 `tests/e2e/` 改為「禁止匯入 sqlalchemy」；可行就改並做變異驗證，不可行說明原因。AC7 沿用並擴充 `test_e2e_no_direct_sql.py`，不另寫一份。處理後在 deferred-work.md 標記（第 521 行的 59 人 seed、10.1 的守門 defer）。
- 順序：主線（買票 → 入場 1／60 → 離場 0／60、剩餘次數 9）後，才建 59 人，再兩次入場（第一位 60／60 成功，第二位 `VENUE_FULL`「人數已滿」、current＝capacity＝60）；快轉 22:00 觸發 tick 後 0／60。
- 時間一律 dev 時鐘；測試結束重設；fixture 前置失敗也要清表（沿用 10.1 的 `e2e` fixture）。
- `docs/demo/flow-b.md`：開始前的準備引用 flow-a.md 的 0-1～0-4（另建 `sports_demo`）不重抄，另寫明本流程額外要跑的 `seed-full-gym` 時機與指令；所有切換環境變數的指令同時附 PowerShell（`$env:`）與 cmd（`set`）；flow-a.md 的 0-3、0-4 也補 cmd 寫法（只改文件）；逐步寫帳號、畫面、點什麼、預期（金額、剩餘次數、在場人數）、何時快轉／觸發 tick、最後重設時鐘；提醒每段 seed 指令要看到成功訊息再繼續；末尾 Chrome、Edge 空白檢核表。
- 「在畫面上展示」的部分（AC 的畫面面向、Chrome／Edge 實跑）**由人工完成**；我不假裝跑過。

**Never:**
- 流程 C（10.3）、規則對照表與效能測試（10.4）。
- 改業務邏輯；走流程若發現 bug，停下來回報。
- 新增套件（需先問人）、新增權限鍵、修改 Epic 1 程式（`app/cli/*` 屬 Story 1.8 範圍，但本張明確要求新增指令與 seed，僅做最小增補）、commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 首次補滿 | 開放時間內，0 人在場 | 新增 59 人在場 | N/A |
| 重複執行 | 已 59 人 | 不變，印「已有 59 人」 | N/A |
| 部分在場 | 例如 1 人在場 | 補到 59（新增 58） | N/A |
| 超過 | ≥ 60 人在場 | 不寫入，印提示 | N/A |
| 不在開放時間 | 例如 05:00 | 不寫入 | exit 1、stderr 明確訊息 |
| 無健身房 | 未跑 seed-demo | 不寫入 | exit 1，提示先 seed-demo |

</frozen-after-approval>

## Code Map

- `backend/app/cli/main.py` -- `main(argv, settings)`；新增 `seed-full-gym` 子命令。CLI 現用 `SystemClock`，與 api 的 dev 時鐘是不同行程
- `backend/app/cli/seed.py` -- `DEMO_*` 常數、`@register_seed`；新增長者會員 seed（email 為自然鍵）
- `backend/app/cli/gym.py`（新）-- `seed_full_gym(uow)`；`uow.now` 即目前時鐘；直接 SQL 寫 member／member_ticket／entry（比照 seed.py 作法，不經他模組 Service）
- `backend/app/modules/access/service.py` -- `occupancy`、`entry_scan`、`exit_scan`、`settle_exit`（**不改**）；`repository.py` 的 `count_open_entries` 以 `exit_at IS NULL` 計算在場人數
- `backend/app/modules/access/jobs.py` -- 閉館 job `auto_exit_at_closing`，以入場日閉館時間補離場（不改）
- `backend/app/domain/entry_rules.py` -- `is_open(now, open, close)`：`open ≤ t < close`，可重用於開放時間判斷（不改）
- `backend/app/platform/dev.py` -- `GET /api/dev/clock`：CLI 讀取 api 目前 dev 時鐘的唯一途徑（不改）
- `backend/tests/e2e/conftest.py` -- `e2e` fixture、`E2E` 輔助；新增 `seed_full_gym()` 輔助以注入 `app.state.clock` 呼叫 CLI
- `backend/tests/unit/test_e2e_no_direct_sql.py` -- 守門；擴充（禁止匯入 sqlalchemy）
- `backend/tests/integration/test_cli.py` -- 含 seed-demo 測試（member 筆數 1 → 2）；新增 seed-full-gym 測試
- 端點：`POST /api/v1/payments`（`source_type=member_ticket`、`target=ticket_type_id`）、`GET /api/v1/ticket-types?status=active`、`GET /api/v1/member-tickets/me`、`GET /api/v1/entries/me`、`POST /api/v1/counter/tickets`（`member_no`、`ticket_type_id`、`Idempotency-Key`）、`POST /api/v1/venues/{id}/entry-scan`／`exit-scan`（`member_no`）、`GET /api/v1/venues/occupancy`（公開）、`GET /api/v1/payments`（`method`）
- 畫面：`/m/tickets`、`/s/entry`（入場／離場）、公開在場人數頁（路徑於撰寫腳本時從程式查證）

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/cli/seed.py` -- 新增長者示範會員 seed（冪等，category=`senior`）
- [x] `backend/app/cli/gym.py`、`main.py` -- `seed-full-gym`：讀 dev 時鐘（見 Design Notes）、檢查開放時間、補到 59、冪等
- [x] `backend/tests/integration/test_cli.py` -- member 筆數改 2；新增 seed-full-gym 測試（補滿／重複／部分／超過／不在開放時間／無健身房／production 拒絕／其他表不被改），並做變異驗證
- [x] `backend/tests/e2e/conftest.py`、`test_flow_b.py` -- 流程 B（AC1～AC6），fixture 清表沿用
- [x] `backend/tests/unit/test_e2e_no_direct_sql.py` -- 評估並改為「e2e 禁止匯入 sqlalchemy」＋自測＋變異驗證（AC7）
- [x] `docs/demo/flow-b.md`；`docs/demo/flow-a.md` 的 0-3、0-4 補 cmd 寫法
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 標記第 521 行與 10.1 守門 defer 已處理
- [x] 後端 API 無變動，不跑 `gen:api`

**Acceptance Criteria:**
1. Given 已登入一般會員、seed-demo 的 10 次卡（1000），when 線上購買並付款成功，then `member-tickets/me` 剩餘 10 次、到期日＝購買日＋89 天
2. Given 該會員，when 工作人員於開放時間內在健身房刷卡入場，then 成功、剩餘 9、`venues/occupancy` 為 1／60
3. Given 同一會員，when 刷卡離場，then `exit_at` 有值（`entries/me`）、在場 0／60、停留未滿 1 小時剩餘仍 9
4. Given 已執行 `seed-full-gym`（59 人），when 兩次刷卡入場，then 第一位成功（occupancy 60、capacity 60），第二位 409 `VENUE_FULL`（current＝capacity＝60）
5. Given 時鐘快轉 22:00 並觸發 tick，when 查在場人數，then 0／60
6. Given 櫃台售票，when 工作人員為長者會員現場售出同一票種，then 金額 500、`GET /payments` 該筆 method＝`counter`
7. Given 整個測試，when 掃描 `tests/e2e/`，then 沒有直接 SQL 寫入（守門測試＋自測，沿用 10.1 那份）

## Implementation Notes

- 新增：`backend/app/cli/gym.py`、`backend/tests/e2e/test_flow_b.py`、`docs/demo/flow-b.md`；修改：`cli/main.py`（`seed-full-gym`、`main(..., clock=)`、`--api-url`）、`cli/seed.py`（長者會員）、`tests/e2e/conftest.py`（`seed_full_gym()`）、`tests/integration/test_cli.py`（筆數 1→2＋新增測試）、`tests/unit/test_e2e_no_direct_sql.py`、`docs/demo/flow-a.md`（cmd 寫法）、`deferred-work.md`。
- 守門：評估可行，改為 AST 禁止匯入 sqlalchemy／DB 驅動／`app.platform.db`／`uow`／動態匯入，保留 SQL 文字掃描；`test_no_forbidden_sources` 禁止原始碼出現特定字串，故檔內以字串相接寫。
- e2e 順序：AC6 櫃台售票放在滿場前（讓長者持有有效票供第二次入場）；AC4 第一位用大明（剩 8 次）、第二位用長者。
- 變異驗證：守門 13 個＋真實 e2e 目錄放違規檔；`seed-full-gym` 12 個（4 個存活者補測試後擋下）；e2e 對 5 個業務程式變異全擋下（驗後皆已還原）。
- 驗證：前端 618 passed；後端全跑 2287 passed、1 failed（`test_no_forbidden_sources` 抓到守門檔字串），修正後僅重跑 3 個相關檔（61 passed），**未整套重跑**。
- UI 用語取自程式碼，未在瀏覽器實際操作（人工驗收）。

## Design Notes

**CLI 如何得知「目前的 dev 時鐘」：** dev 時鐘是 api 行程的記憶體狀態（`OffsetClock`），CLI 是另一行程。決定：`seed-full-gym` 以標準庫 `urllib` 呼叫 `GET {api}/api/dev/clock`（預設 `http://localhost:8000`，可用 `--api-url` 覆寫）；回 404（dev 工具未啟用，系統時間即真實時間）退回 `SystemClock`；連不上 api 回明確錯誤，不默默改用系統時間。`main()` 另接受選用的 `clock` 參數供測試注入（e2e 傳入 app 的 dev 時鐘，與實際 HTTP 讀取等效）。不新增套件。

**59 人在場的建立：** 以 `demo.gym01@example.com`～`demo.gym59@example.com` 為自然鍵（冪等）；每人一張健身房 10 次卡（剩餘 9，視為已入場扣 1 次，金額 1000、到期＝今日＋89）與 `entry_at＝now` 的未離場入場紀錄；補到 59 時優先使用目前不在場的示範會員，不重複建人。

**展示專用資料（人工補充，核准時加入）：** 這 59 張票券**沒有付款紀錄**（不寫 `payment`），因此不計入營收，也不能拿來示範退費（退費需有付款）。此點必須寫進 `docs/demo/flow-b.md`，並在 `seed-full-gym` 成功訊息或程式註解中註明。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過（跑前確認無其他測試在跑、api 非 demo 模式）
- `docker compose exec web npm test` -- expected: 全部通過

### Review Findings

（code review 2026-11-21，baseline 47edba4，4 個 reviewer：Blind／Edge／Verification Gap／Acceptance）

- [x] [Review][Patch] flow-b.md 日期格式與畫面不符：步驟 5 的啟用日、到期日（`MyTicketsTab` 用 `dateText` 轉成斜線）與兩份檢核表第 5 列改為 `2026/11/05`、`2027/02/02`；**步驟 7 不能改**，入場成功面板（`EntryPage.tsx:176`）直接印 `t.end_date`，畫面是 `2027-02-02`（連字號）。建議在步驟 7 註明兩處格式不同 [docs/demo/flow-b.md:62,64,163,189]
- [x] [Review][Patch] 閉館補離場的扣次寫成明確預期並補斷言：`settle_exit` 扣 `min(計費時數−1, 剩餘)`，`exit_at` 取入場日 22:00。腳本：大明 10:30 入場 → 計費 12 小時 → 剩 8 次全扣 → 剩餘 0；seed 會員剩 9 次 → 剩餘 0；示範長者沒入場 → 仍 10。移除「不列入通過判定」，腳本補一步登入查看，檢核表補一列；`test_flow_b.py` 在 tick 後斷言：大明與 `demo.gym01` 的 `exit_at` 為 22:00、剩餘 0、示範長者仍 10 [docs/demo/flow-b.md:119、tests/e2e/test_flow_b.py:115-118]
- [x] [Review][Patch] e2e 守門漏洞（已實測未擋）：`from importlib import import_module as im`、`importlib.util`、`getattr(importlib, …)`、`exec`／`eval`；以及 `from app.modules.*.repository import …` 搭配直接要 `migrated_engine` fixture 或 `e2e.app.state.engine`（不需匯入 sqlalchemy、也不含 SQL 文字就能寫入）。建議：禁止匯入 `importlib`、禁止模組路徑最後一段為 `repository`／`staff_repository`、`BANNED_CALLS` 加 `exec`／`eval`／`compile`、禁止測試函式參數名稱 `migrated_engine`／`test_database_url`／`engine` 與 `.state.engine` 屬性；補自測，做變異驗證；同步更正 deferred-work 對「已處理」的描述（字串拼接屬啟發式，無法全擋，要寫明）[tests/unit/test_e2e_no_direct_sql.py:26-56]
- [x] [Review][Patch] `_api_clock` 非 404 的 HTTP 錯誤（500、403）沒有測試；把整個 `HTTPError` 分支改成回傳 `SystemClock()`，現有測試仍全過。補 `_serve(500)` 測試，斷言退出碼 1、stderr 含「讀取 api 時鐘失敗」、未寫入；做變異驗證 [backend/app/cli/main.py:44-47、tests/integration/test_cli.py]
- [x] [Review][Patch] 檢核表缺 1280px／390px 版面列：deferred-work 寫明「瀏覽器版面確認仍待人工（flow-b.md 檢核表）」，但兩份檢核表沒有這一列（入場成功「目前 N／M」、`VENUE_FULL` 紅色面板、首頁 59／60）。補列 [docs/demo/flow-b.md:159-172,185-198]
- [x] [Review][Patch] 「長者 0.5 折」用語錯誤：專案畫面為「0.50（5 折）」，0.5 折是 0.05 倍；改「5 折」 [docs/demo/flow-b.md:5]
- [x] [Review][Patch] seed 時間窗寫法：程式 `is_open` 在 22:00 整為不開放（測試有 (22,0) 案例），文件寫「06:00–22:00 內」；改「06:00（含）～22:00（不含）」 [docs/demo/flow-b.md:86,105]
- [x] [Review][Patch] 測試用 mock server 只 `shutdown()` 沒 `server_close()`，socket 沒釋放 [tests/integration/test_cli.py `_serve`]

#### Rejected

- seed 重用既有票時不扣次：只在「重跑時示範會員已離場又被補回」才發生，標準展示流程（跑一次）不會遇到；`effective_status='active'` 已排除用完與過期，不會把 0 次票補進場；資料只是剩餘數比新票多 1，無法造成錯誤營收或容量（沒有付款、不影響在場數）；修法要加分支。
- 場地容量被改到 59 以下、場地維修中訊息仍說「不在開放時間」：demo 容量固定 60，維修狀態不在展示流程；修法要加分支與參數。
- 狀態／開放時間在上鎖前讀取（TOCTOU）：只有人在毫秒間改場地狀態才會發生；即使發生，寫入的入場紀錄合法、人數仍在鎖內計算，不會超過容量，結果等同「場地維修時本來就可能存在的在場紀錄」。
- seed 與真實刷卡入場並行會超過容量：不會。入場走 `get_venue(for_update=True)` 鎖同一把 venue 列後才算人數，seed 也鎖同一列再 `count(*)`，兩者排隊；離場與閉館 job 不鎖 venue，只會讓人數變少，所以最壞是少於 59，不會超過。兩個 seed 同時跑也因鎖在逐人建立之前而序列化。
- `_api_clock` 的 `{"now": null}`／無時區／`file://`／非 api 的 404／預設埠：api 自己的端點固定回帶時區的字串；`--api-url` 由操作者自己給；容器內 api 在 8000（已實際呼叫成功）；全部是大聲失敗或不可達。
- 電話可能與 `0911000000` 撞號：`member.phone` 沒有唯一限制（migrations 無任何 phone unique），且號碼不同（0911000001、0922xxxxxx）。
- 「步驟 14 缺登出」：步驟 13 結尾已寫「登出」，Blind Hunter 讀漏。
- `DEFAULT_API_URL` 定義在 `_parser()` 之後：函式內於呼叫時才取值，不會出錯。
- 「營運儀表板查不到」未驗證：`reporting/queries.py:77` 的營收來自 `payment` 表，seed 不寫 payment。
- 守門允許 `app.cli.main`、`tests.conftest`：spec 明訂前置可經 CLI，屬設計。
- `.import_module` 同名方法誤判：大聲失敗、改寫即可。
- 守門比 spec 嚴格（禁 psycopg、uow）：不是缺陷。
- 完整測試未重跑、live api 路徑未實測：已由人工重跑 2288 個全過、並實際呼叫 `/api/dev/clock` 成功。
- Chrome／Edge 兩份檢核表重複、PowerShell／cmd 指令相同：spec 與人工要求兩份、兩種 shell。
- tick `skipped` 假設、deferred-work 備註寫在 summary：不影響行為／風格問題。
