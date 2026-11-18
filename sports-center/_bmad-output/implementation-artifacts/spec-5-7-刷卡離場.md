---
title: 'Story 5.7 刷卡離場'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: 'c45f4fcf63e6eb3f7369af401a51e006ff05b64a'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員入場後沒有離場流程：在場人數釋不出名額，停留超過 1 小時也不會加扣次數。

**Approach:** 新增 `POST /venues/{venue_id}/exit-scan`：找到該會員在該場地未離場的 `entry`，填入離場時間，依 `domain/entry_hours.billable_hours` 加扣「時數 − 1」次（月票不扣、不足扣到 0 並回傳還差小時數、不退次數）。前端在 `/s/entry` 以 shadcn Tabs 加「入場／離場」模式，共用服務場地（`serviceVenue.ts`）；側欄改名「刷卡入場／離場」。

## Boundaries & Constraints

**Always:**
- 鎖順序 member → 入場紀錄（`FOR UPDATE`）→ 該筆 `member_ticket`（`FOR UPDATE`）。**不鎖 venue、不檢查開放時間與場地狀態**（閉館、維修中、停用仍可離場）。路由 `require("entry_scan")`（不新增權限鍵）。
- 檢查順序：會員不存在、場地不存在或非入場制 → 404 `NOT_FOUND`；無該會員該場地的未離場紀錄 → 404 `NO_ENTRY_RECORD`（message「查無在場紀錄」；他場地的紀錄不受影響）。任何拒絕整筆回滾。
- `billable_hours(entry_at, exit_at)`（`domain/entry_hours.py`，純函式、不取時間）：不滿 1 小時以 1 小時計、最少 1 小時；整點算整數（60 分＝1、61 分＝2）。
- 扣次用該入場紀錄的 `member_ticket_id`（不重選票）：月票不扣（`remaining_uses` 維持 NULL）；其餘加扣 `min(時數 − 1, remaining_uses)`，`shortfall_hours = (時數 − 1) − 實扣`，**單次票與月票的差額規則**：單次票入場後已為 0，故 `shortfall_hours = 時數 − 1`；月票恆為 0。不退次數（提早離場也不退）。
- **開發時鐘倒退**：離場時間取 `max(now, entry_at)`，故 `exit_at ≥ entry_at`（滿足 `ck_entry_exit_after_entry`）、計 1 小時、不回 500。
- 回應含會員編號與姓名、場地、`entry_at`、`exit_at`、`stay_minutes`（≥0 整數）、`billable_hours`、`deducted`（本次離場加扣次數）、`shortfall_hours`、票（id、`kind`、`remaining_uses`、`end_date`）、離場後 `occupancy` 與 `capacity`（現算）。
- 扣次與填 `exit_at` 的核心函式第一參數收 `uow`（供 5.8 閉館 job 重用）；Router／Repository 不得出現 `commit(`；時間只經 `uow.now`。
- 「最近失效」算法維持 5.5 定義（以最後一次入場時間計），不改。
- 前端（`/s/entry`）：Tabs 完整模式（`tablist`／`tab`／`tabpanel`，方向鍵切換），切換後焦點回輸入欄並清空結果面板；入場與離場共用服務場地、單一結果面板與兩個 live 容器。文案依 EXPERIENCE.md：成功綠色「離場完成」＋停留（`stay_minutes` < 60 為「停留未滿 1 小時」，否則「停留 N 小時 M 分」）、「計費 N 小時」、「扣 K 次」、剩餘次數（月票「不限」）、「目前 N／M」；`shortfall_hours` > 0 時標題為「離場完成，還差 N 小時」（仍為綠色成功面板），並附連結「前往櫃台售票」→ `/s/tickets?member_no=…`；`NO_ENTRY_RECORD`：「查無在場紀錄」＋建議行「請確認會員編號與目前服務場地；閉館時系統已自動離場。」。`shared/errors.ts` 補 `NO_ENTRY_RECORD` 訊息與建議行；離場拒絕的播報前綴為「無法離場：」。
- 新增權限矩陣列、`gen:api` 並 `git add schema.d.ts`；文件、註解、訊息用繁體中文。

