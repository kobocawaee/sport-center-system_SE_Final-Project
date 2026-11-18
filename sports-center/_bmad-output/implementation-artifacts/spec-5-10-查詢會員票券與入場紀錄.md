---
title: 'Story 5.10 查詢會員票券與入場紀錄'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: '12044921f43356ab3f0c4d27928c9ae91efb12bb'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員買了票之後看不到票券內容（剩餘次數、啟用日、到期日、狀態）與入場紀錄，UC-19 第 6 步未滿足（購票後導回的是付款紀錄）；工作人員的會員查詢卡也看不到有效票券。

**Approach:** 後端在 `access` 新增 `GET /member-tickets/me`、`GET /entries/me?limit=`，狀態一律取 `member_ticket_effective(today)`（台北日期，讀取時判定）。前端在「我的紀錄」加「票券與入場」分頁，購票 `TICKET_RETURN_TO` 改指該分頁；會員查詢卡片加「有效票券」區塊。

## Boundaries & Constraints

**Always:**
- 有效狀態只用 5.2 的 `member_ticket_effective`／`effective_status`，`today = taipei_date(Clock.now())`；不另寫過期／用完條件。前端不推算狀態（AD-8）：`active`→「有效」；`expired`→「失效」＋副標「已過期」；`exhausted`→「失效」＋副標「次數用完」；`refunded`→「已退費」（無副標）。狀態詞維持「有效／失效」。
- 只能看自己：會員端點由 principal 取 `member_id`，不收 member 參數。權限鍵沿用 `buy_ticket`（會員專屬，訪客 401、員工 403；不新增鍵）。
- 票券列表排序（SQL 內定義）：有效者在前，依到期日 `end_date` 由近到遠（早到期在前），同日 `id` 遞減；非有效者（已過期、次數用完、已退費）在後，依 `end_date` 遞減、`id` 遞減。入場紀錄 `entry_at` 遞減、`id` 遞減，預設 `limit=10`，範圍 1～50。
- 票種名稱經 JOIN `ticket_type.name` 取得（僅顯示用，不參與選票判斷；票種改名後顯示新名稱）。月票剩餘次數為 `null`，前端顯示「不限」。
- 前端新分頁依 EXPERIENCE 順序插在「場地預約」與「付款紀錄」之間，空狀態「還沒有票券」＋「購買票券」連結（`/m/tickets`）。
- **決定（人已定，刻意偏離 epics「追加到 `GET /members` 回應」）**：工作人員卡片的有效票券走新端點 `GET /counter/members/{member_no}/tickets`（`maintain_member`，只回有效票券，排序同上；會員不存在 404），路徑比照 EXPERIENCE Flow 9 的 `GET /counter/members/{member_no}/reservations`（epics-sync-list E-15）。理由：避免 identity → access 循環引用；Epic 6.3 代辦退費可重用同一端點。`MemberCard` 以 `member.member_no` 自行查詢。
- 錯誤沿用 `DomainError`；文件、註解、訊息用繁體中文；不 commit。

**Never:**
- 不做退費與「操作」欄、「申請退費」鈕（Epic 6）；不做並行測試（5.11）；不新增套件、權限鍵、migration。
- `identity` 不得 import `access`（依賴方向 access → identity）；`GET /members` 與 `MemberOut` 不變。
- 不改 Epic 1 程式；不改 `PaymentPage.tsx`（3.2 的檔案）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 四種狀態 | 計次卡剩 7、月票、已用完單次票、已過期計次卡 | 每張含票種名、剩餘次數（月票 `null`）、`start_date`、`end_date`、`effective_status`；`active`,`active`,`exhausted`,`expired` | N/A |
| 讀取時判定 | 到期日 12-04；NOW=12-05 00:00（台北），無排程 | `expired` | N/A |
| 入場紀錄 | 12 筆；`limit=10` | 最近 10 筆，含場地名、入場、離場（未離場為 `null`） | `limit` 超出範圍回 400 |
| 隔離 | 會員 A、B | A 只看到自己的票券與入場 | N/A |
| 無資料 | 無票券／無入場 | `[]` | 前端顯示「還沒有票券」＋購買連結 |
| 身分 | 訪客／員工呼叫 `/member-tickets/me` | 401／403 | N/A |
| 工作人員卡片 | 會員有 1 張有效票、1 張失效票 | 只列 1 張有效票 | 會員不存在 404 |

</frozen-after-approval>

## Code Map

