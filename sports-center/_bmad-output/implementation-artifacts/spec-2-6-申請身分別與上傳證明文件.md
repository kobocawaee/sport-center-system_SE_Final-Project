---
title: '2-6 申請身分別與上傳證明文件'
type: 'feature'
created: '2026-11-13'
status: 'done'
route: 'dispatch'
baseline_commit: '7d33b0f7509fa10a2d9e9c138c372d3e3ddcc76d'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** 會員無法申請長者、身障、在地居民身分別，也看不到申請狀態。

**Approach:** 新增 `category_application` 表與 `POST /api/v1/category-applications`（multipart）、`GET /api/v1/category-applications/{id}/certificate`；`GET /members/me` 帶最近一筆申請；個人頁加申請表單與狀態。審核（待審清單、通過／駁回）屬 Story 2.7。

## Boundaries & Constraints

**Always:** 身分別代碼為 general／senior／disabled／local_resident；上限 5,242,880 位元組，邊讀邊計；只收 JPG／PNG／PDF，副檔名與 magic bytes 皆須符合；檔存 `certificates/<uuid>.<ext>`（相對儲存根目錄，根目錄由設定 `storage_root` 提供）；DB 寫入失敗須刪檔；下載 `Cache-Control: no-store`；工作人員下載用 `review_category`；只用 permissions.py 既有鍵；不提供 storage 靜態目錄。

**Never:** 不做審核畫面與審核端點；不新增權限鍵；不改 Epic 1 程式；不 commit。

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error |
|---|---|---|---|
| 申請成功 | general 會員、senior、2 MB PDF | 201，status pending，category 不變 | — |
| 超大 | 5,242,880 ok；+1 | 前者 201 | 422 FILE_TOO_LARGE |
| 型別不符 | `.exe`；`.png` 內容非 PNG | — | 422 FILE_TYPE_NOT_ALLOWED，不寫檔 |
| 已有 pending | 再送一筆／並行 | 恰一筆成功 | 409 APPLICATION_PENDING，無孤兒檔 |
| 目標等於現況 | 申請 general 或目前身分別 | — | 422 INVALID_TARGET_CATEGORY |
| 下載 | 本人／工作人員 200；他會員 404；教練、營運主管 403；訪客 401 | no-store | — |

</frozen-after-approval>

## Code Map

- `backend/migrations/versions/0005_category_application.py` -- 新表與 partial unique
- `backend/app/platform/settings.py`／`storage.py` -- storage_root、檔案驗證與存取
- `backend/app/modules/identity/{errors,schemas,repository,service,router}.py` -- 錯誤碼、輸出型別、查詢、流程、端點
- `frontend/src/features/identity/{ProfilePage,useMemberMe,applicationForm}.ts(x)`、`shared/{errors,statusLabels}.ts` -- 表單與狀態

## Tasks & Acceptance

- [x] 後端：migration、設定、儲存、端點、`/members/me` 擴充、測試（含 /storage 404、並行、孤兒檔）
- [x] 前端：申請表單（預檢大小與格式）、狀態顯示、錯誤訊息、測試、`gen:api`

## Implementation Notes

## Verification

- `docker compose exec api pytest -q`；`docker compose exec web npm test`；`npm run typecheck`；`npm run build`

### Review Findings

- [x] [Review][Patch] 被駁回／已通過後可再申請，後端沒有測試（medium）[backend/tests/integration/test_category_application.py] — 已補 `test_非pending的申請不擋新申請_且最近一筆為最新`
- [x] [Review][Patch] `PATCH /members/me` 回應的 `latest_application` 沒有測試（medium）[backend/tests/integration/test_category_application.py] — 已補 `test_PATCH_members_me_回應帶最近一筆申請`
- [x] [Review][Patch] 補償刪檔（DB 例外）、sys_admin 403、員工權限先於 404 缺測試（low）[backend/tests/integration/test_category_application.py] — 已補兩個測試
- [x] [Review][Patch] 檔案錯誤時 aria-describedby 丟掉格式提示；駁回原因句號重複（low）[frontend/src/features/identity/CategoryApplication.tsx] — 已修並補前端測試
- [x] [Review][Defer] 下載證明文件無 `Content-Disposition`／CSP sandbox（low 到 medium）[backend/app/modules/identity/application_router.py:131] — deferred: 已有 `nosniff`，Content-Type 依驗證過的副檔名決定；inline 或 attachment 取決於 2.7 審核畫面的預覽方式，由使用者同意延後到 Story 2.7 決定

#### Rejected

- 儲存目錄無 volume／`.gitignore`：false，`docker-compose.yml:29` 有掛載、`.gitignore:10-11` 有忽略。
- 上傳繞過共用 client、401 不導向登入：false，`api/client.ts` 沒有 401 middleware，兩條路徑行為一致。
- `save_certificate` 寫到一半失敗留殘檔、`delete_file` 自身丟例外、commit 回應遺失後刪檔、`ClientDisconnect`：low，不易遇到，修正需加分支。
- category 欄位重複、空檔／極小檔、檔案內容無深度驗證、會員身分別檢查與寫入間被改：low，無具體危害。
- 前端未在 `INVALID_TARGET_CATEGORY` 重新整理、錯誤未隨選項清除、`MemberMe` 手寫型別與 schema 的 optional 不一致：low，無具名危害。
- 依賴 Starlette 內部 `MultiPartParser`、`python-multipart` 無上限：low，上傳測試會在升版壞掉時失敗。
- 驗證順序、`ERROR_SUGGESTIONS` 缺項、無存取稽核、review 欄位無 CHECK、downgrade 不刪檔：無具體危害或屬 2.7／已記 deferred-work。
- spec 的 Implementation Notes 為空、Code Map 少列檔案：修正需編輯 spec，駁回。
