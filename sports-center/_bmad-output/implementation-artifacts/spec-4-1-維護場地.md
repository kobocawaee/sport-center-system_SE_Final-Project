---
title: '4-1 維護場地'
type: 'feature'
created: '2026-11-13'
status: 'in-review'
baseline_commit: '278c7832dfb8f92ffe45fb495e0b5a5390bbcd48'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 預約制、入場制、課程制的場地沒有資料表與維護介面，Epic 4／5／8 無場地可用；示範資料（Story 2.9 通知）提到「羽球場B」卻沒有對應場地。

**Approach:** 建立 `venue` 表與 `POST/GET/PATCH /api/v1/venues`（`manage_venue` 限系統管理員）；前端員工殼 `/s/venues`「場地維護」頁；以 `@register_seed` 加入示範場地。

## Boundaries & Constraints

**Always:**
- `POST`／`PATCH` 掛 `require("manage_venue")`；`GET /venues` 只依賴登入（訪客 401），**不掛權限鍵**。回 `status=open`；`include_inactive=true` 時須 `allows(principal,"manage_venue")`，否則 403 且無本文資料。403 檢查寫在專用 dependency（讀原始 query 字串，不經型別驗證），先於其他參數驗證（沿用 Story 3.3 `require_payment_viewer` 原則）。可選篩選 `usage_mode`、`venue_type`（後者同樣正規化後比對）。
- `venue_type` 存入與篩選前 `NFKC` 正規化＋`strip`（1～30 字）；「羽球場 」、全形「羽球場」＝「羽球場」。類型清單由 `GET /venues` 結果前端去重取得，不設端點。
- 欄位：`name`（trim，1～50）、`venue_type`、`usage_mode`∈`reservation|entry|course`、`capacity`>0（int，上限 100000）、`open_time`／`close_time`（輸入 `HH:MM`，回應 `HH:MM`；`open_time < close_time`，不跨午夜）、`status`∈`open|maintenance|disabled`（新增預設 `open`）。PATCH 只收這些欄位（`extra=forbid`，至少一欄、不可為 null），以合併後的值驗證 `open_time < close_time`，在 `SELECT … FOR UPDATE` 後進行。DB 以 CHECK 兜底。
- 錯誤一律 `DomainError`；驗證失敗 400 `VALIDATION_ERROR`（訊息不含輸入值）；PATCH 查無 → 404 `NOT_FOUND`。時間只經 `Clock`（本張不需要取當下時間）。
- 狀態切換（開放／維修中／停用）前端一律 AlertDialog，焦點落「返回」，失敗時對話內 `role="alert"` 顯示錯誤（沿用 `ConfirmDisableDialog` 模式）。
- 新依賴只有 `cmdk@1.1.1`（已獲使用者同意）；其餘新畫面元件用 shadcn（新增 `popover.tsx`、`command.tsx`）。

