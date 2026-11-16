---
title: '7-3 違規紀錄查詢與撤銷'
type: 'feature'
created: '2026-11-17'
baseline_commit: 'b15e8e7'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/deferred-work.md'
  - '{project-root}/_bmad-output/implementation-artifacts/epic-7-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-7-2-自動停權與停權檢查.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員看不到自己的違規，員工在申訴成立時無法撤銷；而 7.2 以 `created_at` 判斷點數，同一次排程處理多筆違規時時間全部相同，撤銷後「這筆違規是不是造成停權的那幾點」會判錯（撤銷停權之後才記的違規，卻把停權取消）。

**Approach:** `suspension` 新增 `trigger_violation_id`（migration 0017），點數與觸發集合都改以違規 id 為準；compliance 新增查詢、撤銷、`revoke_by_source` 與兩個端點；前端加會員「違規」分頁與員工 `/s/violations` 頁（會員卡片有入口）。

## Boundaries & Constraints

**Always:**
- **D1 以 id 判斷**：`suspension.trigger_violation_id`（FK → `violation.id`，NOT NULL）。migration 回填：該會員 `created_at ≤ 停權 created_at` 的最大違規 id；回填後設 NOT NULL；downgrade 移除欄位；補往返測試（含回填）。
  - `points(member_id)`＝未撤銷、且 `id` 大於「最近一次未取消停權的 `trigger_violation_id`」的違規筆數；沒有停權過則計全部。「最近一次」以 `trigger_violation_id` 排序（不再用 `created_at`）。
  - 觸發集合（造成某次停權的違規）＝`id ≤` 該次 `trigger_violation_id` 且 `id >` 「上一次未取消停權」的 `trigger_violation_id`（沒有則從 0）。
  - `record_violation` 建立停權時寫入本次違規 id；7.2 的「`now` 必須等於 `uow.now`」檢查保留。7.2 的點數測試改以 id 為準，補「同一次排程記多筆違規、其中一筆觸發停權」測試（不少算、不誤判）。deferred-work 第 653、659、662、665 行註明處理方式。`active_suspension` 與 `count_points` 用同一個排序規則。
- **D2 撤銷後不自動重新停權**：取消停權後即使點數仍達門檻，也只在下一次記點時判斷（與 7.2 期滿後一致）；寫進 spec 並補測試。
- **D3 查詢權限（不新增權限鍵）**：會員只看自己的（登入身分），帶 `member` 指定他人（編號不是自己的）回 403；具 `revoke_violation` 的員工（工作人員、營運主管）依會員編號查，未帶 `member` 回 400 `VALIDATION_ERROR`、查無會員回 404；教練、系統管理員 GET 與 POST 皆 403、訪客 401。路由 dependency 先擋無權者（403 先於參數驗證），Service 層再用 `allows()` 分流，比照 `GET /payments`。
- **D4 撤銷規則**：`POST /violations/{id}/revoke`（`require("revoke_violation")`）；`reason` 去頭尾空白後為空 → 422 `REASON_REQUIRED`（狀態不變）；已撤銷 → 409 `ALREADY_REVOKED`；不存在 → 404。成功時 `revoked=true`，`revoked_by`（操作員工）、`revoked_at`（`uow.now`）、`revoke_reason` 皆有值。被撤銷者在「最近一次未取消停權」的觸發集合內，**且該停權仍在期內**（`start_date ≤ 今天 ≤ end_date`，今天＝`taipei_date(uow.now)`，同 `active_suspension`）→ 該停權 `cancelled=true`；停權已期滿則只撤銷違規、停權不動（人的決定：避免取消後點數回升、下一筆違規立刻二次停權）；停權之後才記的違規被撤銷，停權不變。撤銷與取消停權都不發通知。
- **D5 `revoke_by_source(uow, source_type, source_id, actor, reason)`**：放 `compliance/public.py`，給 8.8 教練呼叫；不檢查 `revoke_violation`；`actor` 為員工 id，`revoked_by` 記之；找不到「未撤銷的同來源違規」時不報錯、回 `None`，成功回違規 id；撤銷邏輯與端點共用同一份（含取消停權判斷）。
- **D6 鎖順序**：撤銷與 `revoke_by_source` 都是先鎖會員，再鎖違規列與停權列（與記點一致）；先不加鎖取 `member_id`，鎖內重查是否已撤銷。入口 Service 才用 `open_uow`，被跨模組呼叫的函式不開交易、不 commit。
- **D7 GET /violations 回應**：每筆含 `id`、來源類型、來源 id、原因、發生時間（`created_at`）、是否撤銷、撤銷原因、撤銷時間；員工另有撤銷人。依時間新到舊（同時間以 id 新到舊）。撤銷後同來源再記點，partial unique 不阻擋，可新增一筆。
- **D8 前端**：
  - 會員「我的紀錄」加「違規」分頁（`recordTabs.ts` 放最後，分頁權限用既有的 `reserve`），列出違規、狀態徽章「有效／已撤銷」（附撤銷原因），空狀態「沒有違規紀錄」。
  - 員工 `/s/violations`（`revoke_violation`；加進 `StaffShell` 側欄與 `routeAccess`）：依會員編號查詢，列違規並可撤銷；頁首麵包屑「會員查詢 → 違規撤銷」。會員卡片加「違規撤銷」連結（有 `revoke_violation` 才顯示），帶 `?member_no=` 跳轉。
  - 撤銷對話：原因必填（空白前端也提示，以後端 `REASON_REQUIRED` 為準）、二次確認；後端拒絕時對話保持開啟並就地顯示錯誤；成功後 Toast 並重新查詢。成功後讓違規清單相關快取失效（補測試並做變異驗證）。
  - `notificationTargets.ts`：`violation_recorded`、`suspension_started` 改為 `/m/records?tab=violations` 並加進 `AVAILABLE_TARGETS`，更新 `NotificationsPage` 測試。`shared/errors.ts` 補 `REASON_REQUIRED`、`ALREADY_REVOKED` 中文訊息。新頁面用 `components/ui/` 的 shadcn 元件，桌面與手機寬度皆可用，不新增 npm 套件。