**Never:**
- 不做閉館自動離場（5.8）、頁首即時人數（5.9）、票券查詢頁（5.10）、並行測試（5.11）；點交、售票併入櫃台工作台留待後續。不改 Epic 1 程式、不改入場流程的鎖順序與檢查順序、不新增權限鍵與套件、不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 計費邊界 | 計次卡入場後剩 5、10:00 入場；10:40／11:00／11:01／12:30 離場 | 時數 1／1／2／3；剩餘 5／5／4／3；`exit_at`＝NOW | N/A |
| 次數不足 | 計次卡入場後剩 1 次、10:00 入場、12:30 離場（計費 3 小時，須再扣 2） | 離場成功、剩 0、實扣 1、`shortfall_hours`＝1 | N/A |
| 單次票／月票 | 10:00 入場、12:30 離場 | 單次票 `shortfall_hours`＝2、剩 0；月票 `remaining_uses` 仍 NULL、差額 0 | N/A |
| 不退次數 | 入場後立即離場 | 剩餘次數不增加 | N/A |
| 離場後重新入場 | 同一會員入場 → 離場 → 再入場（partial unique 只限制未離場紀錄） | 再入場成功，建立第二筆 `entry`（第一筆保留 `exit_at`） | N/A |
| 釋出名額 | 場地 60／60，一人離場後另一人入場 | 離場回 `occupancy`＝59；入場成功 | N/A |
| 無在場紀錄 | 從未入場／已離場／泳池紀錄卻在健身房離場 | 無寫入，泳池紀錄不受影響 | 404 `NO_ENTRY_RECORD` |
| 閉館與維修 | 場地已過 22:00 或 `maintenance` | 離場成功 | N/A |
| 時鐘倒退 | NOW 早於 `entry_at` | `exit_at`＝`entry_at`、`stay_minutes`＝0、計 1 小時、200 | N/A |
| 不存在 | 不存在會員、不存在或預約制場地 | 無寫入 | 404 `NOT_FOUND` |
| 無權 | 會員、教練、營運主管、系統管理員、訪客 | 不回資料 | 403／訪客 401 |
| 回滾 | 扣次後、更新 `exit_at` 前拋錯 | 剩餘次數不變、`exit_at` 仍為 NULL | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/domain/entry_hours.py`（新）＋`tests/unit/test_entry_hours.py`（新）-- `billable_hours`，不 import clock。
- `backend/app/modules/access/{repository,service,schemas,router,errors}.py` -- repository 加 `lock_open_entry`（`FOR UPDATE`，回 id、`member_ticket_id`、`entry_at`）、`lock_ticket`、`deduct_uses`（最多扣到 0）、`close_entry`；service 加 `exit_scan` 與 `settle_exit(uow, entry, exit_at)`；router 在既有 `entry_router` 加 `/{venue_id}/exit-scan`（回 200）；errors 註冊 `NO_ENTRY_RECORD`（404）。重用 `_find_member`、`identity.lock_member`、`venues.get_venue`（不鎖）、`occupancy`。
- `backend/tests/integration/test_exit_scan.py`（新）、`test_permission_matrix.py` -- 矩陣加 `POST /api/v1/venues/{venue_id}/exit-scan: front_desk`；重用 `test_entry_scan` 的 `base`／`give`／`jump`／`scan`、`test_venue_capacity` 的 `fill`。
- `frontend/src/features/entry/`（`EntryPage.tsx`、`entryApi.ts`、`EntryPage.test.tsx`）、`features/staff/StaffShell.tsx`、`features/auth/menuByRole.test.tsx`、`shared/errors.ts`、`api/schema.d.ts`（`gen:api`）-- `components/ui/tabs.tsx` 已有；既有入場測試以 `getByRole("button", { name: "入場" })` 等定位，加 Tabs 後要避免同名衝突。
- `_bmad-output/implementation-artifacts/deferred-work.md`、`sprint-status.yaml` -- 補 5.7 條目；狀態同步。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/domain/entry_hours.py`＋unit 測試 -- 邊界 0／59／60／61 分、倒退（負值）→ 1
- [x] `backend/app/modules/access/*` -- 離場 Service、端點、`NO_ENTRY_RECORD`
- [x] `backend/tests/integration/test_exit_scan.py`、`test_permission_matrix.py` -- 逐列涵蓋矩陣，含「離場後重新入場」整合測試（入場→離場→再入場成功，`entry` 共 2 筆、第一筆 `exit_at` 有值、第二筆為 NULL）
- [x] `frontend` -- Tabs 模式、離場呼叫與面板、錯誤訊息、側欄與 menu 測試、元件測試（切換回焦點、離場成功／還差／月票、`NO_ENTRY_RECORD`、網路失敗重送）
- [x] `gen:api`、`deferred-work.md`、`sprint-status.yaml`

**Acceptance Criteria:**
- Given 會員有未離場入場紀錄，when 工作人員刷卡離場，then `exit_at`＝NOW、在場人數減 1、依時數加扣次數，畫面綠色「離場完成」與「目前 N／M」。
- Given 離場拒絕或拋錯，when 檢查資料庫，then `exit_at` 不變、無扣次。
- Given `shortfall_hours` > 0，when 查看面板，then 標題「離場完成，還差 N 小時」且連到售票頁並預填會員編號。

### Review Findings

（code review 2026-11-15，範圍 c45f4fc..HEAD；四層審查，共 33 項原始發現，歸併後 1 項 patch）

