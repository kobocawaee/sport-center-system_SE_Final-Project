---
title: 'Story 10.1 流程 A 驗收（註冊 → 身分別 → 預約 → 付款 → 點交）'
type: 'feature'
created: '2026-11-20'
baseline_commit: 'f8f443ce52f6ff577bbbd748f5acb2d29421c00a'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-10-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 流程 A（長者註冊、申請身分別、預約羽球場、付款、點交）沒有端到端自動化測試，也沒有可照著做的示範腳本；示範時不知道哪一步會出錯。

**Approach:** 新增只經 HTTP 與 dev 時鐘操作的 e2e 測試、掃描 e2e 目錄不含直接 `INSERT`／`UPDATE` 的守門測試，以及 `docs/demo/flow-a.md`（逐步腳本＋Chrome／Edge 人工檢核表，檢核表留空白）。不改任何業務邏輯。

## Boundaries & Constraints

**Always:**
- epics.md Story 10.1 共 **7 組 Given/When/Then**，下方 AC 一一對應，不合併、不新增。
- AC7（Chrome、Edge 依腳本實跑）**由人工執行**：我只寫好 `docs/demo/flow-a.md` 的檢核表（瀏覽器、版本、日期、執行者、每步是否通過、備註，空白），不假裝已跑過。
- e2e 放 `backend/tests/e2e/test_flow_a.py`，新增 `e2e` marker 並登記於 `pyproject.toml`。測試步驟只經 HTTP 與 dev 時鐘（`/api/dev/clock` 設定、`/api/dev/scheduler/tick`）；前置準備可執行 `create-admin` 與 `seed-demo`，步驟本身不寫 SQL。
- 數字與 seed 一致：羽球場A 平日 200 × 長者 0.5 ＝ 100；2026-11-06（週五）18:00 起 1 小時；NOW＝2026-11-05 10:00；2026-11-06 17:50 點交（點交時間窗 15 分鐘）。
- 身分別申請上傳**有效** PDF（結構完整、能被開啟），不用只有檔頭的殘缺檔。
- 付款失敗再重試：第一次失敗沒有 `payment` 列、預約仍待繳費；第二次成功。
- 另一位會員逾期：快轉超過繳費期限並觸發 tick 後預約被取消；腳本註記為加分展示。
- 時間一律用 dev 時鐘；測試結束重設時鐘，不影響其他測試。
- `seed-demo` 若需補資料，只能新增、可重複執行（再跑不重複），不改既有示範資料的值。
- 示範腳本「開始前的準備」（人工補充決定，核准時加入）：寫出具體指令，不只寫「用乾淨資料庫」。(a) 乾淨資料庫的取得（如 `docker compose down -v` 再 `up`、跑 create-admin 與 seed-demo），並以醒目警告寫明會刪除整個開發資料庫；(b) 不想刪資料時的替代方式（如 `APP_ENV=demo` 搭配另一個資料庫），有就寫出、沒有就說明；(c) 展示前確認 `demo.member` 沒有違規點數或停權（舊資料可能有），否則逾期那段可能被停權擋下。只寫進腳本，**不得真的執行**刪除資料庫的指令。
- 示範腳本：帳號用 seed-demo 的示範帳號（密碼 `Demo1234`）；逐步寫帳號、畫面、點什麼、預期（含金額）、何時快轉到幾點、何時按「觸發 tick」、結束後按「重設為真實時間」；寫明開始前的準備（乾淨資料庫或清除上一輪資料，如已註冊帳號撞名）；末尾附 Chrome、Edge 各一份檢核表。畫面用語依 EXPERIENCE.md Flow 1。

**Never:**
- 流程 B、C（Story 10.2、10.3）、規則對照表、效能測試（Story 10.4）。
- 改業務邏輯；走流程若發現 bug，停下來回報，不直接修。
- 新增套件（需先問人）；新增權限鍵；修改 Epic 1 程式；commit。

