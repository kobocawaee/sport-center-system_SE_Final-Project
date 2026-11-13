---
title: '2-8 角色權限矩陣整合測試'
type: 'feature'
created: '2026-11-13'
status: 'done'
baseline_commit: '4fa5d1a2c42f71d1d5dd2da6fee49428ef61e4a8'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 目前沒有任何測試保證「每個端點都宣告了權限」；後續 Epic 新增端點時漏掛 `require()` 不會被發現（NFR-5）。

**Approach:** 讓 `require()` 回傳的 dependency 帶 `permission` 屬性，測試從 `app.routes` 的依賴樹讀出權限鍵，對每個端點 × 六種身分（訪客、會員、工作人員、教練、營運主管、系統管理員）實際發請求比對；前端補各角色選單與 permissions 一致的元件測試。

## Boundaries & Constraints

**Always:**
- 端點分四類：公開、登入即可（不需權限鍵）、需權限鍵、依身分分流；未宣告者測試失敗並指出路由。
- 偏離 AC：`POST /auth/logout` 歸為「公開」類（AC 白名單未列）。理由：只清除 cookie、可重複呼叫、不回傳資料；所有身分（含訪客）皆回 204。最後回報須註明此偏離。
- 權限鍵只從依賴樹的 `permission` 屬性讀出，不另寫「端點→權限鍵」表；預期角色一律由 `PERMISSIONS` 推得。公開／登入即可／分流三類的資料列（含逐角色狀態碼）寫在測試檔頂端單一表。
- 401／403 本文逐欄位斷言：只有 `error.code/message/details`，且不含種子資料的任何值。
- `/api/dev/*` 列為例外（只在 dev tools 啟用時存在），另測「未啟用時不存在、啟用時只有已知三條」。
- 即時在場人數（`GET /api/v1/venues/occupancy`）先保留公開白名單位置，路由不存在時不失敗。
- FR 1.7（B 文件）與 `permissions.py` 逐格比對；不一致時只回報，不改 `permissions.py`。
- 權限檢查前就回 400／422 的端點只回報，不改端點行為。
- 失敗訊息寫明端點、角色、預期、實際，以及新增端點要在哪補資料列。

**Never:** 修改端點行為、`PERMISSIONS`、Epic 1 以外的既有權限測試（保留不刪）；commit；修改 .docx。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 權限端點，無權角色 | 訪客／其他角色呼叫 | 401／403，本文僅錯誤格式 | 失敗訊息含端點、角色、預期、實際 |
| 權限端點，有權角色 | `PERMISSIONS` 允許者 | 非 401／403（用不存在的 id 或無效本文，不改資料） | 同上 |
| 假路由未宣告 | 測試 app 暫加 `GET /__fake` 無依賴 | 檢查回報該路由 | 守門測試斷言回報內容含該路由 |
| 分流 `POST /members` | 訪客帶密碼／工作人員不帶密碼／其他已登入者 | 201／201／403 | — |
| 分流證明文件下載 | 本人／他人會員／工作人員／教練、營運主管、系統管理員／訪客 | 200／404／200／403／401 | — |

</frozen-after-approval>

## Code Map

