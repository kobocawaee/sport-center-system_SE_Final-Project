---
title: 'Story 10.3 流程 C 驗收（報名 → 候補 → 取消遞補 → 缺席停權 → 退費）'
type: 'feature'
created: '2026-11-21'
baseline_commit: 'a2ea27b30ba881dd18d33f4fab4e8fdbb680c41a'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-10-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 流程 C（課程額滿候補、取消遞補、點名缺席停權、撤銷違規、計次卡退費）沒有端到端自動化測試與示範腳本；`seed-demo` 沒有示範課程（deferred-work 第 716 行、交接說明「Epic 8 留下」），展示得自己建課程、場次、違規點數。

**Approach:** 新增獨立 CLI `seed-flow-c`（比照 `seed-full-gym`）、`tests/e2e/test_flow_c.py`（測試步驟只經 HTTP 與 dev 時鐘）、`docs/demo/flow-c.md`（含 Chrome／Edge 空白檢核表）；e2e 守門沿用並擴充現有那份。不改任何業務邏輯。

## Boundaries & Constraints

**Always:**
- epics.md Story 10.3 共 **6 組 Given/When/Then**，下方 AC 一一對應，不合併、不新增、不把決定補成 AC。
- **`seed-flow-c`**（獨立 CLI，不放進 seed-demo）：依 api 的 dev 時鐘建立；台北日期不是 2026-11-05 時拒絕（exit 1、stderr、不寫入）；可重複執行（以 email、課程名為自然鍵）；production 拒絕；e2e 前置可呼叫，步驟只經 HTTP 與 dev 時鐘。
- **付款紀錄一律經 `payments.pay`（唯一寫入點）產生，不直接 INSERT `payment`**。有付款紀錄：S1 的 2 位 enrolled（A、D，各 500）、D 的 10 次卡（1000）、E 的 10 次卡（1000）。沒有付款紀錄：D 過去兩場的 `absent` 報名（歷史資料，不參與退款）、候補者 C（流程中才付款）。spec、腳本、CLI 成功訊息都要寫明。
- **會員 D** 在 seed 時：S1 `enrolled`、已有 2 點未撤銷違規（`record_violation`，來源為過去兩場 `absent` 報名）、無停權、持有有效 10 次卡（AC3 刷卡入場仍可）。
- **AC4 撤銷第 3 筆**（S1 點名缺席產生者）：依 7.3，只有撤銷「造成目前停權」的違規才取消停權；撤銷前兩筆停權不動。腳本與測試都要撤銷第 3 筆，並在腳本說明原因。
- **數字**：S1 名額 2、價格 500；取消全額退款（`session_cancel_refund_hours_before`＝24）；停權門檻 3 點、30 天（結束日＝2026-12-06）；計次卡 10 次 NT$ 1,000、剩 5 次、手續費 10% → 退款 NT$ 450；候補截止 2 小時；繳費期限 24 小時。
- **時間軸（dev 時鐘，台北）**：
  1. 2026-11-05 10:00 執行 `seed-flow-c`；C 報名得 `SESSION_FULL` → 加入候補，順位 1（AC1）。
  2. 2026-11-06 10:00 A 取消（S1 開始 11-07 14:00，距開始 28 小時 > 24）→ 退款 500；C 變 `pending_payment`（期限 11-07 10:00）並收到通知；10:05 C 付款成功 → `enrolled`（AC2）。
  3. 2026-11-07 14:10 教練點名（窗口 13:30～23:59:59）：D 缺席、C 出席 → D 達 3 點、停權至 12-06、收到通知；D 預約場地 `SUSPENDED`；14:20 櫃台刷卡入場成功（AC3）。
  4. 2026-11-07 14:30 工作人員撤銷第 3 筆 → 停權取消，D 預約成功（AC4）。
  5. 2026-11-07 14:40 E 申請退費：試算 450、票券 `refunded`（AC5）。
  每次快轉後登入已過期，要重新登入；結束重設時鐘。
- **E 的計次卡剩 5 次（人決定：方案 A）**：購買經 `payments.pay`（有付款紀錄 1000），之後 seed 直接把 `remaining_uses` 設為 5；**沒有對應的入場紀錄**，這是展示資料預先設定，唯一一處直接改狀態。spec、flow-c.md（含被問到「為什麼剩 5 次卻沒有入場紀錄」的回答）、CLI 成功訊息都要寫明；並以測試確認退費金額只依剩餘次數、總次數、付款與手續費計算，不受入場紀錄影響（E 無入場紀錄仍退 450）。
- 時間一律 dev 時鐘；測試結束重設；fixture 沿用 10.1／10.2 review 後寫法（前置失敗也要清表）。
- `docs/demo/flow-c.md`：準備引用 flow-a.md 的 0-1～0-4，只寫本流程額外的指令與時機；指令同時附 PowerShell 與 cmd；逐步寫帳號、畫面、點什麼、預期（金額、候補順位、點數、停權結束日、退款金額）、快轉到幾點、何時觸發 tick、最後重設時鐘；每段 seed 指令要看到成功訊息再繼續；寫明 AC4 撤銷哪一筆與原因；附 Chrome、Edge 空白檢核表（含 1280px、390px 版面列）。
- 畫面操作、Chrome／Edge 實跑**由人工完成**；我不假裝跑過。