**Never:**
- 不做「受影響預約確認對話」與取消／退款／通知（Story 6.4；記入 deferred-work）。不新增權限鍵、不新增 `GET` 類型端點、不改 Epic 1 程式與 `permissions.py`、不處理時鐘面板。
- 不加場地名稱唯一約束（記入 deferred-work）；不做刪除端點。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 新增 | 系統管理員 POST 羽球場A／羽球場／reservation／4／08:00–22:00／open | 201，回 `open_time:"08:00"` | N/A |
| 缺欄位、usage_mode 非法、open>=close、capacity≤0 | POST／PATCH | 400 `VALIDATION_ERROR`，不寫入 | 欄位名放 details.fields |
| 類型正規化 | 先有「羽球場」，再新增「羽球場 」或全形「羽球場」 | 存為「羽球場」，GET 去重後僅一項 | N/A |
| 會員列表 | 有 maintenance／disabled 場地 | GET /venues 不含之 | N/A |
| include_inactive | 管理員 `=true` | 全部狀態 | N/A |
| include_inactive 無權 | 非管理員 `=true`（含同時帶非法 `usage_mode`） | 403 `FORBIDDEN`，無資料 | 403 先於 400；訪客 401 |
| PATCH 單欄 | 只改 `close_time` 使 ≤ 現有 `open_time` | 400 | 以合併值驗證 |
| POST/PATCH 無權 | 訪客／其他角色 | 401／403，無資料 | N/A |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0009_payment_request_hash.py` -- 目前 head；新 migration `0010_venue.py`（`down_revision="0009"`），手寫 `create_table`＋CHECK（名稱 `ck_venue_*`）。
- `backend/app/modules/venues/{__init__,errors,schemas,repository,service,router}.py` -- 新模組，仿 `identity/staff_*`：Router 無 commit、Service 以 `open_uow`、Repository 用 `text()` SQL。`errors.py` 僅 `register_errors({})` 留空或不建（本張無新碼；不建，免空註冊）。
- `backend/app/main.py` -- 匯入並 `include_router(venues_router, prefix="/api/v1")`。
- `backend/app/platform/permissions.py` -- 只讀：`manage_venue` 已存在（SA）。
- `backend/app/cli/seed.py` -- 加 `@register_seed("demo-venues")`，以 `name` 判斷存在（冪等）。
- `backend/tests/integration/test_permission_matrix.py` -- 補資料列（見 AC）。
- `backend/tests/integration/test_venues.py`、`backend/tests/unit/test_venue_schemas.py` -- 新測試；`test_cli.py` 補示範場地。
- `frontend/src/features/venues/{venueApi.ts,venueRules.ts,VenuesPage.tsx,VenueForm.tsx,VenueTypeCombobox.tsx,ConfirmStatusDialog.tsx}` + 測試 -- 新頁面。
- `frontend/src/features/auth/routeAccess.ts`、`App.tsx`、`features/staff/StaffShell.tsx` -- 加 `/s/venues`（`manage_venue`）、路由、側欄「場地維護」（`<Can permission="manage_venue">`）。
- `frontend/src/features/auth/menuByRole.test.tsx` -- `STAFF_NAV` 補一列；`frontend/src/shared/statusLabels.ts` -- 加 `venue_status`、`usage_mode` 中文；`frontend/src/api/schema.d.ts` -- `gen:api` 重新產生。
- `frontend/package.json`、`package-lock.json` -- 加 `cmdk@1.1.1`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0010_venue.py` -- 建 `venue`（id identity、name、venue_type、usage_mode、capacity、open_time/close_time `time`、status、created_at；CHECK 列舉、capacity>0、open<close；索引 `(status)`）
- [x] `backend/app/modules/venues/*`、`main.py` -- 實作 API 與正規化；`HHMM` 型別（輸入嚴格 `HH:MM`，輸出 `%H:%M`）
- [x] `backend/app/cli/seed.py` -- 示範場地：羽球場A、羽球場B（羽球場／reservation／4／08:00–22:00／open）、健身房（健身房／entry／60／06:00–22:00）、泳池（泳池／entry／40／06:00–21:00）、瑜伽教室（教室／course／20／08:00–22:00）。出處：epics 與 EXPERIENCE.md 無規定清單；羽球場A/B 見 Flow 1（L439）與 Story 2.9 示範通知，健身房／泳池見 Flow（L104、L456），教室見 L278；容量與時間為示範值
- [x] backend 測試 -- 正負向 AC、正規化單元測試、並行 PATCH 不破壞 CHECK、seed 冪等
- [x] 前端頁面與元件、`shared/errors.ts`（無新碼則不動）、`statusLabels.ts` -- 清單（`include_inactive=true`）、新增／編輯、類型 combobox（可選既有或輸入新類型，顯示「新增『xxx』」）、狀態切換 AlertDialog
- [x] `docker compose exec web npm install cmdk@1.1.1`、`npm run gen:api` -- 依賴與型別
- [x] `deferred-work.md` -- 記：Story 6.4 在場地狀態切換時加入受影響預約確認對話；場地名稱唯一性；其他實作發現

**Acceptance Criteria:**
- Given 路由表，when 跑 `test_permission_matrix`，then `POST /api/v1/venues`、`PATCH /api/v1/venues/{venue_id}` 列入 `EXPECTED_ROLES`（`frozenset({"sys_admin"})`）；`GET /api/v1/venues` 列入 `SPLIT`（歸「依身分分流」：只要求登入、不掛權限鍵，與 `GET /payments` 同類），各角色預期 `guest:401`、其餘五種身分 `200`（不帶 `include_inactive`）；include_inactive 的 403 由 `test_venues.py` 逐角色驗證
- Given 非管理員，when `GET /venues?include_inactive=true&usage_mode=bad`，then 403（不是 400）；`include_inactive=true` 的管理員回全部狀態
- Given 管理員在前端切換狀態，when 開啟確認對話，then 焦點在「返回」；按「返回」狀態不變；確認後清單更新
- Given 非管理員直接開 `/s/venues`，then 顯示無權限頁；側欄只對具 `manage_venue` 者顯示「場地維護」
- Given `seed-demo` 執行兩次，then `venue` 筆數仍為 5，且涵蓋三種 usage_mode

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠
- `docker compose exec web npm run typecheck` 與 `npm run build` -- expected: 無錯誤
- `npm run check:api`（主機 `frontend/`，新檔先 `git add`）-- expected: 無差異
