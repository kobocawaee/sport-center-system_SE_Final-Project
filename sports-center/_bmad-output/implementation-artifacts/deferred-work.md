# 延後處理事項

## Deferred from: code review of spec-5-10-查詢會員票券與入場紀錄 (2026-11-16)

- `MyTicketsTab` 的 UNAUTHENTICATED 自動登出（`useEffect` 呼叫 `logout`）沒有前端測試。行為沿用既有分頁範本，風險低。補測試時順便確認 `MemberTicketsSection` 是否也要在 session 失效時處理。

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
  summary: 【Story 8.7 已處理（2026-11-19）：`platform/ownership.py` 新增 `ensure_own_session`，非本人授課或不存在一律 404，見 `test_coach_roster.py`】本人檢查只涵蓋會員；FR 1.7「自己的課表、報名名單、點名」的教練本人檢查尚無輔助。
  evidence: `ownership.py:6` 的 `ensure_self` 對員工一律回 404，教練不能用；Story 8.7 實作課程相關端點時須補教練版本人檢查（例如 `ensure_own_course`）。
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
  summary: 會員頁首目前只有「會員名稱（member_no）、我的 QR、改密碼、登出」文字連結，底部分頁與「更多」選單等 UX 版面待各功能頁完成後補。**已排入 Story 2.10。**
  evidence: 依指示只放已存在的功能；首頁、預約、我的紀錄等頁面尚未建立。
- source_spec: `spec-2-3-個人資料與會員-qr-code.md`
  summary: `PATCH /members/me` 對本文中其他未知欄位直接忽略（不回 400）。
  evidence: `MemberUpdate` 以 before 驗證器攔下 `name`／`birth_date`／`birthday`（422 `FIELD_NOT_EDITABLE`），其他未知欄位由 pydantic 預設忽略；若要嚴格拒絕未知欄位需另訂規則。

## Deferred from: code review of spec-2-3-個人資料與會員-qr-code (2026-11-12)

- 測試缺口（low）：`App` 層 `/m/profile` 的 `RequireAuth`（訪客導向 `/login`、員工顯示無權限）沒有測試；與 Story 2.2 記錄的 `/change-password` 守衛測試缺口同類，建議一起補。後端 401／403 已有整合測試。
- `PATCH /members/me` 修改 Email（即登入帳號）不需重新輸入目前密碼，也不通知舊 Email（嚴重度約 low）。目前沒有以 Email 重設密碼的流程，被盜 session 仍須知道密碼才能完整接管；需決定是否改為要求目前密碼或加驗證信（Story 2.5 或之後）。

## Story 2.4 實作（2026-11-13）

- source_spec: `spec-2-4-員工帳號管理.md`
  summary: Story 2.1～2.3 既有頁面（註冊、登入、個人頁、改密碼）改用 shadcn 元件與 Tailwind，並移除 `layout.css` 手寫樣式。**已排入 Story 2.10**（preflight 與 `legacy` layer 一併處理）。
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
  summary: 【Story 7.3「違規撤銷」已處理（2026-11-17）：卡片有「違規撤銷」連結，帶 member_no 到 /s/violations】【Story 6.2「代取消預約」已處理（2026-11-16）；Story 6.3「代辦退費」已處理（2026-11-16）；7.3 見前】**各 Story 實作時，在會員查詢卡片加入對應操作按鈕**：Story 5.4「售票」（`sell_ticket`）、Story 6.3「代辦退費」（`refund_ticket_for_member`，列在有效票券各列尾）、Story 7.3「違規撤銷」（`revoke_violation`）、Story 6.2「代取消預約」（`cancel_reservation_for_member`，展開鈕，需先建 `GET /counter/members/{member_no}/reservations`）；各按鈕只為有對應權限鍵者顯示。
  evidence: 本張只做卡片（基本資料、身分別）與「編輯」「重設密碼」；EXPERIENCE.md「會員卡片」規定的四個操作與端點分屬 Epic 5、6、7，尚不存在。卡片元件在 `frontend/src/features/members/MemberCard.tsx`，按鈕區已預留，加入時用 `can(me, <權限鍵>)` 判斷；同頁多顆同名按鈕須有可區分的 `aria-label`。
- source_spec: `spec-2-5-工作人員代註冊與會員資料維護.md`
  summary: 【有效票券已處理（Story 5.10，2026-11-15）：卡片以 `GET /counter/members/{member_no}/tickets` 取得，刻意不追加到 `GET /members`（避免 identity → access 循環引用，Epic 6.3 可重用）；「違規點數與停權結束日」（Epic 7）區塊仍待做】會員卡片的「有效票券」（Story 5.10）、「違規點數與停權結束日」（Epic 7）區塊，以及 `GET /members` 回應追加有效會員票券（epics 2.5／5.10 AC）。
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
  summary: 證明文件只有 `front_desk`（`review_category`）能下載；`sys_admin` 得 403，系統管理員無法協助查看證明文件。**【依 2.7 AC 維持現狀（2026-11-13）】**
  evidence: 依使用者指示只用 permissions.py 既有的 `review_category` 鍵；Story 2.7 AC 規定系統管理員呼叫審核端點一律拒絕，故下載與審核端點對 sys_admin 皆維持 403（`test_sys_admin不能下載證明文件_維持403`、`test_權限_訪客401_其他角色403_不回資料`）。若日後需要 sys_admin 查看，須先問人新增或調整權限鍵。
- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: 本張前端沒有做瀏覽器手動確認（個人頁「身分別與申請」區塊在 1280px 與 390px 的版面、實際選檔上傳）；只有 jsdom 元件測試。另外舊的「會員狀態」資訊卡已併入新區塊，`.info-card` 樣式現已無使用處。
  evidence: 同 Story 2.5 的手動確認條目；`layout.css` 的 `.info-card` 可在下次整理樣式時移除。

## Deferred from: code review of spec-2-6-申請身分別與上傳證明文件.md (2026-11-13)

- source_spec: `spec-2-6-申請身分別與上傳證明文件.md`
  summary: **【D1 已處理（Story 2.7，2026-11-13）】** 證明文件下載回應沒有 `Content-Disposition` 與 `Content-Security-Policy: sandbox`；PDF 會 inline 開在同源。
  evidence: 決定：維持 inline（EXPERIENCE.md 第 325 行：圖片內嵌預覽、PDF 新分頁），不改 attachment。標頭改為 `Cache-Control: no-store`、`X-Content-Type-Options: nosniff`、`Content-Disposition: inline`、`Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Cross-Origin-Resource-Policy: same-origin`。以真實 Chrome 157（puppeteer 驅動、非 headless，經 vite 5173 與直連 8000 兩種來源）確認：PDF 新分頁能開（Chrome PDF 檢視器載入並顯示內容）、圖片能內嵌（`<img>` naturalWidth 240）。**刻意不加 `CSP: sandbox`**：本機 Chrome 157 實測 sandbox 也打得開 PDF，但它對 inline PDF 的相容性在各瀏覽器與版本間歷史上不一致（Chrome 曾因它擋下內建 PDF 檢視器），而 Content-Type 已依驗證過的副檔名決定且有 nosniff，不會被當 HTML 執行，收益小於風險。Firefox、Safari、Edge 未實測。標頭由 `test_證明文件下載_inline加安全標頭` 守住。

## Story 2.7 實作（2026-11-13）

- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: **epics 2.7 與資料庫代碼不一致待更正**：epics.md Story 2.7 寫 `disability`，實際（`member.category`、`category_application`、Story 2.6）一律為 `disabled`；`category_discount` 預設資料用 `disabled`。
  evidence: 依指示以資料庫現有值為準；本張不改 epics.md。Epic 3、4 呼叫 `get_discount_rate` 時請傳 `disabled`。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: 待審清單回應多了規格未列的 `document_type`（`pdf`｜`image`），由 `document_path` 副檔名推得，供前端決定「內嵌預覽」或「新分頁開啟」。
  evidence: 前端不能在不下載的情況下得知檔案型別；未回傳 `document_path`（不外洩儲存路徑）。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: `get_discount_rate` 的測試需要資料庫，放在 `tests/integration/test_discount_rate.py`（不是 `tests/unit/`，專案的 unit 不連資料庫）；`tests/conftest.py` 的 `KEEP_TABLES` 加入 `category_discount`（Epic 1 的測試檔），否則並行測試的清表會洗掉預設折扣。
  evidence: 之後新增由 migration 植入預設資料的表，也須加進 `KEEP_TABLES`。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: 「身分別審核」頁只有待審清單：沒有「已審核紀錄」檢視、沒有分頁；`GET /category-applications` 只支援 `status=pending`（其他值回 400）。
  evidence: 規格只要求待審清單；`reviewer_id`、`reviewed_at` 已寫入但尚無畫面可查（NFR-8 的查閱介面屬 Epic 9）。待審筆數預期很少。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: 工作人員審核端點沒有稽核紀錄之外的節流，也沒有限制駁回原因的內容（僅 ≤500 字、不含 NUL）。
  evidence: 併入 Story 2.5 條目「工作人員端點稽核與頻率限制」。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: 前端駁回原因上限 500 字（`maxLength`）是後端 `ApplicationReview.reason` 的手寫副本；審核頁的 jsdom 測試之外，瀏覽器手動確認只用 Chrome 157 在 1280px 寬做過（員工殼、清單、圖片預覽、PDF 新分頁、駁回空白與通過對話、會員個人頁駁回原因），390px 手機版面與鍵盤操作未做。
  evidence: 手動確認以 puppeteer-core 驅動本機 Chrome 完成（腳本在暫存目錄，未納入專案）。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: dev 資料庫中 id=1 的申請（Story 2.6 手動測試留下）其證明文件是無效 PDF（只有檔頭的殘缺檔），Chrome 會顯示「無法載入 PDF 文件」，這是資料問題、不是標頭或程式問題；本次手動確認另留下 `Browser Test 1～3`（brow1～3@example.com，密碼 Abc12345）三位會員與其申請／檔案（`storage/certificates/`，已被 .gitignore），並執行過 `seed-demo`。
  evidence: 需要乾淨資料時重建資料庫或手動刪除這些列；不影響測試（測試使用 `sports_test` 與暫存儲存目錄）。
- source_spec: `spec-2-7-工作人員審核身分別.md`
  summary: 本次未啟動 code-review 的獨立子代理（Blind／Edge Case／Verification Gap 三層），改由實作者自行檢視 diff；建議之後另開 session 跑 `/code-review`。
  evidence: 工作階段指引不允許自行派生子代理；自行檢視未發現未處理的問題。
- source_spec: `spec-2-9-站內通知.md`
  summary: 【Story 7.3 已處理（2026-11-17）：違規分頁為 /m/records?tab=violations，violation_recorded、suspension_started 已改指向並加入 AVAILABLE_TARGETS；剩 4.10 已完成、8.9 課程報名待做】各 Story 建立「我的紀錄」分頁後，把對應 `event_type` 改為可點擊：Story 4.10（場地預約）→ `reservation_venue_closed`；Story 8.9（課程報名）→ `waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`；Story 7.x（違規）→ `violation_recorded`、`suspension_started`。做法：把該分頁的實際路徑加進 `frontend/src/features/notifications/notificationTargets.ts` 的 `AVAILABLE_TARGETS`，並視實際路由調整 `NOTIFICATION_TARGETS` 的暫定路徑（`/m/records/enrollments`、`/m/records/reservations`、`/m/records/violations`；EXPERIENCE.md 只定到 `/m/records`）。
  evidence: 本張時「我的紀錄」尚未建立，所有通知一律純文字。`NotificationsPage.test.tsx` 的「目前沒有任何目標頁已建立」測試會在加入路徑時失敗，屆時一併更新。
- source_spec: `spec-2-9-站內通知.md`
  summary: `GET /notifications/me` 暫回最新 200 則、不分頁；前端也沒有「載入更多」。
  evidence: 規格未要求分頁；示範與期末情境通知量很小。若之後需要，加 `before`／`limit` 參數並重新 `gen:api`。
- source_spec: `spec-2-9-站內通知.md`
  summary: 各觸發通知的 Story（6.4、7.1、7.2、8.2、8.4、8.6）須依 spec 2-9 `## Design Notes` 的 payload 欄位表呼叫 `Notifier.notify`（時間傳 aware `datetime`、日期傳 `date`）；欄位缺漏或型別不符會拋 `ValueError`（會使該交易回滾）。`notify` 是同步丟錯，呼叫端不要吞掉。
  evidence: 內文由 `NotificationService` 依 payload 產生，欄位定義是跨 Story 的契約；修改文字模板只影響之後的通知。
- source_spec: `spec-2-9-站內通知.md`
  summary: 測試 fixture 以 conftest 自動還原 `NoopNotifier`；因此後續 Story 的整合測試若要驗證「通知有寫入」，須在測試內 `register_notifier(NotificationService())`（參考 `tests/integration/test_notification.py` 的 `env`），否則 `uow.notifier.notify` 是 no-op。
  evidence: `create_app()` 於每次建立 app 時註冊全域通知器；為避免測試互相影響，每個測試前後都重置。
- source_spec: `spec-2-9-站內通知.md`
  summary: 示範通知因經 `notify` 寫入，`created_at` 都是 seed 當下（同一時間），列表靠 id 由大到小排序；其中「違規」「停權」兩則為隨附的示範文字，不代表示範會員實際被記點或停權。
  evidence: AD-1 要求 `notification` 只由 identity 寫入，seed 不能自行 INSERT。
- source_spec: `spec-2-9-站內通知.md`
  summary: 【已處理】原先記載：本次沒有啟動 code-review 的獨立子代理，改由實作者自行檢視 diff；`tests/concurrency/test_staff_last_admin_race.py::…[body0]` 曾失敗一次，疑為既有的不穩定測試。
  evidence: 已處理。(1) code-review 已於 2026-11-13 以四層獨立審查補跑，結果見 spec-2-9 的 `## Review Findings`。(2) 不穩定測試的原因是一方先把另一方停用或降級後，另一方的請求在身分檢查就回 401／403，而不是 `LAST_ADMIN`（422）；結果仍安全（剩一位啟用中的管理員），只是測試預期過嚴。已在 Story 2.9 修正測試預期：輸的一方接受 401／403／422（422 時 code 須為 `LAST_ADMIN`），並確認最後啟用中的 sys_admin 恰為 1；重跑 20 次穩定。
- source_spec: `spec-2-9-站內通知.md`
  summary: 【已處理（Story 7.2，2026-11-17）：決定停權中仍可讀 `GET /notifications/me`，不擋；`test_suspension.py::test_D4_停權中仍可讀站內通知_且看得到suspension_started` 已補測試】給 Epic 7 的提醒：停權只限制預約與報名（B 文件 L1411），停權中的會員必須仍能讀 `GET /notifications/me`（也要能看到 `suspension_started` 通知）。Epic 7 實作停權檢查時不可擋住此端點，並補測試。會員沒有「停用」狀態（FR 1.8），只需考慮停權。
  evidence: code review 提出「停用／停權會員是否仍能讀通知」；本張端點只檢查會員身分，未檢查停權，現況符合上述要求。
- source_spec: `spec-2-9-站內通知.md`
  summary: `NotificationService.notify` 不檢查 `member_id` 是否存在，不存在時只會在 FK 處拋 `IntegrityError`，離呼叫端較遠。觸發通知的 Story（6.4、7.x、8.x）接線時自行確保會員存在，或屆時包成較清楚的錯誤（2026-11-16 Story 7.1 備註：`record_violation` 呼叫端已先 `lock_member`，且 `violation.member_id` 有外鍵，不存在的會員會在違規插入處以 IntegrityError 重新拋出，已有測試）。
  evidence: code review（Blind Hunter、Edge Case Hunter）。
- source_spec: `spec-2-9-站內通知.md`
  summary: 內文模板的列舉（如 `violation_recorded` 的 reason、`reservation_venue_closed` 的 reason）是封閉的；Epic 7 或 Epic 6 若新增原因，須同步改 `notification_service.py` 的模板與測試，否則 `ValueError` 會使業務交易回滾。
  evidence: code review（Blind Hunter）；規格要求未登錄值拋錯，這是刻意的耦合。