- 新錯誤碼登記在 `compliance/errors.py`；新端點補進 `test_permission_matrix.py`；API 變動後跑 `gen:api`、先 `git add` `schema.d.ts` 再 `check:api`（結束碼 0）。依賴方向 booking → compliance → identity；compliance 不引用 booking、access、venues、payments。時間只經 `uow.now`。

**Never:**
- 個人頁與會員卡片顯示點數與停權結束日（7.4）；教練的出席更正與自動撤銷（8.8，只提供 `revoke_by_source`）。
- 新增權限鍵、npm 套件（含 shadcn 新元件若會新增套件，先問）；改 Epic 1 程式；commit；派審查子代理。
- 不以 `created_at` 判斷點數或觸發集合；不為撤銷發通知。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 同一次排程多筆 | 同一 `now` 記違規 v1、v2、v3（v3 觸發停權）、再 v4、v5 | 觸發 id＝v3；點數＝2（v4、v5）；撤銷 v4 不取消停權，撤銷 v2 取消 | N/A |
| 撤銷觸發集合內 | 停權中，撤銷 v1／v2／v3 任一 | `cancelled=true`；點數＝(上次停權後的未撤銷筆數) | N/A |
| 撤銷後未再停權 | 取消後點數仍 ≥ 門檻 | 不新增停權；下一次記點時才判斷 | N/A |
| 撤銷期滿停權的觸發違規 | 停權結束日已過，撤銷集合內違規 | 違規撤銷成功；停權維持未取消；點數不變 | N/A |
| 撤銷停權之後的違規 | v4（觸發 id 之後） | 停權不變 | N/A |
| 會員查詢 | 會員帶自己或不帶 `member` | 本人違規（含已撤銷，附原因） | 帶他人 → 403 |
| 員工查詢 | `member=Mxxxxxx` | 該會員違規＋撤銷人 | 缺 member → 400；查無 → 404 |
| 無權者 | 教練／系統管理員／會員 POST；任何參數 | 403（先於參數驗證）；訪客 401 | — |
| 撤銷 | reason 空白 → 422 `REASON_REQUIRED`；已撤銷 → 409；不存在 → 404 | 狀態不變 | — |
| `revoke_by_source` | 無未撤銷同來源違規 | 回 `None`，無任何變更 | N/A |
| 同來源再記點 | 舊違規已撤銷後再 `record_violation` | 新增一筆 | N/A |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0016_violation_suspension.py` -- 欄位現況（不改）；新增 `0017_suspension_trigger_violation.py`；往返測試放 `tests/integration/test_migrations.py`（參考 `test_0016…`）。
- `backend/app/modules/compliance/{repository,service,public,errors}.py` -- `count_points`、`find_active_suspension`、`insert_suspension` 改以 id；`record_violation` 傳 vid 給 `_evaluate_suspension`；新增查詢、撤銷、`revoke_by_source`；`errors.py` 加 `REASON_REQUIRED`（422）、`ALREADY_REVOKED`（409）、違規不存在沿用 `NOT_FOUND`。
- `backend/app/modules/compliance/{router,schemas}.py`（新增）、`backend/app/main.py` -- `include_router` 於 `/api/v1`；比照 `payments/router.py` 的 `require_payment_viewer`／Service `allows()` 分流與 `TaipeiDatetime`。
- `backend/app/modules/identity/public.py:lock_member`、`find_member_by_no_or_qr` -- 鎖會員、員工以 `member_no` 查會員；員工姓名取得方式實作時查 identity。
- `backend/tests/integration/test_suspension.py`、`test_no_show.py`（7.2 點數測試改 id）、`test_permission_matrix.py`（`SPLIT`／矩陣表，新增 `GET`、`POST /api/v1/violations…`）、`tests/concurrency/test_suspension_race.py`（並行與鎖測試範本，含 `_holding`、`_spawn`）。
- `frontend/src/features/records/recordTabs.ts`、`notifications/notificationTargets.ts`、`staff/StaffShell.tsx`、`members/MemberCard.tsx`、`auth/routeAccess.ts`、`App.tsx`（路由）、`shared/errors.ts`；新增 `features/violations/`（會員分頁、員工頁、撤銷對話、api）；參考 `payments/MyPaymentsTab.tsx`、`StaffPaymentsPage.tsx`。
- `_bmad-output/implementation-artifacts/deferred-work.md` -- 第 145、220、287、653、659、662、665 行註明處理；`sprint-status.yaml`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0017_*.py`、`tests/integration/test_migrations.py` -- 加欄、回填、NOT NULL、downgrade；往返與回填測試（含無法回填時的處理）-- D1
- [x] `compliance/{repository,service,public,errors}.py` -- 以 id 算點數與觸發集合；停權寫入 trigger id；撤銷、查詢、`revoke_by_source` -- D1～D7
- [x] `compliance/{router,schemas}.py`、`main.py` -- 兩個端點與回應模型 -- D3、D4、D7
- [x] `tests/integration/test_suspension.py`、`test_no_show.py`、新增 `test_violations.py` -- 9 組 AC、D1（同一次排程多筆）、D2、D3 權限、`revoke_by_source`、停權檢查缺口（尚未開始、已取消不擋預約、重疊、已取消不擋新停權）-- 逐條對應
- [x] `tests/integration/test_permission_matrix.py` -- 新端點矩陣 -- D3
- [x] `tests/concurrency/test_violation_revoke_race.py` -- (a) 同筆違規同時撤銷兩次：恰一次成功、其餘 409；(b) 撤銷與未到場記點同一會員同時發生：不死結、最終點數與停權一致；(c) 另一連線以 `FOR NO KEY UPDATE` 占住會員列，撤銷須被擋住（逾時、`try/finally` rollback）-- D6
- [x] `frontend/…`（見 Code Map）及各自測試 -- D8；撤銷成功後快取失效的測試與變異驗證
- [x] `deferred-work.md`、`frontend/src/api/schema.d.ts`（`gen:api`、`check:api`）-- 交接
- [x] 變異驗證（不留在程式裡）-- 拿掉會員鎖、點數改回 `created_at`、觸發集合邊界 `≤` 改 `<`、撤銷後不取消停權、拿掉已撤銷 409 判斷；各自對應測試失敗，還原後通過，結果寫進回報

