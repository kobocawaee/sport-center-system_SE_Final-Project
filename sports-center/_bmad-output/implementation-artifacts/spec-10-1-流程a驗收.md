---
title: 'Story 10.1 流程 A 驗收（註冊 → 身分別 → 預約 → 付款 → 點交）'
type: 'feature'
created: '2026-11-20'
baseline_commit: 'f8f443ce52f6ff577bbbd748f5acb2d29421c00a'
status: 'in-review'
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
- [x] `docs/demo/flow-a.md`、`docs/demo/sample-certificate.pdf` -- 示範腳本、檢核表（空白）、有效示範 PDF（AC7 由人完成）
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
- 新增：`backend/tests/e2e/{__init__,conftest,pdf,test_flow_a}.py`、`backend/tests/unit/test_e2e_no_direct_sql.py`、`docs/demo/flow-a.md`、`docs/demo/sample-certificate.pdf`；`pyproject.toml` 登記 `e2e` marker。
- 時鐘：fixture 以 `OffsetClock(FixedClock(11-05 10:00))` 取代 app 時鐘（基準固定），之後只經 `/api/dev/clock`；結束時 reset 並清表。
- 快轉後原登入 token 過期（8 小時），測試與腳本都要求重新登入。
- 人工補充決定：腳本「開始前的準備」含 `down -v` 警告、`sports_demo` 替代方案、demo.member 違規／停權檢查；指令只寫入腳本、未執行。
- 腳本中的 UI 用語取自程式碼與 EXPERIENCE.md，未在瀏覽器實際操作驗證（AC7 由人完成）；PDF 僅做結構檢查，未用檢視器開啟。
- 驗證：後端全部 2217 passed、前端 618 passed。未做 code review 分層（由使用者另跑 /bmad-code-review）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過
- `docker compose exec web npm test` -- expected: 全部通過