- source_spec: `spec-2-9-站內通知.md`
  summary: 索引為 `(member_id, created_at)`，查詢排序為 `created_at DESC, id DESC`；資料量大時可改為含 `id DESC` 的索引。
  evidence: code review；期末情境通知量小，暫不處理。
- source_spec: `spec-2-9-站內通知.md`
  summary: `tests/unit/test_notification_guard.py` 只掃 `INSERT INTO notification` 字串，抓不到 Core `insert()`、ORM `session.add(Notification(...))` 或帶 schema 的寫法；AD-1（只有 identity 寫 `notification`）這部分靠人工審查。通知頁也沒有重試鈕，`logout()` 失敗時頁面只剩標題。
  evidence: code review（Edge Case Hunter、Blind Hunter），皆為 low。
- source_spec: `spec-2-10-會員端版型與既有頁面改用-shadcn.md`
  summary: 個人頁「申請身分別」仍用原生 `<select>`（以 Tailwind 套 44px、圓角 lg），沒有換成 shadcn `Select`（Radix）。換成 Radix Select 會改變既有測試的操作方式（`fireEvent.change`），超出「純樣式改寫」；需要時與測試一併調整，Portal 即吃會員主題。
  evidence: Story 2.10 實作；`CategoryApplication.test.tsx` 以原生 select 操作。
- source_spec: `spec-2-10-會員端版型與既有頁面改用-shadcn.md`
  summary: 登入頁的分頁籤用 shadcn Tabs（Radix），但保留原有同步的方向鍵／Home／End 處理（`preventDefault` 後 Radix 的非同步處理略過），因為 Radix 以 `setTimeout` 移焦點，會使既有測試的同步斷言失敗。改測試為 `waitFor` 後即可移除自訂 `onTabKey`。
  evidence: Story 2.10 實作；`LoginPage.test.tsx`「方向鍵可切換分頁」。
- source_spec: `spec-2-10-會員端版型與既有頁面改用-shadcn.md`
  summary: `layout.css` 已整檔刪除（沒有保留規則）。載入 preflight 後 `components/ui/button.tsx` 的 `border border-transparent` 仍需要（variant 以邊框色區分）；`table.tsx` 的 `border-collapse` 已與 preflight 重複但無害，保留 shadcn 原樣。字型改為 DESIGN.md 的 Noto Sans TC 優先，員工端字形因此略有不同（版面不變）。員工端三頁只驗了無資料／預設狀態的畫面，查詢結果卡片、審核清單有資料時的外觀未逐一目視。
  evidence: Story 2.10 步驟 5；前後截圖比對與 `scrollWidth` 量測。

- source_spec: `_bmad-output/implementation-artifacts/spec-3-1-付款帳本與-payablesource-協定.md`
  summary: Story 3.2 的 `POST /payments` 須處理 `uq_payment_member_key` 衝突（同會員同 Idempotency-Key）：回放第一次結果，而非讓 `pay` 的裸 IntegrityError 變 500；並驗證 key 非空且 ≤100 字元。
  evidence: 3.1 的 `pay` 只把 `uq_payment_source_payment` 轉成 `ALREADY_PAID`，其他唯一衝突仍拋 IntegrityError；Verification Gap／Edge Case／Blind Hunter 皆指出。

- source_spec: `_bmad-output/implementation-artifacts/spec-3-1-付款帳本與-payablesource-協定.md`
  summary: 已知限制：`payment` 只以 row-level trigger 擋 UPDATE／DELETE，`TRUNCATE payment` 不會觸發，決定不補 BEFORE TRUNCATE 的 statement-level trigger。
  evidence: NFR-6 與 Story 3.1 AC 只要求擋 UPDATE／DELETE；`tests/conftest.py` 清表用 `TRUNCATE … CASCADE`，補了會讓測試失敗；且 `TRUNCATE member CASCADE` 仍會連帶清掉 `payment`，繞過該 trigger。防護屬資料庫帳號權限層面，非本專案範圍。

- source_spec: `_bmad-output/implementation-artifacts/spec-3-1-付款帳本與-payablesource-協定.md`
  summary: Story 5.4（櫃台售票）與 Epic 4 的櫃台預約：呼叫 `payments.pay(method="counter")` 的路由必須自行 `require("sell_ticket")` 或對應的既有權限鍵。`pay` 內的 `payer.kind == "staff"` 只是備援，不是權限檢查，目前會放行教練與系統管理員。
  evidence: `backend/app/modules/payments/service.py:30` 只檢查 `kind`。決定 `pay` 內不用 `payer.role` 縮小範圍，以免在 `permissions.py` 之外另寫權限表（AGENTS.md）。目前沒有任何路由呼叫 `pay`，故尚無實際漏洞；風險在日後路由漏掉 `require`。Story 3.2 的 `POST /payments` 只服務會員的 `online_sim`，不會用到 counter。

- source_spec: `spec-3-2-模擬付款畫面-失敗與重複送出.md`
  summary: 「我的紀錄」（Epic 4）建立後，付款成功改為依來源類型導回對應分頁（預約→預約分頁、購票→票券分頁、報名→報名分頁）；目前只顯示成功結果與（站內相對路徑的）`return_to` 返回連結。`ALREADY_PAID` 的建議行「請到『我的紀錄』查看狀態」在該頁建立前是純文字。
  evidence: EXPERIENCE.md「模擬付款」；`PaymentPage.tsx`。
- source_spec: `spec-3-2-模擬付款畫面-失敗與重複送出.md`
  summary: 冪等回放的 `item_name` 靠重新呼叫來源的 `prepare` 取得（帳本沒有項目名稱欄位）；若真實來源在付款後 `prepare` 會拋 `DomainError`，回放的 `item_name` 會是空字串，金額仍取自帳本。接入 Story 4.x／5.x 的 PayableSource 時須確認 `prepare` 在已付款狀態下仍可唯讀呼叫，或改於帳本存名稱。
  evidence: `payments/service.py` 的 `_replay`。
- source_spec: `spec-3-2-模擬付款畫面-失敗與重複送出.md`
  summary: 舊的 payment 列（`request_hash` 為 NULL，0009 之前寫入）以同 key 重送時會回 `IDEMPOTENCY_KEY_REUSED`；目前沒有任何路由在 0009 前寫入過 payment，故無實際影響。`pay` 現把 `uq_payment_member_key` 衝突也轉為 `ALREADY_PAID`（原本只轉來源索引），由入口 Service 重查後決定回放或維持 `ALREADY_PAID`。
  evidence: `payments/service.py`。
- source_spec: `spec-3-2-模擬付款畫面-失敗與重複送出.md`
  summary: Epic 4／5／8 接入 PayableSource 時須約定 `prepare` 對已付款來源的行為：`pay_online` 在 `pay` 前先呼叫 `prepare`，若來源對已付款項目的 `prepare` 拋自己的 `DomainError`，新 key 重付會看到該錯誤而非 `ALREADY_PAID`；`outcome=failure` 也只呼叫 `prepare`，對已付款來源會回 `failed`（依 `prepare` 是否擋下而定）。建議來源的 `prepare` 對已付款狀態拋 `ALREADY_PAID`，並加契約測試。
  evidence: `payments/service.py` 的 `pay_online`；3.2 審查（Blind Hunter、Edge Case Hunter）。目前只有測試用 FakeSource，尚無實際影響。
- source_spec: `spec-3-3-付款紀錄查詢.md`
  summary: 【Story 8.9 已處理（2026-11-19）】【Story 7.3 已處理（2026-11-17）：「違規」分頁已加入 recordTabs.ts，分頁權限暫用 reserve（無「看自己違規」的權限鍵）；剩 8.9 課程報名】「我的紀錄」（`/m/records`）其餘分頁由各 Story 加入：4.10 場地預約、5.10 票券與入場（已處理 2026-11-15）、8.9 課程報名、7.3 違規；目前只有「付款紀錄」。
  evidence: 分頁登記在 `frontend/src/features/records/recordTabs.ts` 的 `RECORD_TABS`（`{value, label, permission, Component}`），依 EXPERIENCE.md 順序（場地預約／票券與入場／課程報名／付款紀錄／違規）在對應位置加一項即可，不需改 `RecordsPage`；元件自己負責載入、空狀態（文案見 EXPERIENCE.md State Patterns）與錯誤顯示。`permission` 須用 `permissions.py` 既有的鍵。
- source_spec: `spec-3-3-付款紀錄查詢.md`
  summary: 會員殼手機底部分頁已改為 5 欄（QR 在正中央、其右為「我的紀錄」、最右為「更多」），首頁、預約兩欄因頁面尚未存在而留空；對應頁面建立時（首頁 Story、4.x 預約）須把入口補進 `MemberShell.tsx` 左側兩欄，桌面導覽列同步補「首頁」「預約場地」「課程」「購買票券」。
  evidence: EXPERIENCE.md 版面框架：首頁／預約／QR／我的紀錄／更多。左側兩欄現為 `aria-hidden` 的空 `span`，只佔位使 QR 維持置中。
- source_spec: `spec-3-3-付款紀錄查詢.md`
  summary: 【Story 8.9 已處理（2026-11-19）】【票券部分已處理（Story 5.10，2026-11-15）：購票 `return_to` 已改指 `/m/records?tab=tickets`；`return_to` 由各呼叫端自行帶入，`recordTabs.ts` 沒有導向邏輯，不需分流；`PaymentPage.tsx` 的 ALREADY_PAID 建議行仍屬 3.2 的檔案，未改】3.2 延後事項可部分處理：「我的紀錄」已存在，付款成功後的返回連結與 `ALREADY_PAID` 建議行「請到『我的紀錄』查看狀態」可改指 `/m/records?tab=payments`；依來源類型導向預約／票券／報名分頁仍待 4.10、5.10、8.9 加入對應分頁。
  evidence: `PaymentPage.tsx` 目前仍是純文字；本張依規定不改 3.2 的檔案。
- source_spec: `spec-3-3-付款紀錄查詢.md`
  summary: 付款紀錄的「來源」欄只顯示來源類型與編號（例：「會員票券 #7」），沒有項目名稱（帳本沒有名稱欄位）；Epic 4／5／8 註冊真實 PayableSource 後，可評估是否讓來源提供唯讀的顯示名稱。
  evidence: `payments/repository.list_payments` 只 JOIN `member`、`staff`；`PayableSource` 協定只有 `prepare`／`apply_paid`／`apply_refunded`。
- source_spec: `spec-3-3-付款紀錄查詢.md`
  summary: 員工付款查詢以會員編號精確比對，沒有以姓名／Email／電話查詢；且 `GET /payments` 的 `member` 篩選與 `GET /members?q=` 同樣沒有頻率限制（併入「公開端點防濫用策略」那一筆）。
  evidence: 規格決定 `member` 用 `member_no`；員工可先用會員查詢頁找到編號再貼過來。

## Deferred from: code review of spec-3-3-付款紀錄查詢.md (2026-11-13)

- 員工付款查詢預設（無 `member` 篩選）需排序並 count 全表，且各篩選以 `CAST(:p AS …) IS NULL OR …` 寫成固定 SQL，通用計畫下可能用不上 `ix_payment_member_created`。未驗證的 medium；資料量大時以 EXPLAIN 確認，必要時改動態組 WHERE 或補 `created_at` 索引。

## 人工檢查發現（2026-11-13）

- source_spec: `EXPERIENCE.md`（開發用時鐘面板）
  summary: **【已處理（Story 4.5，2026-11-14）：面板已改為右下角可收合、所有頁面可見，見下方 Story 4.5 條目；快轉後重新查詢已於 2026-11-14 補上】** **Epic 4 中與時間有關的 Story（例如 4.5 繳費期限、逾期取消）開工前先處理**：開發用時間控制目前只是 `/` 首頁上的一張卡片（`features/devtools/ClockPanel.tsx`），EXPERIENCE.md 第 419 行規定應為「固定於視窗右下角的可收合面板（預設收合），所有頁面（會員殼與員工殼，不只首頁）可見；收合時為小標籤『開發用 12:34』」。目前在其他頁面測試時間相關功能須先跑回首頁。
  evidence: 沒有任何 Story 負責；`ClockPanel.tsx` 屬 Epic 1（Story 1.4），修改需在該 Story 中明確授權。只在 dev tools 啟用時顯示，正式環境不存在，不影響功能正確性。

## Story 4.1 實作（2026-11-13）

- source_spec: `spec-4-1-維護場地.md`
  summary: **Story 6.4 在場地狀態切換時加入受影響預約確認對話**（改為維修中／停用時列出未來待繳費與已確認預約與退款總額、確認後取消、退款、通知會員，`confirm=true`）。
  evidence: 本張的 `PATCH /venues/{id}` 與 `ConfirmStatusDialog.tsx` 只做狀態切換與基本確認；需要預約表（Story 4.4）與取消、退款、通知（Story 6.4）。完成前，維修中／停用不會處理既有預約。
- source_spec: `spec-4-1-維護場地.md`
  summary: 場地名稱沒有唯一約束，可建立同名場地（seed 以名稱判斷冪等）。
  evidence: AC 未要求；若要加，需 migration 加唯一索引、新錯誤碼（例如 `VENUE_NAME_TAKEN` 409）與前端欄位錯誤對應。
- source_spec: `spec-4-1-維護場地.md`
  summary: 示範場地的容量與開放時間（羽球場 4／08–22、健身房 60／06–22、泳池 40／06–21、瑜伽教室 20／08–22）為示範值，epics 與 EXPERIENCE.md 無規定清單。
  evidence: 名稱出處：Flow 1（羽球場A/B）、Flow 2（健身房 0／60）、Story 2.9 示範通知（羽球場B）；Story 5.x／8.x 若需不同容量可直接改 `backend/app/cli/seed.py` 的 `DEMO_VENUES`（seed 只新增不存在的名稱，已存在的資料庫需手動調整）。
- source_spec: `spec-4-1-維護場地.md`
  summary: 動到先前 Story 的測試檔：`App.test.tsx`、`menuByRole.test.tsx`（員工側欄新增「場地維護」）、`test_permission_matrix.py`（補資料列）、`test_cli.py`（補示範場地）。
  evidence: 皆為新增功能必然連動的斷言更新，未改 Epic 1 的程式（`routeAccess.ts`、`StaffShell.tsx`、`App.tsx`、`statusLabels.ts` 為 Epic 2／3 檔案，只增不改既有行為）。

## Deferred from: code review of spec-4-1-維護場地 (2026-11-13)

- source_spec: `spec-4-1-維護場地.md`
  summary: 場地編輯表單與狀態對話以開啟當下的快照比對，他人同時修改時為 last-write-wins；與過期快照相同的修改會被當成無變更而取消。
  evidence: 需版本欄位（`updated_at` 或 If-Match）與前端衝突提示；`venue` 表目前沒有 `updated_at`。
- source_spec: `spec-4-1-維護場地.md`
  summary: `test_並行修改開閉館不會破壞約束` 兩個執行緒間沒有同步點，移除 `FOR UPDATE` 時可能仍通過。
  evidence: 以 `threading.Barrier` 或讓第一個交易持鎖等待後才放行第二個，才能穩定偵測；有 DB CHECK 兜底，風險低。

## Deferred from: code review of spec-4-2-時段類型與計價 (2026-11-14)

- source_spec: `spec-4-2-時段類型與計價.md`
  summary: `pricing.py` 的折扣未檢查範圍（NaN／Infinity 拋原生 `InvalidOperation`；負值、>1 算出負數或多收）。
  evidence: 未驗證嚴重度 medium。折扣由 Story 4.3 的 `category_discount` 寫入，應在寫入端驗證 0＜折扣≤1（是否允許 0 需業務決定）。
- source_spec: `spec-4-2-時段類型與計價.md`
  summary: `reservation_amount` 不驗證時段整點、重複、跨場地；重複時段會重複計費。
  evidence: 未驗證嚴重度 medium。Story 4.4 只查詢、不建立預約，改由 Story 4.5 建立預約時決定在哪一層檢查。
