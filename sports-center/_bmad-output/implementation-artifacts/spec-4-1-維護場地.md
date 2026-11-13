---
title: '4-1 維護場地'
type: 'feature'
created: '2026-11-13'
status: 'done'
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

### Review Findings

- [x] [Review][Decision] 場地類型大小寫不分：選 (a) casefold，沿用既有寫法，已實作（low）— 前端 combobox 的搜尋不分大小寫，但「新增」判斷與後端正規化（NFKC＋trim）分大小寫，輸入 `badminton` 而既有 `Badminton` 時會出現「新增」並建立近似重複的類型，影響 R10 以類型分組計算。選項：(a) 後端 `normalize_venue_type` 與前端同時做 casefold 比對；(b) 維持現狀並在 deferred-work 註明類型分大小寫。[VenueTypeCombobox.tsx:21-22、schemas.py normalize_venue_type]
- [x] [Review][Patch] `GET /venues` 的 `venue_type` 篩選未與 body 同規則驗證（low）— 帶 `%00` 時 psycopg 拒絕綁定參數，已登入者可得 500；帶空白字串正規化成 `''` 會靜默回 0 筆。處理：Query 加 `pattern=r"^[^\x00]*$"`，正規化後為空視為未篩選 [router.py、service.py:list_venues]
- [x] [Review][Patch] 場地狀態切換與新增／編輯送出時遇 401 不登出（medium）— 其他員工端對話（ConfirmResetDialog、MemberFormDialog、ReviewDialog）皆處理 `UNAUTHENTICATED`，本張只有清單查詢處理；session 過期後使用者停在永遠失敗的頁面 [ConfirmStatusDialog.tsx、VenueForm.tsx]
- [x] [Review][Patch] 缺少非管理員直接開 `/s/venues` 顯示無權限頁的測試（low，AC 未被測試鎖住）— 仿 `App.test.tsx` 的 `/s/payments` 守衛測試補一則，含訪客導向登入 [App.test.tsx]
- [x] [Review][Patch] 缺少「確認後清單更新」的測試（low，AC）— 現有測試只斷言 PATCH、對話關閉與成功提示，`api.GET` 未回傳變更後的清單 [VenuesPage.test.tsx]
- [x] [Review][Patch] 缺少編輯流程測試（low）— 只改容量時 PATCH body 應恰為 `{capacity: n}`；未修改直接儲存不應送出請求 [VenuesPage.test.tsx、VenueForm.tsx]
- [x] [Review][Patch] 並行 PATCH 測試放在 integration，專案慣例是 `tests/concurrency/` 並標 `concurrency` marker（low）[test_venues.py]
- [x] [Review][Defer] 編輯表單與狀態對話以開啟當下的快照比對，他人同時修改時為 last-write-wins，且「與過期快照相同」會被當成無變更而靜默取消 — deferred: 需要版本欄位（`updated_at`／If-Match）設計，超出本張範圍；與場地名稱唯一性一併於後續場地管理 Story 處理
- [x] [Review][Defer] 並行 PATCH 測試無同步點（Barrier），移除 `FOR UPDATE` 時可能仍通過 — deferred: 有 DB CHECK 兜底，風險低；補同步機制成本高，可與上一筆一起重寫

#### Rejected

- [false] `mapVenueServerError` 在 `details` 為 undefined 時拋 TypeError — `parseApiError` 與後端 `DomainError` 都保證 `details` 為物件（`{}`）。
- [false] `include_inactive` 的 `_TRUE` 集合可能與 pydantic 解析不一致而繞過 403 — pydantic 的真值字串為 `1/on/t/true/y/yes`，皆在集合內，且比對前已 `strip().lower()`。
- [low] 確認對話成功後關閉動畫期間標題短暫變成「將改為開放」— 只持續動畫的一瞬間，修正需引入 ref，不值得。
- [low] migration 缺 `capacity <= 100000` 與非空白 CHECK — spec 任務清單只要求列舉、capacity>0、open<close，皆已有；上限與空白由應用層擋。
- [low] `ix_venue_status` 在 5 筆資料上無用 — spec 任務清單明列此索引，無具體危害。
- [low] OpenAPI 時間欄位顯示 `Format: time` 而非 `HH:MM` — 前端以字串處理，無人受影響。
- [low] 場地名稱未做 NFKC、seed 並行可能重複 — spec 只要求 `venue_type` 正規化，名稱唯一性已在 deferred-work；seed 為示範工具。
- [low] 伺服器端 `VALIDATION_ERROR` 一律顯示「格式不正確」、清單無分頁、deferred-work 含 ClockPanel 條目、其餘前端測試覆蓋偏薄 — 不會在日常使用遇到，或修正需增加複雜度。
- [agreed] 受影響預約確認留給 Story 6.4 — 使用者已同意。
