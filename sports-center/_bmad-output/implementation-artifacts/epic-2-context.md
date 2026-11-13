# Epic 2 Context: 會員與身分管理（identity）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

訪客能註冊、登入、取得 QR code 並申請身分別；工作人員能代註冊、審核身分別與維護會員；系統管理員能管理員工帳號與角色。

## Stories

- Story 2.1: 會員線上註冊（done）
- Story 2.2: 登入、登出與修改密碼
- Story 2.3: 個人資料與會員 QR code
- Story 2.4: 員工帳號管理
- Story 2.5: 工作人員代註冊與會員資料維護
- Story 2.6: 申請身分別與上傳證明文件
- Story 2.7: 工作人員審核身分別
- Story 2.8: 角色權限矩陣整合測試
- Story 2.9: 站內通知
- Story 2.10: 會員端版型與既有頁面改用 shadcn

## Requirements & Constraints

- 密碼 ≥8 碼且 ≤128 碼、含英文與數字，argon2 雜湊；密碼與 token 不入日誌與回應。
- Email 以 `strip().lower()` 正規化，唯一性靠資料庫約束。
- 登入失敗一律 `INVALID_CREDENTIALS`（401，「帳號或密碼錯誤」），不透露哪項錯；停用員工以正確密碼登入回 403 `ACCOUNT_DISABLED`。
- 會員只能存取自己的資料；權限檢查在伺服器端，前端依 `/auth/me` 的權限鍵顯示選單。

## Technical Decisions

- identity 模組：`router.py`／`service.py`／`repository.py`／`schemas.py`／`errors.py`；入口 Service 以 `open_uow`，Repository 不 commit。
- 會員與員工分表、登入端點分開；cookie 為 HttpOnly＋SameSite=Lax；token 只放身分與時間，帳號狀態每請求重查。
- 錯誤一律 `DomainError`，前端依 `code` 分支並在 `shared/errors.ts` 補中文訊息。

## UX & Interaction Patterns

- 單一登入頁 `/login`，分頁籤「會員（以 Email）」「員工（以員工帳號）」；登入頁用會員主題；登入與改密碼欄位不得禁止貼上，須帶 `autocomplete`（`username`、`current-password`、`new-password`）。
- 登入端點的 `INVALID_CREDENTIALS` 不導頁，只顯示訊息；僅 `UNAUTHENTICATED` 導回 `/login`。
- dev tools 啟用時登入頁底部有可收合的示範帳號清單，只帶入帳號、不帶密碼。
- 表單錯誤：欄位旁行內錯誤、失敗後焦點移到第一個錯誤欄、不清空已填內容。

## Cross-Story Dependencies

- Story 2.3 建立 `GET /members/me`，頁首會員資訊與 QR 頁共用；個人頁的改密碼沿用 Story 2.2 端點。
- Story 2.4、2.5 的重設密碼／員工密碼變更須一併更新 `password_changed_at`（Story 2.2 引入）。
