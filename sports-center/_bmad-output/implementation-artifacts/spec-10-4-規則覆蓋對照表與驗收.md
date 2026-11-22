---
title: 'Story 10.4 R 規則覆蓋對照表、跨瀏覽器與效能驗收'
type: 'feature'
created: '2026-11-22'
baseline_commit: '30f6153660b32c8ce43f360f09d86134e92feead'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-10-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** (b) 對 R1～R16 與 NFR 的驗證要求沒有現成證據：測試沒有統一的規則標記（只有零星的 `R4`／`R6`／`R8`）、沒有「規則 × 測試」對照表、沒有負載測試結果與測試報告，Edge 與手機 QR 等人工驗收也沒有總表。

**Approach:** 統一標記 `@pytest.mark.rule("Rn")`，以 `scripts/rule_coverage.py` 產生 `docs/test/rule-coverage.md`（缺規則即失敗）；邊界案例逐項核對（有→標記、缺且只需補測試→本張補、需改業務程式→列「缺口」並停下來回報）；以 Python＋httpx 寫負載測試；重跑三份並行測試；新增人工驗收總表與測試報告。不改任何業務邏輯與前端。

## Boundaries & Constraints

**Always:**
- epics.md Story 10.4 共 **7 組 Given/When/Then**，下方 AC 一一對應，不合併、不新增、不把決定補成 AC。
- **規則標記**統一為 `@pytest.mark.rule("R10")`（可疊多個；模組層級用 `pytestmark`）。現有 `R4`／`R6`／`R8` marker 改成新寫法；`pyproject.toml` 的 marker 登記改為 `rule(id): …`，舊 `R4`／`R6`／`R8` 登記移除。交接說明與其他文件中的 `-m R8` 等指令要驗證是否仍可用，不能用的要更新說明（pytest 的 `-m` 不比對位置參數，預期 `-m R8` 失效，需改寫並實測）。
- **`scripts/rule_coverage.py`**：只用標準庫（`ast` 掃描 `backend/tests/`，不 import 測試、不連資料庫）；輸出 `docs/test/rule-coverage.md`；R1～R16 任一條沒有測試時以非 0 結束碼失敗；另有 **NFR 區**（NFR-1、3、5、7、8、9、10 各列對應測試檔名；NFR-4 標為手動）；另有「缺口」節。對照表要能列出測試名稱。
- **邊界案例核對**（AC2 列的每一項）：已有測試涵蓋→加標記、對照表寫測試名稱；缺少且只要補測試、不改業務程式→本張直接補，補完做**變異驗證**；**需改業務程式才能補→列進「缺口」並先停下來告訴人，不自己改、不自己開新 Story**。
- **負載測試**：不安裝 `hey`，改用 Python＋專案已有的 `httpx` 寫 `scripts/load_test.py`（此為偏離 epics「以 hey」的決定，已由人決定），模擬 300 個使用者同時操作主要 API（查空檔、預約、購票、入場、報名），記錄 95% 回應時間與錯誤率。**絕不能打在 `sports_dev`**：腳本必須檢查目標是 demo 環境（`APP_ENV=demo`）才執行；文件寫明在清空重建的 `sports_demo`（參考 flow-a.md 0-4）上跑，並附準備與還原指令（PowerShell 與 cmd）。可寫好並實際跑一次，**跑之前先告訴人要執行的指令、等人確認**。數字不好照實記錄並告知，**不為效能數字修改業務程式**。
- **並行驗收**：重跑 4.11、5.11、8.10 的並行測試，把成功數、是否有重疊／超額／超容量、失敗者是否被扣款寫進測試報告。
- **`docs/test/manual-acceptance.md`** 為總表，連結三份腳本的檢核表並標狀態：已完成＝流程 A（Chrome、Edge）、流程 B（Chrome）、流程 C（Chrome，版面除外）；待人工＝流程 B、C 的 Edge 實跑、流程 C 的 1280px／390px 版面、手機 Chrome 開會員個人頁並以另一台裝置掃 QR 解出 `member_no`。**待人工的欄位留空白，不假裝做過。**
- **`docs/test/test-report.md`**：規則覆蓋摘要、負載測試、並行測試結果（文件 g 之後會用）。
- 文件、註解一律繁體中文；時間只經 `Clock`；補的測試連真 PostgreSQL，以 `unit`／`integration`／`concurrency` 分類；權限鍵只用既有。