**Acceptance Criteria（epics 7.3 共 9 組，一一對應；人的決定 D1～D8 另編，不計入）：**
- AC1 Given 會員有 2 筆違規（1 筆已撤銷），when 會員呼叫 `GET /violations`，then 回自己的 2 筆，標示是否已撤銷與撤銷原因
- AC2 Given 會員 A 以其他會員編號查詢，when 呼叫，then 403
- AC3 Given 一筆未撤銷違規，when 工作人員撤銷但 `reason` 為空或全空白，then 422 `REASON_REQUIRED`，狀態不變
- AC4 Given 一筆未撤銷違規，when 工作人員撤銷並填原因，then `revoked=true`，`revoked_by`、`revoked_at`、`revoke_reason` 皆有值
- AC5 Given 會員因 3 點停權中，when 撤銷其中任一筆計入該次停權門檻的違規，then 停權立即取消（`cancelled=true`），點數恢復為該次停權開始前的計算結果
- AC6 Given 停權之後才發生的違規，when 撤銷它，then 停權不取消
- AC7 Given 已撤銷的違規，when 再撤銷，then 409 `ALREADY_REVOKED`
- AC8 Given 教練、系統管理員、會員、訪客，when 呼叫 `POST /violations/{id}/revoke`，then 教練與系統管理員 403、會員 403、訪客 401，不回資料
- AC9 Given 撤銷後同來源再次需要記點，when `record_violation`，then 舊紀錄已撤銷，partial unique 不阻擋，可新增一筆

