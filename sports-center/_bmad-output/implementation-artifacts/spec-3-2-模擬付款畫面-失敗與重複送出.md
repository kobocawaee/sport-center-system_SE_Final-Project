---
title: '3-2 模擬付款畫面、失敗與重複送出'
type: 'feature'
created: '2026-11-13'
baseline_commit: '9e927a7548e34b887a63397335387f83957d29f2'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 3.1 只有後端 `pay`，會員沒有入口付款，也沒有防連點與重送的機制。

**Approach:** 新增 `POST /payments`、`GET /payments/preview`（只給會員）與前端 `/pay` 付款頁；以 `Idempotency-Key` 冪等回放。同 key 不同請求內容以新錯誤碼拒絕，靠 payment 新增的 `request_hash` 欄位比對（已與人確認）。

## Boundaries & Constraints

**Always:**
- `POST /payments`：本文 `{source_type, target(int≥1), outcome: success|failure}`，標頭 `Idempotency-Key`（去除前後空白後非空、≤100 字元）。缺少回 400 `IDEMPOTENCY_KEY_REQUIRED`；空白或過長回 400 `VALIDATION_ERROR`（details 指出欄位為 `Idempotency-Key`，不含輸入值）。回應 `{result: paid|failed, payment_id|null, amount, item_name}`；成功與回放皆 200。
- `outcome=failure`：不寫列、不改來源，回 200 `result=failed`；不佔用 key。
- 回放：先以 `(member_id, key)` 查既有 payment 列；`request_hash`（`sha256("{source_type}:{target}")`）相同則回同一 `payment_id`，不同回 409 `IDEMPOTENCY_KEY_REUSED`。並發同 key 時 `pay` 遇 `uq_payment_member_key`（或同來源索引）衝突，入口 Service 回滾後以新 uow 重查，找到同 key 列即走回放／衝突判斷，否則維持 `ALREADY_PAID`。
- 不同 key 對已付款來源：409 `ALREADY_PAID`。
- migration `0009`：`payment` 加 `request_hash varchar(64) NULL`（不動 trigger 與既有約束，含 downgrade）。`pay` 加可選參數 `request_hash`，一併寫入（退款列為 NULL）。
- 權限：兩端點只給會員，不使用權限鍵，以 Router 依賴擋非會員（員工 403、訪客 401）；他人來源 404 沿用 `pay`／`ensure_self`（preview 同樣做本人檢查）。
- `ALREADY_PAID`／`IDEMPOTENCY_KEY_REQUIRED`（400）／`IDEMPOTENCY_KEY_REUSED`（409）註冊於 `payments/errors.py`；前端於 `shared/errors.ts` 補訊息並依 code 與 details 顯示，不比對 message。
- 前端：`features/payments/PaymentPage`，路由 `/pay?source_type=&target=&return_to=`（`RequireAuth`、會員殼內、shadcn＋會員主題）。每次開啟產生一個 UUID 為 key；送出中兩鈕停用、文字「處理中…」，連點只送一次。成功顯示結果；`return_to` 僅接受站內相對路徑（以 `/` 開頭、非 `//`）才顯示返回連結。失敗留在頁面可重付，文案依 EXPERIENCE.md。
- 付款失敗後在同一頁再按「付款成功」沿用同一個 key（`failed` 不寫列、不佔 key）。

