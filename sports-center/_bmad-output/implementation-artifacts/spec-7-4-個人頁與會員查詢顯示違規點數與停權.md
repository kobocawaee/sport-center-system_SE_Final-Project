---
title: '7-4 個人頁與會員查詢顯示違規點數與停權'
type: 'feature'
created: '2026-11-17'
baseline_commit: '247ee1a'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/deferred-work.md'
  - '{project-root}/_bmad-output/implementation-artifacts/epic-7-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-7-3-違規紀錄查詢與撤銷.md'
  - '{project-root}/_bmad-output/implementation-artifacts/spec-5-10-查詢會員票券與入場紀錄.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員在個人頁看不到自己的違規點數與停權結束日，工作人員與營運主管也無法在會員卡片或違規頁即時回答詢問。

**Approach:** 比照 5.10 **刻意偏離 epics**：不改 identity 的 `GET /members/me`、`GET /members?q=`（否則 identity ↔ compliance 互相引用），全部端點放 compliance：會員用 `GET /violations/summary`，員工用 `GET /members/{id}/suspension`。前端個人頁、會員卡片、`/s/violations` 顯示點數與停權。

## Boundaries & Constraints

**Always:**
- **D1 偏離 epics（人的決定）**：epics 7.4 的「`GET /members/me`、`GET /members?q=` 加 `violation_points`、`suspension_end_date`」改為上述兩個新端點，回同樣兩欄 `violation_points`（int）、`suspension_end_date`（`YYYY-MM-DD`，無停權為 null）。之後同步文件 B／C 時照實作寫（記入 deferred-work）。epics 的 AC1～AC3 測試改對新端點斷言同樣的值。
- **D2 `{id}` 是會員內部 id**（與 `/members/{member_id}`、`/members/{member_id}/reset-password` 一致）；會員不存在 404。
- **D3 權限（不新增權限鍵）**：`GET /members/{id}/suspension` 沿用 `revoke_violation`（工作人員、營運主管）；會員一律 403（含查自己，會員改用 summary）、教練與系統管理員 403、訪客 401；路由依賴先擋無權者（403 先於參數驗證）。`GET /violations/summary` 只限會員本人（登入身分，不收參數），員工、教練、系統管理員 403，訪客 401。
- **D4 單一算法**：點數只用 `points()`；停權結束日只用 `active_suspension`（已取消、已期滿都回 null，結束日當天仍回結束日）；「今天」＝`taipei_date(uow.now)`。前端不自行判斷日期或狀態（EXPERIENCE 第 29 行）。
- **D5 `active_suspension` 改回傳具名型別**（dataclass 或 TypedDict，含 `id`、`start_date`、`end_date`、`trigger_violation_id`），不再回傳裸 dict；`assert_not_suspended`、`_evaluate_suspension`、既有測試等呼叫端一併更新；deferred-work 該條註明 7.4 已處理。
- **D6 `GET /violations` 員工查詢回應多附會員基本資料** `member: {id, member_no, name}`（只新增欄位，會員視角同樣回自己）；`/s/violations` 以該 id 呼叫 `/members/{id}/suspension`。營運主管沒有會員查詢權限，這頁是其查看會員狀態處。
- **D7 前端**：
  - 個人頁：常駐顯示違規點數；停權中顯示 danger「停權中」徽章與「停權至 ‹YYYY/MM/DD›」（完整年份）；無停權不出現停權字樣。QR 頁 390px 排得下；載入失敗時個人頁其他內容照常。
  - 會員卡片：在「違規撤銷」連結附近顯示點數、停權結束日、「停權中」徽章；只有 `can(me,"revoke_violation")` 才查詢與顯示（無權者不發請求）；載入失敗卡片其他內容照常。
  - `/s/violations`：查詢會員後頁面上方顯示同樣點數與停權狀態（與卡片共用 `useMemberSuspension` 與同一快取鍵）。
  - 快取鍵放在 `["violations", …]` 前綴下（會員本人 `["violations","me","summary"]`、員工 `["violations","suspension",id]`）；撤銷成功後既有的 `VIOLATIONS_KEY` 失效須連帶使摘要與違規清單失效，補測試並做變異驗證。
  - 新畫面用 `components/ui/`（Badge、Card 等既有元件），桌面與手機寬度皆可用，不新增 npm 套件。
