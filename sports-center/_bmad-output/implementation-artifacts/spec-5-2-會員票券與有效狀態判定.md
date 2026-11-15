---
title: 'Story 5.2 會員票券與有效狀態判定'
type: 'feature'
created: '2026-11-15'
status: 'done'
baseline_commit: '0aa056a580e8a2ee66dc50342e9c83f58f073ce8'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 系統沒有會員票券資料表，也沒有「票是否仍有效」的單一判定；5.3 購票、5.5 入場選票、5.10 顯示、Epic 6 退費都無處依靠，且 5.1 留下的「改價下架不影響已售出票券」尚未驗證。

**Approach:** 新增 `member_ticket` 表與 SQL 函式 `member_ticket_effective(on_date)`（migration 0014），及 Python 純函式 `effective_status(ticket, today)`；兩者以同一組資料逐列比對一致。補測 5.1 延後的 AC。僅後端資料層與測試，無端點、無前端。

## Boundaries & Constraints

**Always:**
- `member_ticket` 欄位：`id`（Identity）、`member_id`（FK member）、`ticket_type_id`（FK ticket_type）、`venue_id`（FK venue）、`kind`、`total_uses`、`remaining_uses`、`start_date`、`end_date`、`status`、`amount_payable`、`created_at`。`venue_id`、`kind` 為購買當下從票種複製（決定：票種之後改場地或類型不影響已售出票券）。
- CHECK：`kind IN ('single','punch_card','monthly')`；`status IN ('active','refunded')`；`remaining_uses IS NULL OR remaining_uses >= 0`；依 kind 檢查次數：月票 `total_uses`、`remaining_uses` 皆 NULL；單次票 `total_uses = 1` 且 `remaining_uses` 0～1；計次卡 `total_uses >= 1` 且 `remaining_uses` 0～`total_uses`；`end_date >= start_date`；`amount_payable >= 0`。索引 `(member_id, status)`。
- 有效狀態規則（優先序）：`status='refunded'` → `refunded`；`today > end_date` → `expired`；`remaining_uses = 0` → `exhausted`；其餘 `active`。到期日當天仍有效。`remaining_uses IS NULL`（月票）不會是 `exhausted`。
- `effective_status` 為無 I/O 純函式，`today` 由呼叫端傳入，不取系統時間；SQL 與 Python 兩邊不得各自發明條件，以測試資料逐列比對守住。
- 錯誤、權限、時間慣例比照既有：不新增權限鍵、不新增套件、不 commit。

**Never:**
- 不做購買（5.3）、櫃台售票（5.4）、入場與扣次（5.5）、任何端點、前端畫面。
- 不改 Epic 1 程式；不改 `ticket_type` 表與 5.1 行為。
- 「票券仍可入場」留給 5.5，本張不驗證。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 到期日當天 | 計次卡 end_date=2026-12-04、剩 3；today=12-04 | `active` | N/A |
| 到期日隔天 | 同上；today=12-05 | `expired` | N/A |
| 次數用完 | 計次卡剩 0、未過期 | `exhausted` | N/A |
| 月票 | remaining NULL、end_date=12-04；today 12-04／12-05 | `active`／`expired` | N/A |
| 已退費 | status=refunded，任何次數與日期 | `refunded` | N/A |
| 過期且剩 0 | 剩 0 且 today>end_date | `expired` | N/A |
| 資料違規 | 直接 INSERT 剩 -1、end<start、未知 kind／status、計次卡缺次數 | 資料庫拒絕 | `IntegrityError` |
| 票種異動 | 已售出票券；票種改價、次數、天數並下架 | 票券 total／remaining／end_date／amount_payable 不變 | N/A |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0013_ticket_type.py` -- 範本；新檔 `0014_member_ticket.py`，down_revision `"0013"`；downgrade 先 `DROP FUNCTION` 再 `drop_table`。
- `backend/app/domain/reservation_rules.py` -- 純函式範本（不 import clock、`today` 由呼叫端傳入）；新檔 `app/domain/ticket_status.py`。
- `backend/tests/integration/test_ticket_types.py` -- `env` fixture、`client(app, who)`、`make()`；新測試沿用，直接以 `text()` INSERT 票券。
- `backend/tests/conftest.py:72` -- `truncate_business_tables` 自動涵蓋新表，不需改。
- `backend/tests/integration/test_migrations.py` -- roundtrip 已涵蓋 downgrade／upgrade。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0014_member_ticket.py` -- 建表、CHECK、FK、索引，與 SQL 函式 `member_ticket_effective(on_date date)`（回傳 member_ticket 全欄＋`effective_status`）-- 資料約束與 SQL 側判定。
- [x] `backend/app/domain/ticket_status.py` -- `effective_status(ticket, today)` 回 `active|expired|exhausted|refunded` -- Python 側判定。
- [x] `backend/tests/unit/test_ticket_status.py` -- 涵蓋 I/O 矩陣各列 -- 邊界。
- [x] `backend/tests/integration/test_member_ticket.py` -- 矩陣組合資料逐列比對 SQL 函式與 Python；CHECK 違規直接 INSERT；票種改價／次數／天數並下架後票券欄位不變（以 PATCH API 改票種）-- AD-8 與 5.1 延後 AC。
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 新增 5.2 條目：「仍可入場」留 5.5 -- 追蹤。

