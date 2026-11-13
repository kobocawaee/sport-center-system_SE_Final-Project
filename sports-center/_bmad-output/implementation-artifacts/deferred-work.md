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
- （Story 2.5 審查合併）同一套防濫用策略也要涵蓋 Story 2.5 的工作人員端點：`GET /members?q=` 可用短關鍵字（如 `0`）反覆撈會員清單（每次最多 20 筆）、`POST /members/{id}/reset-password` 與代註冊 `POST /members` 沒有頻率限制；兩位櫃台同時重設同一會員時，先顯示的密碼會立刻失效。嚴重度暫標中（未驗證）。

## Story 2.2 實作（2026-11-12）

- 處理結果（deferred-work 三項）：
  - 登入 Email 大小寫：已處理。`member_login` 對 `body.email` 做 `strip().lower()` 再比對。
  - 改密碼後舊 token 失效：已處理。`member`、`staff` 加 `password_changed_at`（migration 0003），token 帶簽發時間 `a`（微秒），簽發早於它即失效；改密碼成功後換發本次 session 的新 token。
  - 登入限速：已處理（方案 A）。新表 `login_throttle`，以（端點，正規化帳號）計數，連續失敗 5 次鎖 15 分鐘，429 `TOO_MANY_ATTEMPTS`，`details.retry_after_minutes` 與 `Retry-After` 標頭。已知限制：他人可故意輸錯鎖住別人帳號（無 IP 限制）；demo 輸錯 5 次會被鎖（可用 ClockPanel 快轉或清空 `login_throttle`）。
- source_spec: `spec-2-2-登入-登出與修改密碼.md`
  summary: **Story 2.3 接上頁首會員資訊**：登入後另查 `GET /members/me`（TanStack Query 快取，頁首與 QR 頁共用，G-12）。
  evidence: 本張不建立也不呼叫 `GET /members/me`，頁首目前只顯示「已登入：會員／員工（角色）」。
- source_spec: `spec-2-2-登入-登出與修改密碼.md`
  summary: **epics 2.2 AC 的 `member_no` 待更正**：epics.md Story 2.2 第一條 AC 寫 `GET /auth/me` 回 `{kind:"member", id, member_no}`，應以 G-12 為準（`/auth/me` 不含 `member_no`，由 `GET /members/me` 提供）。
  evidence: UX 同步（`epics-sync-list.md` E-1）時漏改此條；本張依指示不改 epics.md，`/auth/me` 維持 `{kind, id, role, permissions}`。
- source_spec: `spec-2-2-登入-登出與修改密碼.md`
  summary: Story 2.4（員工密碼）、2.5（代註冊／重設會員密碼）任何改寫 `password_hash` 的路徑都須同時寫 `password_changed_at`。
  evidence: 否則舊 token 在重設密碼後仍有效。可重用 `identity/repository.set_password`。
- source_spec: `spec-2-2-登入-登出與修改密碼.md`
  summary: `change-password` 的舊密碼錯誤尚無限速；`login_throttle` 過期列沒有清理。
  evidence: 被竊取的 session 可無限次猜舊密碼（argon2 僅減緩）；`login_throttle` 只在該帳號成功登入時刪列，失敗後不再登入的列會留存（數量受帳號字串數量限制）。
- source_spec: `spec-2-2-登入-登出與修改密碼.md`
  summary: 登入後導向各角色首頁尚未實作，目前一律導到 `/`（或登入前的來源頁）。
  evidence: EXPERIENCE 要求依角色導向各自首頁與選單，但各角色首頁路由要到後續 Story 才存在。

## Deferred from: code review of spec-2-2-登入-登出與修改密碼 (2026-11-12)

- `login_throttle` 可被刻意灌入大量隨機帳號字串的列（嚴重度未驗證，約 medium）；現有條目只記過期列未清理。需決定清理機制（排程，或寫入時順便刪除過期列）。
- 測試缺口（low）：`App` 層 `/change-password` 的 `RequireAuth` 與「改密碼」連結；舊格式（無 `a`）token 改密碼後的整合測試；`ChangePasswordPage` 伺服器端 `WEAK_PASSWORD`／`TOO_MANY_ATTEMPTS`／一般錯誤分支；員工鎖定到期。

## Story 2.3 實作（2026-11-12）