**Never:**
- 改任何業務邏輯或前端；發現 bug 先停下來告訴人。開新 Story。commit、push。
- 新增套件或工具（先問人）。修改 Epic 1 程式（除非補測試所必需且為純測試檔）。改 .docx。
- 搜尋或開啟 `SE期末作業參考/`。在 `sports_dev` 上跑負載測試。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 全規則有測試 | R1～R16 皆有標記 | 輸出 `rule-coverage.md`、exit 0 | N/A |
| 某規則無測試 | 任一 Rn 無標記 | 表中該列標「無」、仍輸出檔案 | exit 非 0、stderr 列出缺的規則 |
| 標記寫錯 | `rule("R17")`、`rule()`、非字串 | 不計入覆蓋 | 列為警告／失敗（腳本自測固定） |
| 負載目標非 demo | `APP_ENV` 非 demo 或連到 `sports_dev` | 不送任何請求 | exit 非 0、說明原因 |

</frozen-after-approval>

## Code Map

- `backend/pyproject.toml` -- marker 登記（`unit`／`integration`／`concurrency`／`e2e`／`R4`／`R6`／`R8`）；改為 `rule(id)`
- 現有舊標記共 9 個檔案：`tests/concurrency/test_{enrollment_concurrency,entry_race,payment_refund_race,reservation_cancel_race,reservation_race,ticket_refund_race,venue_closure_race}.py`、`tests/integration/test_{reservation_cancel,venue_closure}.py`；`test_reservation_race.py` 有 `-m R8` 報告輸出（4.11 review）須確認改標記後仍輸出
- `交接說明.md:270` 並行測試寫法段；`spec-4-11` 的 `pytest -m R8` 為歷史紀錄不改
- `backend/tests/concurrency/`：`test_reservation_race.py`（4.11，N=100）、`test_entry_race.py`（5.11）、`test_enrollment_concurrency.py`（8.10）
- `backend/tests/{unit,integration}/`：規則測試的主要來源（`test_reservation_rules.py`、`test_time_slots.py`、`test_pricing.py`、`test_session_refund.py`、`test_ticket_refund.py`、`test_entry_rules.py`、`test_suspension.py`、`test_auto_exit.py`、`test_reservation_expiry.py`、`test_promote_waitlist.py` 等；逐項核對為本張工作）
- `backend/tests/e2e/`、`docs/demo/flow-{a,b,c}.md` -- 10.1～10.3 成果；檢核表（Edge、版面皆標「未執行／延至 Story 10.4」）
- `docker-compose.yml` -- **不改**（Epic 1 檔案）。api 單 worker、只掛載 `./backend`，所以負載腳本與規則覆蓋腳本的實作都放 `backend/tools/`（比照 10.1 做法）；`scripts/rule_coverage.py` 只是轉呼叫，在主機執行
- `docs/demo/flow-a.md` 0-4 -- `sports_demo` 建立／重建／還原指令範本（PowerShell、cmd）
- 前置 dev 端點：`POST /dev/clock`（demo 才有）；`seed-demo` 帳號密碼 `Demo1234`

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml` 與 9 個測試檔 -- 舊標記改 `rule("Rn")`；登記 `rule`；`pytest --markers` 驗證 -- 統一寫法
- [x] `backend/tests/**` -- 依 B 表「測試方式」逐規則核對，為既有涵蓋的測試補 `rule` 標記；缺且只需補測試者補測試並做變異驗證；需改業務程式者記入缺口
- [x] `scripts/rule_coverage.py`、`backend/tests/unit/test_rule_coverage_script.py` -- 掃描、輸出、失敗碼、NFR 區；自測（含缺規則、標記寫錯）並做變異驗證
- [x] `docs/test/rule-coverage.md` -- 由腳本產生，含「缺口」節
- [x] `scripts/load_test.py` -- 300 並行使用者、五類主要 API、p95 與錯誤率、demo 環境守門；`docs/test/load-test.md` 寫準備、執行、還原（PowerShell 與 cmd）
- [x] 並行測試重跑 -- 4.11、5.11、8.10；記錄成功數與三項不變量
- [x] `docs/test/manual-acceptance.md`、`docs/test/test-report.md` -- 見 Boundaries
- [x] `交接說明.md`、`deferred-work.md` -- 更新 `-m` 指令；標記已處理條目（僅限 Epic 10 相關）
- [x] 後端 API 無變動，不跑 `gen:api`

**Acceptance Criteria:**
1. Given 專案的所有測試，when 執行 `scripts/rule_coverage.py`，then 輸出表格，R1～R16 每一列都至少有 1 個測試案例；且任一列為空時指令失敗
2. Given 對照表，when 核對 (b) 商業規則表的測試方式欄，then 邊界案例都有對應（R1 頭尾相接與重疊 1 分鐘；R2 四種身分別；R3 到期日當天、剩 0 次、離場依時數加扣與次數不足、計次卡退費；R4＋R8 差 1 人容量；R5 決策表；R6 前 1 天與當天、課程剛好 24 小時；R7 決策表；R9 第 0、14、15 天；R10 1、2、3 小時；R11 四種身分別於場地、票券、報名；R12 到期日當天與隔天；R13 決策表；R14 健身房與泳池各自容量；R15 模擬時鐘；R16 期限前後 1 分鐘）；缺少者列入「缺口」
3. Given 手動驗收表，when 在 Chrome 與 Edge 桌面版各跑一次流程 A、B、C，then 兩個瀏覽器皆無阻斷問題，結果與日期填入驗收表
4. Given 手機版 Chrome，when 開啟會員個人頁，then QR code 完整顯示且可被另一台裝置掃描解出 `member_no`
5. Given 密碼規則、權限矩陣、付款不可改、經手人員紀錄、時間，when 檢視對照表的 NFR 區，then NFR-1、3、5、7、8、9、10 各有對應測試檔名（NFR-4 為手動）
6. Given 300 個使用者同時操作主要 API，when 量測，then 記錄 95% 請求的回應時間與錯誤率，結果填入測試報告
7. Given 100 個同時請求搶同一場地時段、同一課程最後名額、同一健身房最後 1 人容量，when 執行 Story 4.11、5.11、8.10 的並行測試，then 成功數皆為 1，資料庫無重疊預約、超額報名或超過容量的在場人數，失敗者無扣款

## Implementation Notes

- **新增：** `backend/tools/{rule_coverage,rule_boundaries,load_test}.py`（`scripts/rule_coverage.py` 僅轉呼叫）、`backend/tests/unit/test_{rule_coverage_script,load_test_guard}.py`、`backend/tests/integration/test_connection_pool.py`、`docs/test/{rule-coverage,load-test,manual-acceptance,test-report}.md`。**修改：** 約 48 個測試檔加 `@pytest.mark.rule("Rn")`（舊 `R4`／`R6`／`R8` 改寫法）、`pyproject.toml`（登記 `rule(id)`）、`交接說明.md`（一行：marker 新寫法與 `--run`）、`deferred-work.md`、`test_staff_last_admin_race.py`（判準）、補強邊界的 6 個測試。
- **`-m R8` 已失效：** `rule("R8")` 的位置參數無法被 `-m` 篩選；改用 `python scripts/rule_coverage.py --run R8`（`--list` 只印節點 id）。
- **工具放 `backend/tools/`、不改 docker-compose.yml**（人決定，比照 10.1）：api 容器只掛載 `./backend`。曾短暫加掛 `./scripts` 已還原。`load_test.py` 守門（APP_ENV=demo、資料庫 sports_demo、目標本機）有單元測試與變異驗證。
- **負載測試偏離 epics（以 `hey`）：** 改用 Python＋httpx（人決定）。
- **負載測試發現真缺陷並修正（人授權動 Epic 1 的 `auth.py`／`db.py`，獨立 commit）：** 每個已登入請求同時佔 2 條資料庫連線，30 並發即連線池逾時（修正前 30 人錯誤率 98.7%）。改為 `_read_first` 短暫連線、連線池 20＋30；判斷邏輯不變。詳見 test-report.md 第 4 節。
- **邊界核對：** 缺口 0 項；補 R9 第 0／14／15 天、R2／R11 四種身分別（場地、報名）、R1 資料庫層重疊 1 分鐘；變異驗證皆擋下。
- **AC3、AC4 為人工驗收：** 總表待人工欄位留空，未假裝做過。
- **AC6 結果：** 修正後 300 人 p95 約 7.0 秒、錯誤率 0.07%（1／1500），是否達標 NFR-2 由人判斷。

## Spec Change Log

## Review Triage Log

### Review Findings（2026-11-22 code review，baseline 30f6153）

- [x] [Review][Patch] F1 負載測試守門只檢查執行腳本程序的環境變數，在主機執行時無法代表 api 實際連的資料庫：`load_test.py` 新增 `in_api_container()`（`/.dockerenv` 存在且本檔在 `/srv/backend/` 底下），不在容器內一律拒絕（結束碼 2）並提示用 `docker compose exec` 執行；docs/test/load-test.md 同步；補 3 個守門測試，變異驗證（拿掉容器檢查）2 個失敗 [backend/tools/load_test.py、backend/tests/unit/test_load_test_guard.py]
- [x] [Review][Patch] F2 `prepare()` 的 dev 時鐘設定未檢查回應且 client 未關閉；連線池註解仍寫 5＋10：改為檢查狀態碼並關閉 client，註解更正 [backend/tools/load_test.py]
- [x] [Review][Patch] F3 R7「累計 2 點不停權」對到沒有斷言「無停權」的測試：改對應 `test_suspension::test_AC1_第三點…`（斷言 `suspensions == []`），重新產生 rule-coverage.md [backend/tools/rule_boundaries.py]
- [x] [Review][Patch] F4 模組層級 `pytestmark` 讓整份檔案都算同一規則（R6 56 個含權限、清單等無關測試）：`test_reservation_cancel.py`、`test_venue_closure.py`、`test_reservation_expiry.py`、`test_auto_exit.py` 改為只在真正測到規則的函式標記；R6 29、R15 13、R16 14；R1～R16 仍各至少 1 個、邊界缺口 0 [backend/tests/integration/]
- [x] [Review][Patch] F5 test-report 只寫「三份」R8 並行測試調大連線池：改為「所有既有 R8 並行測試」並列出 7 個檔名 [docs/test/test-report.md]
- [x] [Review][Defer] F6 連線池 20＋30 是每個 worker 的上限；多 worker 部署需重算：已補入 deferred-work.md
- [x] [Review][Dismiss] F7 邊界對照只以函式名稱比對、不含檔案：目前沒有跨檔同名測試，人決定不處理
- [x] [Review][Reject] 身分檢查與業務交易用不同連線：舊版 `get_session` 的 Session 與 `open_uow` 本來就是兩條連線，不是新行為
- [x] [Review][Reject] 身分檢查後、業務交易前員工被停用仍會完成該請求：舊版同樣有此時間窗，修正沒有放大它；三位 admin 測試的判準已獲同意
- [x] [Review][Reject] `test_connection_pool.py` 斷言用到 `pool._max_overflow` 私有屬性：沒有它就無法確認用的是正式設定；SQLAlchemy 升級壞掉時測試會直接失敗而非靜默放行

## Design Notes

- **AC3、AC4 屬人工驗收**：我不假裝跑過；總表待人工欄位留空，Edge 與手機掃 QR 由人完成後填入。這兩條的「完成」以總表為證據，自動化部分只到總表與連結檢核。
- **負載測試的偏離**：epics 寫 `hey`；人決定改 Python＋httpx（不新增套件、Windows 友善）。測試報告需註明此偏離與工具差異。
- **R8 標記降級**：原 `R8`／`R4`／`R6` marker 可用 `-m R8`；新 `rule("R8")` 在 pytest `-m` 無法以位置參數篩選，故文件要改。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過（跑前確認無其他測試在跑、api 非 demo 模式）
- `docker compose exec web npm test` -- expected: 全部通過
- `python scripts/rule_coverage.py` -- expected: exit 0、`docs/test/rule-coverage.md` 更新；缺口若有則列於其中