- source_spec: `spec-4-2-時段類型與計價.md`
  summary: 同場地、同時段類型、同生效日有兩條價格規則時，結果依輸入順序。
  evidence: 未驗證嚴重度 medium。Story 4.3 建 `price_rule` 時加唯一約束（venue, time_type, effective_date）。
- source_spec: `spec-4-2-時段類型與計價.md`
  summary: 錯誤訊息（如 `NO_PRICE_RULE`）後端與前端各寫一份，無對照測試。
  evidence: 跨模組通用議題；可加「每個後端註冊碼在 `errors.ts` 都有訊息」的對照測試。

## Story 4.4 實作（2026-11-14）

- source_spec: `spec-4-4-查詢場地空檔.md`
  summary: Story 4.5 建立預約的確認步驟，實付金額須以後端回傳的 `amount_payable` 為準；4.4 空檔頁摘要的金額是各格金額（已各自折扣、四捨五入）的加總。
  evidence: `pricing.reservation_amount` 多時段先加總再乘折扣、四捨五入一次；折扣比例為 0.85 等非整除值時，逐格四捨五入後加總可能差幾元。4.4 的 slots 回應只帶每格折後金額。4.5 確認步驟若顯示金額，應改用建立前的試算或回傳值，避免畫面與實收不同。
- source_spec: `spec-4-4-查詢場地空檔.md`
  summary: （已完成 2026-11-14）空檔頁 `/m/venues` 的人工瀏覽器檢查。
  evidence: 人工檢查鍵盤、已過去時段、桌面與手機版面、Toast 皆通過；過程發現手機版橫向溢出與 Toast 播報為 assertive，已於 code review 後修正。

## Deferred from: code review of spec-4-4-查詢場地空檔.md (2026-11-14)

- 折扣取「今天」而非 use_date 沒有測試鎖定（`service.py:325`）。未驗證嚴重度 low；4.5 可補「未來生效折扣」案例。
- reservation 表無整點／同日 CHECK，`sum_booked_hours` 用 `int()` 截斷（`repository.py:204`）。未驗證嚴重度 medium；4.5 建立預約時須限制整點與時長，或改用 `ceil`。

## Story 4.5 實作（2026-11-14）

- source_spec: `spec-4-5-預約場地-規則檢查鏈.md`
  summary: 【已處理（2026-11-14，人追加授權）】開發用時鐘面板在「設定」「快轉」「重設為真實時間」成功後重新查詢資料，預約的剩餘時間立即依新系統時間重算。
  evidence: `ClockPanel.tsx` 在三個操作成功後呼叫 `queryClient.invalidateQueries()`（其他行為不變，tick 不觸發）。預約頁的時差改由「最新一次 slots 查詢的 `server_now`－該次取得的瀏覽器時間」計算（確認步驟與成功卡共用），不再用送出當下存下的時差。測試：`ClockPanel.test.tsx`、`VenueBookingPage.test.tsx`「時鐘快轉後重新查詢」。注意：Story 4.7、4.10 的待繳費列也要用「重新查詢的 server_now」算剩餘時間，才會隨快轉更新。
- source_spec: `spec-4-5-預約場地-規則檢查鏈.md`
  summary: Story 4.6 補 R10 時，鎖順序須為 member → venue → reservation；`create_reservation` 已先鎖 venue 列，4.6 要把 member 的 `FOR UPDATE` 放在取得場地鎖之前。
  evidence: 4.5 實測：兩人同時插入重疊時段，EXCLUDE 約束會讓雙方互相等待而死結（500）；現以先鎖 venue 列排隊解決（`tests/concurrency/test_reservation_overlap_race.py`）。
- source_spec: `spec-4-5-預約場地-規則檢查鏈.md`
  summary: `VENUE_HAS_FUTURE_RESERVATIONS` 的中文主文與 `OUTSIDE_OPENING_HOURS` 以外的新錯誤碼文案：前者 EXPERIENCE.md 沒有定稿文案，是自擬；Story 6.4 改為受影響清單對話時一併取代。
  evidence: 場地維護頁（4.1 的 `ConfirmStatusDialog`）以既有的 `messageForError` 顯示；列出受影響預約的清單對話屬 Story 6.4。
- source_spec: `spec-4-5-預約場地-規則檢查鏈.md`
  summary: 建立預約時，與目標時段重疊的逾期待繳費預約會在同一交易被取消，但若之後因別的原因失敗（例如 `RESERVATION_OVERLAP`），整個交易回滾、舊預約不會被取消；排程取消屬 Story 4.8。另外 `hours` 上限為 24，場地營業時間外由 `OUTSIDE_OPENING_HOURS` 擋下。
  evidence: 惰性取消與新預約同一交易（epics 4.5）；失敗回滾是刻意行為。

## Deferred from: code review of spec-4-5-預約場地-規則檢查鏈.md (2026-11-14)

- 惰性取消後續失敗時整個交易回滾（舊待繳費不被取消）沒有測試鎖定（`booking/service.py:185`）。刻意行為；排程取消屬 Story 4.8，屆時一併補測。
- 進行中（`start_at ≤ now < end_at`）的 confirmed 預約不會擋場地改維護／停用（`booking/repository.py:114`）。Story 6.4 的受影響預約清單與退款流程須決定是否納入。【Story 6.4 已處理（2026-11-16）：依 AC4 不納入進行中預約（`start_at ≤ now`），受影響預約只含 `start_at > now` 的待繳費（未逾期）與已確認。】
- 場地維護頁收到 `VENUE_HAS_FUTURE_RESERVATIONS` 時只顯示通用訊息，不顯示 `details.reservations`，也沒有前端測試。Story 6.4 取代為清單對話。【Story 6.4 已處理（2026-11-16）：`ConfirmStatusDialog` 改為受影響清單對話並補前端測試。】
- api 容器以 `APP_ENV=demo` 啟動時，settings／auth／clock／dev 路由的 12 個測試會失敗（需 `env -u APP_ENV -u ENABLE_DEV_TOOLS pytest`）。環境脆弱性，後續 Story 跑測試前須留意。

## Deferred from: code review of spec-4-6-每日預約上限-r10 (2026-11-14)

- 鎖順序 member → venue → reservation 目前只有 `create_reservation` 遵守；Story 4.7（付款）、4.8（逾時取消）、6.4（場地改狀態）實作時若需鎖 member 列，須維持此順序，否則與 R10 的 member 鎖有死結風險（`booking/service.py:148`）。【Story 6.4 已處理（2026-11-16）：場地改狀態改為先鎖相關會員（member_id 由小到大）再鎖 venue，`test_venue_closure_race.py` 在改回 venue → member 時死結失敗。】
- R10（⑦）與 `NO_PRICE_RULE`、`RESERVATION_OVERLAP` 同時違反時的優先順序沒有測試鎖住；規格未規定 ⑦ 與 R1 的先後，若日後要固定順序再補。
- 前端缺少「送出後回 `DAILY_CAP_EXCEEDED`」的元件層測試（`VenueBookingPage.tsx:125` 既有 `setSubmitError` 路徑）；目前只有 `errors.test.ts` 單元測試。

## Deferred from: Story 4.7 預約付款並確認 (2026-11-14)

- source_spec: `spec-4-7-預約付款並確認.md`
  summary: Story 4.10 建立「預約」分頁後，付款成功卡與預約成功卡的「立即付款」`return_to` 由 `/m/records?tab=payments` 改指預約分頁（epics 4.7：付款成功後回到預約列表並顯示「已確認」）。
  evidence: 預約列表在 4.7 時尚不存在；`VenueBookingPage.tsx` 的「立即付款」連結。
- source_spec: `spec-4-7-預約付款並確認.md`
  summary: 已付款預約以同 key 回放時，`_replay` 重新呼叫 `prepare`，因已付款拋 `ALREADY_PAID` 而 `item_name` 為空字串（金額仍取自帳本）；前端成功卡會顯示「，已付 NT$…」前面無項目名。
  evidence: `ReservationSource.prepare` 依 3.2 待辦對已付款拋 `ALREADY_PAID`；`payments/service.py` `_replay`。
- source_spec: `spec-4-7-預約付款並確認.md`
  summary: 4.7 完成後，待繳費預約的唯一付款入口是「剛送出預約的成功卡」；離開或重新整理後就沒有入口（含逾期後看不到「已超過繳費期限，無法付款」）。Story 4.10 的預約紀錄頁須補待繳費列的「前往付款」，逾期列顯示該主訊息（以重新查詢的 `server_now` 計算）。
  evidence: `VenueBookingPage.tsx` 的 `done` 狀態只存在於本次送出後；epics.md Story 4.7、4.10 分工。2026-11-14 決定不在 4.7 先做臨時入口。

## Deferred from: code review of spec-4-7-預約付款並確認 (2026-11-14)

- 後端「全綠」與 `check:api` 無差異未見驗證證據（嚴重度未驗證，若失敗為 high/medium）：需在無 `APP_ENV=demo` 環境執行 `docker compose exec api pytest -q` 與 `npm run check:api` 才能判定。
- Story 4.10 須補「待繳費列的前往付款／逾期訊息」，但 epics.md 與 sprint 規格尚未載明（目前只在上方 deferred 條目）：4.10 開工前須確認 epics.md 補上，避免需求遺失。

## Deferred from: code review of spec-4-8-待繳費逾時自動取消 (2026-11-14)

- 「逾時取消不記違規（R16）」目前只以靜態檢查 `booking/jobs.py` 不 import compliance 鎖定（`tests/integration/test_reservation_expiry.py::test_不呼叫compliance`），擋不住經其他模組的間接呼叫；因 compliance 模組與違規資料表尚未建立（Epic 7）。Story 7.1 建立違規表後，須在該測試補「逾時取消後該會員違規筆數為 0」。
  - 2026-11-16 已處理（Story 7.1）：`test_reservation_expiry.py` 補「逾時取消後違規筆數為 0」，`test_venue_closure.py` 補同類資料庫斷言（見 spec-7-1 code review）。
- `find_due` 一次取回所有到期 id，無分批上限（`booking/repository.py` `list_expired_pending_ids`）；目前資料量無虞，資料量大時再考慮分批。

## Deferred from: code review of spec-4-9-場地點交 (2026-11-14)

- 點交沒有留下操作員與時間（`booking/repository.py` `mark_in_use` 只改 `status`，`reservation` 表無 `checked_in_at`／操作員欄）；epics 4.9 未要求且規格禁止新增 migration。若需稽核（例如爭議時查「誰何時放行」），要另立 Story 加欄位。未驗證，成立的話為 medium。
- 【已決定（Story 7.2，2026-11-17）：停權中仍可點交停權前已確認的預約（依 epics 7.2 AC6「維持有效」），`check_in` 與候選清單不加停權檢查；`test_D4_停權中仍可點交停權前已確認的預約` 已補測試。待審、停用的部分仍未驗證】候選清單與 `check_in` 不檢查會員帳號狀態（停權、待審、停用）；epics 4.9 未規定。須先確認「停權會員已有的 `confirmed` 預約是否仍可點交」（Story 7.2 停權規則）才能判斷是缺陷。未驗證，成立的話為 medium。

## Deferred from: code review of spec-4-10-查詢場地預約紀錄 (2026-11-14)

- `GET /reservations/me` 沒有分頁或筆數上限（`booking/repository.py` `list_member_reservations`）；首頁待繳費區與分頁共用同一查詢且每次進頁都重新載入，長期會員會下載全部預約。epics 4.10 規定回純陣列、不新增欄位，故本 Story 不處理；資料量大時再加分頁或首頁專用查詢。

## Deferred from: Story 5.1 票種維護 (2026-11-15)

- 「已售出的會員票券不受票種改價／下架影響」的資料列斷言留給 Story 5.2：`member_ticket` 尚未建立，5.1 無法驗證。`ticket_type` 不存任何會被票券引用的派生值，5.2 建票時須複製 `uses`／`valid_days`／`price`（以及適用場地），並補測「票種改價、下架後，已售出票券的次數、到期日、實付金額不變，且仍可入場」。

## Deferred from: code review of spec-5-1-票種維護 (2026-11-15)

- source_spec: `spec-5-1-票種維護.md`
  summary: 場地的 `usage_mode` 可被 `PATCH /venues` 改成非入場制，但既有票種仍掛在該場地，也仍可被重新上架（`PATCH /ticket-types` 只改 `status` 時不檢查場地）。
  evidence: `venues/schemas.py` 的 `VenueUpdate.usage_mode` 可改；`access/service.py` 只在帶 `venue_id` 時 `_check_venue`。未驗證嚴重度 medium；須與場地維護（Story 4.1／6.4）一併決定「場地改模式時如何處理既有票種」。【Story 6.4 續延（2026-11-16）：6.4 只處理場地維修中／停用（見下方購票擋下），場地改成非入場制屬另一個決策（既有票種下架或阻擋改模式），本張不做。】
- source_spec: `spec-5-1-票種維護.md`
  summary: 缺少並行與資料庫層測試：兩個同時 `PATCH`（`kind→monthly` 與 `uses→5`）的 `FOR UPDATE` 行為，以及直接對 `ticket_type` INSERT 違規值（單次票帶 uses、計次卡無 uses、price=0）應被 CHECK 擋下。
  evidence: `tests/concurrency` 沒有票種測試；目前 PATCH 測試皆循序；拿掉 `for_update=True` 或 `ck_ticket_type_uses` 時所有測試仍通過。可比照 `tests/concurrency/test_price_rule_race.py` 補；Story 5.11 可一併處理。未驗證，成立的話為 medium。

## Deferred from: Story 5.2 會員票券與有效狀態判定 (2026-11-15)

- source_spec: `spec-5-2-會員票券與有效狀態判定.md`
  summary: 「票券仍可入場」的斷言留給 Story 5.5；5.5 選票須讀票券自己的 `venue_id`／`kind`，不要回頭 JOIN `ticket_type`。
  evidence: 5.2 已驗證票種改價、次數、天數並下架後，票券的總次數、剩餘次數、到期日、實付金額、場地與類型不變；入場流程尚未存在，無法驗證「照樣能入場」。
- source_spec: `spec-5-2-會員票券與有效狀態判定.md`
  summary: 單次票票券的 `total_uses=1`、購買時 `remaining_uses=1`（票種表單次票 `uses` 為 NULL）；只有月票的次數為 NULL。5.3、5.4 建票時須照此寫入，否則被 `ck_member_ticket_uses` 擋下。
  evidence: epics 5.5 規定單次票扣 1 次，需要次數欄；CHECK 依 kind 檢查次數。
- source_spec: `spec-5-2-會員票券與有效狀態判定.md`
  summary: `member_ticket_effective(on_date)` 為 SQL 函式而非 view（PostgreSQL view 不能帶參數）；過期且剩 0 次判為 `expired`。5.5（選票與「最近失效」判斷）、5.10、Epic 6 沿用，不要另寫條件。
  evidence: epics 5.2 原文為「view」；`app/domain/ticket_status.py` 與 migration 0014 以測試逐列比對。
- source_spec: `spec-5-2-會員票券與有效狀態判定.md`
  summary: `member_ticket.kind`／`venue_id` 與 `ticket_type_id` 之間沒有資料庫層關聯，資料庫不會擋下與票種不一致的票券。
  evidence: Edge Case Hunter 提出；未驗證嚴重度 low～medium。目前唯一寫入路徑是 5.3／5.4，須在同一個 uow 內從鎖住的 `ticket_type` 列複製 `kind`、`venue_id`，並補測。

## Deferred from: Story 5.3 線上購買會員票券 (2026-11-15)

- source_spec: `spec-5-3-線上購買會員票券.md`
  summary: 【已處理（Story 5.10，2026-11-15）：`TICKET_RETURN_TO` 已改為 `/m/records?tab=tickets`】Story 5.10 建立票券分頁後，把購票的 `return_to`（`features/tickets/TicketShopPage.tsx` 的 `TICKET_RETURN_TO`，現為 `/m/records?tab=payments`）改指票券分頁；同時把 `recordTabs.ts` 的付款成功導向依來源類型分流。
  evidence: epics 5.3 寫付款後回「查詢會員票券與入場紀錄」頁，但該頁屬 5.10；本張依指示先導回付款紀錄。