**Acceptance Criteria:**
- Given 一組涵蓋 active／expired／exhausted／refunded 與月票的資料，when 以 `member_ticket_effective(today)` 與 `effective_status` 逐列比對，then 兩者一致。
- Given 已寫入一張計次卡票券，when 票種改價、次數、天數並下架，then 票券 `total_uses`、`remaining_uses`、`end_date`、`amount_payable` 不變。
- Given 票種之後改場地或類型，when 讀票券，then `venue_id`、`kind` 仍為購買當下的值。

## Implementation Notes

- 直接實作（未派子代理）。新增 `0014_member_ticket.py`、`app/domain/ticket_status.py`、`tests/unit/test_ticket_status.py`、`tests/integration/test_member_ticket.py`，追加 deferred-work。
- 測試先抓到 CHECK 漏洞：計次卡／單次票的 `remaining_uses` 為 NULL 時 BETWEEN 回 NULL 而放行，已補 `remaining_uses IS NOT NULL` 並加兩列測試；code review 再發現 `total_uses` 為 NULL 同樣被放行，已補 `total_uses IS NOT NULL` 並加兩列測試（見 Review Findings）。`sports_dev`、`sports_test` 需降版再升版才吃到修正的 migration。
- 驗證：build 時 `pytest -q` 1090 通過；code review 修正後 1096 通過、6 略過。

## Spec Change Log

## Review Triage Log

| # | 發現（來源） | 裁決 | 處置與證據 |
|---|---|---|---|
| 1 | 缺 `total_uses=0`、單次票剩 2 的 CHECK 案例（Blind） | low／patch | 已補兩列到 `test_資料庫擋下違規票券`。 |
| 2 | deferred-work 第一條缺 `source_spec`／`summary`／`evidence`（Blind） | low／patch | 已改為結構化條目。 |
| 3 | `kind`／`venue_id` 與 `ticket_type_id` 無資料庫層關聯（Edge） | maybe-false／defer | 唯一寫入路徑為 5.3／5.4；已記入 deferred-work。 |
| 4 | 規格 `in-review` 與 sprint-status `in-progress` 不一致（Blind） | false | 步驟 5 呈現時才同步 sprint-status。 |
| 5 | NULL `on_date`、datetime 型別、未知 `status` 傳入 `effective_status`（Edge、Blind） | low／reject | 呼叫端傳台北日期；未知 `status` 已被 `ck_member_ticket_status` 擋下，不可能進入函式；加守衛是多餘複雜度。 |
| 6 | 總次數、金額無上限 CHECK（Edge） | low／reject | 上限屬 5.3 的 API／票種驗證（5.1 已限制 uses ≤999）；規格只要求 ≥0。 |
| 7 | downgrade 未用 `IF EXISTS`（Edge） | low／reject | 與既有 migration 慣例一致，不為半套升級設計。 |
| 8 | 測試取會員 `LIMIT 1` 與 fixture 相依（Edge、Blind） | low／reject | fixture 固定只建一位會員。 |
| 9 | 缺 before-start、FK 違規、函式欄位對照表測試（Edge、Blind） | low／reject | 規格未定義「尚未啟用」狀態；FK 為資料庫標準行為；欄位漂移屬未來假設。 |
| 10 | 測試 import 自 `test_ticket_types.py`（Blind） | low／reject | 為重用 5.1 的 fixture，搬移會動既有測試，效益低。 |
| 11 | 兩個 PATCH 測試合併 venue 與 kind（Edge） | low／reject | 實測 200 通過，兩項皆有斷言。 |
| 12 | 索引只有 `(member_id,status)`（Blind） | low／reject | 規格與 epics 只要求此索引；資料量小。 |
| 13 | 「驗證」無輸出證據、migration 已套用後被修改（Blind） | false | 已實際跑 pytest 1090 通過；0014 在未合併的分支上修改，無人依賴舊版。 |
| 14 | 無 `Literal` 型別、`Mapping` 缺鍵拋 KeyError（Blind） | low／reject | 專案純函式慣例為簡單型別（`reservation_rules.py`）；缺鍵屬程式錯誤應大聲失敗。 |
| 15 | CHECK 測試不指名約束（Verification Gap 備註） | low／reject | 審查者標明非缺口；資料正確性不受影響。 |

