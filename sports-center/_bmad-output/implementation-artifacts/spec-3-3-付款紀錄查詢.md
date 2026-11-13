---
title: '3-3 付款紀錄查詢'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: 'b738e92de8f8f41b8e234016e7522200110a5a56'
route: 'dispatch'
review_loop_iteration: 1
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 帳本（3.1）與付款（3.2）都有了，但會員無法核對自己的付款，櫃台與營運主管無法對帳；會員端「我的紀錄」頁也還不存在。

**Approach:** 新增唯讀 `GET /payments`，只要求登入，Service 層以 `allows()` 分流（不新增權限鍵、不加 `require_any`）；前端建立「我的紀錄」頁（先只有「付款紀錄」分頁）與員工付款查詢頁。

## Boundaries & Constraints

**Always:**
- `GET /payments` 只依賴 `require_principal`（訪客 401）。分流：具 `view_all_payments`（櫃台、營運主管）→ 全部＋篩選；具 `view_own_payments`（會員）→ 自動限定本人；兩者皆無（教練、系統管理員）→ 403，不回資料。全以 `permissions.allows()` 判斷，不另寫角色對照；順序先看 `view_all_payments`。
- 篩選參數（皆可省略）：`member`（會員編號 `member_no`，格式 `M` ＋6 位數字）、`date_from`、`date_to`（`YYYY-MM-DD`，台北日期、含當天：`created_at ≥ date_from 00:00:00+08:00` 且 `< (date_to+1) 00:00:00+08:00`）、`source_type`（`reservation|member_ticket|enrollment`）。`date_from > date_to` 回 400 `VALIDATION_ERROR`（details 指出欄位，不含輸入值）。
- **member 用 `member_no` 而非 id 的理由**：員工在櫃台以 `member_no`（會員卡、QR、會員查詢頁皆顯示）辨識會員，`id` 是內部流水號、員工看不到；且與既有 `/counter/members/{member_no}` 的慣例一致。格式不符回 400 `VALIDATION_ERROR`；格式正確但查無此會員 → 200 空清單（員工本就能以會員查詢頁確認會員存在）。
- 會員帶 `member`：等於自己的 `member_no` 視為本人（無害）；其他任何值（含不存在的編號）一律 403 `FORBIDDEN`、不回資料，不洩漏他人是否存在。會員可用 `date_from`／`date_to`／`source_type`，均只作用於本人資料。
- 分頁：`limit`（1～100，預設 50）、`offset`（≥0，預設 0）；排序固定 `created_at DESC, id DESC`。回應 `{items, total, limit, offset}`，`total` 為符合條件的總筆數。無無限捲動。
- 每筆含：`id`、`created_at`（`TaipeiDatetime`）、`member_no`、`member_name`、`source_type`、`source_id`、`type`（`payment|refund`）、`method`（`online_sim|counter`）、`amount`、`staff_name`（無經手員工則為 `null`）。
- 只有 GET 與既有的 POST，不新增 PUT／PATCH／DELETE（NFR-7）；以路由測試固定 `/api/v1/payments*` 的 HTTP 方法集合。
- 權限矩陣：在 `test_permission_matrix.py` 的 `SPLIT` 加 `GET /api/v1/payments` 一列（guest 401、member／member_other／front_desk／ops_manager 200、coach／sys_admin 403）。
- 前端「我的紀錄」`/m/records`：shadcn `Tabs`（`aria-label="我的紀錄分頁"`），分頁以 `RECORD_TABS` 陣列註冊（`{value, label, permission, Component}`），後續 Story 只需在陣列加一項；目前只有「付款紀錄」。分頁以 `?tab=` 同步，未知值退回第一個可見分頁；僅對具該分頁權限鍵者顯示。付款紀錄分頁：表格（時間、類型、來源、金額、方式）；空狀態「尚無付款紀錄」。
- `MemberShell`：依 EXPERIENCE.md 順序「…｜我的紀錄｜通知｜QR｜帳號」。桌面導覽加「我的紀錄」在「通知」之前；手機底部分頁改為 5 欄，`我的紀錄` 置於 QR 右側、「更多」之前，QR 維持置中（首頁、預約尚未建立，左側兩欄留空）；「更多」清單不加我的紀錄。
- 員工付款查詢頁 `/s/payments`（`ROUTE_PERMISSION` 加 `view_all_payments`；`StaffShell` 側欄項目以 `<Can permission="view_all_payments">` 包住）：篩選（會員編號、起訖日期、來源類型）＋shadcn Table（時間、會員、來源、類型、金額、方式、經手員工，無則空白）＋上一頁／下一頁與「共 N 筆」；無結果顯示「查無資料」＋「請放寬篩選條件，例如清除會員編號或擴大日期區間。」。
- 錯誤依 `code` 與 `details` 顯示（`messageForError`），不比對 `message`；`shared/errors.ts` 不需新碼。