- `backend/app/modules/access/repository.py` -- 新增 `list_member_tickets(session, member_id, today, *, only_active)`（`FROM member_ticket_effective(:today)` JOIN `ticket_type`、`venue`）與 `list_member_entries(session, member_id, limit)`；沿用 `list_effective_tickets` 的 SQL 函式寫法。
- `backend/app/modules/access/service.py` -- 新增入口 `list_my_tickets`／`list_my_entries`（`open_uow`，`taipei_date(uow.now)`）；卡片查詢以 `identity.find_member_by_no_or_qr` 找會員（無則 404）。
- `backend/app/modules/access/{schemas,router}.py`、`backend/app/main.py` -- `MemberTicketOut`、`MyEntryOut`；新增 `member_tickets_router`（`/member-tickets`）、`entries_router`（`/entries`），卡片端點掛在既有 `counter_router` 之外的新 prefix `/counter/members`並匯入 `main.py`。
- `backend/tests/integration/test_permission_matrix.py:130` -- `EXPECTED_ROLES` 補新端點；`test_entry_scan.py` 的 `base`／`give`／`jump`／`leave` 可重用造資料。
- `frontend/src/features/records/recordTabs.ts` -- 在 `reservations` 與 `payments` 之間加 `tickets`（`permission: "buy_ticket"`）；`RecordsPage` 不改。
- `frontend/src/features/tickets/TicketShopPage.tsx:10` 與其測試 -- `TICKET_RETURN_TO` 改 `/m/records?tab=tickets`。
- `frontend/src/features/booking/MyReservationsTab.tsx`、`payments/MyPaymentsTab.tsx` -- 分頁元件範本（載入、空狀態、錯誤、UNAUTHENTICATED 登出）。
- `frontend/src/shared/statusLabels.ts` -- 補票券狀態與副標字典；`features/members/MemberCard.tsx` -- 加「有效票券」`h4` 區塊。
- `frontend/src/api/schema.d.ts` -- `npm run gen:api`。

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/modules/access/{repository,service,schemas,router}.py`、`backend/app/main.py` -- 會員票券、入場紀錄端點與卡片有效票券端點 -- 讀取時判定、排序於 SQL
- [x] `backend/tests/integration/test_member_ticket_query.py` -- 四種狀態、到期日隔天、排序、limit 與範圍、隔離、空陣列、401／403、卡片只列有效票 -- 覆蓋 I/O 矩陣
- [x] `backend/tests/integration/test_permission_matrix.py` -- 補新端點預期角色
- [x] `frontend/src/api/schema.d.ts` -- 重新產生並 `check:api`
- [x] `frontend/src/features/tickets/MyTicketsTab.tsx`（＋API、測試）、`shared/statusLabels.ts`、`records/recordTabs.ts` -- 票券表與最近入場表，欄位與文案依 EXPERIENCE 第 93 行（不含「操作」欄）
- [x] `frontend/src/features/members/MemberCard.tsx`（＋測試） -- 「有效票券」區塊，無則「沒有有效票券」
- [x] `frontend/src/features/tickets/TicketShopPage.tsx`＋測試 -- `TICKET_RETURN_TO` 改指票券分頁
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 2.5 有效票券、3.2／3.3／5.3 return_to、UC-19 第 6 步條目改「已處理」；新增延後：「申請退費」操作欄留 Epic 6、卡片違規區塊留 Epic 7

**Acceptance Criteria:**
- Given 會員買票並付款成功，when 導回，then 落在 `/m/records?tab=tickets` 並看到啟用日、到期日、剩餘次數
- Given 失效票，when 顯示，then 徽章「失效」＋副標由後端 `effective_status` 對應（已過期／次數用完），前端無日期或次數比較
- Given 全部後端與前端測試，when 執行，then 通過且 `check:api` 無差異

## Implementation Notes

- 後端：`access` 新增 `list_member_tickets`／`list_member_entries`（repository）、`list_my_tickets`／`list_my_entries`／`list_member_active_tickets`（service）、三支 GET 端點（`member_tickets_router`、`my_entries_router`、`counter_members_router`，已在 `main.py` 掛載）、`MemberTicketOut`／`MyEntryOut`。排序在 SQL：`ORDER BY (狀態<>'active'), CASE 有效 THEN end_date END ASC, end_date DESC, id DESC`。
- 前端：`features/tickets/` 新增 `MyTicketsTab`、`TicketStatusBadge`（含 `usesText`）、`memberTicketsApi`；`features/members/MemberTicketsSection` 掛進 `MemberCard`；`statusLabels.ts` 新增 `member_ticket`、`member_ticket_sub` 字典；`recordTabs.ts` 加 `tickets`（`buy_ticket`）；`TICKET_RETURN_TO` 改 `/m/records?tab=tickets`。
- 驗證：`docker compose exec api pytest -q` 1311 通過；`docker compose exec web npm test` 423 通過；`tsc --noEmit` 無錯；`git add` 後 `npm run check:api` 無差異（驗證後已取消暫存）。
- 依使用者決定（Open Question A，改用 `/counter/members/{member_no}/tickets`）刻意偏離 epics「追加到 `GET /members`」。
- 未派審查子代理：使用者未授權；比照 5.9，由實作者對照 diff 自行審查（見下）。

### Review Findings

（bmad-code-review，2026-11-16；範圍 1204492..HEAD；四個 layer 皆完成）

- [x] [Review][Patch] 「我的紀錄」票券分頁的登記與路由沒有測試：需補 `RecordsPage.test.tsx` 案例，會員帶 `buy_ticket` 開 `/m/records?tab=tickets`，斷言「票券與入場」分頁被選中且顯示票券列；另斷言沒有 `buy_ticket` 者看不到該分頁。把 `permission` 改錯或拿掉 `Component`，現有測試仍全過（AC1 無端到端驗證）[frontend/src/features/records/RecordsPage.test.tsx]
- [x] [Review][Patch] `test_member_ticket_query.py` 匯入 `FixedClock` 但未使用，刪除該行 [backend/tests/integration/test_member_ticket_query.py:7]
- [x] [Review][Defer] `MyTicketsTab` 的 UNAUTHENTICATED 自動登出沒有測試（刪掉 `useEffect` 或 `!unauthenticated` 守衛，五個測試仍全過）[frontend/src/features/tickets/MyTicketsTab.tsx] — deferred: 行為沿用既有分頁範本，風險低；補測試時順便確認 `MemberTicketsSection` 是否也要處理

#### Rejected

- 卡片區塊遇 UNAUTHENTICATED／403 只顯示通用錯誤（low）：員工頁面本來就由路由層守住，補處理要加分支，日常不易遇到。
- 卡片在售票／退費後顯示舊清單（false）：`refetchOnMount: "always"`，且售票在別的頁面，回到會員查詢頁會重新載入。
- `list_member_tickets` 的 inner JOIN 會漏票（false）：`member_ticket.ticket_type_id`、`venue_id` 皆 `nullable=False` 且有 FK（migration 0014）。
- QR token 放在 URL 路徑可能進 access log（low）：前端傳的是卡片上的 `member_no`；改限制查詢方式要動共用的 `_find_member`。
- 票券、卡片清單沒有 LIMIT 或分頁（low）：筆數受購買次數限制，加分頁要新增參數。
- 兩個查詢只有一個失敗時沒有各自重試（low）：需新增控制項，非必要。
- `TicketStatusBadge` 遇新狀態顯示英文 key／依賴 `statusLabel` 回退（low）：後端 `EffectiveStatus` 是 Literal 四值；耦合目前正確。
- 員工卡片未檢查 `maintain_member`（false）：卡片只在 `/s/members` 顯示，路由要求 `maintain_member`，後端也回 403。
- 票券表沒有場地欄（low）：票種名稱已帶出票券內容，EXPERIENCE 欄位定義沒有場地；若要加屬於需求變更。
- `dateText` 重複、`usesText` 放在 Badge 檔、`formatDateTime` 跨 feature 匯入、測試 fixture 跨檔匯入、匯入排序、`deferred-work.md` 寫法（low）：專案沒有設定 ruff／isort，且修正要搬檔或重構。
- 缺 NUL／QR 路徑測試、`entry_at` 同時間 tie-break 測試（low）：SQL 已寫 `id DESC`，日常不會碰到。
- spec 的 `status: done` 與 sprint-status `review` 不一致、Triage Log 寫「最多 20 筆」、Code Map 的 `entries_router` 名稱與行號過時（low）：修正等於改 spec 本身；狀態會在本次審查結束時同步。

## Spec Change Log

## Review Triage Log

（未啟動審查子代理，由實作者自行對照 diff 審查。）

| 發現 | 判定 | 證據與處理 |
|------|------|------------|
| 卡片每張一次請求（最多 20 筆） | low／reject | 已知並由使用者核准的取捨（Open Question A）。 |
| 票種改名後票券顯示新名稱 | low／defer | 已記入 deferred-work；5.2 只複製 `kind`、`venue_id`。 |
| `member_no` 路徑參數含特殊字元／NUL | false | `find_member_by_no_or_qr` 已處理 NUL，其餘查無即 404；路徑不含 `/`。 |
| 付款後回票券分頁時快取過舊 | false | 兩個查詢皆 `refetchOnMount: "always"`。 |
| 前端自行判斷失效原因 | false | 只做字典對應；元件測試以「到期日 2099、剩 7 次卻 expired」證明不推算。 |

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全數通過（api 非 demo 模式）
- `docker compose exec web npm test` -- 全數通過
- `docker compose exec web npm run gen:api`；主機 `frontend/` 先 `git add -N src/api/schema.d.ts` 再 `npm run check:api` -- 無差異

**Manual checks (if no CLI):**
- demo 模式：購票後導回票券分頁；用時鐘面板快轉過到期日，狀態變「失效／已過期」；櫃台會員查詢卡片只列有效票