- 新端點補進 `test_permission_matrix.py`；API 改完跑 `gen:api`，先 `git add` `schema.d.ts` 再 `check:api`（結束碼 0）。依賴方向 booking → compliance → identity；identity 不引用 compliance。時間只經 `uow.now`。

**Never:**
- 不改 `GET /members/me`、`GET /members?q=`、`MemberOut`；不新增 migration、權限鍵、通知、npm 套件；不改 Epic 1 程式；不 commit；不派審查子代理。
- 不在個人頁顯示「停權曾被撤銷取消」（deferred-work 第 680 行）；不做課程報名（Epic 8）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 有點數無停權 | 會員 2 點 | summary：`2`、`null` | N/A |
| 停權中 | 3 點觸發停權，停權後再 1 筆 | `1`（停權開始後計算）、結束日 | N/A |
| 結束日當天／隔天 | today＝end_date／end_date+1 | 回結束日／`null` | N/A |
| 已取消、已期滿 | 撤銷取消停權／已過結束日 | `suspension_end_date=null` | N/A |
| 員工查會員 | `GET /members/{id}/suspension` | 同兩欄 | 不存在 404 |
| 無權者 | 會員（含查自己）、教練、系統管理員 | 403（先於參數驗證）；訪客 401 | summary：員工 403 |
| 卡片載入失敗 | 摘要請求失敗 | 卡片其餘內容照常 | 顯示簡短錯誤 |

</frozen-after-approval>

## Code Map

- `backend/app/modules/compliance/service.py`、`public.py`、`repository.py` -- `active_suspension`（回具名型別）、`points`；新增入口 `my_summary`、`member_summary`（`open_uow`）；`assert_not_suspended` 等改用屬性存取。
- `backend/app/modules/compliance/{router,schemas}.py` -- 加 `GET /violations/summary`（會員限定依賴）、`GET /members/{member_id}/suspension`（`require("revoke_violation")`、`Path(ge=1, le=2**63-1)`）；`ViolationListOut` 加 `member`；`main.py` 已掛 router，不必改。
- `backend/app/modules/identity/public.py` -- 用 `list_member_briefs` 取會員基本資料與判斷存在，不改。
- `backend/tests/integration/test_suspension.py`、`test_violations.py`（`compliance.active_suspension` 呼叫端）、新增 `test_violation_summary.py`、`test_permission_matrix.py`（第 110、160 行附近）。
- `frontend/src/features/violations/violationsApi.ts`、`StaffViolationsPage.tsx`；新增 `useMemberSuspension.ts`、`SuspensionSummary.tsx`（共用顯示元件）；`identity/ProfilePage.tsx`、`members/MemberCard.tsx`；`ViolationStatusBadge.tsx` 為徽章寫法範本。
- `frontend/src/api/schema.d.ts`（`gen:api`）；`_bmad-output/implementation-artifacts/deferred-work.md`（第 662 行、文件 B／C 同步、7.4 完成）、`sprint-status.yaml`。

## Tasks & Acceptance

**Execution:**
- [x] `compliance/{service,public,repository,router,schemas}.py` -- 具名型別、兩個端點、`GET /violations` 附 `member` -- D1～D6
- [x] `tests/integration/test_violation_summary.py`、`test_suspension.py`、`test_violations.py` -- 見下列測試 -- 覆蓋 I/O 矩陣
- [x] `tests/integration/test_permission_matrix.py` -- 兩個新端點 -- D3
- [x] `frontend/src/api/schema.d.ts` -- `gen:api`、`git add`、`check:api`
- [x] `frontend/…`（見 Code Map）及測試 -- D7；個人頁有／無停權、卡片顯示與無權不查詢、違規頁摘要、撤銷後快取失效
- [x] `deferred-work.md`、`sprint-status.yaml` -- 交接
- [x] 變異驗證（不留在程式裡）-- 停權結束日改自行判斷日期條件、點數改回 `created_at`、拿掉兩個路由權限檢查、拿掉撤銷後快取失效；各自對應測試失敗，還原後通過，結果寫進回報

