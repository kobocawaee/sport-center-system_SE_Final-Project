# 延後處理事項

## Story 1.3 走查（2026-11-11）

- **`check:api` 對尚未 `git add` 的新產生檔不會失敗**：比對對象為工作樹與 index，新檔未加入 index 時 `git diff --exit-code -- src/api` 不會偵測到。
  目前以 README 註明「需先 `git add` 新檔」處理；若要根治，可改為比對 `git status --porcelain -- src/api`，或在 CI 以乾淨 checkout 執行。
  延後原因：`src/api/` 已提交，僅「新增檔案」時才受影響，風險低；待 CI 建立（或 `src/api/` 拆成多檔）時再處理。

## Story 1.6 審查（2026-11-11）

- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: 會員 email 登入比對區分大小寫，唯一約束亦然。
  evidence: `A@x.com` 與 `a@x.com` 可並存且互相登入不了；Story 2.1 註冊時須正規化為小寫（或改 lower(email) 唯一索引）。
- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: demo 等非 production 環境未設 SECRET_KEY 時使用公開開發金鑰，可偽造 sys_admin token。
  evidence: `auth._secret` 只對 production 擋；對外展示的 demo 部署應設 SECRET_KEY，或改為任何非 dev/test 環境都要求金鑰。
- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: 登入無限速／鎖定；token 無伺服器端撤銷（登出與改密碼後舊 token 8 小時內仍有效）。
  evidence: 無失敗計數與 token 版本欄位；Story 2.2（登入／改密碼）應補 `password_changed_at` 檢查與限速。
- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: `member_no_seq` 超過 999999 會違反 CHECK；前端 `/auth/me` 遇 5xx 會被當成未登入；`RequireAuth`／`Can` 尚無路由使用與元件測試。
  evidence: 專案規模不會觸及 6 位數上限；首個受保護路由出現時（Epic 2）補元件測試並區分錯誤與未登入。

## Story 1.8 走查（2026-11-11）

- source_spec: `spec-1-8-cli-create-admin-與-seed-demo.md`
  summary: **Story 2.1 開工前必讀**：重用 `validate_password` 時須補上密碼長度上限（例如 128 碼），避免超長密碼讓 argon2 雜湊耗費過多運算資源（DoS 風險）。
  evidence: `backend/app/platform/password_policy.py:7` 只檢查最小長度（≥8）、無上限；`POST /api/v1/members` 為訪客可呼叫的公開端點。上限應加在 `validate_password`（超長拋 `ValueError`，對應 `WEAK_PASSWORD` 422），並補單元測試；Story 2.2 改密碼端點同樣會呼叫它，故一併受益。`create-admin` 亦共用，不需另外處理。

## Story 1.6 走查（2026-11-11）

- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: Story 3.3 的 `GET /api/v1/payments` 需同時服務會員（`view_own_payments`）與工作人員／營運主管（`view_all_payments`），但 `require()` 一次只收一個權限鍵；須在 Story 3.3 開工前決定用 `require_any`，或只要求登入、改在 Service 層依角色分流。
  evidence: `permissions.py:68` 的 `require(permission)` 為單鍵；走查時決定本 Story 先不做 `require_any`。選 Service 層分流時要自行檢查權限並對無權者回 403，不能漏掉。
- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: 本人檢查只涵蓋會員；FR 1.7「自己的課表、報名名單、點名」的教練本人檢查尚無輔助。
  evidence: `ownership.py:6` 的 `ensure_self` 對員工一律回 404，教練不能用；Epic 7 實作課程相關端點時須補教練版本人檢查（例如 `ensure_own_course`）。
- source_spec: `spec-1-6-認證與權限骨架.md`
  summary: 「權限表只出現在 `permissions.py`」的守門測試防護力弱。
  evidence: `test_permissions.py:40` 只檢查同一檔案是否同時含 `front_desk` 與 `manage_venue`；他處另寫權限表只要不同時含這兩個字串就繞得過。規格要求以 grep 斷言，故依規格實作；若要加強可改為檢查 `frozenset({` 與角色常數同時出現，或以 AST 掃描。

## Story 2.1 實作（2026-11-12）

- 處理結果（來自 Story 1.6、1.8 的兩項遺留）：
  - Email 正規化：已處理。註冊時 `strip().lower()`，`uq_member_email` 即可擋住大小寫重複（未改為 `lower(email)` 索引）。
  - 密碼長度上限：已處理。`validate_password` 加上 128 碼上限（`password_policy.py`），Story 2.2 改密碼與 `create-admin` 共用，自動受益。
- source_spec: `spec-2-1-會員線上註冊.md`
  summary: **Story 2.2 開工前必讀**：會員登入仍以原樣 Email 比對，使用者輸入 `A@X.com` 會登入失敗（註冊後存的是小寫）。
  evidence: `auth.py` 的 `member_login` 用 `member_t.c.email == body.email`；Epic 1 檔案，本 Story 未改。Story 2.2 須在登入端點對 `body.email` 做 `strip().lower()`。註冊頁註冊成功後的自動登入已先用小寫 Email，不受影響。
- source_spec: `spec-2-1-會員線上註冊.md`
  summary: 生日未檢查是否為未來日期或不合理的過去日期。
  evidence: AC 只要求必填；`birth_date` 為 `date` 型別，格式錯誤會回 400。若要擋，需經 `Clock` 比對今天。

## Deferred from: code review of spec-2-1-會員線上註冊 (2026-11-12)

- 公開註冊端點 `POST /api/v1/members` 無節流／驗證碼，每個有效請求都跑 argon2，且 `EMAIL_TAKEN` 可探測 Email 是否已註冊（規格要求回此錯誤）。嚴重度暫標中（未驗證）；需另訂防濫用策略。