## Implementation Notes

- 新增：migration `0017`、`compliance/{router,schemas}.py`、`test_violations.py`（31）、`test_violation_revoke_race.py`（4）、`test_migrations.py` 加 2 個 0017 測試、`frontend/src/features/violations/`（API、會員分頁、員工頁、撤銷對話、徽章、12 個測試）。修改：`compliance/{repository,service,public,errors}.py`、`main.py`、權限矩陣測試、前端路由／側欄／卡片／分頁／通知目標。
- 既有測試受 NOT NULL 影響：`test_entry_scan.py`、`test_member_ticket_purchase.py` 直接 INSERT suspension 處改為先建違規；`test_suspension.py` 註解改為以 id 為準（行為斷言不變）。
- **與指示不同處**：`REASON_REQUIRED` 已由 2.7 註冊（「駁回時須填寫原因」），同 code 不可有兩個訊息，三處（`identity/errors.py`、`compliance/errors.py`、前端 `ERROR_MESSAGES`）統一為「請填寫原因」。前端 errors.ts 本來就有 `REASON_REQUIRED`，只新增 `ALREADY_REVOKED`。
- 會員違規分頁權限暫用 `reserve`；營運主管沒有 `maintain_member`，進不了會員卡片，只能由側欄進入（deferred-work）。
- 變異驗證（後端）：拿掉會員鎖 → b、c1、c2 失敗；點數改回 created_at → `test_D1_同一時間記五筆…` 失敗；邊界 `<=` 改 `<` → AC5 失敗；撤銷後不取消停權 → AC5 失敗；拿掉已撤銷 409 → AC7 失敗；各自還原後通過。前端：撤銷成功後不失效快取 → 3 個測試失敗；只失效員工頁子鍵 → 快取失效測試失敗；還原後通過。
- 驗證：後端 1609 通過 0 失敗；前端 484 通過 0 失敗；`alembic current` 為 `0017 (head)`；`check:api` 結束碼 0。

## Spec Change Log

## Review Triage Log

## Design Notes

- **我（AI）自行決定、請核對：**
  1. `GET /violations` 不分頁，回 `{items}`（每位會員違規筆數有限）；員工未帶 `member` 回 400、會員編號格式沿用 `^M[0-9]{6}$`。
  2. 沒有「查看本人違規」的權限鍵，分頁權限暫用 `reserve`（只有會員有）；後端以登入身分分流，不靠此鍵。
  3. `revoked_by` 對員工回員工姓名（會員視角不回此欄）。
  4. migration 無法回填（停權列找不到違規）時直接拋明確錯誤中止，不刪資料；實際流程不會有此情況（觸發違規必與停權同交易）。
  5. 觸發集合只看同一會員的違規；撤銷後該停權的 `cancelled=true` 讓「最近一次未取消停權」自動退回上一次，點數算法不另改。
- **範例（D1）**：同一 `now` 記 v1～v5，v3 觸發停權：`trigger=v3.id`，點數＝2（v4、v5）；撤銷 v4 → 停權不變；撤銷 v2 → 取消，點數＝4（v1、v3、v4、v5 計入，若 v4 未撤銷）。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過（回報通過／失敗數）
- `docker compose exec web npm test` -- expected: 全部通過（回報通過／失敗數）
- `docker compose exec api alembic current` -- expected: `0017 (head)`
- `npm run check:api`（主機 `frontend/`，先 `gen:api` 並 `git add` schema.d.ts）-- expected: 結束碼 0
- 五項後端變異驗證＋快取失效變異驗證 -- expected: 拿掉保護後對應測試失敗，還原後通過

