---
title: '2-6 申請身分別與上傳證明文件'
type: 'feature'
created: '2026-11-13'
status: 'in-review'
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