**Never:**
- 不新增權限鍵、不改 `permissions.py`、不新增 `require_any`；不新增任何寫入或刪除付款的端點；不改 Epic 1／2 程式（`app/main.py` 本張不需動）；不新增 migration（既有索引 `ix_payment_member_created` 足夠）；不在 `app/` 註冊 `FakeSource`；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 會員本人 | A 有 2 筆、B 有 1 筆；A 呼叫 | 只回 A 的 2 筆，total=2 | N/A |
| 會員指定他人 | A 帶 `member=B 的編號` | — | 403 FORBIDDEN，不回資料 |
| 會員指定不存在編號 | A 帶 `member=M999999` | — | 403（與他人無差別） |
| 員工無篩選 | 櫃台／營運主管 | 回全部 3 筆，含 member_no、member_name、staff_name | N/A |
| 日期邊界 | 11-04 23:59:59+08:00 與 11-05 00:00:00+08:00 兩筆；`date_from=date_to=2026-11-05` | 只回後者 | N/A |
| 日期含當天 | 11-05 23:59:59+08:00 一筆；`date_to=2026-11-05` | 納入；`date_to=2026-11-04` 則不納入 | N/A |
| 起迄顛倒 | `date_from=2026-11-06&date_to=2026-11-05` | — | 400 VALIDATION_ERROR |
| 篩選組合 | `source_type=member_ticket`＋日期＋`member` | 交集 | N/A |
| 會員編號格式錯／查無 | `member=abc`／`M999999`（員工） | — ／200 空清單 | 400 VALIDATION_ERROR |
| 分頁 | 120 筆；`limit=50&offset=100` | 20 筆，total=120 | `limit=0／101` → 400 |
| 教練、系統管理員、訪客 | 呼叫 | — | 403／403／401，不回資料 |
| 退款列、櫃台付款 | `type=refund`、`staff_id` 有值 | 如實回傳，`staff_name` 為員工姓名 | N/A |
| 路由表 | `/api/v1/payments*` | 只有 GET（列表、preview）與 POST（建立） | N/A |
| 前端空狀態 | 會員無資料／員工篩選無結果 | 「尚無付款紀錄」／「查無資料」＋建議 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/payments/{repository,service,schemas,router}.py` -- 3.2 已有的 `insert_payment`／`pay_online`／`require_member`；新增列表查詢（raw SQL `text()`，JOIN `member`、LEFT JOIN `staff`）、`list_payments(engine, clock, principal, filters)`（入口 Service 用 `open_uow`）、`PaymentListOut`／`PaymentItemOut`。`router.py` 現有 `GET /payments/preview`，新增 `GET /payments`。
- `backend/app/platform/permissions.py` -- 只讀 `allows()`；**不改**。`ownership.py` 不適用（會員編號比對自行處理）。
- `backend/app/platform/schemas.py` -- `TaipeiDatetime`。
- `backend/tests/integration/test_permission_matrix.py` -- `SPLIT` 加一列，並在 `test_依身分分流的端點_逐角色`（約 481 行）補該端點的請求。
- `backend/tests/integration/test_payment_api.py` -- `FakeSource`／會員登入範式；新測試檔 `test_payment_query.py`（直接 INSERT 付款列，不經 `pay`）。
- `frontend/src/App.tsx`、`features/member/MemberShell.tsx`、`features/staff/StaffShell.tsx`、`features/auth/routeAccess.ts`、`shared/errors.ts`（messageForError）、`api/schema.d.ts`（`gen:api`）、`features/notifications/NotificationsPage(.test).tsx`（頁面與 mock 範式）、`features/staff/StaffForm.tsx`（shadcn Select 用法）、`components/ui/{tabs,table,select,input,button,card}.tsx`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/payments/{schemas,repository,service,router}.py` -- 列表查詢、分流、篩選驗證、分頁
- [x] `backend/tests/integration/test_payment_query.py` -- 依矩陣與 AC（含 23:59:59／00:00:00 邊界、403 不回資料、路由方法集合、分頁）
- [x] `backend/tests/integration/test_permission_matrix.py` -- SPLIT 一列＋請求
- [x] `frontend/src/api/schema.d.ts` -- `docker compose exec web npm run gen:api`
- [x] `frontend/src/features/payments/{paymentsApi.ts,MyPaymentsTab.tsx,StaffPaymentsPage.tsx}`＋測試 -- 兩個畫面
- [x] `frontend/src/features/records/{RecordsPage.tsx,recordTabs.ts}`＋測試 -- 分頁結構
- [x] `frontend/src/{App.tsx,features/member/MemberShell.tsx,features/staff/StaffShell.tsx,features/auth/routeAccess.ts}` -- 路由與入口
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 記「我的紀錄其餘分頁由各 Story 加入」與其他延後事項

