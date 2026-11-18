---
title: 'Story 4.2 時段類型與計價（純函式）'
type: 'feature'
created: '2026-11-14'
status: 'done'
baseline_commit: '5ce756a23977fe2068d96b4dd890144bb499af92'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 預約、購票、報名都要算金額，若各自計算會差 1 元（先捨入再加總、銀行家捨入、float 誤差）。

**Approach:** 新增無 I/O 的純函式模組 `app/domain/pricing.py` 作為唯一計價入口：判時段類型、挑價格規則、算預約金額與簡單金額。無前端、無 migration、無端點。

## Boundaries & Constraints

**Always:**
- 金額為 `int`（元）；每個 slot＝1 小時，金額＝每小時價格；折扣為 `Decimal`，傳入非 `Decimal`（如 `float`）拋 `TypeError`；捨入用 `ROUND_HALF_UP`，多時段先加總（整數×Decimal，不先捨入）再捨入一次。
- 時段類型：週六、週日（台北時區）＝`holiday`，其餘＝`weekday`；國定假日不特別處理。無時區的 datetime 視為台北時間。
- `pick_price_rule(rules, venue_id, time_type, use_date)` 只接 `venue_id`，不認識場地物件。`reservation_amount` 收到空時段清單拋 `ValueError`。
- 價格規則取「`effective_date <= use_date` 中最晚者」，符合場地與時段類型；無則 `DomainError("NO_PRICE_RULE")`。
- 模組不 import sqlalchemy、`app.platform.clock`、`uow`、`db`；不取系統時間；程式碼中不出現 `float`。
- `NO_PRICE_RULE`（422，「此場地尚未設定價格」）在新建的 `app/modules/booking/errors.py` 註冊，並於 `main.py` 匯入；前端 `shared/errors.ts` 補中文訊息。
- 規則與時段以結構型別（Protocol／dataclass）傳入，價格規則表 `price_rule` 於 Story 4.3 才建立。

**Never:**
- 不建 `price_rule`／`category_discount` 資料表、端點、前端畫面（Story 4.3）；不修改 Epic 1 程式；不新增權限鍵；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 時段類型 | 週四 17:00／21:00；週六 10:00；週日 18:00 | weekday／weekday／holiday／holiday | N/A |
| 國定假日 | 2026-10-09、2026-12-25（週五）10:00 | weekday | N/A |
| 規則生效日 | 200@2026-01-01、250@2026-11-10；使用日 11-09／11-10 | 200／250 | N/A |
| 多時段 | 17:00、18:00 平日各 200，折扣 1.0／0.5 | 400／200 | N/A |
| 先加總再捨入 | 3 時段各 101，折扣 0.5 | 152（303×0.5=151.5） | N/A |
| half-up | 單時段 125，折扣 0.5 | 63 | N/A |
| simple_amount | 300，折扣 0.8 | 240 | N/A |
| 空時段／非 Decimal 折扣 | `[]`；折扣 0.5（float） | N/A | `ValueError`；`TypeError` |
| 無規則 | 場地×時段類型無規則（或生效日皆在使用日之後） | N/A | `NO_PRICE_RULE` |

</frozen-after-approval>

## Code Map

