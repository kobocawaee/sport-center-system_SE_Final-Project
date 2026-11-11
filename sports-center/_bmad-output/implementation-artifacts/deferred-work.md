# 延後處理事項

## Story 1.3 走查（2026-11-11）

- **`check:api` 對尚未 `git add` 的新產生檔不會失敗**：比對對象為工作樹與 index，新檔未加入 index 時 `git diff --exit-code -- src/api` 不會偵測到。
  目前以 README 註明「需先 `git add` 新檔」處理；若要根治，可改為比對 `git status --porcelain -- src/api`，或在 CI 以乾淨 checkout 執行。
  延後原因：`src/api/` 已提交，僅「新增檔案」時才受影響，風險低；待 CI 建立（或 `src/api/` 拆成多檔）時再處理。
