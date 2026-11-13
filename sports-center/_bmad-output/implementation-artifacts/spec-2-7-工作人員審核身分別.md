---
title: '2-7 工作人員審核身分別'
type: 'feature'
created: '2026-11-13'
status: 'done'
route: 'dispatch'
baseline_commit: '93f8668cc97575d1dc57d5151c3f5a1013631048'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 申請身分別的會員永遠停在「審核中」：沒有待審清單、審核端點與折扣查詢，工作人員無法決定通過或駁回。

**Approach:** 新增 `category_discount` 表與 `get_discount_rate`、`GET /category-applications?status=pending`、`POST /category-applications/{id}/review`；員工殼加「身分別審核」頁（`/s/category-review`）。審核以條件式 UPDATE 防並行。

## Boundaries & Constraints

**Always:** 權限鍵只用 `review_category`（會員／教練／營運主管／系統管理員 403，訪客 401）；身分別代碼為 general／senior／disabled／local_resident；折扣 `NUMERIC(3,2)`、Python 用 `Decimal`；生效日 2000-01-01 預設 general 1.00／senior 0.50／disabled 0.50／local_resident 0.80；審核只更新 `status='pending'` 的列並檢查影響筆數，0 筆回 409 `ALREADY_REVIEWED`；核准時更新申請與會員 `category` 在同一交易；駁回 `reason` 去頭尾空白後為空回 422 `REASON_REQUIRED`；寫入 `reviewer_id`、`reviewed_at`（經 `uow.now`）；待審清單回會員編號、姓名、目前身分別、申請身分別、申請時間，依申請時間舊到新；證明文件下載維持 inline，保留 `nosniff`、`no-store`，另加的標頭須在真實瀏覽器驗證 PDF 新分頁與圖片內嵌；前端用 shadcn 元件，確認對話失敗時保持開啟並就地顯示錯誤。

**Never:** 不新增權限鍵；不讓 sys_admin 下載證明文件或審核；不改成 attachment；不用 float；不 commit；Epic 1 檔案除非必要不改（`tests/conftest.py` 的 `KEEP_TABLES` 須加入 `category_discount`，否則清表會洗掉預設資料）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error |
|---|---|---|---|
| 核准 | pending 長者申請 | status approved、reviewer_id／reviewed_at 有值、member.category=senior | — |
| 駁回 | reason「證件模糊」 | rejected、category 不變、`/members/me` 看得到原因 | — |
| 駁回無原因 | reason 空白或缺 | 狀態不變 | 422 REASON_REQUIRED |
| 重複審核／並行 | 已審核，或兩人同時審核 | 恰一人成功 | 409 ALREADY_REVIEWED |
| 改申請 | senior → local_resident 核准 | category=local_resident | — |
| 不存在 | id 不存在 | — | 404 NOT_FOUND |
| 折扣邊界 | senior 另有 0.60 生效 2026-12-01 | 11-30 → 0.50、12-01 → 0.60 | — |
| 權限 | 非 front_desk | 不回資料 | 401／403 |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0006_category_discount.py` -- 新表、unique `(category, effective_date)`、預設四筆
- `backend/app/modules/identity/{public,repository,service,application_router,schemas,errors}.py` -- `get_discount_rate`、待審清單、審核、端點、`REASON_REQUIRED`／`ALREADY_REVIEWED`
- `backend/tests/{unit,integration,concurrency}/` -- 折扣單元、審核整合、並行審核；`tests/conftest.py` -- `KEEP_TABLES`
- `frontend/src/features/identity/CategoryReviewPage.tsx` 等 -- 待審清單、預覽、兩個確認對話；`App.tsx`、`StaffShell.tsx`、`auth/routeAccess.ts`、`shared/errors.ts`、`api/schema.d.ts`
- `deferred-work.md` -- D1 標為已處理（附決定）、sys_admin 條目標「依 2.7 AC 維持現狀」

## Tasks & Acceptance

**Execution:**
- [x] 後端：migration、`get_discount_rate`、清單／審核端點、安全標頭、測試（含並行）、`gen:api`
- [x] 前端：審核頁與路由／側欄、確認對話、錯誤訊息、測試；確認個人頁顯示駁回原因
- [x] 瀏覽器實測 PDF 新分頁與圖片內嵌，決定安全標頭；更新 deferred-work

**Acceptance Criteria:**
- 矩陣所列情境皆通過；`pytest -q`、`npm test`、`typecheck`、`build` 全綠。

## Implementation Notes

- 待審清單多回 `document_type`；`KEEP_TABLES` 加 `category_discount`；安全標頭決定與瀏覽器實測見 deferred-work「D1 已處理」。未用子代理，review 為自行檢視。

## Verification

**Commands:**
- `docker compose exec api alembic upgrade head`、`docker compose exec api pytest -q`、`docker compose exec web npm test`、`npm run typecheck`、`npm run build`、`npm run check:api`

### Review Findings

審查方式：由單一審查者自行讀完整份 diff（未派子代理）；使用者另指定檢查 800px 寬度。

- [x] [Review][Patch] 【中】視窗 768～1023px 時側欄與主區左右並排，審核表格可用寬約 512px、需約 800px，「通過／駁回」在橫向捲軸外 [frontend/src/features/staff/StaffShell.tsx] — 側欄改在 `lg`（1024px）以上才並排；PDF 連結文字縮短為「開啟 PDF」（aria-label 仍註明新分頁）、姓名欄允許換行。以真實 Chrome 157（puppeteer）在 800px 與 1280px 實測身分別審核、員工帳號、會員查詢（含查詢結果）三頁：頁面與表格容器皆無橫向捲動（800px 審核表 752/752、員工帳號 750/750），所有按鈕在可視範圍內
- [x] [Review][Patch] 【低】`load` 依賴每次重繪都重新建立的 `logout`，`AuthProvider` 重繪時會重抓清單並搶走焦點 [frontend/src/features/identity/CategoryReviewPage.tsx] — 以 `useRef` 保存 `logout`，`load` 不再依賴它；未改 `AuthProvider`
- [x] [Review][Patch] 【低】審核時遇到 `UNAUTHENTICATED` 只在對話內顯示錯誤，不登出 [frontend/src/features/identity/ReviewDialog.tsx] — 比照清單載入呼叫 `logout`；補測試（審核 401、清單載入 401）
- [x] [Review][Patch] 【低】缺測試：駁回原因 501 字／含 NUL 回 400、`GET ?status=approved` 等回 400、`document_type` 的 jpg／png 分支 [backend/tests/integration/test_category_review.py] — 已補（另補 500 字邊界可通過）
- [x] [Review][Patch] 【極低】圖片預覽載入失敗後收合再展開仍顯示錯誤 [frontend/src/features/identity/CategoryReviewPage.tsx] — 展開時重設 `broken`，補測試
- [x] [Review][Patch] 【極低】證明文件 `Content-Disposition: inline` 無檔名 [backend/app/modules/identity/application_router.py] — 改用 `FileResponse(filename=f"certificate-{id}{副檔名}", content_disposition_type="inline")`，測試同步更新

#### 備註

- Vite dev server 在此 Windows 掛載下不偵測檔案變更，改前端檔後須 `docker compose restart web` 才會看到新版。
