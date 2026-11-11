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