- source_spec: `spec-5-3-線上購買會員票券.md`
  summary: 【已處理（Story 5.10，2026-11-15）：購票後導回票券分頁，列出啟用日、到期日、剩餘次數】文件 B UC-19 第 6 步要求購買成功後顯示會員票券內容（啟用日、到期日、剩餘次數）；目前導回付款紀錄只看得到金額，由 5.10 把 `return_to` 改為票券分頁時一併滿足。
  evidence: 本張付款成功卡（`PaymentPage.tsx`，3.2 的檔案）只顯示項目名稱與金額，票券本身的欄位要到 5.10 的票券分頁才看得到。
- source_spec: `spec-5-3-線上購買會員票券.md`
  summary: `MemberTicketSource.prepare` 遇員工付款（`payer.kind != "member"`）一律拋 `FORBIDDEN`；Story 5.4 櫃台售票須擴充：`target` 需同時帶會員與票種（或另設入口），`prepare` 的 `member_id` 不能再取 `payer.id`，且 `POST /counter/tickets` 路由要自行掛 `sell_ticket`。
  evidence: `access/payable.py`；3.1 已記錄 `pay` 內的員工檢查只是備援。
- source_spec: `spec-5-3-線上購買會員票券.md`
  summary: 「已付款來源再 `prepare` 拋 `ALREADY_PAID`」不適用票券：`target` 是票種而非票券，付款前沒有來源列，重複購買只靠 Idempotency-Key；同 key 重送時 `_replay` 會重呼 `prepare`，若票種之後被下架，回放的 `item_name` 為空字串（金額仍取自帳本）。另外 `ALREADY_PAID` 的建議行「請到『我的紀錄』查看狀態」對票券較少見。
  evidence: `payments/service.py` 的 `_replay`；`test_member_ticket_purchase.py` 的冪等測試。
- source_spec: `spec-5-3-線上購買會員票券.md`
  summary: 票券商店每個票種多一次 `GET /payments/preview` 取折後價（N 次請求）；票種很多時可改為單一端點回傳全部折後價。
  evidence: 本張決定不新增端點，避免第二份金額計算；示範資料只有 3 種票種。
- source_spec: `spec-5-3-線上購買會員票券.md`
  summary: `category_discount` 在測試中不會被清表（`KEEP_TABLES`），測試若插入折扣列必須自行刪除，否則會污染其他測試（本張測試曾因此失敗一次）。
  evidence: `tests/conftest.py` 的 `KEEP_TABLES`；`test_member_ticket_purchase.py::test_購買後改價與改折扣_票券金額不變`。

## Deferred from: code review of spec-5-3-線上購買會員票券 (2026-11-15)

- 付款成功後票種被下架，同 key 重送的回放沒有測試：行為在 3.2 的 `_replay`（下架時項目名稱為空、金額取帳本），規格已記為已知；補測試放 `test_member_ticket_purchase.py`。
- 票種所屬場地被停用或不再是入場型，票種仍上架時仍可購買（medium，未驗證）：需先確認停用場地時是否連動下架票種；若不連動，購買端要加場地狀態檢查。【Story 6.4 已處理（2026-11-16）：不連動下架票種；場地非 open 時線上購票、櫃台售票與報價回 422 `TICKET_VENUE_UNAVAILABLE`，恢復開放後可直接再賣。「不再是入場型」的部分見第 431～432 行，續延。】

## Deferred from: Story 5.4 櫃台售票 (2026-11-15)

- source_spec: `spec-5-4-櫃台售票.md`
  summary: 櫃台售票頁查詢會員時，對每個上架票種各打一次 `GET /counter/tickets/quote`（N 次請求；會員姓名與身分別取自報價回應）；票種很多時可改為單一端點回傳全部票種的報價，上架票種為 0 時頁面看不到會員資料。
  evidence: 決定 1 只開放單票種報價端點，避免第二份金額計算；示範資料只有 3 種票種。
- source_spec: `spec-5-4-櫃台售票.md`
  summary: 冪等鍵的唯一性是（被服務會員，key）：不同員工若碰巧用同一個 key 替同一會員售票會被視為重送；key 由前端 UUID 產生，實務上不會撞。`newKey()` 在 `counterSaleApi.ts` 與 `PaymentPage.tsx` 各有一份，之後可抽成共用。
  evidence: `payments.find_by_key` 以 `(member_id, key)` 查；`pay_counter`。
- source_spec: `spec-5-4-櫃台售票.md`
  summary: 櫃台工作台（Epic 5 後續）建立後，售票頁 `/s/tickets` 要併入工作台「售票」模式，並重新決定工作人員落地頁；代註冊完成後不自動帶回售票模式（本張決定）。
  evidence: 決定 2、3；epics 櫃台工作台 UX。
- source_spec: `spec-5-4-櫃台售票.md`
  summary: 本張前端沒有做瀏覽器手動確認（售票頁、會員卡片「售票」按鈕在 1280px 與 390px 的版面）；只有 jsdom 元件測試。員工殼的 `docs`／EXPERIENCE 若有側欄順序規定，需對照。
  evidence: 同 Story 2.5、5.3 的手動確認條目。

## Deferred from: Story 5.5 刷卡入場 (2026-11-15)

- source_spec: `spec-5-5-刷卡入場-票券驗證與扣次.md`
  summary: Story 5.6 要做的事：`service.entry_scan` 內 `venues.get_venue(...)` 改成 `for_update=True`、在 `_check_capacity(uow, venue)` 補容量檢查與 `VENUE_FULL`，並建立 `access.occupancy(venue_id)`；入場結果面板補「目前 N／M」（EXPERIENCE 結果面板）。鎖順序已是 member → venue → member_ticket，不用改。
  evidence: 本張依決定 2 只預留位置；`entry_scan` 的註解標出兩處。
- source_spec: `spec-5-5-刷卡入場-票券驗證與扣次.md`
  summary: 入場頁（`/s/entry`）與售票頁（`/s/tickets`）、點交頁（`/s/checkin`）要併入櫃台工作台；服務場地的 localStorage 鍵 `sports-center:service-venue` 與 `features/entry/serviceVenue.ts` 供 5.7 離場與工作台共用。`TICKET_EXPIRED`／`TICKET_EXHAUSTED` 的建議行目前只有文字（本張只有 `NO_VALID_TICKET` 連到售票頁）。
  evidence: 決定 1；EXPERIENCE 錯誤碼表三者建議行皆為「引導購票」。
- source_spec: `spec-5-5-刷卡入場-票券驗證與扣次.md`
  summary: 服務場地下拉只列開放中的入場制場地（`GET /venues` 對非 manage_venue 只回開放中），所以 `VENUE_CLOSED` 的 `maintenance`／`disabled` 在畫面上不會出現，只有 API 層可達；場地改為維修後，若頁面仍開著舊選項才會看到。
  evidence: `venues/router.py` `list_venues`；入場頁文案已備妥三種 reason。
- source_spec: `spec-5-5-刷卡入場-票券驗證與扣次.md`
  summary: 「最近失效」的失效時刻以最後一次入場時間計（不看 `exit_at`）；5.7 離場加扣把次數歸零時，若需以離場時間為準，改 `repository.list_effective_tickets` 的 `last_entry_at` 子查詢與 `entry_rules.invalid_since`。另無並行測試（同會員並行刷卡、扣次與 5.7 加扣互鎖）——【該並行測試部分已處理：Story 5.11 test_entry_race.py「同會員 100 次同時入場」與「離場加扣與再入場同時」兩個測試】。
  evidence: Design Notes 已列取捨；`entry_scan` 以會員列鎖序列化同會員，並以 partial unique 為最後防線。
- source_spec: `spec-5-5-刷卡入場-票券驗證與扣次.md`
  summary: 本張前端只有 jsdom 元件測試，沒有瀏覽器手動確認（入場頁在 1280px 與 390px 的版面、掃描槍 Enter 送出、焦點回到輸入欄）。
  evidence: 同 5.4 的紀錄。

## Deferred from: Story 5.6 在場人數上限 (2026-11-15)

- source_spec: `spec-5-6-在場人數上限-r4-r14.md`
  summary: 【已處理：Story 5.11 test_entry_race.py 情境1／4】容量檢查只有循序測試，沒有並行測試（容量只差 1 人時同時刷卡不超額、`entry_scan` 取 `venue` 列鎖後才算人數）；拿掉 `for_update=True` 時現有測試仍全過。
  evidence: 依指示並行測試留給 Story 5.11；循序測試無法偵測鎖被拿掉。可比照 `tests/concurrency/test_reservation_race.py`。
- source_spec: `spec-5-6-在場人數上限-r4-r14.md`
  summary: `EntryScanOut` 追加 `occupancy`（入場後人數）與 `capacity` 兩欄；5.5 的 spec 原寫「不回在場人數」，此為 5.6 的預定變更。5.9 的公開在場人數端點是另一支，不共用此回應。
  evidence: 結果面板「目前 N／M」需要入場後人數；在鎖住 venue 列的交易內、插入 entry 之後現算，與容量判斷同一份資料。
- source_spec: `spec-5-6-在場人數上限-r4-r14.md`
  summary: 【59 人 seed 部分 Story 10.2 已處理（2026-11-21）：新增獨立 CLI `seed-full-gym`（`app/cli/gym.py`），流程見 `docs/demo/flow-b.md`；瀏覽器版面確認仍待人工（flow-b.md 檢核表）】沒有瀏覽器手動確認：入場成功面板「目前 N／M」與 `VENUE_FULL` 紅色面板在 1280px、390px 的版面，只有 jsdom 元件測試；也沒有 59 人 seed（Epic 10），手動展示滿場要自行建資料。
  evidence: 同 Story 5.5 的手動確認條目。

## Deferred from: code review of spec-5-6-在場人數上限-r4-r14.md (2026-11-15)

- source_spec: `spec-5-6-在場人數上限-r4-r14.md`
  summary: 拒絕入場的播報句式與 EXPERIENCE.md 第 319 行範例不完全一致：實際為「無法入場：人數已滿（目前 60／60）。請會員稍候，…」，範例為「拒絕入場：人數已滿，目前 60／60。請會員稍候，…」。
  evidence: `EntryPage.tsx` 的 `submit` 以「無法入場：」為所有拒絕的播報前綴（5.5 起）；標點差異來自 `denyCopy` 把人數放在括號內。留待櫃台工作台整合時一併處理。

## Deferred from: Story 5.7 刷卡離場 (2026-11-15)

- source_spec: `spec-5-7-刷卡離場.md`
  summary: 【已處理：Story 5.11 test_entry_race.py 5.7 兩情境】離場沒有並行測試（同會員並行刷卡離場、離場加扣與入場扣次互鎖、與 5.8 閉館 job 的 entry → member_ticket 鎖順序）；拿掉 `FOR UPDATE` 時現有測試仍全過。
  evidence: 依指示並行測試留給 Story 5.11；鎖順序為 member → 入場紀錄 → member_ticket，不鎖 venue。
- source_spec: `spec-5-7-刷卡離場.md`
  summary: 5.8 閉館 job 請重用 `service.settle_exit(uow, entry, exit_at)`（已處理 `exit_at` 取 `max(exit_at, entry_at)`、加扣與差額），job 本身要先以 `FOR UPDATE SKIP LOCKED` 鎖 entry 再呼叫。
  evidence: `settle_exit` 第一參數為 `uow`，不開交易、不 commit。
- source_spec: `spec-5-7-刷卡離場.md`
  summary: 【Story 6.3 已處理（2026-11-16）：6.3 以禁止在場中退費處理，離場不需略過加扣】離場對已退費（`refunded`）的票仍照常加扣次數（Epic 6 退費若允許在場中退費，需決定離場是否略過加扣）；差額也不另產生紀錄，只在回應回報。
  evidence: `settle_exit` 只讀 `kind`／`remaining_uses`，不看 `status`。
- source_spec: `spec-5-7-刷卡離場.md`
  summary: 本張前端沒有瀏覽器手動確認（離場模式 Tabs 在 1280px／390px 的版面、方向鍵切換、切換後焦點回輸入欄、掃描槍 Enter 送出）；只有 jsdom 元件測試。「還差 N 小時」以綠色成功面板呈現（EXPERIENCE 列為「非錯誤，面板提示」）。
  evidence: 同 Story 5.5、5.6 的手動確認條目。

## Deferred from: Story 5.8 閉館自動離場 (2026-11-15)

- source_spec: `spec-5-8-閉館自動離場.md`
  summary: 【已處理：Story 5.11 test_entry_race.py 5.8 情境】「手動離場與閉館 job 同時處理同一會員」的並行測試（鎖順序 member → entry → member_ticket 防死結）尚未寫；現有並發測試只涵蓋兩條連線同時跑 job 的 `handle`。拿掉 job 的 `lock_member` 先於 entry 的順序時，現有測試仍可能全過。
  evidence: 依指示此項留給 Story 5.11；job 的「同一筆只處理一次、只扣一次」並發測試已在 `tests/concurrency/test_auto_exit_race.py`。
- source_spec: `spec-5-8-閉館自動離場.md`
  summary: 本張沒有瀏覽器手動確認「開發時鐘快轉到 22:00 → 觸發 tick → 在場人數歸零」；只以 `run_due_jobs` 的整合測試驗證。頁首即時人數（5.9）完成後才看得到數字。
  evidence: 本張無前端，展示以開發時鐘面板的「觸發 tick」為準。
- source_spec: `spec-5-8-閉館自動離場.md`
  summary: 閉館時間以 job 執行當下 venue 的 `close_time` 計算；若營運主管事後改了閉館時間，已入場但尚未被補登的紀錄會依新時間判斷（可能提前或延後補登）。
  evidence: 依指示「以 job 執行時 venue 的 close_time 計算」；不另存入場當下的閉館時間。

## Deferred from: Story 5.9 即時在場人數查詢 (2026-11-15)

- source_spec: `spec-5-9-即時在場人數查詢.md`
  summary: 本張沒有瀏覽器手動確認：會員殼與員工殼頁首的在場人數（1280px、390px）、Popover／Sheet 的版面與焦點回到觸發按鈕；只有 jsdom 元件測試。
  evidence: 員工殼頂部細列已改為可換行，窄寬度的實際表現未在瀏覽器確認。
- source_spec: `spec-5-9-即時在場人數查詢.md`
  summary: （已處理 2026-11-15）會員殼桌面 640～1000px 頁首擠壞。
  evidence: 使用者實測確認；斷點改為 lg（1024px），<1024px 用底部分頁＋「在場人數」按鈕＋Sheet，導覽加 `whitespace-nowrap`，見 spec「版面斷點」。
- source_spec: `spec-5-9-即時在場人數查詢.md`
  summary: 【營運儀表板部分已處理（Story 9.1，2026-11-20）：`DashboardPage.tsx` 重用 `OccupancySection`；營運主管落地頁改為 `/s/dashboard`】在場人數元件未放入「入場結果」面板；工作人員的員工端落地頁（櫃台工作台）仍待整合時重新決定。
  evidence: 依指示本張只做頁首與訪客首頁區塊；EXPERIENCE 的 `occupancy-chip` 清單另含入場結果與儀表板。
- source_spec: `spec-5-9-即時在場人數查詢.md`
  summary: 首頁 `/` 的在場人數區塊對所有身分顯示（登入者的頁首已有 chip），待會員首頁 `/m` 建立後再決定 `/` 是否只給訪客。
  evidence: 目前沒有 `/m` 首頁，登入者也落在 `/`。

## Deferred from: Story 5.10 查詢會員票券與入場紀錄 (2026-11-15)

- source_spec: `spec-5-10-查詢會員票券與入場紀錄.md`
  summary: 【Story 6.3 已處理（2026-11-16）：`MyTicketsTab.tsx` 與 `MemberTicketsSection.tsx`】票券表的「操作」欄與「申請退費」鈕（含非有效票的 `aria-disabled` 與「這張票券目前無法退費」原因字）、卡片有效票券列尾的「代辦退費」鈕，留給 Epic 6（6.3）。
  evidence: EXPERIENCE 第 93、329、331 行規定的欄位與按鈕；本張依指示不做退費。工作人員卡片端點 `GET /counter/members/{member_no}/tickets` 與 `MemberTicketsSection.tsx` 可直接沿用；退費成功後要讓 `["member-tickets", member_no]` 與 `["tickets","me"]` 查詢失效。