- source_spec: `spec-2-3-個人資料與會員-qr-code.md`
  summary: **Story 2.6 在 `GET /members/me` 與個人頁加入最近一筆身分別申請的狀態與駁回原因**。
  evidence: `category_application` 表在 Story 2.6 才建立，本張 `GET /members/me` 只回目前的 `category`（epics 2.3「分工」所列的申請狀態欄位延後）；個人頁「身分別」區塊目前只顯示身分別徽章，2.6 補申請入口與狀態。
- source_spec: `spec-2-3-個人資料與會員-qr-code.md`
  summary: 個人頁的「違規點數與停權結束日」區塊屬 Epic 7，本張未顯示。
  evidence: UX 個人頁（`EXPERIENCE.md`、`mock-member-qr-mobile`）含違規點數與停權欄；Epic 7 建立違規資料後再補到個人頁。
- source_spec: `spec-2-3-個人資料與會員-qr-code.md`
  summary: 會員頁首目前只有「會員名稱（member_no）、我的 QR、改密碼、登出」文字連結，底部分頁與「更多」選單等 UX 版面待各功能頁完成後補。
  evidence: 依指示只放已存在的功能；首頁、預約、我的紀錄等頁面尚未建立。
- source_spec: `spec-2-3-個人資料與會員-qr-code.md`
  summary: `PATCH /members/me` 對本文中其他未知欄位直接忽略（不回 400）。
  evidence: `MemberUpdate` 以 before 驗證器攔下 `name`／`birth_date`／`birthday`（422 `FIELD_NOT_EDITABLE`），其他未知欄位由 pydantic 預設忽略；若要嚴格拒絕未知欄位需另訂規則。

## Deferred from: code review of spec-2-3-個人資料與會員-qr-code (2026-11-12)

- 測試缺口（low）：`App` 層 `/m/profile` 的 `RequireAuth`（訪客導向 `/login`、員工顯示無權限）沒有測試；與 Story 2.2 記錄的 `/change-password` 守衛測試缺口同類，建議一起補。後端 401／403 已有整合測試。
- `PATCH /members/me` 修改 Email（即登入帳號）不需重新輸入目前密碼，也不通知舊 Email（嚴重度約 low）。目前沒有以 Email 重設密碼的流程，被盜 session 仍須知道密碼才能完整接管；需決定是否改為要求目前密碼或加驗證信（Story 2.5 或之後）。

## Story 2.4 實作（2026-11-13）

- source_spec: `spec-2-4-員工帳號管理.md`
  summary: Story 2.1～2.3 既有頁面（註冊、登入、個人頁、改密碼）改用 shadcn 元件與 Tailwind，並移除 `layout.css` 手寫樣式。
  evidence: 本張導入 Tailwind 4＋shadcn/ui，但只用於員工新畫面；既有頁面不改寫。為保持既有頁面外觀不變，未載入 Tailwind preflight，且把 `layout.css` 放進最低優先的 `legacy` layer（`src/index.css`）；遷移完成後可改載入 preflight、移除 `legacy` layer 與 `layout.css`，並把 `components/ui/*` 內為了沒有 preflight 而補的重置（按鈕邊框、表格 collapse）一併檢視。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: 員工密碼重設尚無入口：員工忘記密碼，或要換掉被盜用的帳號密碼時，目前沒有任何路徑（只能自己改密碼）。
  evidence: 本張依指示不做；若之後要做，改寫 `password_hash` 的路徑須同時寫 `password_changed_at`（可重用 `identity/repository.set_password`），並決定是由 `PATCH /staff/{id}` 還是 `POST /staff/{id}/reset-password` 提供。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: 員工殼只有「員工帳號」與帳號選單；在場人數、其他角色的側欄項目與落地頁待各功能 Story 補，補一項就在 `StaffShell.tsx` 加一個 `Can`；員工頁路由前綴一律 `/s/<頁名>`。
  evidence: EXPERIENCE.md 角色與選單矩陣；其他角色登入後仍導向 `/`（已記於 Story 2.2 的「登入後導向」條目）。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: 員工清單無分頁與搜尋；停用員工後 token 以 `password_changed_at` 撤銷（沿用既有機制），因此「密碼變更時間」欄同時代表「最近一次 session 撤銷時間」。
  evidence: 員工人數預期很少；若之後要區分「改密碼」與「停用撤銷」，需另加欄位（例如 `sessions_revoked_at`）並改 `auth.py` 的比對。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: 低嚴重度小項：帳號選單用 Esc 關閉後焦點未回到「帳號」按鈕；停用對話關閉動畫期間內文的姓名與帳號會先消失；`/s/staff` 的 `RequireAuth` 在 App 層只測了無權限與訪客，未測載入中。
  evidence: 自行檢視（無子代理）；皆不影響功能。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: dev 環境的 web 容器在 Windows bind mount 下，vite 對新增或修改檔案常不重新載入（需 `docker compose restart web`），手動確認畫面前要先重啟。
  evidence: 本張手動截圖時，修改 `StaffShell.tsx`、設定檔後畫面沒變，重啟 web 後才更新；與程式無關，屬開發環境。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: 既有的 demo 資料庫不會因 `seed.py` 改名而更新：已存在的 `demo_front_desk` 姓名仍是「示範櫃台」。
  evidence: seed 以帳號判斷是否已存在，已存在即略過；要看到「示範工作人員」須重建資料庫，或在員工帳號頁手動編輯姓名。
