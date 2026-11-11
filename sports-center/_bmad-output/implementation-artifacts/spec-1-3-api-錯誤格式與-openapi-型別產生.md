---
title: 'Story 1.3：API 錯誤格式與 OpenAPI 型別產生'
type: 'feature'
created: '2026-11-11'
status: 'done'
baseline_commit: '194526c2f21bd32ec382ffe3418e29d13790e7a9'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 後端沒有統一的錯誤回應格式與日期時間輸出規則，前端也沒有 API 型別來源，組員會各寫各的型別、用中文訊息做分支。

**Approach:** 後端建 `DomainError(code, details)`、全域 exception handler 與「錯誤碼→狀態碼／繁中訊息」註冊慣例，並讓時間輸出為 `+08:00`；前端用 OpenAPI 產生 `src/api/` 型別與 client，加上依 `code` 分支的 `shared/` 錯誤處理與狀態值→中文字典骨架。

## Boundaries & Constraints

**Always:** 錯誤格式只有 `{"error":{"code","message","details"}}`，`code` 為 UPPER_SNAKE，`message` 為繁體中文；狀態碼 400 格式、401 未登入、403 無權限、404 不存在、409 衝突、422 違反商業規則；所有 HTTP 錯誤（含路由不存在、方法不允許、未處理例外 500 `INTERNAL_ERROR`）都轉成同格式，且 500 不洩漏例外內容；401／403／404 回應不含任何資源資料；前端型別一律由 OpenAPI 產生、不手寫重複型別；前端依 `code` 分支，不比對 `message`；所有檔案文字與註解用繁體中文。

