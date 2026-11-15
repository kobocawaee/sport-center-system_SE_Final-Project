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

## Review Triage Log

未啟動 code-review 子代理（使用者未要求），由實作者自行檢視 diff；建議另開 session 跑 `/code-review`。

| # | 發現（自行檢視） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | `occupancy` 在鎖住 venue 之後才計算；若呼叫端未鎖，數字可能被並行改變 | low／reject | docstring 已註明；唯一的寫入路徑 `entry_scan` 已鎖，5.9 公開查詢本就允許讀到瞬時值。 |
| 2 | 守門測試以欄位名稱 regex 比對，改個名字可繞過 | low／reject | 目的在擋明顯的誤用；另有「`occupancy` SQL 只算 `entry` 未離場筆數」的斷言。 |
| 3 | 並行下容量被超額的風險 | maybe-false／defer | 鎖順序（member → venue → member_ticket）與 `for_update=True` 已就位，並行測試屬 5.11，已記入 deferred-work。 |