**後端額外測試：** 已取消停權回 null、已期滿回 null、結束日當天回結束日、員工呼叫 summary 403、會員查自己的 `/members/{id}/suspension` 403、會員不存在 404、403 先於參數驗證（非整數 id）。

**Acceptance Criteria（epics 7.4 共 4 組，一一對應；人的決定 D1～D7 另編，不計入）：**
- AC1 Given 會員有 2 點、無停權，when 會員呼叫 `GET /violations/summary`（取代 `GET /members/me`），then `violation_points=2`、`suspension_end_date=null`
- AC2 Given 會員停權中，when 呼叫同端點，then 含停權結束日，點數為停權開始後的計算結果
- AC3 Given 工作人員以會員編號查詢，when 查詢，then 卡片以既有 `GET /members?q=` 取基本資料與身分別、以 5.10 端點取有效票券，並以 `GET /members/{id}/suspension`（取代 `GET /members?q=` 加欄位）取得違規點數與停權結束日
- AC4 Given 會員 A 呼叫 `GET /members/{B}/suspension`，when 呼叫，then 403；教練與系統管理員 403；訪客 401

## Implementation Notes

- 後端：`compliance` 新增 `ActiveSuspension`（frozen dataclass）、`my_summary`／`member_summary`／`_summary`、`GET /violations/summary`（`require_member_only`）、`GET /members/{member_id}/suspension`（`require("revoke_violation")`）、`SuspensionSummaryOut`、`MemberBriefOut`；`GET /violations` 回應頂層加 `member`。新增 `test_violation_summary.py`（17 個）；矩陣補兩列；`test_violations.py` 一處 dict 存取改屬性。
- 前端：新增 `violations/{SuspensionSummary.tsx,useViolationSummary.ts}`；`ProfilePage`（獨立 `ProfileViolationSummary`，失敗時不顯示）、`MemberCard`（`MemberViolationSummary` 只在 `can(me,"revoke_violation")` 時渲染，故無權不查詢）、`StaffViolationsPage`（頂部摘要）；快取鍵 `["violations","me","summary"]`、`["violations","suspension",id]`，撤銷後既有的 `VIOLATIONS_KEY` 失效自動涵蓋。
- 變異驗證：(1) 結束日改自行判斷（`max(end_date) WHERE end_date >= 今天`）→ `test_已取消的停權回null` 失敗；(2) 點數改回 `created_at` → `test_同一次排程記5筆_點數以違規id判斷_停權後算2點` 失敗；(3) 兩個路由改回只要求登入 → 10 個失敗（矩陣 9 個、`test_403先於參數驗證…` 1 個）；(4) 撤銷後不失效快取 → 4 個失敗（含新增的 7.4 快取失效測試）；皆已還原並重跑通過。
- 驗證：後端 `pytest -q` 1658 通過 0 失敗；`check:api` 結束碼 0；前端見回報。
- 未派審查子代理（使用者指示）。

## Spec Change Log

## Review Triage Log

## Design Notes

- **我（AI）自行決定、請核對：** (1) 回應型別名 `SuspensionSummaryOut`（兩端點共用）；(2) `GET /violations` 的 `member` 對會員視角也回（自己）；(3) 會員 summary 的 403 用 `FORBIDDEN`，不新增錯誤碼；(4) 卡片的摘要查詢 `retry: false`、`refetchOnMount: "always"`；(5) 本張超過 1600 token（含 7 項人的決定與四項變異驗證），不拆分。
- 範例：停權 12/01～12/30，今天 12/30 → `end_date=2026-12-30`；12/31 → `null`；撤銷觸發違規取消 → `null`。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- 全部通過（回報通過／失敗數，不只跑部分）
- `docker compose exec web npm test` -- 全部通過（回報通過／失敗數）
- 主機 `frontend/`：`docker compose exec web npm run gen:api` → `git add src/api/schema.d.ts` → `npm run check:api` -- 結束碼 0
- 四項變異驗證 -- 拿掉保護後對應測試失敗，還原後通過