**Acceptance Criteria:**
- Given 4 種員工＋會員＋訪客，when 呼叫 `GET /payments`，then 矩陣列通過
- Given `alembic`／資料不變，when 任何查詢，then `payment` 列數不變（唯讀）
- Given 元件測試，when 會員無付款，then 顯示「尚無付款紀錄」；when 員工無結果，then 顯示「查無資料」與建議
- Given 員工無 `view_all_payments`，then 側欄不顯示「付款查詢」

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全過
- `docker compose exec web npm test`、`npm run typecheck`、`npm run build`（`frontend/`）-- expected: 全過
- `npm run check:api`（主機 `frontend/`，新檔先 `git add`）-- expected: 無差異

## Implementation Notes（補充）

- 實作與驗證：`pytest -q` 651 過、6 略過；`npm test` 25 檔 207 測試全過；`typecheck`、`build`、`check:api` 通過。
- 未使用子代理：實作直接在主對話完成；審查層（Blind／Edge Case／Verification Gap）未執行，改由實作者自審下表，建議另開 `bmad-code-review`。
- 既有檔案連動：`App.test.tsx`、`auth/menuByRole.test.tsx`（會員導覽與員工側欄的預期值）。
- 自審紀錄：`member` 查詢參數格式錯誤（400）先於身分判斷，教練／系統管理員帶不合格式的 `member` 會得 400 而非 403（不含資料，無洩漏）；會員帶不存在編號與他人編號同為 403；`limit` 前端固定 20、後端上限 100。

### Review Findings

（code review 2026-11-13，範圍 `main...story-3.3`；Blind／Edge Case／Verification Gap／Acceptance 四層）