- `backend/app/domain/`（新）-- `__init__.py`、`pricing.py`；`pyproject.toml` 的 `packages.find include = ["app*"]` 已涵蓋
- `backend/app/platform/errors.py` -- `ErrorSpec`、`register_errors`、`DomainError`（只讀，不改）
- `backend/app/modules/payments/errors.py` -- 錯誤註冊寫法範本；`backend/app/main.py:12` 為匯入位置
- `backend/tests/unit/test_no_direct_time_calls.py`、`test_payment_guard.py` -- 守門測試寫法範本（`APP` 路徑、`pytestmark = pytest.mark.unit`）
- `frontend/src/shared/errors.ts` -- 補 `NO_PRICE_RULE` 中文訊息

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/domain/__init__.py`、`pricing.py` -- `Slot(venue_id, start)`、`PriceRuleLike`；`time_type`、`pick_price_rule`、`reservation_amount`、`simple_amount` -- 唯一計價入口
- [x] `backend/app/modules/booking/__init__.py`、`errors.py`、`app/main.py` -- 註冊 `NO_PRICE_RULE` 並匯入
- [x] `frontend/src/shared/errors.ts` -- 補 `NO_PRICE_RULE` 訊息（若有對應測試一併補）
- [x] `backend/tests/unit/test_pricing.py` -- I/O 矩陣各列（等價類別、邊界）
- [x] `backend/tests/unit/test_pricing_guard.py` -- 以 AST 掃描 `domain/pricing.py`：程式碼中無 `float` 名稱或呼叫（註解、docstring 不算）、無 sqlalchemy／clock／uow／db import

**Acceptance Criteria:**
- Given 全部測試，when `docker compose exec api pytest -q`，then 全綠（含既有 `test_no_direct_time_calls`）
- Given `pricing.py`，when 守門測試掃描，then 無 `float`、無 DB 或 clock import

## Verification

**Commands:**
- `docker compose exec api pytest -q` -- expected: 全綠
- `docker compose exec web npm test` -- expected: 全綠（若改 `errors.ts`）

（Implementation Notes 補記）直接實作，未派 subagent。主機驗證：`test_pricing.py`、`test_pricing_guard.py`、`test_no_direct_time_calls.py`、`test_no_commit_in_router_repository.py` 共 37 項通過（Docker 未啟動，無法跑容器內完整 `pytest -q` 與 `npm test`）。新增 `app/domain/`、`app/modules/booking/errors.py`；`main.py` 匯入；前端 `errors.ts` 與 `errors.test.ts` 補 `NO_PRICE_RULE`。獨立審查（`bmad-code-review`）尚未執行。


### Review Findings

- [x] [Review][Patch] 守門測試漏掉 `from app.platform import clock`／`import app.platform` 形式的禁止 import（只比對 `ImportFrom.module`，未檢查 `names`） [backend/tests/unit/test_pricing_guard.py:24-26]
- [x] [Review][Patch] `NO_PRICE_RULE` 的註冊（HTTP 422、訊息）沒有任何後端測試；移除 `main.py` 的匯入或改狀態碼，現有測試仍全過 [backend/app/modules/booking/errors.py:5-7]
- [x] [Review][Defer] 折扣未檢查範圍（NaN／Infinity 會拋原生 `InvalidOperation`；負值、>1 會算出負數或多收） [backend/app/domain/pricing.py:58-60] — deferred: 折扣由 Story 4.3 的 `category_discount` 寫入，範圍驗證應在寫入端；4.3 需確認 0＜折扣≤1（是否允許 0 為業務決定）。未驗證嚴重度：medium
- [x] [Review][Defer] 時段未驗證整點、重複、跨場地；重複時段會重複計費 [backend/app/domain/pricing.py:73-85] — deferred: 這些屬預約建立端（Story 4.4）的輸入責任；4.4 開工時決定在哪一層檢查。未驗證嚴重度：medium
- [x] [Review][Defer] 同場地、同時段類型、同生效日有兩條規則時，結果依輸入順序（嚴格 `>` 取先到者） [backend/app/domain/pricing.py:51] — deferred: 應由 4.3 的 `price_rule` 以唯一約束（venue, time_type, effective_date）擋掉；4.3 建表時處理。未驗證嚴重度：medium
- [x] [Review][Defer] 後端 `NO_PRICE_RULE` 訊息與前端 `errors.ts` 各寫一份，沒有對照測試 [backend/app/modules/booking/errors.py:6] — deferred: 跨模組通用的前後端對照問題，非 4.2 專屬；前端依 `code` 分支，影響小。

**Rejected**
- `price` 未驗證型別／負值（`price` 來自 DB int 欄位，4.3 才建立；low，需加多處 guard）。
- `pick_price_rule` 參數 `time_type` 遮蔽模組函式（簽名為規格指定；目前正確運作；修正即改規格）。
- `time_type` 字串未驗證（打錯只得 `NO_PRICE_RULE`，loud failure；low）。
- 無時區 datetime 視為台北時間（規格明訂）。
- DST／時區邊界測試不足（台灣無夏令時間；UTC→台北換日已有測試；low）。
- 捨入測試太少（「3 時段各 101 × 0.5 → 152」已區分先加總與逐筆捨入）。
- `simple_amount` 無呼叫者（規格要求的公開函式）。
- tzdata 在容器中可能缺少（false：`pyproject.toml:12` 已列 `tzdata>=2024.1`）。
- `test_no_direct_time_calls` 可能未涵蓋 `app/domain/`（false：該測試以 `APP.rglob("*.py")` 掃整個 `app/`）。
- guard 未擋 `datetime.now()`（已由 `test_no_direct_time_calls` 涵蓋）。
- `__init__.py` 內容不一致、未更新 `deferred-work.md`／`schema.d.ts`（無實害，且本次無端點變更）。
- 同日重複規則的排序、同場地混用等其餘重複回報（併入上列 Defer）。

**驗證缺口（非程式缺陷）：** 規格 AC1 要求的 `docker compose exec api pytest -q` 與 `docker compose exec web npm test` 尚未在容器內跑過（Implementation Notes 已載明）。