**Never:**
- 不新增權限鍵；不加進會員殼導覽列或「更多」；`FakeSource` 只放 `tests/`，不註冊進 `app/`；不實作櫃台付款、`refund`、付款紀錄查詢（3.3）；不改 Epic 1／2 程式（`app/main.py` 僅加 router 與匯入）。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| preview | 會員本人來源，金額 500 | 200 `{source_type,item_name,amount:500}`，無寫入 | 他人 404；未註冊來源 404 |
| 付款成功 | key=K1 | 200 paid，payment 1 列，含 request_hash | N/A |
| 重送 | 同會員同 K1、同內容 | 200，同一 payment_id，仍 1 列 | N/A |
| key 改用於他處 | 同 K1、不同 source_type 或 target | — | 409 IDEMPOTENCY_KEY_REUSED |
| 重複付款 | 新 key、來源已付 | — | 409 ALREADY_PAID |
| 付款失敗 | outcome=failure | 200 failed，無新列、來源不變 | N/A |
| key 缺／空白／>100 | — | — | 400 IDEMPOTENCY_KEY_REQUIRED／VALIDATION_ERROR |
| 並行 | 同來源兩個不同 key | 恰一成功、另一 409 ALREADY_PAID | 索引兜底 |
| 前端連點 | 連點「付款成功」3 次 | 只送出 1 個請求 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/modules/payments/{service,repository,errors,source}.py` -- 3.1 的 `pay`（只轉 `uq_payment_source_payment`）、`insert_payment`、registry；加 `request_hash`、新錯誤碼、冪等入口 Service（用 `open_uow(engine, clock)`）。
- `backend/app/modules/payments/{router,schemas}.py`（新增）-- 路由；於 `app/main.py` 加 `include_router` 與錯誤匯入。
- `backend/migrations/versions/0008_payment.py` -- 最新 revision 為 0008；新增 `0009`，手寫。
- `backend/app/modules/identity/notification_router.py` -- 「員工 403、不使用權限鍵」的 Router 範式。
- `backend/tests/integration/test_permission_matrix.py` -- 在 `SPLIT` 加兩列（逐角色：guest 401、member／member_other 通過權限檢查、四種員工 403）；需在 `test_依身分分流的端點_逐角色` 補這兩個端點的請求本文／查詢參數。
- `backend/tests/integration/test_payment_ledger.py` -- 內含 `FakeSource` 範式；並行測試放 `tests/concurrency/test_payment_race.py`（比照既有 race 測試）。
- `frontend/src/App.tsx`、`features/member/MemberShell.tsx`（**不改導覽**）、`features/notifications/NotificationsPage.test.tsx`（元件測試 mock `api` 的範式）、`shared/errors.ts`、`api/schema.d.ts`（執行 `gen:api`）。

## Tasks & Acceptance

**Execution:**
- [x] `backend/migrations/versions/0009_payment_request_hash.py` -- 加欄位與 downgrade
- [x] `backend/app/modules/payments/{errors,repository,service}.py` -- 新錯誤碼；寫入 `request_hash`；冪等入口（回放、衝突、並發重查）；preview 入口
- [x] `backend/app/modules/payments/{router,schemas}.py`、`backend/app/main.py` -- 兩端點、會員限定、Header 驗證
- [x] `backend/tests/{integration/test_payment_api.py,concurrency/test_payment_race.py}` -- 依矩陣與 AC；`FakeSource` 只在測試註冊並於結束時 unregister
- [x] `backend/tests/integration/test_permission_matrix.py` -- 加兩列 SPLIT
- [x] `frontend/src/features/payments/PaymentPage.tsx`＋`.test.tsx`、`App.tsx`、`shared/errors.ts`（含測試）、`api/schema.d.ts` -- 付款頁、路由、訊息
- [x] `_bmad-output/implementation-artifacts/deferred-work.md` -- 記「我的紀錄（Epic 4）建立後，付款成功改為導回對應分頁」，及其他延後事項

**Acceptance Criteria:**
- Given 4 個身分，when 呼叫兩端點，then 訪客 401、員工 403、會員通過權限檢查（矩陣）
- Given 會員 B，when 對會員 A 的來源付款或預覽，then 404
- Given 連點 3 次，when 元件測試，then 只送出 1 次請求
- Given `alembic upgrade head`／`downgrade -1`，then 皆成功

## Implementation Notes

## Spec Change Log

## Review Triage Log

| 發現 | 判定 | 處置 |
|---|---|---|
| target 超過 int64 會讓資料庫溢位回 500 | medium | patch：schema 與 preview 查詢加 `le=2**63-1`，加測試 |
| 並發同 key 撞索引的恢復分支沒有確定性測試（含不同內容） | medium | patch：以 monkeypatch 讓第一次查詢落空，加兩個測試 |
| 回放時 prepare 丟錯的 item_name 退路無測試 | low | patch：加測試 |
| ALREADY_PAID 建議行沒被斷言 | low | patch：元件測試加斷言 |
| return_to 含 tab／換行可繞過 `//` 檢查 | medium | patch：拒絕控制字元，加測試案例 |
| 同頁換網址參數沿用舊 key 與舊結果 | low | patch：以參數為 key 重新掛載 |
| 送出時未清舊的「付款失敗」提示 | low | patch：submit 開頭 `setOutcome(null)` |
| 非安全來源無 crypto.randomUUID 會整頁空白 | low | patch：退回 getRandomValues |
| 預覽遇網路錯誤（非 ApiError）畫面空白 | low | patch：轉為 INTERNAL_ERROR |
| prepare 在已付款來源的行為；failure 對已付款來源回 failed | medium（尚無真實來源） | defer：寫入 deferred-work，待 Epic 4／5／8 |
| 舊 NULL hash 列重送回 REUSED | low | 已於 deferred-work 記載，不處理 |
| find_by_key 可能回傳退款列 | false | 退款列 idempotency_key 必為 NULL（CHECK），查不到 |
| pay 把 key 衝突轉 ALREADY_PAID 對 counter 呼叫端誤導 | low | 拒絕：無呼叫端、修法需加分支 |
| 員工進 /pay 看到 403 訊息；無日誌；h1 焦點；header／body 驗證順序；共用 TestClient；矩陣以未註冊來源 | low | 拒絕：伺服器端為安全邊界、無具體傷害或測試已穩定通過 |
| 規格未結案、頁面不在會員殼 | false | 已結案；`/pay` 在 AppShell 內，會員即為會員殼 |