**Never:** 不實作認證／權限（Story 1.6）、Clock（1.4）、真實業務錯誤碼（各模組 Epic 自行註冊）；不開 CORS；不手改 `frontend/src/api/` 的產生檔；不比對 `message` 字串。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 領域錯誤 | 路由丟 `DomainError("RESERVATION_OVERLAP", {...})`（已註冊 409） | HTTP 409，`code` 同、`message` 繁中、`details` 原樣 | N/A |
| 驗證錯誤 | 缺必填欄位 | HTTP 400，`VALIDATION_ERROR`，`details.fields` 列出欄位名稱與原因 | N/A |
| 401／403／404 | 丟 `UNAUTHENTICATED`／`FORBIDDEN`／`NOT_FOUND` | 分別 401／403／404，`details` 為 `{}`，無資源資料 | N/A |
| 未註冊代碼 | `DomainError("NOT_REGISTERED")` | HTTP 500 `INTERNAL_ERROR`，並記錄日誌 | 不回傳原 code |
| 路由不存在 | GET `/api/v1/nope` | HTTP 404 `NOT_FOUND`（同格式） | N/A |
| 未處理例外 | 路由 `raise RuntimeError("secret")` | HTTP 500 `INTERNAL_ERROR`，回應不含 `secret` | 記錄日誌 |
| 時間輸出 | 回傳 UTC 的 aware datetime 與 date | `"…+08:00"`（轉台北時區）、`"YYYY-MM-DD"` | N/A |
| 型別過期 | 後端 API 變更未重新產生 | 檢查腳本失敗（exit≠0） | N/A |
| 未知 code | 前端收到未登記的 `code` | 顯示通用訊息，不拋例外 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/platform/errors.py` -- 新增：`ErrorSpec(status, message)`、`register_errors(dict)`（重複註冊不同內容即拋錯）、`DomainError(code, details=None)`；預置 `VALIDATION_ERROR`(400)、`UNAUTHENTICATED`(401)、`FORBIDDEN`(403)、`NOT_FOUND`(404)、`INTERNAL_ERROR`(500)；`install_error_handlers(app)` 處理 `DomainError`、`RequestValidationError`、Starlette `HTTPException`、`Exception`；並改寫 OpenAPI：新增 `ErrorResponse` schema、以 400 `ErrorResponse` 取代 FastAPI 預設 422／`HTTPValidationError`
- `backend/app/platform/schemas.py` -- 新增：`TaipeiDatetime`（pydantic Annotated，輸出轉 `Asia/Taipei`，naive 輸入拒絕）；`pyproject.toml` 加 `tzdata`
- `backend/app/main.py` -- `create_app` 內呼叫 `install_error_handlers`；移除「統一格式由 1.3 處理」的註解；中介層的 500 日誌保留
- `backend/app/health.py` -- 加 `HealthResponse` response_model（讓 OpenAPI 有型別，供前端取代手寫 `Health`）；503 回應內容不變
- `backend/app/modules/__init__.py`、`modules/README` 慣例寫在 `errors.py` docstring：各模組 `modules/<name>/errors.py` 在匯入時 `register_errors`，由 `main.py` 匯入
- `frontend/package.json` -- 加 `openapi-typescript`（dev）、`openapi-fetch`、`vitest`（dev）；scripts：`gen:api`（讀 `${API_PROXY_TARGET:-http://localhost:8000}/openapi.json` 寫 `src/api/schema.d.ts`）、`check:api`（`gen:api` 後 `git diff --exit-code -- src/api`）、`test`
- `frontend/src/api/schema.d.ts`、`client.ts` -- 產生檔（提交進版控）與 `createClient<paths>` 薄封裝（`client.ts` 手寫但不含型別）
- `frontend/src/shared/errors.ts`、`statusLabels.ts` -- `ApiError`、`parseApiError(body)`、`errorMessage(code)`（字典＋通用後備）；狀態值→中文字典骨架（空表＋`label(kind, value)` 後備回原值）
- `frontend/src/App.tsx` -- 改用 `api/` 產生型別，移除手寫 `Health`
- `backend/tests/integration/test_error_format.py`、`test_datetime_format.py`；`frontend/src/shared/errors.test.ts` -- 覆蓋 I/O 矩陣
- `README.md` -- 補 `gen:api`／`check:api`（`check:api` 需在有 git 的主機執行，容器內無 git）與新增錯誤碼慣例
- 不要動：`migrations/`、`conftest.py` 既有夾具、日誌格式

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/platform/errors.py`、`main.py` -- 錯誤型別、註冊表、全域 handler、OpenAPI 改寫 -- AC 1、2、3
- [x] `backend/app/platform/schemas.py`、`pyproject.toml` -- `TaipeiDatetime` 與 `tzdata` -- AC 4
- [x] `backend/app/health.py` -- 加 response_model -- AC 5
- [x] `backend/tests/integration/test_error_format.py`、`test_datetime_format.py` -- 以測試用 router（測試內註冊 `RESERVATION_OVERLAP`）覆蓋矩陣前七列 -- AC 1–4
- [x] `frontend/package.json`、`src/api/`、`src/shared/`、`App.tsx` -- 產生型別、錯誤處理、字典、vitest 測試 -- AC 5、6
- [x] `README.md` -- 指令與慣例 -- 交接

**Acceptance Criteria:**
- Given 一個測試路由丟已註冊的 `DomainError`，when 呼叫，then 狀態碼與格式如矩陣
- Given 請求缺必填欄位，when 呼叫，then 400 `VALIDATION_ERROR` 且 `details.fields` 列欄位
- Given 401／403／404／500 情境，when 呼叫，then 狀態碼正確、格式同上、不含資源資料或例外內容
- Given 回傳 aware datetime 與 date，when 檢查 JSON，then 為 `+08:00` 與 `YYYY-MM-DD`
- Given 後端 API 有變，when 執行 `npm run gen:api`，then `src/api/` 更新且 `tsc --noEmit` 通過；未重新產生時 `npm run check:api` 失敗
- Given 前端收到未知 `error.code`，when 顯示，then 為通用訊息且不崩潰

## Implementation Notes

- 直接實作（未派 subagent）。後端 `pytest` 41 passed；前端 `typecheck`、`vitest`（5 passed）、`vite build` 皆通過。
- `check:api` 以 `git diff --exit-code -- src/api` 實測：新鮮 exit 0、人為改動後 exit 1、重新產生後 exit 0。因比對的是工作樹與 index，新產生檔需先 `git add`（或已提交）才會被偵測，已寫入 README。
- 額外新增 `METHOD_NOT_ALLOWED`(405)，用於 Starlette 的方法不允許；`ErrorBody` 也進入 OpenAPI。
- 「型別過期」矩陣列為腳本行為，無自動化測試，以上述手動實測驗證。

## Spec Change Log

## Review Triage Log

審查由本 session 自行逐項檢視（未啟動獨立審查 subagent，與前兩個 Story 相同；三個 reviewer 層未以 subagent 執行）。

| 發現 | 判定 | 證據 |
|---|---|---|
| `gen:api` 原用 `${VAR:-default}` shell 語法，Windows 主機的 npm（cmd.exe）無法展開，`check:api` 在主機會壞 | medium → patch 已修 | 改為 `scripts/gen-api.mjs` 以 node 讀環境變數；主機與容器皆實測產生成功 |
| Starlette 其他 HTTP 狀態（如 413／429）一律轉為 500 `INTERNAL_ERROR`，狀態碼失真 | low | 目前無路由會丟這類例外；修正需新增分支 → 不修 |
| `check:api` 對「尚未 git add 的新檔」不會失敗 | low | 比對對象為工作樹與 index；提交後即正常，README 已註明 → 不修 |
| `_patch_openapi` 就地修改 `app.openapi_schema` | false | 快取為同一物件，第二次呼叫直接回傳已改寫版本；測試已檢查 OpenAPI 內容 |
| 驗證錯誤是否洩漏輸入值 | false | 僅回欄位名與 `msg`；測試以密碼樣字串驗證不回顯 |

## Design Notes

`DomainError` 只帶 `code` 與 `details`；狀態碼與繁中訊息由註冊表依 `code` 查出，使 Service 層不依賴 HTTP。`details` 一律為物件（無內容時 `{}`），前端型別因此固定。FastAPI 預設的 422 驗證回應在本專案語意上屬「商業規則違反」，故 OpenAPI 改寫為 400 `ErrorResponse`，避免前端型別誤導。`check:api` 用 `git diff` 而非自寫比對，是 epics 的明文驗收方式。

## Verification

**Commands:**
- `docker compose build api web && docker compose up -d` -- expected: 啟動成功
- `docker compose exec api pytest -q` -- expected: 全數通過
- `docker compose exec web npm run gen:api && docker compose exec web npm run typecheck && docker compose exec web npm test` -- expected: 皆成功
- 主機 `cd frontend && npm run check:api` -- expected: 無差異時 exit 0；改動後端後未重新產生 exit≠0