- source_spec: `spec-5-10-查詢會員票券與入場紀錄.md`
  summary: 【「預約清單」與「代取消預約」已處理（Story 6.2，2026-11-16）：`MemberReservationsSection.tsx`】會員查詢卡片尚缺「違規點數與停權結束日」（Epic 7）、「預約清單」與「代取消預約」（Epic 6.2）區塊。
  evidence: 本張只加「有效票券」區塊；卡片檔頭註解已列後續 Story。
- source_spec: `spec-5-10-查詢會員票券與入場紀錄.md`
  summary: 票券列表的票種名稱 JOIN `ticket_type.name`，票種改名後已售出的票券會顯示新名稱；`member_ticket` 沒有存名稱快照。
  evidence: 5.2 只複製 `kind`、`venue_id`；改名不影響資格判斷，僅影響顯示。若需穩定名稱，須加欄位與 migration。
- source_spec: `spec-5-10-查詢會員票券與入場紀錄.md`
  summary: 會員殼手機底部分頁與桌面導覽已有「購買票券」入口（5.3），但「我的紀錄」票券分頁沒有 `?tab=tickets` 的通知導向目標登記；若日後有票券相關通知（例如到期提醒），須加進 `notificationTargets.ts` 的 `AVAILABLE_TARGETS`。
  evidence: 目前沒有任何票券通知類型，僅記錄。

## Deferred from: code review of spec-6-1-退款核心與退款紀錄.md (2026-11-16)

- source_spec: `spec-6-1-退款核心與退款紀錄.md`
  summary: 【Story 6.3 依設計，不需處理（2026-11-16）：計次卡退剩餘價值扣手續費後整張作廢，是預期行為】部分退款時 `MemberTicketSource.apply_refunded` 仍把整張票券標為 `refunded`（例如退 200／500 也一樣），剩餘價值作廢。
  evidence: `access/repository.py` 的 `mark_refunded` 不看金額；6.1 依決定只負責紀錄，「哪些票可退、退費金額試算」屬 6.3，需在 6.3 決定部分退款時票券狀態如何處理。
- source_spec: `spec-6-1-退款核心與退款紀錄.md`
  summary: 【給 Story 6.2、6.3】`refund` 寫入的退款列 `idempotency_key` 為 NULL，沒有重送防護；呼叫端逾時重試會多寫一筆退款（僅受「合計 ≤ 付款」上限約束）。退款 API 要決定防重送（例如 Idempotency-Key 或以來源狀態判斷）。【Story 6.2 部分已處理（2026-11-16）：取消預約不另加 Idempotency-Key，取消先鎖預約、取消與退款同一交易，第二次送出時狀態已是 `cancelled` 回 `RESERVATION_NOT_CANCELLABLE`，不會重複退款（並行測試已驗）；Story 6.3 部分已處理（2026-11-16）：票券退費同樣不加 Idempotency-Key，先鎖 member → member_ticket，退費與 `apply_refunded` 同一交易，第二次送出時票券已是 `refunded`，回 `TICKET_NOT_REFUNDABLE`（並行測試已驗）。】
  evidence: `payments/service.py` 的 `refund` 傳 `idempotency_key=None`；AC 規定退款列 key 為 NULL。
- source_spec: `spec-6-1-退款核心與退款紀錄.md`
  summary: `payments/repository.py` 的 `refund_totals` 以 `max(member_id)`、`max(method)` 取原付款列的值；若同一來源有多筆付款列且內容不同會取到任意一個。目前 `ALREADY_PAID` 擋住多筆付款所以到不了；日後若允許分次付款，須改為取最早一筆。
  evidence: 要觸發須先出現同一 `(source_type, source_id)` 的多筆 payment 列。
- source_spec: `spec-6-1-退款核心與退款紀錄.md`
  summary: 【給 Story 6.2、6.4】`lock_for_refund` 自己會先鎖 member 再鎖來源；呼叫 `refund` 前不得已持有 member 以外的鎖（例如 6.4 停用場地若先鎖 venue 再呼叫 `refund`，會變成 venue → member，與入場、付款的 member → venue 相反而可能死結）。請在 6.2、6.4 的 spec 註明並維持 member → venue → reservation／member_ticket 的順序。【Story 6.2 部分已處理（2026-11-16）：`cancel_reservation` 鎖 member → venue → reservation 後才呼叫 `refund`，spec 已寫明；Story 6.4 須比照。】【Story 6.4 已處理（2026-11-16）：停用先鎖會員再鎖 venue，之後才呼叫 `refund`（`lock_for_refund` 重鎖同樣的列，可重入）；spec 已寫明。】
  evidence: 預約 `lock_for_refund` 順序 member → venue → reservation，票券為 member → member_ticket，與入場（member → venue → member_ticket）、離場（member → entry → member_ticket）、付款（member → venue → reservation）無相反的邊。
- source_spec: `spec-6-1-退款核心與退款紀錄.md`
  summary: 【Story 6.2 已處理（2026-11-16）：`test_reservation_cancel_race.py`，鎖順序改為 venue → member 時 20 回全數死結失敗】補「取消預約退款 vs 付款」的跨流程並行測試，目的：`lock_for_refund` 鎖順序被改反時測試要失敗。
  evidence: 6.1 的 4 個並行測試只有「退款 vs 退款」，鎖順序改反時抓不到。
- source_spec: `spec-6-1-退款核心與退款紀錄.md`
  summary: 【Story 6.3 已處理（2026-11-16）：`test_ticket_refund_race.py`；退費改為 member_ticket → member 鎖順序時 20 回全數死結失敗；在場中不可退費】補「票券退費 vs 入場／離場」的跨流程並行測試（與「在場中能否退費」的決定一起處理），目的：鎖順序被改反時測試要失敗。
  evidence: 同上。

## Deferred from: code review of spec-6-2-取消場地預約與退費.md (2026-11-16)

- source_spec: `spec-6-2-取消場地預約與退費.md`
  summary: 員工取消預約時，若沒有退款列（待繳費、或已過退費期限），系統只留下 `cancel_reason='staff_cancelled'`，查不到是哪位員工取消的；`staff_id` 只記在退款列。NFR-8 只要求退款列記 `staff_id`；若之後需要取消稽核，要在 `reservation` 加欄位並寫 migration（屬 Epic 7 稽核範圍）。 另見 Story 7.3 條目「取消停權沒有記錄是誰取消」（同屬稽核機制，建議一起設計）。
  evidence: `booking/service.cancel_reservation` 只在 `refundable > 0` 才呼叫 `payments.refund`；`cancel_by_request` 只寫 `status`、`cancel_reason`。
- source_spec: `spec-6-2-取消場地預約與退費.md`
  summary: 【給 Story 6.4】可退金額以 `reservation.amount_payable` 計算（`booking/payable.cancel_refund`），不讀付款帳本的淨額。目前不變式成立：`confirmed` 只由 `apply_paid` 產生（必有等額付款列），6.2 每筆預約只會取消一次、不會有部分退款，萬一不一致 `payments.refund` 會以 `NO_PAYMENT_TO_REFUND`／`REFUND_EXCEEDS_PAYMENT` 回滾整筆（不會多退）。6.4 場地停用取消也會對預約退款，須重看；若可能出現部分退款或無付款列的 `confirmed`，改為以帳本淨額（已付 − 已退）計算並處理這兩個錯誤碼。（嚴重度未驗證：目前無可觸發的路徑）【6.4 檢查後結案（2026-11-16）：confirmed 只由付款產生、預約只會取消一次，refund 也以帳本上限把關；6.4 以 `amount_payable` 全額退款，不經 `reservation_refund`。】
  evidence: `repository.confirm_reservation` 只被 `ReservationSource.apply_paid` 呼叫；6.4 尚未實作。

## Deferred from: code review of spec-6-3-會員票券退費.md (2026-11-16)

- source_spec: `spec-6-3-會員票券退費.md`
  summary: 票券退費金額四捨五入為 0 時（票價低、次數多或手續費高），`request_refund` 不寫退款列、直接作廢票券，因此沒有 `staff_id` 或時間可查是誰作廢的；NFR-8 只要求退款列記 `staff_id`。專案目前沒有稽核紀錄機制，待稽核機制成形（Epic 7 稽核範圍）後補。（嚴重度：中） 另見 Story 7.3 條目「取消停權沒有記錄是誰取消」（同屬稽核機制，建議一起設計）。
  evidence: `access/payable.request_refund` 在 `amount <= 0` 時只呼叫 `apply_refunded(uow, source_id, 0)`；`member_ticket` 無取消者欄位。
- source_spec: `spec-6-3-會員票券退費.md`
  summary: 【Story 9.2 已處理（2026-11-20）：`PUT /rule-parameters/{key}` 檢查 `punch_card_fee_rate` 介於 0～1（含），見 `rules/ranges.py`、`test_rule_parameters.py`】【給 Epic 9 規則參數維護】Epic 9 提供規則參數編輯端點時，編輯 `punch_card_fee_rate` 必須檢查值介於 0 到 1（含），否則填錯會讓 `punch_card_refund` 拋 `ValueError`，所有計次卡的退費試算與退費都回 500。目前只能直接改資料庫，預設 0.10。
  evidence: `domain/refund.punch_card_refund` 在 `fee_rate` 不在 0..1 時拋 `ValueError`；`access/payable._refund_quote` 讀 `uow.rules.get("punch_card_fee_rate")` 後直接傳入，無範圍檢查；目前無編輯端點。

## Deferred from: code review of spec-6-4-場地停用時取消既有場地預約.md (2026-11-16)

- source_spec: `spec-6-4-場地停用時取消既有場地預約.md`
  summary: 受影響預約超過 1000 筆時，前端一律帶的 `seen_reservations` 超過 schema `max_length=1000` 上限，PATCH 回 400，該場地無法停用。此規模對運動中心不實際；真的需要時改為分批取消，或超過上限時改以筆數與退款總額比對。（嚴重度：低）
  evidence: `venues/schemas.py` `VenueUpdate.seen_reservations` 的 `Field(max_length=1000)`；`venues/service.py` 第 ⑤ 步以集合比對 (id, 狀態)。
- source_spec: `spec-6-4-場地停用時取消既有場地預約.md`
  summary: 購票與場地停用同時發生的並行測試。`access/payable._lock_and_load` 讀場地不上鎖（鎖順序維持 member → ticket_type），停用瞬間最多多賣出一張票，已售出的票本來就不受停用影響；目前並行測試只涵蓋停用對建立預約、付款。待補一個斷言「最多多賣一張、不死結」的並行測試。（嚴重度：低）
  evidence: `access/payable.py` `_lock_and_load` 的場地檢查；`tests/concurrency/test_venue_closure_race.py` 無購票案例。
## Deferred from: code review of spec-7-1-未到場判定與記點.md (2026-11-16)

- `suspension` 表沒有「同會員停權期間不重疊」的約束，`created_at` 也沒有預設值。Story 7.2 實作自動停權時決定要用資料庫約束（EXCLUDE）還是在鎖內判斷，並一併決定 `created_at` 是否由程式傳入。（嚴重度：低）
  【已處理（Story 7.2，2026-11-17）：不加 EXCLUDE 約束。`record_violation` 先 `identity.lock_member`，鎖內判斷「目前是否停權中」，不是才 INSERT `suspension`；`created_at` 由程式傳 `uow.now`。`test_suspension_race.py` 以並行與「占住會員列」的確定性測試保護】
  evidence: `migrations/versions/0016_violation_suspension.py` 的 `suspension` 定義。


## Deferred from: spec-7-2-自動停權與停權檢查.md (2026-11-17)

- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【8.3 已處理（2026-11-18）：`EnrollmentSource._lock_and_check` 在鎖會員後呼叫 `assert_not_suspended`，`test_enrollment.py` 已補報名被擋；停權中取消既有報名（8.5）仍待；8.4 已處理（2026-11-18）：`join_waitlist` 與付款報名共用 `lock_and_check_enrollable`（含 `assert_not_suspended`），`test_waitlist.py` 補候補被擋與停權前已候補維持有效】給 Story 8.3、8.4：課程報名與加入候補要呼叫 `compliance.public.assert_not_suspended(uow, member_id, today)`（`today` 用 `taipei_date(uow.now)`，在鎖住會員列後呼叫），並補 epics 7.2 AC2（報名與候補被擋，回 422 `SUSPENDED`）的報名部分測試；停權中取消既有報名、停權前已報名維持有效（AC3、AC6 的報名部分）也要各補測試。
  evidence: 7.2 只接了場地預約（4.5 檢查順序 ③）；課程模組尚不存在。
- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【Story 7.3 已改為以違規 id／suspension.trigger_violation_id 判斷（migration 0017），本條作廢】點數用 `created_at` 大於「最近一次未取消停權的 `created_at`」計算（決定 D1）。已知例外：同一會員有兩筆預約在同一次排程 tick 被判未到場時，第二筆違規的 `created_at` 與停權相同，被「大於」排除，少算 1 點。很罕見，本張不處理；若要精確，需在 `violation` 或 `suspension` 新增欄位（如停權當下的違規 id）並寫 migration。
  evidence: `compliance/repository.py` `count_points`；觸發停權與同 tick 的下一筆違規共用同一個 `uow.now`。（嚴重度：低）

## Deferred from: code review of spec-7-2-自動停權與停權檢查.md (2026-11-17)

- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【Story 7.3 已處理（2026-11-17）：suspension 新增 trigger_violation_id，點數與觸發集合以違規 id 判斷；同一次排程多筆違規不再少算，見 test_violations.py::test_D1_*】【給 Story 7.3】同一次排程 tick 內多筆違規少算點數的實際情境（上方「點數用 created_at…已知例外」條目補充）：同一會員有多筆未到場在同一次排程 tick 處理時（例如 api 停機後重啟、筆電休眠後恢復、用開發時鐘一次快轉多天），違規的 created_at 會與停權相同，停權後的點數會少算。示範與測試時這種情況不少見，不是罕見情況。建議 7.3 處理撤銷與取消停權時一併評估：在 `suspension` 存觸發的違規 id（需新增 migration），點數改以違規 id 為基準。（嚴重度：中）
  evidence: `compliance/repository.py` `count_points`；`booking/no_show_job.handle` 每筆違規共用該次 tick 的 `now`。
- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【Story 9.2 已處理（2026-11-20）：`suspension_days`（1～3650）、`suspension_threshold`（1～1000）皆為整數範圍檢查，非數字回 400，見 `rules/ranges.py`】【給 Epic 9 規則參數維護】編輯 `suspension_days` 須為 ≥ 1 的整數、`suspension_threshold` 須為 ≥ 1 的整數；否則 `_evaluate_suspension` 會算出結束日早於開始日（等於沒停權），或 0 點門檻使每次記點都停權，非數字則讓 `record_violation` 整筆回滾。與 6.3 留下的 `punch_card_fee_rate` 範圍檢查放在同一處實作（見 `spec-6-3-會員票券退費.md` 條目，互相引用）。目前只能直接改資料庫。
  evidence: `compliance/service.py` `_evaluate_suspension` 以 `int(uow.rules.get(...))` 直接使用，無範圍檢查；目前無規則編輯端點。
- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【Story 7.3 已處理（2026-11-17）：find_active_suspension 與 count_points、取消停權都以 trigger_violation_id 排序；重疊停權測試見 test_violations.py::test_重疊停權_*】【給 Story 7.3】「目前是否停權中」（`find_active_suspension`，取結束日最晚）與「點數基準」（`count_points`，取最晚 `created_at`）在停權重疊或 7.3 取消部分停權時可能不一致；7.3 實作取消停權時，兩處要用同一個排序規則核對，並補重疊停權的測試。
  evidence: `compliance/repository.py` `count_points`、`find_active_suspension`。
- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【Story 7.4 已處理（2026-11-17）：改回傳具名型別 `ActiveSuspension`（frozen dataclass：id、start_date、end_date、trigger_violation_id），`assert_not_suspended`、`_summary` 與測試呼叫端一併更新；經 `compliance.public` 匯出】`compliance.public.active_suspension` 回傳裸 `dict | None`（欄位名與 SQL 相同），7.3、7.4 與 Epic 8 開始使用後，評估改為 TypedDict，避免他模組依賴欄位名。
  evidence: `compliance/service.py` `active_suspension`、`public.py`。
- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: 【Story 7.3 已補（2026-11-17）：尚未開始、已取消不擋預約、重疊、已取消不擋新停權，見 test_violations.py】停權檢查的測試缺口（目前資料流下不易出現）：停權尚未開始（`start_date > today`）、已取消停權擋預約路徑、重疊停權（`ORDER BY end_date DESC`）、「取消的停權不擋新停權」。7.3 加入取消停權後一併補。
  evidence: `tests/integration/test_suspension.py`；`find_active_suspension` 的條件。
- source_spec: `spec-7-2-自動停權與停權檢查.md`
  summary: `record_violation` 內的 `lock_member` 是為了鎖內判斷停權，但不強制呼叫端先鎖會員；Epic 8 課程缺席記點的呼叫端要在鎖任何場地或課程列之前先鎖會員（鎖順序 member → venue/其他），否則可能與建立預約死結。
  evidence: `compliance/service.py` `record_violation` docstring「呼叫端須已鎖住會員列」；`booking/no_show_job.handle` 已依此順序。

## Deferred from: Story 7.3 違規紀錄查詢與撤銷 (2026-11-17)

- source_spec: `spec-7-3-違規紀錄查詢與撤銷.md`
  summary: 「看自己的違規」沒有對應的權限鍵（依指示不新增），會員「我的紀錄」違規分頁的前端權限暫用 `reserve`；若日後新增 `view_own_violations` 之類的鍵，要改 `recordTabs.ts`，並更新 `/auth/me` 相關測試。後端以登入身分分流，不受影響。
  evidence: `frontend/src/features/records/recordTabs.ts`、`compliance/router.py` `require_violation_viewer`。
- source_spec: `spec-7-3-違規紀錄查詢與撤銷.md`
  summary: `REASON_REQUIRED` 錯誤碼 2.7 已用於「駁回時須填寫原因」，7.3 共用同一個 code，故訊息統一改為「請填寫原因」（後端 `identity/errors.py`、`compliance/errors.py`、前端 `ERROR_MESSAGES` 三處同步）。文件 C 的錯誤碼表若寫了原文，要同步。
  evidence: `app/platform/errors.py` `register_errors` 不允許同 code 不同內容。
- source_spec: `spec-7-3-違規紀錄查詢與撤銷.md`
  summary: 撤銷「已期滿」停權的觸發違規時，只撤銷違規、不取消停權（人的決定）；7.4 若要在個人頁顯示「停權曾被撤銷取消」不在本張範圍。`GET /violations` 不分頁，若單一會員違規筆數日後很多再補分頁。
  evidence: `compliance/service.py` `_revoke`。
- source_spec: `spec-7-3-違規紀錄查詢與撤銷.md`
  summary: 營運主管具 `revoke_violation` 但沒有 `maintain_member`，進不了「會員查詢」頁，只能從側欄「違規撤銷」直接輸入會員編號查詢；若要讓營運主管也能從卡片進入，要另外決定會員查詢頁的權限。
  evidence: `permissions.py`（`maintain_member` 僅 front_desk）、`StaffShell.tsx`。

## Deferred from: code review of spec-7-3-違規紀錄查詢與撤銷.md (2026-11-17)

- source_spec: `spec-7-3-違規紀錄查詢與撤銷.md`
  summary: 【Story 8.8 已處理（2026-11-19）：`roll_call` 先鎖會員再鎖場次，`revoke_by_source` docstring 已註明】【給 Story 8.8】`revoke_by_source` 的呼叫端須在鎖任何場地、課程列「之前」先鎖會員（`identity.lock_member`），否則 `_revoke` 內才鎖會員，可能與建立預約（會員 → 場地）形成死結；與 `record_violation` 的要求相同。8.8 實作時請照此順序，並考慮在 `revoke_by_source` docstring 寫明。
  evidence: `compliance/service.py` `_revoke`、`revoke_by_source`（內部才鎖會員）；7.2 條目「`record_violation` 內的 `lock_member` …」同一規則。
- source_spec: `spec-7-3-違規紀錄查詢與撤銷.md`
  summary: 取消停權沒有記錄是誰取消、何時取消、因撤銷哪一筆違規（只改 `suspension.cancelled`）；日後爭議時查不出停權為何消失。專案目前沒有稽核紀錄機制，要與 6.2、6.3 留下的稽核條目（員工取消預約、票券作廢查不到操作員）、2.x 的員工端點稽核條目一起設計（新增稽核表或欄位，需 migration）。嚴重度：低（未驗證）。
  evidence: `compliance/repository.py` `cancel_suspension` 只 `UPDATE suspension SET cancelled = true`；`_revoke` 已記 `violation.revoked_by`／`revoked_at`，可由違規反查，但停權本身沒有欄位。另見 `spec-6-2-取消場地預約與退費.md`、`spec-6-3-會員票券退費.md` 條目。

## Deferred from: Story 7.4 個人頁與會員查詢顯示違規點數與停權 (2026-11-17)

- source_spec: `spec-7-4-個人頁與會員查詢顯示違規點數與停權.md`
  summary: 【給文件 B／C 同步】7.4 刻意偏離 epics：不在 `GET /members/me`、`GET /members?q=` 加 `violation_points`、`suspension_end_date`（會造成 identity ↔ compliance 互相引用），改為 `GET /api/v1/violations/summary`（會員本人，員工 403）與 `GET /api/v1/members/{member_id}/suspension`（`revoke_violation`；`{member_id}` 為內部 id；會員一律 403）。`GET /violations` 另新增頂層 `member: {id, member_no, name}`。同步 .docx 時照實作寫；依規則不改 .docx。
  evidence: `compliance/router.py`、`compliance/schemas.py`；與 5.10 的 `GET /counter/members/{member_no}/tickets` 同一種處理。
- source_spec: `spec-7-4-個人頁與會員查詢顯示違規點數與停權.md`
  summary: 個人頁仍不顯示「停權曾被撤銷取消」的紀錄（沿用 7.3 的取捨）；若要顯示，需新增欄位或稽核紀錄（見 7.3 條目「取消停權沒有記錄操作員與原因」）。
  evidence: `frontend/src/features/identity/ProfilePage.tsx` 只顯示 `suspension_end_date`。
- source_spec: `spec-7-4-個人頁與會員查詢顯示違規點數與停權.md`
  summary: 【給文件 B／C 同步，順帶評估】員工端為了取得內部 id，`GET /violations` 新增的頂層 `member` 與會員卡片已由 `GET /members?q=` 取得的資料重複；卡片與 `/s/violations` 每次查詢都多發一次 `GET /members/{member_id}/suspension`（卡片的摘要不重試、每次打開重新查詢，是已同意的取捨）。若日後要減少請求，可讓 `GET /members?q=` 直接帶 `member.id` 之外的摘要，但會造成 identity ↔ compliance 互相引用，需先重新決定模組邊界。嚴重度：低。
  evidence: `compliance/schemas.py` `ViolationListOut.member`；`frontend/src/features/members/MemberCard.tsx` `MemberViolationSummary`、`frontend/src/features/violations/StaffViolationsPage.tsx` `useMemberSuspension`。
- source_spec: `spec-8-1-課程維護.md`
  summary: 場地改為非課程制、縮小容量或停用／維修後，既有課程（`course.classroom_id`）與名額不會重新檢查；課程仍掛在不再是課程制或容量不足的教室。與 5.1 票種的 `ticket_type`／場地改模式（第 431～432 行）同源，需和場地維護一併決定（例如場地 PATCH 時檢查是否有課程引用，或課程維護時標示異常）。
  evidence: `venues/service.py` 的場地更新不查詢 `course`；`courses/service.py` 只在新增與修改課程時檢查 `usage_mode` 與 `capacity`（僅在有改教練／教室／名額時）。
- source_spec: `spec-8-1-課程維護.md`
  summary: 課程維護的並行競態：`PATCH /courses` 只鎖課程列，不鎖教室列；與同時發生的場地容量縮小（venues PATCH）互不排隊，可能讓名額大於新容量。窄窗口、僅營運主管與系統管理員同時操作才會發生。
  evidence: `courses/service.py` `update_course`；場地鎖順序為 member → venue → 其他列，課程維護沒有會員，若要補鎖須在鎖課程前先鎖教室並跑並行測試。【「有改教室」的情況已於 2026-11-20 在 story-9.1 分支處理：改教室時鎖舊＋新教室列，見下方 8.1 並行死結條目；只改名額、不改教室時仍未鎖教室列。】
- source_spec: `spec-8-1-課程維護.md`
  summary: 【給 Story 8.2、8.3】`course_session` 表本張只建結構、沒有寫入程式。8.2 寫入場次時要自行填 `session_date`（台北日期，DB CHECK 要求與 `start_at` 一致）、鎖課程列（與 8.1 的 `PATCH /courses` 同序，避免改教練與排場次互相等待 EXCLUDE）；停課時 EXCLUDE 只對 `status='open'` 生效。8.3 的報名端要檢查 `course.status='active'`（8.1 AC7 的「報名被拒」部分）並補測試。8.2 的 `COURSE_SCHEDULE_CONFLICT` 不帶 `details.context`（前端依此顯示 EXPERIENCE 原建議行）。
  evidence: `migrations/versions/0018_course.py`；`frontend/src/shared/errors.ts` `suggestionForError`。
- source_spec: `spec-8-1-課程維護.md`
  summary: 【seed-demo 沒有示範課程：Story 10.3 已處理（2026-11-21）：改以獨立 CLI `seed-flow-c`（`app/cli/flow_c.py`）建立示範課程「晨間瑜伽」、場次與流程 C 會員，須在 dev 時鐘 2026-11-05 執行；流程見 `docs/demo/flow-c.md`，seed-demo 本身仍無課程】【給文件 B／C／D 同步】新資料表 `course`、`course_session`（migration 0018，含兩條 EXCLUDE `ex_course_session_classroom`／`ex_course_session_coach`）；新端點 `GET／POST／PATCH /courses`、`GET /coaches`；新錯誤碼 `INVALID_COACH`、`COURSE_VENUE_NOT_CLASSROOM`、`SEAT_LIMIT_EXCEEDS_CAPACITY`（422）、`COURSE_SCHEDULE_CONFLICT`（409，details 含 `context` 與 `sessions`）；`COURSE_SCHEDULE_CONFLICT` 的建議行與 EXPERIENCE 第 277 行不同（改課程教練／教室時為「請改選其他教練或教室，或先調整衝突的場次。」）；`price` 與 `seat_limit` 至少 1（epics 未寫下限）；`seed-demo` 沒有示範課程。
  evidence: `spec-8-1-課程維護.md` Design Notes。
- source_spec: `spec-8-1-課程維護.md`
  summary: 課程維護沒有稽核與樂觀鎖：兩位營運主管同時編輯同一門課，後存者以舊畫面比對差異送出，只會送出自己改的欄位（不會覆蓋對方沒碰的欄位），但可能覆蓋對方剛改的同一欄位；課程無 `updated_at`。嚴重度：低。
  evidence: `frontend/src/features/courses/CourseForm.tsx` 以編輯時的列比對差異；比照票種（5.1 Triage #14）。

## Deferred from: code review of spec-8-1-課程維護.md (2026-11-18)

- courses 缺「不 import 他模組 repository／router」的靜態檢查（spec Task 4 勾選但無檢查或人工確認紀錄）；目前只 import `identity.public`、`venues.public`。可併入日後的模組依賴檢查。
- 【Story 8.10 已處理（2026-11-19）：見 `tests/concurrency/test_enrollment_concurrency.py`】缺並行測試（同課程兩個 PATCH、PATCH 對 `course_session` 寫入）；屬 Story 8.10 範圍。
- 【Story 8.7 決定不加索引：課表與名單查詢量小（NFR-2 規模），規格禁 migration】`course.coach_id`、`course.classroom_id`、`course_session.coach_id` 無一般 FK 索引；8.2／8.7 依實際查詢再決定。

## Deferred from: spec-8-2-課程場次排定與停課.md (2026-11-18)

- source_spec: `spec-8-2-課程場次排定與停課.md`
  summary: 【Story 8.3 已處理（2026-11-18）：`cancel_session` 同交易取消報名、`enrolled` 全額退款、通知 `session_cancelled`，對話顯示人數與退款總額；已開始場次改為 422 `SESSION_STARTED` 不可停課】停課連動未做：停課目前只把場次改為 `cancelled`（`courses/service.py` `cancel_session`），因 `enrollment` 表要到 8.3 才建立。8.3 起須在同一交易補：有效報名全部 `cancelled`、`enrolled` 者呼叫 Story 6.1 全額退款、`waitlisted`／`pending_payment` 不退款、每位會員通知 `session_cancelled`（payload 依 spec-2-9）、停課確認對話顯示受影響人數與退款總額（`ConfirmCancelSessionDialog.tsx` 目前只寫「停課後無法復原。」）。鎖順序 member → 場次／課程 → 報名列；一次影響多位會員照 6.4（先讀、依 member_id 鎖、重讀、有新會員回 409）。已開始或已過去的場次目前仍可停課，有報名後須一併決定是否擋下。
  evidence: epics Story 8.2 原文三條 AC —— (1) Given 場次有 2 位 `enrolled`（各付 400）、1 位 `waitlisted`、1 位 `pending_payment`／When 營運主管停課／Then 4 筆報名皆 `cancelled`；2 位 `enrolled` 各有一筆 400 的退款；候補與待繳費者無退款；(2) And 4 位會員各收到一則 `session_cancelled` 通知；(3) Given 停課過程中任一步失敗／When 交易回滾／Then 場次與報名維持原狀，無退款列。（(1)(2) 同屬一個 Given。）
- source_spec: `spec-8-2-課程場次排定與停課.md`
  summary: 【Story 8.3 已處理（2026-11-18）：會員分支與人數已補、permission matrix 已改 SPLIT、課程下架已擋報名】`GET /sessions` 目前只有 `manage_course` 分支且不回報名與候補人數（E-17）；8.3 須在同一端點補會員分支（只回未下架、`open`、尚未開始的場次，`status`／`from`／`to`／`course_id` 參數對會員無效、不回人數，含剩餘名額與依身分別算的實付金額），並讓 `manage_course` 分支附報名與候補人數；`test_permission_matrix.py` 的 `GET /api/v1/sessions` 列屆時由 `EXPECTED_ROLES` 改列 `SPLIT`。8.3 也要檢查 `course.status='active'`，並確認 8.2 前端場次面板接上人數。
  evidence: `courses/router.py` `list_sessions` 掛 `require("manage_course")`；sprint-change-proposal-2026-11-12 E-17。
- source_spec: `spec-8-2-課程場次排定與停課.md`
  summary: 【給文件 B／C／D 同步】新端點 `POST /courses/{course_id}/sessions`、`GET /sessions`（`status`／`from`／`to`／`course_id`）、`POST /sessions/{session_id}/cancel`，皆 `manage_course`；新錯誤碼 `SESSION_ALREADY_CANCELLED`（409）；排定另沿用 booking 的 `OUTSIDE_OPENING_HOURS`、`SLOT_IN_PAST`（開始時間 ≤ 現在回 422，epics 未寫、屬本張防呆）；新純函式 `domain/time_slots.within_venue_hours`（不要求整點、同日）；`COURSE_SCHEDULE_CONFLICT` 排定時不帶 `context`，`details.sessions` 另含 `course_id`。`GET /sessions` 的 `status=ended` ＝ `open` 且 `end_at <= now`；已停課的過去場次只算 `cancelled`。
  evidence: `spec-8-2-課程場次排定與停課.md` Design Notes。