- [x] [Review][Decision] 會員版表格欄序與規格不同（規格：時間、類型、來源、金額、方式；實作：時間、來源、類型…，員工版與規格相符）[frontend/src/features/payments/PaymentsTable.tsx] — 選項：(a) 會員版改成規格欄序（需依 staffView 分支）；(b) 維持現狀。
- [x] [Review][Patch] 無權者帶格式錯誤的參數應回 403 而非 400：教練／系統管理員帶 `member=xyz` 現回 400（權限檢查晚於 Query 驗證）；於 router 以區域 dependency 先做 allows() 檢查（不新增 require_any、不動 permissions.py），並補測試：教練／sys_admin 帶壞 member 或 limit=0 → 403、訪客 → 401 [backend/app/modules/payments/router.py:42-67]
- [x] [Review][Patch] 我的紀錄的分頁標籤與內容標題都是「付款紀錄」，移除內容區 h2（連同 section 的 aria-labelledby）[frontend/src/features/payments/MyPaymentsTab.tsx:22-26]
- [x] [Review][Patch] 換頁或套用篩選時 queryKey 改變，表格與分頁列被「載入中…」取代，鍵盤焦點隨按鈕卸載而遺失；兩處 useQuery 加 `placeholderData: keepPreviousData` [frontend/src/features/payments/MyPaymentsTab.tsx:10-15, StaffPaymentsPage.tsx:30-34]
- [x] [Review][Patch] 前端互動缺測試：①「上一頁」與會員分頁在 total>20 時的換頁 ②「清除篩選」重置 ③ App 層 `/s/payments`（教練被擋、櫃台可進）與 `/m/records` 路由 [StaffPaymentsPage.test.tsx, RecordsPage.test.tsx, App.test.tsx]
- [x] [Review][Patch] 會員分頁遇 `UNAUTHENTICATED` 只顯示錯誤訊息，未像員工頁一樣登出導回登入頁 [frontend/src/features/payments/MyPaymentsTab.tsx:10-24]
- [x] [Review][Patch] router.py 檔首多了一個空行 [backend/app/modules/payments/router.py:1]
- [x] [Review][Defer] 員工預設查詢（無 member 篩選）需排序並 count 全表，且各篩選以 `CAST(:p AS …) IS NULL OR …` 寫成固定 SQL，可能使 `ix_payment_member_created` 在通用計畫下用不上 [backend/app/modules/payments/repository.py:list_payments] — deferred: 未驗證的 medium；資料量大時以 EXPLAIN 確認，必要時改動態組 WHERE 或補 created_at 索引。

#### Rejected

- `date_to=9999-12-31` 使 `date_to + 1 day` 溢位成 500（原判 low 不採納）：經你指示改列 patch 並已修正，見修正紀錄。
- `offset` 上限 1,000,000 規格未載（false）：它擋住超過 int64 的 OFFSET 造成的 DB 錯誤，是保護而非偏差。
- 權限矩陣缺逐角色請求（false）：`test_依身分分流的端點_逐角色` 由 `SPLIT` 參數化，GET /payments 不需額外 kwargs，已被執行。
- 會員殼永遠顯示「我的紀錄」（low）：會員身分必具 view_own_payments，實務不會出現空頁。
- 員工進 `/m/records` 無路由守衛（low）：頁面顯示「目前沒有可檢視的紀錄」，後端本來就 403，無資料外洩。
- count 與分頁分成兩個查詢（low）：付款只增不改不刪，兩者短暫不一致可忽略。
- 退款金額無正負號（low）：由「類型」欄區分，規格如此。
- `RecordTab.permission` 型別為 string（low）：尚無實際出錯情境。
- offset 超過 total 的空頁（low）：付款只增不減，且分頁列仍可點上一頁。
- 無效日期 `formatDateTime`、member 列不存在、`setParams` 洗掉其他參數（false）：API 只回有效時間；會員 principal 必有 member 列；目前沒有其他查詢參數。
- 路由測試接受 404/405（low）：同測試已用 openapi 方法集合斷言。
- 規格檔的 Implementation Notes 重複、Triage Log 空白、deferred-work 的限流措辭（rejected）：修法是改規格／文件，不屬程式修正。

#### 修正紀錄（2026-11-13）

- D1：選 (a)，會員版欄序改為「時間、類型、來源、金額、方式」。
- P1：新增 router 區域 dependency `require_payment_viewer`（先於參數驗證，無權者一律 403、訪客 401；矩陣分類仍為 SPLIT）。
- P2：移除我的紀錄內容區的「付款紀錄」h2。P3：兩處查詢加 `keepPreviousData`。P4：補前端測試。P5：會員分頁 `UNAUTHENTICATED` 登出。P6：移除檔首空行。
- 追加：查詢日期限 2000-01-01～2100-12-31，超出回 400 `VALIDATION_ERROR`（原 `date_to=9999-12-31` 溢位回 500）；API 型別已重新產生。