- `backend/app/platform/permissions.py` -- `require()` 內 `dependency.permission = permission`（Epic 1 檔，只加標記）
- `backend/app/platform/auth.py` -- `current_principal`、`require_principal`：測試用來辨識依賴樹
- `backend/app/modules/identity/router.py`、`application_router.py`、`staff_router.py`、`auth.py` 的 `auth_router`、`health.py` -- 現有 19 個端點
- `backend/tests/unit/test_permissions.py` -- 既有 FR 1.7 手寫格子，保留
- `backend/tests/integration/test_category_review.py` -- 種子與登入寫法可參考
- `frontend/src/App.tsx`、`features/staff/StaffShell.tsx`、`features/auth/routeAccess.ts`、`RequireAuth.tsx` -- 選單來源
- `frontend/src/App.test.tsx` -- 既有選單測試，保留；新檔放 `features/auth/menuByRole.test.tsx`

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/permissions.py` -- 加 `permission` 屬性 -- 讓測試自動讀出權限鍵
- [x] `backend/tests/integration/test_permission_matrix.py` -- 路由列舉（openapi 與 app.routes 交叉）、四類宣告表、逐角色實際請求、本文斷言、假路由守門、dev 例外 -- 滿足 AC
- [x] `frontend/src/features/auth/menuByRole.test.tsx` -- 五種身分選單與 permissions 一致，註明隱藏按鈕不是安全邊界 -- 前端 AC
- [x] 回報 FR 1.7 比對結果、權限前驗證端點清單、先前 Story 檔案異動

**Acceptance Criteria:**
- Given 目前所有路由，when 列舉，then 每個都屬於四類之一或例外。
- Given 受保護路由與無權角色，when 呼叫，then 訪客 401、其他 403，本文僅錯誤格式。
- Given 暫加的未宣告假路由，when 檢查，then 失敗並指出該路由。
- Given 各角色，when 檢查選單，then 只含其權限內項目。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全過
- `docker compose exec web npm test`、`npm run typecheck`（frontend）-- 全過

- 實作於主 session 直接完成（未派子代理）。新 FastAPI（0.162）的 `app.routes` 含延遲展開的 `_IncludedRouter`，測試改用 `fastapi.routing.iter_route_contexts` 展開（舊版退回 `app.routes`）。
- 矩陣共 19 個端點：公開 4（health、兩個登入、logout）＋ 預留 `GET /venues/occupancy`、登入即可 2、需權限鍵 11、依身分分流 2。
- 沒有端點在權限檢查前先回 400／422；FR 1.7 與 `permissions.py` 逐格一致。
- 異動：新增 `test_permission_matrix.py`、`menuByRole.test.tsx`；Epic 1 的 `permissions.py` 只加一行 `permission` 標記。

## FR 1.7 與 permissions.py 逐格比對

來源：`docs/B-軟體需求分析文件-運動中心整合管理系統.docx` FR 1.7 權限表（2026-11-13 讀取）對照 `backend/app/platform/permissions.py` 的 `PERMISSIONS`。**結果：全部一致，無差異。** 訪客欄只有「即時在場人數」，其餘功能訪客一律未登入（401），不在 `PERMISSIONS` 內。

| B 文件功能範圍 | 對應權限鍵 | 訪客 | 會員 | 工作人員 | 教練 | 營運主管 | 系統管理員 | 一致 |
|---|---|---|---|---|---|---|---|---|
| 即時在場人數 | view_occupancy | ✓（公開） | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 個人資料、場地預約、購買會員票券、報名、退費（本人） | edit_profile、reserve、buy_ticket、enroll、request_refund | | ✓ | | | | | ✓ |
| 代為註冊、會員資料維護、身分別審核 | register_member、maintain_member、review_category | | | ✓ | | | | ✓ |
| 櫃台售票、刷卡入場／離場、場地點交 | sell_ticket、entry_scan、venue_checkin | | | ✓ | | | | ✓ |
| 代為取消場地預約、代辦會員票券退費 | cancel_reservation_for_member、refund_ticket_for_member | | | ✓ | | | | ✓ |
| 違規紀錄撤銷 | revoke_violation | | | ✓ | | ✓ | | ✓ |
| 自己的課表、報名名單、點名 | view_own_schedule、view_roster、take_attendance | | | | ✓ | | | ✓ |
| 價格規則與身分別折扣、票種 | manage_price、manage_ticket_type | | | | | ✓ | | ✓ |
| 課程與課程場次、規則參數、營運儀表板 | manage_course、manage_rule_params、view_dashboard | | | | | ✓ | | ✓ |
| 維護場地、員工帳號管理 | manage_venue、manage_staff | | | | | | ✓ | ✓ |
| 付款紀錄查詢 | view_own_payments／view_all_payments | | 本人 | 全部 | | 全部 | | ✓ |

## Review Findings

審查日期 2026-11-13，範圍為工作樹（尚未 commit）。四層審查（Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）。使用者已決定如下，並已全部處理。

| # | 嚴重度 | 問題 | 處理 |
|---|---|---|---|
| 1 | 中 | 路由列舉沒有數量下限；數量測試為恆等式，列舉整批消失時逐角色測試會被 skip 而非失敗 | 已修：`test_列舉到的路由數量不得少於下限`（路由 >= 19、權限路由 >= 11，用下限不寫死）；移除恆等式測試 |
| 2 | 中 | 預期角色由路由自己的鍵推得，鍵被改錯／放寬時矩陣仍通過 | 已修：新增 `EXPECTED_ROLES`（路由 → 預期允許的角色，取自各 Story 權限 AC；註解說明這是驗收預期而非第二份權限表），逐角色測試改用它；`test_每個權限路由都有預期角色` 要求一一對應。**變異驗證**：暫把 `PATCH /staff/{staff_id}` 的 `manage_staff` 改成 `view_occupancy`，矩陣對 member／front_desk／coach／ops_manager 四個角色失敗；已還原（`staff_router.py` 無異動）。**此為使用者核准的例外**：凍結區「預期角色一律由 `PERMISSIONS` 推得」在這點不再成立 |
| 3 | 中 | 守門的多個分支沒有測試，測試名稱與內容不符 | 已修：新增假路由測試——重複宣告、多個權限鍵、公開卻依賴登入、登入即可卻無 `require_principal`、分流卻無身分依賴、資料列存在但路由不存在 |
| 4 | 低 | 有權角色接受 5xx | 已修：改為排除 5xx（100–499 且非 401／403） |
| 5 | 低 | 部分失敗訊息缺「去哪補資料列」 | 已修：本文斷言與分流 404 分支都附 `HOW_TO_FIX` |
| 6 | 低 | FR 1.7 比對沒有證據 | 已修：見上表，全部一致 |
| 7 | 低 | spec 與 sprint-status 狀態不一致 | 已修：兩者皆為 `done` |

排除項（不處理）：前端直接輸入網址的路由守門（`App.test.tsx` 已涵蓋）；前端 fixture 手寫、`STAFF_NAV` 手寫（已知且同意）；`hasattr(c, "permission")` 比對較鬆、重複 key 覆蓋、websocket 路由、dev 路由未認證、有權探測改資料（皆為推測的未來情境）；Code Map 與備註的路由數不一（以 19 為準）。

驗證（修正後）：`docker compose exec api pytest -q` → 524 passed、6 skipped（`GET /venues/occupancy` 預留）；`docker compose exec web npm test` → 20 檔 164 通過；`npm run typecheck` 通過。