**Never:**
- 規則對照表與效能測試（10.4）。
- 改業務邏輯；走流程若發現 bug，停下來回報，不直接修。
- 新增套件、新增權限鍵、修改 Epic 1 以外既有業務程式、commit。`app/cli/*`（Story 1.8）僅做最小增補。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 首次建立 | 11-05、已 seed-demo | 建課程、S1、過去兩場、會員 A／C／D／E 與上列付款、違規 | N/A |
| 重複執行 | 已建立 | 不變、印「已就緒」 | N/A |
| 日期不對 | dev 時鐘非 11-05 | 不寫入 | exit 1、stderr |
| 無示範資料 | 未跑 seed-demo | 不寫入 | exit 1，提示先 seed-demo |
| production | `APP_ENV=production` | 不寫入 | exit 1 |
| 無法取得時鐘 | api 沒啟動 | 不寫入 | exit 1（沿用 `_api_clock`） |

</frozen-after-approval>

## Code Map

- `backend/app/cli/main.py` -- 新增 `seed-flow-c` 子命令；時鐘取得沿用 `_api_clock`、`main(..., clock=)`；production 拒絕沿用
- `backend/app/cli/flow_c.py`（新）-- `seed_flow_c(uow)`：課程、場次、過去場次、會員以 SQL（比照 `seed.py`、`gym.py`）；付款經 `payments.service.pay(uow, Principal, …)`；違規經 `compliance.public.record_violation`；日期檢查用 `taipei_date(uow.now)`
- `backend/app/cli/gym.py`、`seed.py` -- 範本（不改）；`DEMO_PASSWORD`＝`Demo1234`
- `backend/app/main.py:79-81` -- 付款來源以 `register_source_if_absent` 註冊；CLI 行程要自行註冊（`ReservationSource`、`MemberTicketSource`、`EnrollmentSource`），寫入時勿重複註冊
- `backend/app/modules/payments/service.py` `pay` -- 付款唯一寫入點；`target`＝場次 id（enrollment）／票種 id（member_ticket）；`refund` 不由 seed 呼叫
- `backend/app/modules/courses/service.py` -- `join_waitlist`、`cancel_enrollment`（取消＋退款＋遞補同交易）、`roll_call`（缺席即 `record_violation`）、`_roll_call_window`；`payable.py` `is_full`／`lock_and_check_enrollable`（**不改**）
- `backend/app/modules/compliance/service.py` -- `record_violation`（`now` 必須等於 `uow.now`）、`_revoke`、`points`、`active_suspension`（**不改**）；`source_id` 無外鍵，故 D 的兩筆舊違規要指向真實存在的過去報名，避免與真實報名 id 撞號
- `backend/app/domain/refund.py` -- `session_refund`、`punch_card_refund`（付款×剩餘÷總次數×(1−0.10)）（不改）
- `backend/tests/e2e/conftest.py` -- `E2E`；新增 `seed_flow_c()`（注入 `app.state.clock`，等同 CLI）
- `backend/tests/e2e/test_flow_b.py` -- 寫法範本；`tests/unit/test_e2e_no_direct_sql.py` -- 守門
- `backend/tests/integration/test_cli.py` -- 新增 seed-flow-c 測試
- 端點：`GET /sessions`、`POST /sessions/{id}/waitlist`、`POST /payments`（`source_type=enrollment`，`target`＝場次 id 或 `enrollment_id`）、`POST /enrollments/{id}/cancel`、`GET /enrollments/me`、`GET /coach/sessions`、`GET|POST /sessions/{id}/roster|roll-call`、`GET /notifications/me`、`GET /violations`、`POST /violations/{id}/revoke`、`GET /violations/summary`、預約建立端點（查證）、`POST /venues/{id}/entry-scan`、`GET /payments/refund-preview`、`POST /payments/refund`、`GET /payments`
- 權限：點名 `take_attendance`（coach）、撤銷 `revoke_violation`（front_desk、ops_manager）；只用既有鍵

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/cli/flow_c.py`、`main.py` -- `seed-flow-c`（見 Boundaries、Design Notes）
- [x] `backend/tests/integration/test_cli.py` -- 首次／重複／日期不對／無示範資料／production／無時鐘、付款與違規筆數、其他表不被改；做變異驗證
- [x] `backend/tests/e2e/conftest.py`、`test_flow_c.py` -- 流程 C（AC1～AC5）
- [x] `backend/tests/unit/test_e2e_no_direct_sql.py` -- 沿用並擴充（AC6）：斷言 `test_flow_c.py` 受掃描、`seed_flow_c` 不被繞過；補自測並做變異驗證
- [x] `docs/demo/flow-c.md` -- 示範腳本與空白檢核表
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 標記「seed-demo 沒有示範課程」「Epic 10 守門」已處理
- [x] 後端 API 無變動，不跑 `gen:api`

**Acceptance Criteria:**
1. Given `seed-flow-c`、NOW=2026-11-05 10:00、S1 名額 2 已有 A、D 兩位 `enrolled`，when 會員 C 報名得 409 `SESSION_FULL` 後加入候補，then C 為 `waitlisted`、順位 1、C 沒有任何付款紀錄
2. Given A 在 2026-11-06 10:00 取消（距開始 28 小時 > 24），when 取消成功，then A 退款 500（`GET /payments` 有 refund 列），C 變 `pending_payment` 並收到 `waitlist_promoted` 通知，C 付款成功後為 `enrolled`
3. Given 教練於 S1 當天 14:10 點名、D 已有 2 點，when 將 D 標缺席，then D 為 3 點、停權至 2026-12-06、收到 `suspension_started` 通知；預約場地 422 `SUSPENDED`；櫃台刷卡入場成功
4. Given 工作人員撤銷 D 的第 3 筆違規（點名缺席產生者），when 撤銷成功，then 停權取消、點數 2，D 可再預約；（另斷言撤銷前兩筆時停權不動）
5. Given E 持有 10 次計次卡（剩 5 次，有付款紀錄 1000），when 申請退費，then 試算與實退皆 450、票券 `refunded`、退款列金額 450
6. Given 整個測試，when 掃描 `tests/e2e/`，then 沒有直接 `INSERT/UPDATE` SQL（沿用並擴充守門測試，不另寫一份）

## Implementation Notes

- 新增：`backend/app/cli/flow_c.py`、`backend/tests/e2e/test_flow_c.py`、`docs/demo/flow-c.md`；修改：`cli/main.py`（`seed-flow-c`）、`tests/e2e/conftest.py`（`seed_flow_c()`）、`tests/integration/test_cli.py`（11 個新測試）、`tests/unit/test_e2e_no_direct_sql.py`（新增「三條流程檔都在掃描範圍」）、`deferred-work.md`。API 無變動，不跑 `gen:api`。
- seed 在 CLI 行程自行 `register_source_if_absent`（member_ticket、enrollment）與 `register_notifier(NotificationService())`；付款經 `payments.pay`，違規經 `compliance.record_violation`；課程、場次、會員、過去報名與 E 的剩餘次數以 SQL 寫入（比照 seed.py、gym.py）。
- **與 frozen 說明不符的事實（7.3 實際規則，已回報人）**：撤銷「計入該次停權門檻的任一筆」（本流程是 3 筆）都會取消停權，**不是只有第 3 筆**；frozen 區與 AC4 括號所寫「撤銷前兩筆停權不動」不成立。AC4 本體（撤銷第 3 筆 → 停權取消、點數 2、可再預約）成立；e2e 另以第二個測試固定「撤銷較早一筆同樣取消停權」。腳本仍撤銷第 3 筆，理由寫在 flow-c.md。
- **畫面上停權中的「違規點數」顯示 0**（7.2：停權開始後重新計算），3 筆違規仍在紀錄；e2e 與腳本都已照此斷言，並在腳本註明不是 bug。
- 變異驗證：e2e 匯入 sqlalchemy、剩餘次數 6、日期檢查關閉、不記舊違規、D 不買卡，共 5 個變異皆被測試擋下（皆已還原）。

## Spec Change Log

## Review Triage Log

## Design Notes

- **E 的卡片為展示資料**：剩 5 次是 seed 直接設定、無入場紀錄（`entries/me` 為空）；退費 `punch_card_refund` 只吃付款、剩餘、總次數、手續費，不看入場紀錄。展示時被問到就說「展示資料預先設定」。
- **D 同時是 S1 的 2 位 enrolled 之一**：epics AC3 要「教練於 S1 點名將 D 標缺席」，點名只能標本場次已 `enrolled` 的報名，所以 S1 的 2 位 enrolled 是 A（取消者）與 D。這是由規則推出、非人另行指定，請核准時確認。
- **課程資料**：課程「晨間瑜伽」（教練 `demo_coach`、瑜伽教室、名額 2、價格 500）；場次 S1＝2026-11-07 14:00–15:00；過去場次 11-03、11-04 14:00（只為 D 的兩筆舊違規提供真實來源；報名直接寫為 `absent`，無付款）。會員身分別皆一般會員（無折扣，金額 500）。
- **帳號**（密碼 `Demo1234`）：`demo.flowc.a`／`.c`／`.d`／`.e` `@example.com`；D 的票券為 `健身房10次卡`。
- **seed 在單一交易內以 `uow.now`（dev 時鐘）執行**：`pay` 與 `record_violation` 都吃 `uow`，不開交易；`record_violation` 的 `occurred_at` 為過去場次開始時間。
- **為何不直接 INSERT payment**：`test_payment_guard` 要求 `payment` 只由付款核心寫入；直接寫會繞過 ledger 規則與冪等鍵。

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全部通過（跑前確認無其他測試在跑、api 非 demo 模式）
- `docker compose exec web npm test` -- expected: 全部通過