### Review Findings

- [x] [Review][Patch] 缺測試：UTC 2026-12-04T16:30 經 `taipei_date` 換算為台北 12-05，到期日 12-04 的票應判為 `expired`（epics 5.2 AC）；需把 `taipei_date` 接到 `effective_status`，最好同時接到 `member_ticket_effective` [backend/tests/unit/test_ticket_status.py、backend/tests/integration/test_member_ticket.py]
- [x] [Review][Patch] `ck_member_ticket_uses` 對 `total_uses IS NULL` 放行：計次卡（`total_uses=NULL, remaining_uses=3`）與單次票（`total_uses=NULL, remaining_uses=1`）的 `total_uses >= 1`／`= 1` 與 `BETWEEN 0 AND total_uses` 皆回 NULL，整條 CHECK 為 NULL 而通過，違反 I/O 矩陣「計次卡缺次數 → 資料庫拒絕」。在兩個分支補 `total_uses IS NOT NULL`，並在 `test_資料庫擋下違規票券` 補 `dict(total_uses=None, remaining_uses=3)` 與 `dict(kind="single", total_uses=None, remaining_uses=1)` [backend/migrations/versions/0014_member_ticket.py:59-65、backend/tests/integration/test_member_ticket.py:69-85]

#### Rejected

- Edge「NULL／datetime 型別的 `on_date`」「`today` 早於 `start_date`」、Blind 同類：與 Triage Log #5、#9 相同，已決定不處理。
- Edge「`created_at` 無 server_default」、Blind 同類：時間只經 `Clock.now()`（AGENTS.md），加 `now()` 預設反而繞過 Clock；5.3／5.4 本來就要傳入。
- Edge「缺 refunded＋過期＋剩 0 的比對列」：`dict(status="refunded", remaining_uses=0)` 在 today=12-05 時已涵蓋。
- Acceptance／Blind「SQL 函式沒有逐列期望值」：Python 側由單元測試釘住，SQL 與 Python 在涵蓋四種狀態的資料上逐列相等，等於間接釘住；兩邊同向漂移會被單元測試抓到。
- Acceptance「spec `done` 與 sprint-status `review` 不一致」、Blind 同類：Triage Log #4，步驟 6 才同步。
- Blind「SQL view 改函式未升級到 sprint-change-proposal」：已由使用者列為同意事項。
- Blind「kind／venue_id 無資料庫層關聯」：已知，留給 5.3、5.4。
- Blind「single 缺測試列」：`single` 剩 0／剩 1 與 CHECK 正反例已有；月票只帶一邊次數會讓 CHECK 三個分支皆為 false 而被擋，不是漏洞。
- Blind「型別／`Mapping` 來源／常數與字串字面值」：Triage Log #14。
- Blind「測試 helper 脆弱、跨檔 import」：Triage Log #8、#10。
- Blind「缺 `ticket_type_id`／`venue_id` 索引」：Triage Log #12。
- Blind「`RETURNS TABLE` 欄位型別寫死」：Triage Log #9。
- Acceptance 其餘三項低風險備註：審查者自標無實際缺口。

## Design Notes

epics 寫「SQL view `member_ticket_effective(on_date)`」，但 PostgreSQL view 不能帶參數，故以 `LANGUAGE sql STABLE` 的資料表函式實作，呼叫端傳入台北日期（符合「不靠排程、不取系統時間」）；名稱沿用。

「過期且剩 0」取 `expired`（先比日期，與 epics AC「剩 0 次、尚未過期 → exhausted」的前提一致）。

單次票的次數：epics 5.5 規定「計次卡與單次票扣 1 次」，故單次票票券 `total_uses=1`、購買時 `remaining_uses=1`（票種表的單次票 `uses` 為 NULL，建票時由 5.3 設為 1）；只有月票的 `remaining_uses` 為 NULL。此為本張的資料決定，5.3／5.5 須遵循。

## Verification

**Commands:**
- `docker compose exec api alembic upgrade head` -- 到 0014
- `docker compose exec api pytest -q` -- 全綠（api 非 demo 模式）