</frozen-after-approval>

## Code Map

- `backend/app/cli/seed.py` -- 已有示範員工（`demo_front_desk` 等）、`demo.member@example.com`、羽球場A/B、價格（平日 200）；身分別折扣（長者 0.5）由 migration 0006 植入。預期**不需修改**；「另一位會員」用 `demo.member@example.com`
- `backend/app/cli/main.py` -- `main(argv, settings)` 可在測試前置呼叫 `create-admin`／`seed-demo`
- `backend/app/platform/dev.py` -- `POST /api/dev/clock`（set／advance／reset）、`POST /api/dev/scheduler/tick`；只在非 production 註冊
- `backend/tests/integration/test_dev_scheduler.py` -- 以 `OffsetClock(FixedClock(BASE))` 取得完全固定的 dev 時鐘的作法
- `backend/tests/conftest.py` -- `migrated_engine`、`truncate_business_tables`（e2e 會真的 commit，前後清表）
- 端點（前綴 `/api/v1`）：`POST /members`、`/auth/member/login`、`/auth/staff/login`、`POST /category-applications`（multipart `category`＋`file`）、`GET /category-applications?status=pending`、`POST /category-applications/{id}/review`（`decision`）、`GET /members/me`（含 `member_no`）、`GET /venues`、`GET /venues/{id}/slots?use_date=`、`POST /reservations`（`venue_id`、`start_at`、`hours`）、`POST /payments`（`Idempotency-Key`；`outcome` success／failure；失敗回 `result:"failed"`）、`GET /payments`、`GET /reservations/me`、`GET /counter/checkin-candidates?member_no=`、`POST /reservations/{id}/check-in`
- `backend/app/platform/storage.py` -- 上傳只驗副檔名＋檔頭 `%PDF-`；有效 PDF 由測試輔助函式產生
- `frontend/src/features/devtools/ClockPanel.tsx` -- 「設定時間」「快轉分鐘數」「觸發 tick」「重設為真實時間」
- 畫面：`/m/profile`（身分別與申請）、`/s/category-review`（通過）、`/m/venues`（預約場地）、`/pay`（付款成功／付款失敗）、`/m/records`、`/s/checkin`（場地點交）

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml` -- 登記 `e2e` marker
- [x] `backend/tests/e2e/__init__.py`、`conftest.py` -- fixture：清表、以 `main()` 執行 create-admin＋seed-demo、固定 dev 時鐘、結束重設時鐘並清表
- [x] `backend/tests/e2e/pdf.py` -- 產生結構完整的最小 PDF（xref 偏移正確），並提供結構檢查函式
- [x] `backend/tests/e2e/test_flow_a.py` -- 流程 A 主線＋付款失敗重試＋逾期取消，逐條對應 AC1～AC5
- [x] `backend/tests/unit/test_e2e_no_direct_sql.py` -- 掃描 `tests/e2e/` 不含 `INSERT INTO`、`UPDATE … SET`（及從 sqlalchemy 匯入 insert／update），以 `tmp_path` 自測抓得到違規（AC6）
- [x] `docs/demo/flow-a.md`、`backend/tests/e2e/fixtures/sample-certificate.pdf` -- 示範腳本、檢核表（空白）、有效示範 PDF（AC7 由人完成；PDF 於 code review 後由 `docs/demo/` 移到 `backend/tests/e2e/fixtures/`）
- [x] 前端／後端 API 無變動，不跑 `gen:api`

**Acceptance Criteria:**
1. Given 乾淨資料庫僅 create-admin＋seed-demo、NOW＝2026-11-05 10:00，when 訪客註冊→會員登入→申請長者（上傳有效 PDF）→工作人員登入核准→查 2026-11-06 羽球場A 空檔，then 註冊成功；18:00 格 `amount`＝100（核准前為 200）
2. Given 上述會員，when 預約 11-06 18:00 起 1 小時並付款成功，then 預約 `confirmed`、`amount_payable`＝100、`payment` 一列金額 100
3. Given 時鐘快轉到 11-06 17:50，when 工作人員以會員編號點交，then 預約 `in_use`
4. Given 同一流程，when 付款失敗再重試成功，then 第一次無 `payment`、預約仍 `pending_payment`，第二次成功
5. Given 另一位會員（seed 示範會員）付款前已逾期，when 快轉超過期限並觸發 tick，then 預約 `cancelled`（`payment_timeout`）；腳本註記加分展示
6. Given 整個測試，when 掃描 `tests/e2e/`，then 無直接 INSERT／UPDATE SQL（守門測試＋自測）
7. Given 示範腳本，when 組員在 Chrome 與 Edge 依腳本操作，then 全程可完成並記錄於檢核表（**人工，非本次自動驗證**）

## Implementation Notes

- seed-demo 未修改（不需補資料）。「另一位會員」用 `demo.member@example.com`。
- 新增：`backend/tests/e2e/{__init__,conftest,pdf,test_flow_a}.py`、`backend/tests/unit/test_e2e_no_direct_sql.py`、`docs/demo/flow-a.md`、`backend/tests/e2e/fixtures/sample-certificate.pdf`；code review 後另增 `backend/tests/unit/test_e2e_pdf.py`、`sports-center/.gitattributes`；`pyproject.toml` 登記 `e2e` marker。
- 時鐘：fixture 以 `OffsetClock(FixedClock(11-05 10:00))` 取代 app 時鐘（基準固定），之後只經 `/api/dev/clock`；結束時 reset 並清表。
- 快轉後原登入 token 過期（8 小時），測試與腳本都要求重新登入。
- 人工補充決定：腳本「開始前的準備」含 `down -v` 警告、`sports_demo` 替代方案、demo.member 違規／停權檢查；指令只寫入腳本、未執行。
- 腳本中的 UI 用語取自程式碼與 EXPERIENCE.md，未在瀏覽器實際操作驗證（AC7 由人完成）；PDF 僅做結構檢查，未用檢視器開啟。
- 驗證（code review 修正後）：後端全部 2249 passed、前端 618 passed。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過
- `docker compose exec web npm test` -- expected: 全部通過

### Review Findings

- [x] [Review][Decision→Patch 已套用，選 (b)] 示範 PDF 本體沒有任何測試檢查 — `docs/` 沒有掛進 api 容器（`docker-compose.yml` 只掛 `./backend`、`./storage`），在容器跑的 pytest 讀不到 `docs/demo/sample-certificate.pdf`；e2e 與 flow-a.md 步驟 4、6 驗的是 `make_valid_pdf` 產生的位元組，不是提交的那份檔。檔案被改壞或截斷時 2217 個測試仍全過，要到 AC7 人工展示才會發現。選項：(a) compose 加 `./docs:/srv/docs:ro` 唯讀掛載後加單元測試讀檔驗證；(b) 把 PDF 移到 `backend/` 下（文件改指新路徑）；(c) 維持現狀，由 AC7 人工把關。
  **處理結果：** PDF 移到 `backend/tests/e2e/fixtures/sample-certificate.pdf`（`git mv`，未改 docker-compose.yml）；`test_flow_a.py` 改讀 `SAMPLE_PDF` 上傳；`test_e2e_pdf.py::test_提交的示範PDF結構完整` 檢查這份檔（含不得有 CR）；flow-a.md 改指新路徑。變異驗證：把提交檔改成 CRLF、改 startxref、破壞檔頭、刪 EOF、改物件偏移，5 個變異皆使測試失敗（單元＋e2e 各失敗）。
- [x] [Review][Patch] 守門正則漏抓：多行括號 import（`from sqlalchemy import (\n insert,\n)`）、別名呼叫（`sa.insert(`／`sqlalchemy.update(`）、`DELETE FROM`／`TRUNCATE`；補對應自測案例並做變異驗證 [backend/tests/unit/test_e2e_no_direct_sql.py:10-12]
  **處理結果：** 新增 DELETE／TRUNCATE、括號多行 import、`sa.`／`sqlalchemy.` 呼叫三組正則；空白也吃字串字面值裡的 `\n`、`\t`（自測時發現 `"INSERT\n INTO"` 原本會漏）。自測由 5 個擴為 19 個違規案例＋7 個不誤判案例。變異驗證 13 個（逐條正則失效、拿掉 `\n` 跳脫、拿掉大小寫不分、拿掉括號多行、過寬的誤判變體、掃描空轉）全部使測試失敗。
- [x] [Review][Patch] `e2e` fixture 的前置（create-admin、seed-demo、set_clock）在 `try` 之外：前置中途失敗時 seed 已 commit 的資料不會被清，會殘留到後面跑的 integration 測試；且 `finally` 裡 `reset_clock()` 的斷言失敗會跳過 `truncate_business_tables`。前置移進 `try`，清表放在巢狀 `finally` [backend/tests/e2e/conftest.py:62-74]
  **處理結果：** 前置全部移入 `try`，`reset_clock()` 放在內層 `try`，`truncate_business_tables` 放在外層 `finally`。變異驗證（手動注入，驗完已刪暫時測試）：①前置失敗（`set_clock` 在 seed 已 commit 後拋錯）②`reset_clock` 斷言失敗；修後兩者之後資料表皆為空，還原成修前的 fixture 則兩者都殘留 member、venue 等資料而失敗。
- [x] [Review][Patch] flow-a.md 0-3 把 api 切到 `APP_ENV=demo` 卻沒寫展示完還原（demo 模式跑測試有 12 個失敗）；補「展示完還原」並讓「結束」段指向 0-3／0-4 兩者 [docs/demo/flow-a.md:0-3, 結束]
  **處理結果：** 0-3 補「展示完還原」（PowerShell／bash 兩種寫法，`Remove-Item … -ErrorAction SilentlyContinue` ＋ `docker compose up -d api`），「結束」段改為方式一、方式二都要還原。純文件，無測試。
- [x] [Review][Patch] Windows 的 `core.autocrlf=true` 會讓 `sample-certificate.pdf`（純 LF、xref 偏移為位元組精確）在組員 checkout 後變 CRLF 而損壞；新增 `sports-center/.gitattributes`：`*.pdf binary` [sports-center/.gitattributes]
  **處理結果：** 新增 `sports-center/.gitattributes`（`*.pdf binary`）。`git check-attr` 顯示 `binary: set`、`text: unset`；在暫存 repo 以 `core.autocrlf=true` 實測：沒有 `.gitattributes` 時 checkout 後 598 位元組變 630（被改成 CRLF），有的話 598 位元組且 `cmp` 位元組相同。
- [x] [Review][Patch] `is_structurally_valid_pdf` 沒有自己的負面測試：若它恆回 True，e2e 的 PDF 斷言照過；補損壞樣本（偏移錯、截斷、缺 `%PDF-`、缺 EOF）的單元測試並做變異驗證 [backend/tests/e2e/pdf.py]
  **處理結果：** 新增 `backend/tests/unit/test_e2e_pdf.py`：10 種損壞樣本（缺／錯檔頭、截斷、缺 EOF、CRLF、startxref 錯、xref 項目偏移錯、項目數不足、空檔、純文字）。變異驗證 7 個：檢查函式恆回 True／恆回 False、不檢查檔頭、不檢查項目數、不檢查項目偏移，皆使測試失敗；另 2 個（拿掉 EOF 檢查、拿掉「startxref 指向 xref」檢查）存活，經 2 萬個隨機損壞樣本比對，與原版結果完全相同，判定為等價變異（這兩個檢查被後面的正則涵蓋，屬冗餘）。
- [x] [Review][Defer] 守門只掃 SQL 文字與 sqlalchemy insert/update 匯入，不擋 ORM `session.add/merge`、`.execute(`、字串拼接成的 SQL — deferred: 目前 e2e 沒有 session；啟發式掃描本就有極限，10.2／10.3 新增 e2e 時再評估改成「禁止匯入 sqlalchemy」

#### Rejected

- Blind「sample-certificate.pdf 不是 PDF」：false。檔頭 `%PDF-1.4`，我實跑 `is_structurally_valid_pdf` 回 True；diff 把它顯示成兩行文字是顯示假象。
- Blind「重設時鐘測試永遠會過／重設是 no-op」：false。若 reset 沒清偏移，set 17:50 後 `now` 會是 17:50，`startswith("2026-11-05T10:00")` 會失敗，測試並非空轉。
- 「時鐘固定會影響其他測試」：false。時鐘掛在每個 `create_app()` 的 `app.state.clock`（main.py:72），請求時才以 contextvar 帶入（main.py:98），沒有模組層全域；fixture 的 reset 作用在隨後丟棄的 app，無害。
- 「共用資料庫清表會影響其他測試」：不採納。專案沒有 xdist（dev 依賴只有 pytest、httpx），`pytest -q` 單程序依序跑；e2e 結束後表已清空，之後的 rollback 型測試看不到殘留。已有先例 `independent_connections` 也是 commit 後清表。只有同時開兩個 pytest 打同一個 `sports_test` 才會互撞，那對既有並行測試同樣成立，不是這張引入的。
- 「Idempotency-Key 失敗與重試共用 `flow-a-pay`」：low，不採納。失敗不產生 payment 列，重試成功正是被測行為；沒有展示出會錯的情境，改 key 純屬風格。
- 「缺 17:40 提早點交、重複點交、逾期付款的負面案例」：不採納。AC 只要求主線；補了是增加範圍，且缺少這些測試不會讓本 Story 的行為出錯（它們是否已被 Epic 4／5 測試涵蓋，我沒有逐一查）。
- 「flow-a.md 步驟 14 與腳本不一致」：false。1500 分鐘從 11/05 10:00 起算是 11/06 11:00，已晚於繳費期限 11/06 10:00，文件寫「晚於 10:00」正確；tick 的取消只取決於是否過期限，與 e2e 設 17:50 結果相同；步驟 17 會再設 17:50。步驟 9 的「已預約 0 小時／上限 2 小時」對應 `VenueBookingPage.tsx:406`，淑芬在 11/06 尚無預約，booked 為 0。
- 「`M000311`、DB 密碼、sports_test 建立、storage 路徑是未查證的殘留」：false。文件已註明編號不固定；`sports_dev_pw` 與 compose 預設相符；`docker/postgres/init/01-create-databases.sql` 存在；`./storage` 是綁定掛載、不在 pgdata。
- 「檢核表缺步驟 5、7、12、無『略過』欄」：low。這些步驟只是登出／時間確認，不影響判定；「資料庫來源」欄已能分辨兩輪。
- 「`pending` 清單用整串相等、`next()` 找不到會拋 StopIteration」：low。條件改變時是大聲失敗，沒有展示出目前會發生；改了只是換訊息。
- 「17:50 tick 可能遮蔽 no-show 取消」：false。斷言的是 `cancel_reason == "payment_timeout"`，不是任意取消。
- 「0-4 的 `Remove-Item Env:` 變數未設定會報錯」：low。只是非終止錯誤紅字，變數本來就不存在，結果相同。
- 「sprint-status 的 epic-9 done、AC7 無追蹤、後端 2217／前端 618 無法從 diff 證實、UI 文字未核對」：已知且同意的事項（你已說明），不重複回報。
- 「conftest 呼叫 `truncate_business_tables` 與守門矛盾」：false。conftest 只呼叫函式，檔內沒有 SQL 文字；SQL 在 `tests/conftest.py`，不在被掃描的 `e2e/`。