- source_spec: `spec-2-4-員工帳號管理.md`
  summary: 前端的帳號、姓名、電話驗證規則（`staffRules.ts`）是後端規則的手寫副本，且與 Python 略有差異（`s` 涵蓋的空白字元、未擋 NUL 字元），也沒有測試保證兩邊一致。
  evidence: Story 2.4 審查；之後既有頁面（註冊、個人頁）改用 shadcn 時，一併決定是否由後端錯誤訊息為準、或抽出共用規則並加對照測試。

## Deferred from: code review of spec-2-5-工作人員代註冊與會員資料維護 (2026-11-13)

- 新增的工作人員端點（代註冊 `POST /members`、`PATCH /members/{id}`、`POST /members/{id}/reset-password`）沒有稽核紀錄（誰在何時對哪位會員做了什麼）：重設密碼會回傳憑證，PATCH 會改身分資料。嚴重度暫標中（未驗證）；要先確認 epics／NFR 是否要求稽核，再決定是新增稽核表還是結構化日誌（不得記密碼）。
- 頻率限制已併入上方「公開註冊端點無節流」條目（Story 2.1 審查），不另立。

## Story 2.5 實作（2026-11-13）

- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: **各 Story 實作時，在會員查詢卡片加入對應操作按鈕**：Story 5.4「售票」（`sell_ticket`）、Story 6.3「代辦退費」（`refund_ticket_for_member`，列在有效票券各列尾）、Story 7.3「違規撤銷」（`revoke_violation`）、Story 6.2「代取消預約」（`cancel_reservation_for_member`，展開鈕，需先建 `GET /counter/members/{member_no}/reservations`）；各按鈕只為有對應權限鍵者顯示。
  evidence: 本張只做卡片（基本資料、身分別）與「編輯」「重設密碼」；EXPERIENCE.md「會員卡片」規定的四個操作與端點分屬 Epic 5、6、7，尚不存在。卡片元件在 `frontend/src/features/members/MemberCard.tsx`，按鈕區已預留，加入時用 `can(me, <權限鍵>)` 判斷；同頁多顆同名按鈕須有可區分的 `aria-label`。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 會員卡片的「有效票券」（Story 5.10）、「違規點數與停權結束日」（Epic 7）區塊，以及 `GET /members` 回應追加有效會員票券（epics 2.5／5.10 AC），尚未做。
  evidence: 票券與違規資料表要到 Epic 5、7 才建立；`GET /members` 目前回 `MemberOut`（不含票券）。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 代註冊完成後是否自動帶回售票模式並預填新會員，未規定；目前只顯示初始密碼，完成後在結果區顯示新會員卡片。
  evidence: EXPERIENCE.md Flow 9 第 549 行；Story 5.4 開工時一併決定。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: `GET /members?q=` 固定最多 20 筆、無分頁與總筆數；前端以「回傳筆數＝20」判斷是否提示縮小條件（`memberApi.SEARCH_LIMIT` 為後端 `SEARCH_LIMIT` 的手寫副本）。電話只在 `q` 全為數字、`+`、`-` 時才比對，且為部分比對（不是完全比對）。
  evidence: 會員數量預期不大；若之後需要分頁，改回傳 `{items, total}` 並同步前端。電話部分比對可能讓過短的數字（如 `09`）列出大量會員，目前靠 20 筆上限控制。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 重設會員密碼不會清除該會員的登入限速（`login_throttle`）：被鎖定的會員重設後仍須等鎖定到期才能用新密碼登入。
  evidence: `reset_member_password` 只經 `set_password` 寫 `password_hash` 與 `password_changed_at`；限速鍵為（端點，正規化 Email），要清除需在 identity 內呼叫 `login_throttle`（Epic 1 的 platform 模組，本張不動）。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 工作人員（`front_desk`）登入後仍導向 `/`，不是 `/s/members`；員工殼側欄只有「會員查詢」「員工帳號」兩項。
  evidence: `features/auth/landing.ts` 依權限鍵 `manage_staff` 導向，本張規格指定不改；櫃台工作台（Epic 5）建立後再決定工作人員的落地頁。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 代註冊／編輯表單的驗證規則（`memberRules.ts`）又是後端規則的手寫副本，與 `staffRules.ts`、`registerForm.ts`、`profileForm.ts` 並列四份，沒有對照測試。
  evidence: 延續 Story 2.4 的同類條目；既有頁面改用 shadcn 時一併抽出共用規則。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 本張前端沒有做瀏覽器手動／截圖確認（員工殼新增「會員查詢」、會員查詢頁、代註冊 Dialog、初始密碼 AlertDialog 在 1280px 與 390px 的版面）；只有 jsdom 元件測試。
  evidence: 在 Windows bind mount 下 dev 的 vite 對新檔不一定重新載入（見 Story 2.4 條目），需 `docker compose restart web` 後人工看一次；新增的 `components/ui/dialog.tsx`、`checkbox.tsx` 為手寫（未跑 shadcn CLI）。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: **Story 2.7 要寫 `reject_reason`／`reviewer_id`／`reviewed_at` 並提供待審清單、審核端點**；本張 `GET /members/me` 的 `latest_application.reject_reason` 一律為 null，個人頁已備好駁回原因顯示。
  evidence: epics 2.6 與使用者指示的範圍切分；`category_application` 已有這三個欄位與 `status` 的 `approved／rejected` 檢查約束，2.7 不需再改表。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 證明文件只增不刪：被駁回、被取代的申請其檔案仍留在 `storage/certificates/`，沒有清理或保存期限政策；另外「寫檔後、commit 前」行程被強制終止（kill -9、容器被停）時會留下孤兒檔，沒有掃描清理工作。
  evidence: 本張只在例外（資料庫失敗、並行衝突）時補償刪檔；行程崩潰無法在同一個請求內補償，需另有排程（Epic 1 的 tick 骨架）比對資料庫與檔案目錄。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 上傳進度條是不定量的（`<progress>` 無 value），沒有百分比。
  evidence: 前端以 `fetch` 送 multipart，瀏覽器 fetch 沒有上傳進度事件；要百分比需改 XMLHttpRequest。EXPERIENCE.md 只要求「上傳中…」與 `role="progressbar"`，故本張不做。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 上傳的整份請求（最多約 5 MB）會先由 Starlette 的 multipart 解析器暫存（記憶體／暫存檔）再檢查檔案大小，並把檔案全讀進記憶體再寫檔；本張以「本文超過 5 MB＋64 KB 即停止讀取」限制風險，但沒有限制同時上傳的並行數量或反向代理層的本文上限。
  evidence: 單機展示規模不成問題；若上線需在反向代理（nginx）設 `client_max_body_size` 並限制並行上傳。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 證明文件只有 `front_desk`（`review_category`）能下載；`sys_admin` 得 403，系統管理員無法協助查看證明文件。
  evidence: 依使用者指示只用 permissions.py 既有的 `review_category` 鍵；若需要 sys_admin 查看，須先問人新增或調整權限鍵。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 本張前端沒有做瀏覽器手動確認（個人頁「身分別與申請」區塊在 1280px 與 390px 的版面、實際選檔上傳）；只有 jsdom 元件測試。另外舊的「會員狀態」資訊卡已併入新區塊，`.info-card` 樣式現已無使用處。
  evidence: 同 Story 2.5 的手動確認條目；`layout.css` 的 `.info-card` 可在下次整理樣式時移除。

## Deferred from: code review of spec-2-6-申請身分別與上傳證明文件.md (2026-11-13)

- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 證明文件下載回應（`FileResponse`）沒有 `Content-Disposition` 與 `Content-Security-Policy: sandbox`；PDF 會 inline 開在同源。
  evidence: 目前有 `X-Content-Type-Options: nosniff`，Content-Type 依儲存時驗證過的副檔名決定，不會被當 HTML 執行。Story 2.7 做審核畫面時決定用 `attachment` 或 inline 預覽（預覽則加 CSP sandbox）。
