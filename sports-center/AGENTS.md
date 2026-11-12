<!-- bmad:context -->
<!-- Verified 2026-11-12 against cd36428. Managed by bmad-project-context; edits inside this block are replaced on refresh. Keep anything you want preserved outside the markers. -->

## sports-center

運動中心整合管理系統（軟體工程期末專案）。FastAPI＋SQLAlchemy＋Alembic＋PostgreSQL 的模組化單體（`backend/`），React＋Vite＋TypeScript 前端（`frontend/`），以 docker compose 啟動。規劃文件在 `_bmad-output/planning-artifacts/`，Story 規格與進度在 `_bmad-output/implementation-artifacts/`（`sprint-status.yaml`）。

## Policy

- 不要自行 commit 或 push；改動留在工作樹，由人決定提交。
- 權限鍵只用 `backend/app/platform/permissions.py` 已有的鍵；需要新鍵時先問人，不要自行新增，也不要在他處另寫權限表。
- Epic 1（Story 1.1～1.8，皆 `done`）的程式，除非當前 Story 明確要求，否則不要修改；各 Story 的檔案範圍見 `_bmad-output/implementation-artifacts/spec-1-*.md`。
- 不要搜尋或開啟 repo 根目錄（`sports-center/` 的上一層）的 `SE期末作業參考/`，那是學長姐的程式碼，只浪費 token。

## Where things are

- 開工前先讀 `_bmad-output/implementation-artifacts/deferred-work.md` 中對應 Story 的條目（例如 Story 2.1 的密碼長度上限、email 轉小寫）。
- 規格：實作以 `_bmad-output/planning-artifacts/epics.md` 為準。`prds/…/prd.md` 與 `architecture/…/ARCHITECTURE-SPINE.md` 已過時，只當背景，衝突時不採用。
- 畫面與互動：依 `_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/` 的 `DESIGN.md`（視覺）與 `EXPERIENCE.md`（行為），兩者已定稿；mock 在同資料夾的 `mockups/`。
- 文件 B、C、D 的正本是 `docs/*.docx`；`_bmad-output/planning-artifacts/source-docs/` 與 `docs/C-*.md`、`docs/D-*.md` 只是參考副本，可能落後。
- 實作某張 Story 時，與 `epics.md` 衝突或不一致的 B/C/D .docx 內容，停下來問人，不要自行擇一，也不要改 .docx。例外：`_bmad-output/planning-artifacts/sprint-change-proposal-2026-11-12.md` 組 L、組 M 列出的差異是已知、尚未同步到 .docx 的修改，這些以 `epics.md` 為準，不用停下來問。

## Running and verifying

- 工具版本：Python ≥3.12、Node 24、PostgreSQL 18（`backend/pyproject.toml`、`frontend/Dockerfile`、`docker-compose.yml`）。
- 測試只在容器內跑：`docker compose exec api pytest -q`（在主機跑會因解析不到 `db` 失敗）。前端：`docker compose exec web npm test`。
- 新增 migration：`docker compose exec api alembic revision -m "說明"`，手寫內容，不用 autogenerate。
- 後端 API 有變時，api 容器啟動中執行 `docker compose exec web npm run gen:api` 並提交 `frontend/src/api/schema.d.ts`；用 `npm run check:api`（在主機的 `frontend/`）驗證，新產生的檔案要先 `git add` 才會被偵測到。
- 手動展示用 dev 工具：`APP_ENV=demo ENABLE_DEV_TOOLS=true docker compose up`；`APP_ENV` 未設時後端視為 `production`。

## Conventions that differ from defaults

- 文件、程式註解、commit 訊息一律用繁體中文。
- 錯誤一律拋 `DomainError(code, details)`，各模組在 `backend/app/modules/<name>/errors.py` 以 `register_errors` 註冊並在 `app/main.py` 匯入；前端依 `code` 分支並在 `frontend/src/shared/errors.ts` 補中文訊息，不比對 `message`。自訂 validator 的訊息不可含使用者輸入值。
- 時間只經 `Clock.now()`（`app/platform/clock.py`）；時間輸出型別用 `TaipeiDatetime`。直接取系統時間會被 `test_no_direct_time_calls` 擋下。
- 被跨模組呼叫的函式第一參數收 `uow`，不得自行開交易或 commit；Router 與 Repository 內不得出現 `commit(`。入口 Service 才用 `open_uow(engine, clock)`。
- schema 只經 Alembic，不用 `create_all`；測試連真 PostgreSQL（`sports_test`），不用 SQLite。
- 前端依 `/auth/me` 回傳的權限鍵決定顯示，不複製權限表；它不是安全邊界，伺服器端才是。
- 測試以 `unit`／`integration`／`concurrency` marker 分類。

<!-- /bmad:context -->