- [x] [Review][Patch] 缺「離場加扣只動入場時那張票」的測試：所有離場測試每位會員只給一張票，把 `lock_ticket(entry["member_ticket_id"])` 改成重選票也全過 [backend/tests/integration/test_exit_scan.py]。建議新增測試：同會員同場地兩張票，用 A 入場、停留超過 1 小時後離場，斷言 A 的 `remaining_uses` 減少、B 不變。

**Rejected**
- 非月票 `remaining_uses` 為 NULL 導致 `min()` TypeError：false，`ck_member_ticket_uses`（0014 migration）限制只有月票可為 NULL。
- `lock_ticket` 的 `.one()` 在票不存在時 500：false，入場紀錄的 `member_ticket_id` 由外鍵保證存在，無可達路徑。
- 票過期／已退費仍加扣：已退費已在 deferred-work；過期是入場時已驗證過的票，規格要求不重選票，屬 low，不改。
- 切換分頁遺失會員編號：false，`memberNo` 在父元件 state，切換不清空。
- `denyCopy` 離場沿用入場文案：false，離場只會出現 `NOT_FOUND`／`NO_ENTRY_RECORD`／通用錯誤，文案皆適用。
- `get_venue` 是否回傳維修中場地：false，「閉館與維修中仍可離場」測試已通過。
- naive／aware datetime 比較：false，`Clock.now()` 與 `entry_at` 皆為 aware，且無不安全呼叫者。
- `NO_ENTRY_RECORD` 建議行提到「閉館時系統已自動離場」但 5.8 未實作：規格逐字指定該文案，修正等於改規格；5.8 一併落地。
- 切回入場後送出的測試、方向鍵測試、stay_minutes=60 邊界測試、punch_card 剩 0 測試、NOT_FOUND 無寫入斷言、無權角色矩陣：low，現行行為已由實測或 permission matrix 覆蓋，補測試成本大於收益。
- 分頁於送出中切換、掃描槍重複 Enter、離場網路失敗後重送得 `NO_ENTRY_RECORD`：low，送出鍵 disabled 擋住隱式送出，且與 5.5 入場路徑同一模式。
- `close_entry` 缺 `exit_at IS NULL` 守衛、`settle_exit` 呼叫者契約：5.8 才有第二個呼叫者，deferred-work 已註明須先鎖 entry。
- OpenAPI 404 描述合併成一串、import 排序、Implementation Notes 測試數差 1、Triage Log 流程用語：cosmetic。

## Implementation Notes

- 直接實作（未派子代理）。後端：`domain/entry_hours.py`（`billable_hours`、`stay_minutes`）；`access` 的 repository（`lock_open_entry`、`lock_ticket`、`deduct_uses`、`close_entry`）、service（`settle_exit(uow, entry, exit_at)` 供 5.8 重用、`exit_scan`）、`ExitScanOut`、`NO_ENTRY_RECORD`（404）、`POST /venues/{id}/exit-scan`（200）。前端：`/s/entry` 加 shadcn Tabs「入場／離場」，live 容器放在 Tabs 外（切換不卸載），側欄與 menu 測試改名「刷卡入場／離場」，`shared/errors.ts` 補 `NO_ENTRY_RECORD`。
- 沒有新增權限鍵、套件或 migration；`gen:api` 已執行並 `git add schema.d.ts`。
- 驗證：新增單元＋整合共 31 個測試通過；前端 `npm test` 396 通過、`tsc --noEmit` 無輸出。未做瀏覽器手動確認；沒有並行測試（見 deferred-work）。

## Spec Change Log

## Review Triage Log

未啟動 code-review 子代理（使用者未要求），由實作者自行檢視 diff；建議另開 session 跑 `/code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | 離場對已退費的票仍照常加扣 | low／defer | 目前沒有退費流程可在場中觸發（Epic 6）；已記入 deferred-work。 |
| 2 | 離場沒有並行測試，拿掉 `FOR UPDATE` 測試仍全過 | maybe-false／defer | 並行測試屬 5.11，已記入 deferred-work。 |
| 3 | `shortfall_hours` 成功面板為綠色而非警示色 | low／reject | EXPERIENCE 第 264 行定義為「非錯誤，面板提示」，且不影響離場。 |

## Design Notes

**時鐘倒退**：`exit_at = max(uow.now, entry_at)`、`billable_hours` 對負值與 0 皆回 1，兩層都不依賴對方。**次數不足的算法**：計次卡入場時已扣 1，離場需再扣 `h − 1`；剩餘不足就扣到 0，差額 `h − 1 − 實扣` 回給櫃台補票。單次票入場後已為 0，故差額即 `h − 1`。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全綠（api 不可為 demo 模式）
- `docker compose exec web npm test` -- 全綠
- `cd frontend && npm run check:api` -- 無差異
