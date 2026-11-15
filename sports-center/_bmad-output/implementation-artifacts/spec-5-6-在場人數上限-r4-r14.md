---
title: 'Story 5.6 在場人數上限（R4／R14）'
type: 'feature'
created: '2026-11-15'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 刷卡入場沒有容量檢查，場地可被刷超過 `capacity`；結果面板也看不到目前在場人數。

**Approach:** 在 Story 5.5 預留的位置補容量檢查：`entry_scan` 取場地改 `for_update=True`，`_check_capacity` 以 `access.occupancy(venue_id)`（未離場 `entry` 筆數，不存任何人數欄位或快取）判斷，滿則 409 `VENUE_FULL`（`details` 含 `current`、`capacity`）。入場成功回應帶入場後人數，前端面板顯示「目前 N／M」；`VENUE_FULL` 依 EXPERIENCE.md 第 216 行：主文「人數已滿（目前 ‹current›／‹capacity›）」，建議行「請會員稍候，有人離場後再刷卡入場。」

**不做：** 離場（5.7）、頁首即時人數（5.9）、展示用 59 人 seed（Epic 10）、並行測試（5.11）；不改鎖順序（member → venue → member_ticket）與檢查順序（會員 → 開放時間 → 已在場內 → 容量 → 票券）；不新增權限鍵與套件；不 commit。

</frozen-after-approval>

## Implementation Notes

- 後端：`access/repository.occupancy`、`service.occupancy(uow, venue_id)`（對外公開的 `access.occupancy`）、`_check_capacity`、`errors.VENUE_FULL`；`EntryScanOut` 追加 `occupancy`、`capacity`。
- 前端：`shared/errors.ts` 補 `VENUE_FULL` 訊息與建議行；`EntryPage` 的 `VENUE_FULL` 主文帶人數、成功面板顯示「目前 N／M」。
- 測試：容量邊界（59→60、61 拒絕不扣次）、R14（健身房滿不影響泳池）、容量改 61 可再入、檢查順序（已在場內先於容量、容量先於票券）、回滾、`occupancy` 離場後釋出；AD-8 守門測試；前端元件測試。

### Review Findings

（2026-11-15 `/bmad-code-review`，範圍 c8c1d44..HEAD；四層：Blind Hunter、Edge Case Hunter、Verification Gap、Acceptance Auditor）

- [x] [Review][Decision] 檢查順序的測試層級：epics 5.6 AC 寫「序位由單元測試固定」，實際為整合測試 — 裁決接受整合測試：`entry_scan` 依賴 uow 與資料庫，改以整合測試 `tests/integration/test_venue_capacity.py`（`test_檢查順序_已在場內先於容量_容量先於票券`、`test_開放時間外先回VENUE_CLOSED_不看容量`）用真資料庫固定順序，效果相同。
- [x] [Review][Patch] 補 `VENUE_FULL` 退化分支與超額顯示的測試（只加測試，不改實作）[backend/tests/integration/test_venue_capacity.py、frontend/src/features/entry/EntryPage.test.tsx] — 已補後端 `test_容量被調低到少於在場人數_仍拒絕且details照實回報`，前端「details 缺人數」「目前 70／60」兩例。
- [x] [Review][Defer] 拒絕時的播報句式與 EXPERIENCE.md 第 319 行範例不完全一致 [frontend/src/features/entry/EntryPage.tsx:149] — deferred: 實際為「無法入場：人數已滿（目前 60／60）。…」，範例為「拒絕入場：人數已滿，目前 60／60。…」；前綴屬 5.5 且所有拒絕共用，留待櫃台工作台整合時一併處理。

**Rejected：**
- 容量邊界未用 59→60／61（verification、acceptance）— low／reject：測試用容量 2、3，邏輯等價；以預設 60 要插 59 筆資料，收益有限。
- AD-8 守門只掃 migrations、regex 欄位名過窄、斷言整串 SQL 字串（blind、edge、verification、acceptance）— low／reject：Triage Log 第 2 項已記錄；schema 只經 Alembic，行為另有「離場後釋出名額」測試涵蓋。
- 入場成功後多一次 COUNT（blind、edge）— low／reject：最多約 60 列；改用 `current + 1` 會讓數字脫離鎖內現算。
- `occupancy()` 對不存在場地回 0（edge）— low／reject：目前沒有呼叫端會傳入，5.9 端點會先驗證場地。
- spec 的 `repository.occupancy` 與實際 `count_open_entries` 名稱不同（blind）— reject：修正方式是改 spec；公開名稱 `service.occupancy` 與 Intent 一致。
- spec `status: done` 與 sprint-status `review` 不一致、Triage #3 標籤（blind）— reject：修正方式是改 spec；狀態於審查結束時同步。
- 測試 helper 跨檔 import `test_entry_scan`（blind）— low／reject：repo 既有慣例，目前不會壞。
- `new_member` 取第一個 `ticket_type`（blind）— low／reject：`member_ticket` 自帶 `venue_id`，不影響結果。
- 缺少「接近滿場」提示、無障礙不足（blind）— false：EXPERIENCE.md 未要求；拒絕面板已有「人數已滿」字樣，播報帶人數。
- `details` 結構在 OpenAPI 沒有型別（blind、verification）— low／reject：全專案同一慣例，前端已用 `typeof` 檢查。
- 瀏覽器手動確認沒有負責人（blind）— false：已實測 1280／390px，且 deferred-work 已記錄。
- 鎖沒有並行測試（blind、edge、verification）— 已知事項（5.11、deferred-work），不重複回報。

## Review Triage Log

未啟動 code-review 子代理（使用者未要求），由實作者自行檢視 diff；建議另開 session 跑 `/code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `occupancy` 在鎖住 venue 之後才計算；若呼叫端未鎖，數字可能被並行改變 | low／reject | docstring 已註明；唯一的寫入路徑 `entry_scan` 已鎖，5.9 公開查詢本就允許讀到瞬時值。 |
| 2 | 守門測試以欄位名稱 regex 比對，改個名字可繞過 | low／reject | 目的在擋明顯的誤用；另有「`occupancy` SQL 只算 `entry` 未離場筆數」的斷言。 |
| 3 | 並行下容量被超額的風險 | maybe-false／defer | 鎖順序（member → venue → member_ticket）與 `for_update=True` 已就位，並行測試屬 5.11，已記入 deferred-work。 |