### Review Findings

（code review 2026-11-17；人已確認分類，並調整：P7 改後端訊息配合 EXPERIENCE 第 275 行、W1 改為 patch。）

- [x] [Review][Patch] 撤銷時停權期間邊界測試：結束日當天取消、隔天不取消、尚未開始不動 [tests/integration/test_violations.py]（已變異驗證：`<=`→`<`、移除 start_date 判斷，皆失敗）
- [x] [Review][Patch] D1 觸發集合下界測試：撤銷上一次停權的觸發違規不取消目前停權 [tests/integration/test_violations.py]（變異：`<`→`<=` 失敗）
- [x] [Review][Patch] D7 排序測試：舊 id 較晚時間、同時間比 id [tests/integration/test_violations.py]（變異：只用 id 排序失敗）
- [x] [Review][Patch] D3 POST：教練／系統管理員送無效 body 或非整數 id 皆 403 先於驗證 [tests/integration/test_violations.py]（變異：路由不擋無權者，8 條失敗）
- [x] [Review][Patch] `test_b` 拿掉恆真斷言 `outcomes <= {0, 1}`，註明真並發無法保證兩種交錯都出現 [tests/concurrency/test_violation_revoke_race.py]
- [x] [Review][Patch] 撤銷原因含 NUL 字元會 500 → 改 400 VALIDATION_ERROR [compliance/schemas.py]（變異：拿掉 pattern 失敗）
- [x] [Review][Patch] 文案：後端 `ALREADY_REVOKED` 改為「這筆違規紀錄已撤銷」（EXPERIENCE 第 275 行）；對話框提示改「請填寫原因」（第 241 行）[compliance/errors.py, RevokeViolationDialog.tsx, Violations.test.tsx]
- [x] [Review][Patch] migration 0017 回填：先改為「上一次觸發之後第 N 筆」，經人指出停權中再記點不觸發、會落在 v6 的漏洞後，改為「候選＝與停權 created_at 相同的違規，依 id 取第一筆使『上次觸發之後、id ≤ 它的筆數』達門檻者」，找不到退回 created_at 最大 id；補測試（同刻五筆、兩次停權、停權中累積 v4～v6 後 v7 觸發、同刻 v7/v8、退路）[migrations/versions/0017_suspension_trigger_violation.py, tests/integration/test_migrations.py]（變異：改回第 N 筆，v7 兩個測試失敗）
- [x] [Review][Defer] `revoke_by_source` 供 8.8 呼叫時須先鎖會員再鎖場地／課程 — deferred: 8.8 才有呼叫端；已寫入 deferred-work.md
- [x] [Review][Defer] 取消停權沒有記錄操作員與原因 — deferred: 需稽核機制與 migration；已寫入 deferred-work.md，並與 6.2、6.3 稽核條目互相引用

#### Rejected

- 空白原因先報 REASON_REQUIRED 而非回 None：呼叫端用固定原因，不會觸發。
- find 與 `_revoke` 之間被重新記點：同來源重複記點不在 7.2 行為內。
- 重疊停權只看最新一筆：需先改 `suspension_days` 才會發生，修法增加分支。
- 依 id 範圍取消、不看點數是否掉到門檻下：D4 的設計。
- `trigger_violation_id` 無索引：每位會員停權筆數很少。
- 員工頁看不到撤銷影響：7.4 處理。
- 會員違規列表無場地／預約時間：不在 7.3 範圍。
- `?member_no=` 只在掛載時讀一次、無效編號靜默忽略：會員卡連結來自 `/s/members` 會重新掛載，頁面不推入不同參數的歷史；外觀問題。
- 全空白且超過 500 字的原因回 VALIDATION_ERROR：不實際。
- `revoke_by_source` 不驗證 `source_type`／`actor`：僅內部呼叫。
- import 順序、空行、型別註記、列表 markup 重複：無具體危害。
- spec 以行號指向 deferred-work、Change Log 為空：修法是改 spec。
- `test_no_show.py` 未改 id 基準：行為斷言不變，D1 新測試已涵蓋。
- `MyViolationsTab` UNAUTHENTICATED 無測試、`schema.d.ts` 的 optional：低風險／產生檔。
- `revoke_by_source` 對已期滿停權無單獨測試：共用 `_revoke`，邊界測試已涵蓋。
- `.docx` 錯誤碼表尚未同步：已記在 deferred-work，依規則不改 `.docx`。