- source_spec: `spec-8-2-課程場次排定與停課.md`
  summary: 前端排定場次的 `OUTSIDE_OPENING_HOURS` 沿用全域訊息「所選時段不在開放時間內（開放 HH:MM–HH:MM）」，但全域建議行「請改選開放時間內的整點時段。」是給場地預約的，課程不要求整點，所以 `sessionServerError` 刻意不帶建議行；EXPERIENCE.md 未定課程排定的營業時間錯誤文案，若定稿要補。
  evidence: `frontend/src/features/courses/courseRules.ts` `sessionServerError`。

## Deferred from: code review of spec-8-2-課程場次排定與停課.md (2026-11-18)

- 已開始或已結束的 `open` 場次仍可停課，面板也沒有「已結束」標示；8.3 連動退款時須決定是否限制，避免對已上完的課退款。
- 停課沒有記錄 `cancelled_at`／`cancelled_by`；8.3 退款與通知若需要再加（unverified medium）。
- 場次面板關閉後焦點是否回到「場次：{name}」觸發鈕、開啟時是否捲入視野，需對照 EXPERIENCE.md 實測（unverified medium）。
- `test_course_sessions.py` 以 import 時的 `datetime.now()` 組時間，22–24 時執行可能跨午夜；需在 22:00 後實跑確認（unverified medium）。

## Deferred from: spec-8-3-瀏覽與報名課程.md (2026-11-18)

- source_spec: `spec-8-3-瀏覽與報名課程.md`
  summary: 【Story 8.4 已處理（2026-11-18）：候補確認對話、「加入候補」鈕、順位徽章、`SESSION_FULL` 建議行與 `/pay` 名額被搶的候補詢問皆已補】【給 Story 8.4】epics 8.3 AC「額滿時前端詢問是否加入候補」本張延後：`/m/courses` 額滿只顯示「額滿」徽章且不提供報名鈕，`/pay` 遇 `SESSION_FULL` 只顯示「這個場次已額滿」、不帶建議行。8.4 須補：候補確認對話（EXPERIENCE.md 第 311 行）、「加入候補」鈕與順位顯示、`errors.ts` 的 `SESSION_FULL` 建議行「您可以加入候補」，以及付款當下名額被搶時的候補詢問（EXPERIENCE.md 第 366 行）。
  evidence: 本張 Never 段；`MemberCoursesPage.tsx` 與 `shared/errors.ts` 的 `SESSION_FULL` 註解。
- source_spec: `spec-8-3-瀏覽與報名課程.md`
  summary: 已開始（`start_at <= now`）的場次不可停課（422 `SESSION_STARTED`），這是 epics 8.2 未寫的決定（避免對已上完的課退款）；停課對話對此碼用專屬文案「場次已開始，無法停課」，與會員報名用的全域文案（EXPERIENCE.md 第 270 行）不同。需要時可回頭改 epics／EXPERIENCE.md 對齊。
  evidence: `courses/service.py` `cancel_session`、`ConfirmCancelSessionDialog.tsx` `failure()`。
- source_spec: `spec-8-3-瀏覽與報名課程.md`
  summary: 【Story 8.10 決定維持現狀、不鎖課程列；並行測試（`tests/concurrency/test_enrollment_concurrency.py`）僅驗證不超額、不 5xx，實測未撞出競態窗口，並未驗證此競態】報名的課程狀態競態：`prepare` 只鎖 `course_session` 列、讀課程 `status` 不上鎖，與同時發生的 `PATCH /courses`（下架）互不排隊，下架瞬間仍可能有一筆報名成功（下架本就不影響既有報名，後果輕）。8.10 並行測試若要驗證可一併決定是否鎖課程列。
  evidence: `courses/payable.py` `_lock_and_check`；epics 8.3「prepare 鎖 course_session 列」。
- source_spec: `spec-8-3-瀏覽與報名課程.md`
  summary: 同 key 並行重送的回放回應 `item_name` 可能為空字串：後到者在 `prepare` 就遇到 `ALREADY_ENROLLED`，`pay_online` 以 `REPLAYABLE_CODES` 重查回放，回放時 `_replay` 再呼叫 `prepare` 又拋錯，項目名稱留空（金額與 payment_id 正確）。前端付款成功頁會顯示「，已付 NT$ …」前面少項目名。
  evidence: `payments/service.py` `_replay`；`test_enrollment.py::test_同key重送_只一筆報名一筆付款_回第一次結果` 只驗 payment_id。
- source_spec: `spec-8-3-瀏覽與報名課程.md`
  summary: 【給文件 B／C／D 同步】新資料表 `enrollment`（migration 0019，partial unique `uq_enrollment_active`）；`GET /sessions` 改為會員（剩餘名額、實付金額）與 `manage_course`（附 `enrolled_count`、`waitlist_count`、`pending_count`、`refundable_total`）分流；`POST /payments` 新增 `source_type=enrollment`（target＝場次 id）；`POST /sessions/{id}/cancel` 連動報名取消、退款與通知，已開始場次 422；新錯誤碼 `SESSION_FULL`、`ALREADY_ENROLLED`、`SESSION_ENROLLMENT_CHANGED`（409）、`COURSE_INACTIVE`、`SESSION_NOT_OPEN`、`SESSION_STARTED`（422）；新頁 `/m/courses`（`enroll`），會員導覽加「課程」。
  evidence: `spec-8-3-瀏覽與報名課程.md`。
- source_spec: `spec-8-3-瀏覽與報名課程.md`
  summary: 【Story 8.9 已處理（2026-11-19）】付款成功後 `return_to` 暫指 `/m/courses`（我的紀錄的報名分頁要到 8.9 才有）；8.9 建立「課程報名」分頁後改導向該分頁，並把 `waitlist_promoted`、`session_cancelled` 等通知加入 `AVAILABLE_TARGETS`。
  evidence: `MemberCoursesPage.tsx` `ENROLL_RETURN_TO`。


## Deferred from: code review of spec-8-3-瀏覽與報名課程.md (2026-11-18)

- 【Story 8.9 已處理（2026-11-19）：場次清單依狀態顯示徽章】會員場次清單沒標示「已報名／停權」，已報名場次的報名鈕仍可按，要到付款頁才得 `ALREADY_ENROLLED`。欄位已於 8.4 加入（`already_enrolled`，`service.list_sessions`），8.9 只剩畫面（已報名徽章、報名鈕處理）。（`courses/repository.py` `list_open_sessions_for_member`）
- 【Story 8.5 已處理（2026-11-19）：`apply_refunded` 報名須存在且已 `cancelled`，否則 `NOT_FOUND`／`ENROLLMENT_NOT_CANCELLABLE`，`test_cancel_enrollment.py` 已補】`EnrollmentSource.apply_refunded` 只驗報名存在、不驗 `cancelled`。（`courses/payable.py`）

## Deferred from: spec-8-4-額滿候補與候補截止.md (2026-11-18)

- source_spec: `spec-8-4-額滿候補與候補截止.md`
  summary: 【Story 8.6 已處理（2026-11-19）：空位保留給候補——額滿＝占用數＋有效候補數（未到截止）≥ 名額；調高 `seat_limit` 與截止空檔由 `promote_waitlist_sweep` job 補掃，遞補已與截止判斷一致，見 `test_promote_waitlist.py`】【給 Story 8.6】有空位時候補者與直接報名的優先順序未定：8.3 的直接付款報名在有空位時仍可插隊，候補者排隊期間若出現空位，新會員可能先搶走。須決定並實作遞補與直接報名的優先規則。兩個觸發情境都要涵蓋：①營運主管調高 `seat_limit` 後出現空位（沒有人取消，也不會觸發 8.5 的遞補）；②截止 job 執行前的空檔：已過候補截止點但 `cancel_waitlist_at_cutoff` 尚未跑（tick 每 30 秒），此時候補者仍為 `waitlisted`，取消報名觸發的遞補須與截止判斷一致（已過截止點者不得被遞補）。
  evidence: `courses/payable.py` `_lock_and_check`（只看占用數）；`courses/jobs.py`；epics 8.6。
- source_spec: `spec-8-4-額滿候補與候補截止.md`
  summary: 【給文件 B／C／D 同步】新端點 `POST /sessions/{session_id}/waitlist`（`enroll`；回 `WaitlistOut`：`enrollment_id`、`session_id`、`status`、`position`）；新錯誤碼 `SESSION_NOT_FULL`（422）、`WAITLIST_CLOSED`（422，`details.waitlist_cutoff_hours`）；新排程 job `cancel_waitlist_at_cutoff`（候補到開始前 `waitlist_cutoff_hours` 小時含剛好即取消、通知 `waitlist_cancelled`、不退款不記違規）；`GET /sessions` 會員分支新增 `waitlist_open`、`my_waitlist_position`、`waitlist_cutoff_hours`。候補順位為派生值（`(enrolled_at, id)` 名次），不存欄位。
  evidence: `spec-8-4-額滿候補與候補截止.md`。

## Deferred from: code review of spec-8-4-額滿候補與候補截止.md (2026-11-18)

- 【Story 8.10 已處理 `join_waitlist` 並行（同時加入候補的順位、同人連點），見 `tests/concurrency/test_enrollment_concurrency.py`；cutoff job 的 course_session 鎖序阻塞測試仍未做，條目保留】候補截止 job 的 course_session 鎖序與 `join_waitlist` 併發沒有測試：`test_waitlist_cutoff_race.py` 三個測試只靠會員鎖與 `SKIP LOCKED`，把 `get_session_for_enroll(..., for_update=True)` 拿掉或換鎖序都不會失敗；`join_waitlist` 本身（兩人同時加入的順位與 `enrolled_at` 同刻排序、同人連點的 `uq_enrollment_active` 後備）也無併發測試。目前 job 只改 enrollment 狀態，影響小。補法：另開一條連線 `SELECT … FROM course_session FOR UPDATE`，斷言 `handle` 會阻塞到放鎖後才完成。（`courses/jobs.py`、`tests/concurrency/test_waitlist_cutoff_race.py`）

## Deferred from: spec-8-5-取消報名.md (2026-11-19)

- source_spec: `spec-8-5-取消報名.md`
  summary: 【Story 8.6 已處理（2026-11-19）：`cancel_enrollment` 取消 `enrolled`／`pending_payment` 後同交易 `promote_waitlist`，鎖會員改為 `lock_waitlist_members`（先讀、依 member_id 鎖、再鎖場次）；`test_promote_waitlist.py` 已補 epics 8.5 AC5、AC8】【給 Story 8.6】取消報名後的遞補本張未做（`promote_waitlist` 尚不存在）：`courses/service.py` `cancel_enrollment` 在取消 `enrolled`／`pending_payment` 後須於同一交易呼叫 `promote_waitlist`（取消 `waitlisted` 不觸發；epics 8.5 AC5「待繳費取消後觸發遞補」、AC8「取消後場次有候補且距開始 > 2 小時，候補第 1 位改為 `pending_payment`」）。同時補這兩條的測試，並確認遞補與 8.4 截止判斷一致（見上方 8.4 給 8.6 的條目）。鎖順序 member → course_session → enrollment 已在 `cancel_enrollment` 完成，遞補時會再鎖候補者會員列，須照「不在持有場次鎖時再鎖會員」的做法（先讀、依 member_id 鎖、重讀）處理。
  evidence: `courses/service.py` `cancel_enrollment` docstring；epics 8.5、8.6。
- source_spec: `spec-8-5-取消報名.md`
  summary: 【Story 8.9 已處理（2026-11-19）】【給 Story 8.9】取消報名的前端畫面本張未做（報名紀錄頁要到 8.9 才建立）：8.9 的課程報名分頁須提供「取消報名」鈕與確認對話（顯示可退金額：`enrolled` 且距開始 ≥ `session_cancel_refund_hours_before` 小時為全額，否則 0；候補與待繳費無退款），呼叫 `POST /enrollments/{id}/cancel`（`schema.d.ts` 已有型別）；成功後顯示退款金額、錯誤依 `code` 分支（`ENROLLMENT_NOT_CANCELLABLE`、`SESSION_STARTED`，訊息已在 `errors.ts`，`SESSION_STARTED` 的通用文案是「無法報名」，取消情境須另寫）。可退金額需由後端提供或前端以同一規則算：建議 8.9 的清單回傳 `refundable_amount`，不在前端重寫退費規則。
  evidence: epics 8.5 分工「前端：查詢報名紀錄頁的『取消報名』與確認」。
- source_spec: `spec-8-5-取消報名.md`
  summary: 【給文件 B／C／D 同步】新端點 `POST /enrollments/{enrollment_id}/cancel`（`enroll`；回 `CancelEnrollmentOut`：`id`、`status`、`refund_amount`）；新錯誤碼 `ENROLLMENT_NOT_CANCELLABLE`（422）；`domain/refund.py` 新增 `session_refund`；使用規則參數 `session_cancel_refund_hours_before`（預設 24，既有）。停權中仍可取消報名。
  evidence: `spec-8-5-取消報名.md`。
- source_spec: `spec-8-5-取消報名.md`
  summary: 【Story 8.10 已處理（2026-11-19）：取消專屬文案由 8.9 完成，並行測試見 `tests/concurrency/test_enrollment_concurrency.py`】【Story 8.9 已處理（2026-11-19）】【給 Story 8.8、8.10】`SESSION_STARTED` 在取消情境的語意是「場次已開始，無法取消報名」，`errors.ts` 現有文案為報名／停課用；8.9 做畫面時另寫取消專屬文案。8.10 並行測試補：同一報名同時兩次取消只退一次、取消與停課同時發生（鎖順序 member → course_session → enrollment）。
  evidence: `courses/service.py` `cancel_enrollment`、`cancel_session`。

## Deferred from: spec-8-6-候補自動遞補與逾期處理.md (2026-11-19)

- source_spec: `spec-8-6-候補自動遞補與逾期處理.md`
  summary: 【給文件 B／C／D 同步】「空位保留給候補」的優先規則：場次「額滿」＝占用數（enrolled＋attended＋absent＋pending_payment）＋有效候補數（`waitlisted` 且距開始 > `waitlist_cutoff_hours`）≥ `seat_limit`。額滿時直接付款報名回 409 `SESSION_FULL`、加入候補照常可排隊；`GET /sessions` 會員分支的 `remaining_seats`（最低 0）與 `waitlist_open` 同此定義。已過候補截止點的候補者不再保留空位。
  evidence: `courses/payable.py` `is_full`、`effective_waitlist`；`courses/repository.py` `list_open_sessions_for_member`。
- source_spec: `spec-8-6-候補自動遞補與逾期處理.md`
  summary: 【給文件 B／C／D 同步】`POST /payments`、`GET /payments/preview` 新增選填 `enrollment_id`（`source_type=enrollment` 時與 `target`（場次 id）二擇一，違反回 400 `VALIDATION_ERROR`）；新錯誤碼 `ENROLLMENT_NOT_PAYABLE`（422，報名不是 `pending_payment`）；`PAYMENT_DEADLINE_PASSED` 同時用於課程待繳費逾期；他人的報名 404。新排程 job `expire_pending_enrollments`（`payment_deadline <= now` → `cancelled`、通知 `promotion_expired`、不記點、同交易遞補）與 `promote_waitlist_sweep`（補掃有候補且有空位、未到截止的場次）。遞補規則：開始前 > `waitlist_cutoff_hours`，`payment_deadline = min(now + payment_deadline_hours, start_at)`，`amount_payable` 依遞補當下身分別折扣，停權中候補者改 `cancelled`（不記點、不通知）續下一位。`request_hash` 沒帶 `enrollment_id` 時維持 `{source_type}:{target}`。
  evidence: `courses/service.py` `promote_waitlist`、`lock_waitlist_members`；`courses/jobs.py`；`payments/{schemas,router,service}.py`。
- source_spec: `spec-8-6-候補自動遞補與逾期處理.md`
  summary: 【Story 8.9 已處理（2026-11-19）】【給 Story 8.9】本張只做後端與 `errors.ts`／`schema.d.ts`，以下前端留給 8.9：報名紀錄頁待繳費列的期限與「前往付款」、會員首頁待繳費區併入課程待繳費、`/pay` 頁接 `enrollment_id`（呼叫 `POST /payments` 與 `GET /payments/preview` 帶 `enrollment_id`，`schema.d.ts` 已有型別）、`waitlist_promoted`／`promotion_expired` 通知點擊導向我的紀錄／課程報名、`ENROLLMENT_NOT_PAYABLE` 與 `PAYMENT_DEADLINE_PASSED` 的畫面處理。剩餘時間以 `server_now` 計算，遞補通知只寫時間點。
  evidence: epics Story 8.6 分工「前端」、`spec-8-6-候補自動遞補與逾期處理.md` Never。
- source_spec: `spec-8-6-候補自動遞補與逾期處理.md`
  summary: 【Story 8.10 已處理（2026-11-19）：見 `tests/concurrency/test_enrollment_concurrency.py`】【給 Story 8.10】`promote_waitlist` 遇到鎖前未讀到的新候補者即停止（座位留給補掃 job，最長一個 tick）；8.10 並行測試可補「取消報名與新候補加入同時發生」的鎖序與順位。逾期、補掃的並行與冪等已在 `tests/concurrency/test_promote_waitlist_race.py`。
  evidence: `courses/service.py` `promote_waitlist`。


## Deferred from: code review of spec-8-6-候補自動遞補與逾期處理.md (2026-11-19)

- source_spec: `spec-8-6-候補自動遞補與逾期處理.md`
  summary: 以 `enrollment_id` 付款（遞補後的待繳費）不檢查停權：遞補後才被停權的會員仍可付款成為 `enrolled`；需求未定（7.2 只規範停權前已「報名」維持有效），待人決定是否在 `_lock_and_check_pending` 加 `assert_not_suspended`。
  evidence: `courses/payable.py` `_lock_and_check_pending`。
- source_spec: `spec-8-6-候補自動遞補與逾期處理.md`
  summary: 【Story 8.9 已處理（2026-11-19）】【給 Story 8.9】`PAYMENT_DEADLINE_PASSED` 的建議行（`errors.ts` 約 181 行）寫「請重新預約。」，課程待繳費逾期時不適用，8.9 做畫面時另寫課程文案。
  evidence: `frontend/src/shared/errors.ts`。

## Story 8.7 實作（2026-11-19）

- source_spec: `spec-8-7-教練課表與報名名單.md`
  summary: 【Story 8.8 已處理（2026-11-19）】【給 Story 8.8】名單頁（`CoachRosterPage`）目前只顯示出缺席文字；8.8 要在同頁加「出席／缺席」切換（開始前 30 分鐘起）與送出 `POST /sessions/{id}/roll-call`，`RosterOut.members[].enrollment_id` 即 marks 用的 id。點名本人檢查請重用 `ensure_own_session`。
  evidence: epics Story 8.8、EXPERIENCE.md 第 110 行。
- source_spec: `spec-8-7-教練課表與報名名單.md`
  summary: 【給文件 B／C／D 同步】新端點 `GET /coach/sessions`（`view_own_schedule`；只回本人授課、未停課、今天（台北）起的場次，附已報名／名額／候補人數）與 `GET /sessions/{id}/roster`（`view_roster`；非本人授課或不存在皆 404；只列 `enrolled`／`attended`／`absent`，不含 `pending_payment`；回 `member_no`、`name`、`enrollment_id`、`status`，不含電話與 email）；已報名人數＝名單列數（含已點名者）。教練登入預設落地頁改為 `/s/schedule`。
  evidence: `courses/router.py`、`courses/service.py`、`spec-8-7-教練課表與報名名單.md`。

## Deferred from: Story 8.8 課程點名 (2026-11-19)

- source_spec: `spec-8-8-課程點名.md`
  summary: 【給文件 B／C／D 同步】新端點 `POST /sessions/{id}/roll-call`（`take_attendance`；body `marks: [{enrollment_id, result: attended|absent}]`，回 `session_id`、`revoked_enrollment_ids`）；新錯誤碼 `ROLL_CALL_NOT_OPEN`、`ROLL_CALL_CLOSED`、`ENROLLMENT_NOT_ROLLCALLABLE`（皆 422，窗口：開始前 30 分鐘～開始日台北 23:59:59；已停課 422 `SESSION_NOT_OPEN`；報名不屬於該場次 404；空 marks／重複 id 400）；`GET /sessions/{id}/roster` 新增 `roll_call_open`。缺席改出席撤銷違規原因「點名更正」、操作者為教練。
- source_spec: `spec-8-8-課程點名.md`
  summary: 【Story 8.10 已處理（2026-11-19）：見 `tests/concurrency/test_enrollment_concurrency.py`】【給 Story 8.10】並行測試補：點名與同會員的取消報名／停課同時發生（鎖順序 member → course_session → enrollment）。「同一報名並行標缺席只記一筆」「相反順序標同批報名不死結」已由 8.8 的 `tests/concurrency/test_roll_call_race.py` 涵蓋，不必重寫。
- source_spec: `spec-8-8-課程點名.md`
  summary: 【給文件 B／C／D 同步】`uq_enrollment_active` 的條件加上 `attended`、`absent`，改為 `status IN ('enrolled','waitlisted','pending_payment','attended','absent')`（migration 0020；原因：點名後狀態變為 attended／absent，舊索引不再視為已報名，會員可重複報名同一場次）。文件 C 第 141、196 行的索引描述要跟著改；`epics.md` Story 8.3 分工已同步。依規則不改 .docx。
  evidence: `backend/migrations/versions/0020_enrollment_unique_attended_absent.py`、`spec-8-8-課程點名.md` Spec Change Log。

## Story 8.9 實作（2026-11-19）

- source_spec: `spec-8-9-查詢報名紀錄.md`
  summary: 【給文件 B／C／D 同步】新端點 `GET /enrollments/me`（`enroll`；回 `MyEnrollmentOut`：`status`、`session{…}`、`waitlist_position`、`payment_deadline`／`server_now`（僅待繳費）、`refundable_amount`（僅已報名）、`cancellable`）；新頁分頁 `/m/records?tab=courses`；`/pay` 新增查詢參數 `enrollment_id`；首頁待繳費區併入課程報名。以下 deferred 條目已由 8.9 處理：取消報名前端、待繳費列與 `/pay` 接 `enrollment_id`、通知點擊導向、`PAYMENT_DEADLINE_PASSED` 課程文案、付款回跳、場次清單「已報名」徽章。
  evidence: `spec-8-9-查詢報名紀錄.md`。

## Deferred from: code review of spec-8-9-查詢報名紀錄.md (2026-11-19)

- 首頁待繳費區（`PendingPaymentPanel.tsx`）：課程或預約任一查詢失敗時該來源被靜默當成沒有資料。目前優雅降級，非 8.9 造成的退化；補一個「`/enrollments/me` 失敗、預約待繳費仍顯示」的測試即可鎖住。

## Story 8.10 實作（2026-11-19）

- 新增 `backend/tests/concurrency/test_enrollment_concurrency.py`（17 個測試，含報告輸出）。正式碼唯一改動：`courses/repository.py` `get_course(for_update=True)` 改為先單表鎖 `course` 再讀完整列（同課程並行 PATCH 會假 404，見 spec Change Log）。
- 「下架 vs 報名」並行測試實測 5 回合皆為 PATCH 先提交（報名 `COURSE_INACTIVE`），沒有實際撞出「下架瞬間報名成功」的窗口；該競態（報名路徑不鎖課程列）維持原決定，後果輕。
- `payment` 帳為 append-only（觸發器擋 DELETE），並行測試每回合以新報名 id 隔離，無法清空付款列。
- `cancel_session` 第 ③ 步（`repo.get_course(..., for_update=True)`）修正後「確實鎖到課程列」只從程式碼確認，沒有專門的阻塞測試。補法同 788 行：另開一條連線先 `SELECT … FROM course FOR UPDATE`，斷言停課會等到放鎖後才完成。（`courses/service.py` `cancel_session`、`courses/repository.py` `get_course`）

## Deferred from: code review of spec-8-10-課程名額並行正確性-r8 (2026-11-19)

- AC4（取消 vs 新會員報名）與「下架 vs 報名」並行測試無法證明確實撞到交錯窗口：兩者結果與誰先提交無關（下架 5 回合皆 PATCH 先提交）。要證明需以另一連線持鎖強制交錯。計時型並行測試的固有限制，非本張缺陷。

## Deferred from: code review of spec-9-1-檢視營運儀表板.md (2026-11-20)

- 營運儀表板的場地使用率（`open_time`／`close_time`）與滿班率（`seat_limit`）以「目前」的值計算：開放時間或名額改過後，歷史期間的數字會被回溯重算。spec 明定如此，且系統沒有場地／課程的異動歷史；要準確需新增異動快照或歷史表。待有異動紀錄／稽核需求（Epic 10）時一併決定。（`reporting/queries.py` `reservation_hours`、`course_fill`）

## Deferred from: Story 8.1 並行死結修正（2026-11-20，在 story-9.1 分支修正）

- source_spec: `spec-8-1-課程維護.md`
  summary: 【Story 8.1 的問題，已於 2026-11-20 在 story-9.1 分支修正；spec-8-1 未改】`PATCH /courses/{id}` 只鎖課程列（spec-8-1 第 27 行），兩個請求把不同課程改成同一教練同一時段，約 45% 在 `sync_future_sessions` 的 UPDATE 因教練時段 EXCLUDE 約束互等而死結（`DeadlockDetected`，500，不是 EXCLUDE 違反所以沒轉成 409）；兩門課互換教練（乙→丙、丙→乙）時只鎖「新」教練仍會死結。新增場次（`POST /courses/{id}/sessions`）同樣只鎖課程列，與 PATCH 有同類風險。8.1 review 曾以「需並行才會出現」駁回相近問題。
  修法：比照 Story 4.5，`courses/service.py` 的 `_lock_schedule` 在鎖完課程列後先鎖教練（`identity.lock_staff`，id 由小到大）、再鎖教室（`venues.get_venue(for_update=True)`，id 由小到大）；PATCH 有改教練或教室時鎖「舊＋新」，POST 場次鎖課程目前的教練與教室。鎖順序固定 course → staff → venue；其他流程（場地 PATCH 的 member → venue、員工 PATCH、停課的 course → session、報名點名的 member → session → enrollment）都不會在持有 venue／staff 鎖後再取 course，沒有反向。
  evidence: `tests/concurrency/test_enrollment_concurrency.py`：原「兩個PATCH同時把不同課程改成同一教練」、新增「兩門課同時互換教練」（拿掉鎖 10/10 回死結、只鎖新教練 10/10 回死結）、「排程鎖」6 個參數化案例（決定性：另一交易持 staff／venue 列鎖時 POST／PATCH 必須等待；拿掉鎖或只鎖新教練時失敗）。POST 與 PATCH 同時搶同一教練時段的時序競態在本機 200 回合都沒撞到死結（POST 太快先提交），所以 POST 的鎖只由決定性的「排程鎖」測試證明。
  residual: 鎖用 `FOR UPDATE`，會讓同一教練／教室的外鍵寫入（例如另一個請求新增該教練的課程）排隊到交易結束；課程維護流量低，視為可接受。


## Deferred from: code review of spec-9-2-規則參數設定 (2026-11-20)

- 規則參數允許範圍的邊界值（`punch_card_fee_rate` 0／1、`suspension_days` 3650、`waitlist_cutoff_hours` 720、`checkin_window_minutes` 1440、`suspension_threshold` 1）沒有跑過消費端流程（票券退費、停權、候補遞補、點交）的整合測試。以程式閱讀判斷不會溢位，補參數化測試即可確認。

## Deferred from: code review of spec-10-1-流程a驗收 (2026-11-21)

- 【Story 10.2 已處理（2026-11-21）：評估後可行，守門改為以 AST 禁止 `tests/e2e/` 匯入 `sqlalchemy`、`psycopg`／`psycopg2`／`asyncpg`／`sqlite3`、`app.platform.db`／`uow` 與動態匯入，並保留 SQL 文字掃描；變異驗證 13 個皆被擋下。10.3 新增 e2e 時自動受同一份守門管轄。code review 後補強：另禁 `importlib`（含別名）、`exec`／`eval`／`compile`、任何 `*repository` 模組，並禁 e2e 測試函式要 `migrated_engine` 等資料庫 fixture、讀 `.engine`（conftest 只豁免後兩項）；9 種規則變異皆被自測擋下。仍屬啟發式：以字串拼接屬性名等刻意寫法擋不住】`test_e2e_no_direct_sql` 只擋 SQL 文字與 sqlalchemy insert／update 匯入，不擋 ORM `session.add/merge`、`.execute(`、拼接字串。目前 e2e 檔沒有 session，正則是啟發式；10.2／10.3 新增 e2e 時再評估改成「e2e 目錄禁止匯入 sqlalchemy」。（Story 10.3：`test_flow_c.py` 受同一份守門管轄，守門測試新增「三條流程檔都在掃描範圍」，沿用不另寫一份。）

## Deferred from: Story 10.4 規則覆蓋、負載測試（2026-11-22）

- 【已修正，見 Story 10.4 獨立 commit】每個已登入請求同時佔 2 條資料庫連線（`get_session` 的 yield 依賴＋`open_uow`），登入還在 argon2 驗證期間佔著連線；超過約 7 個並發請求即互相等待、30 秒後回 500。修正：`auth.py` 改用短暫連線 `_read_first`，`db.py` 明確設連線池 20＋30，並補 `tests/integration/test_connection_pool.py`。既有 R8 並行測試都把連線池調到 100 以上，所以沒有測到正式設定下的連線池問題。
- 300 人同時操作時 95% 回應時間約 7.0 秒（修正後、單一 worker、開發模式 `--reload`、與測試腳本同機）；epics 與 NFR-2 沒有訂出具體秒數門檻，是否可接受由人判斷。瓶頸可能在單一 worker＋argon2 雜湊（登入、註冊）與連線池排隊；要改善需評估多 worker（但 dev 路由要求單 worker）或調整，不在 Story 10.4 範圍。
- 負載測試中 1 個請求回 `RemoteProtocolError`（連線被對方關閉，api 日誌沒有 ERROR）；可能是單一 worker 在 300 個同時連線下的 keep-alive 競爭，僅出現一次，未重現。
- 既有 43 個測試檔呼叫 `create_app`，只有 13 處 `dispose()`；全套後端測試期間資料庫連線數取樣峰值 117（上限 300）、結束後回到 2，沒有 `too many clients`。連線池常駐由 5 改為 20 後若再增加並行測試，可能逼近上限，建議測試 fixture 統一在結束時 `app.state.engine.dispose()`。
- `tests/concurrency/test_reservation_race.py` 檔頭仍寫「每個請求最多同時占 2 條連線（get_session 驗證＋open_uow）」，修正後已不成立；該檔的連線池仍是 200 條，不影響結果，之後順手更新註解即可。
- 規則對照表：R1「重疊 1 分鐘」業務層只收整點（`INVALID_SLOT`），1 分鐘重疊只能在資料庫層驗證（`test_資料庫層_重疊1分鐘被擋_頭尾相接不擋`）。
- 連線池 20＋30 是**每個 worker**的上限（合計 50）；目前 api 為單 worker（dev 路由要求），資料庫 `max_connections=300` 才「遠低於上限」。日後改多 worker 部署時，要以「worker 數 × 50（加排程 job）」重算，超過 300 就要調降連線池或調高 `max_connections`。

## Deferred from: code review of spec-ui-adjust-home-carousel-floor-maps (2026-11-22)

- 首頁營業資訊的「營業時間」現為「各場館開放時間不同，詳見場館設施」，沒有實際時段。原「每日 06:00–22:00」與場館卡矛盾（泳池 21:00 關）才移除；是否補「最早～最晚」區間由人決定。

## Deferred from: code review of spec-ui-adjust-member-courses-tickets-desktop-layout (2026-11-24)

- 課程／票券頁側欄 `lg:sticky` 沒有高度上限；矮視窗（約 1024×600）時，票券頁「樓層分頁＋圖」可能高過視窗而下半部捲不到。未驗證（若成立為 medium）；以瀏覽器 1024×600 檢視側欄是否被截斷即可確認，成立再加 `max-h`＋`overflow-y-auto`。
