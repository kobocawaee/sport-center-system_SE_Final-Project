# 文字一致性審閱（Consistency Review）

審閱範圍：W = `_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/`。檔名縮寫：DES = DESIGN.md，EXP = EXPERIENCE.md，SYNC = epics-sync-list.md，SCR = suggestion-copy-review.md，MEMO = .memlog.md，MH／MV／MS = `.working/` 下三個 mock（member-home／member-venue-booking／staff-frontdesk）。決策以 MEMO 為準。唯讀審閱，只寫本報告。

## Overall verdict

**有條件通過（需小修後定稿）。** 主幹用詞與數字大致一致：點交（無「報到」）、離場（無「出場」）、15 個使用日、點交窗前後 15 分、未到場＝開始後 15 分、42→43／60、立即付款與前往付款的分工、`{cap_hours}` 佔位符、`server_now` 時差決定，全都落實。沒有 critical。

要修的有三類。

1. **一處規格與程式現況相反**：EXP 寫權限鍵缺漏的方向反了（H-1）。
2. **一處 DES 與 EXP 對同一元件描述衝突**：剩餘時間的警示樣式（H-2）。
3. **SYNC 的付款用詞項目互相指向對方**，沒有寫出最終要改的字（H-3）。

另外有殘留的 `[ASSUMPTION]` 標記、會員端 mock 出現「你」、Flow 內顏色與狀態字典不符、數字硬寫與佔位符處理標準不一，以及 EXP 的決策彙整重複造成篇幅膨脹。

數量：critical 0／high 3／medium 11／low 15（合計 29）。

---

## High

### H-1　權限鍵缺漏方向寫反（EXP 與 SYNC、程式現況矛盾）
- EXP L474（G-2 後果欄）：「權限鍵須補（`cancel_reservation_for_member`；epics 另寫 `cancel_reservation`，現有 permissions.py 無此鍵）」。
- SYNC L39（E-15）：現有 `permissions.py` 只有 `cancel_reservation_for_member`（L32），`cancel_reservation` 不存在。我已核對 `backend/app/platform/permissions.py` L32，SYNC 正確。
- EXP L294 也把 `cancel_reservation_for_member` 當作現有鍵使用，EXP 自己前後也不一致。
- 影響：開發者會替已存在的鍵重複新增，漏掉真正缺的 `cancel_reservation`。
- **Fix**：EXP L474 改為「epics Story 6.2 引用的 `cancel_reservation` 在現有 permissions.py 不存在，須補鍵或改寫 epics；`cancel_reservation_for_member` 已存在（L32）。」

### H-2　剩餘時間 <1 小時的警示樣式，DES 與 EXP 衝突
- DES L295–300（`pending-payment-remaining-urgent`）與 L432：用 `danger-tint`／`danger-on-tint` 的**危險色膠囊**。
- EXP L135：「<1 小時時徽章改用警示色」。
- EXP L314：「<1 小時改用 `badge-warning` 加強」。
- 問題：待繳費區容器本身就是琥珀色（`pending-payment-panel`），再用 `badge-warning` 完全看不出「加強」。「警示色」在 DES 色彩詞彙裡是 warning（琥珀），與 danger（紅）不同。MEMO L77 只說「徽章用警示色」，沒指定哪個 token。
- **Fix**：定案為 danger 膠囊（DES 已有對比驗算 L377），EXP L135、L314 改寫為「<1 小時改用 `{components.pending-payment-remaining-urgent}`（danger 成對色膠囊）」。同步修正 MEMO 用語或在 EXP 註明「警示色＝danger」。

### H-3　SYNC 的 O-1（付款用詞）循環指向，且小節標題與內容相反
- SYNC L31（E-7）：「成功頁按鈕用詞見 O-1」。
- SYNC L35（E-11）：「按鈕用詞見 O-1」。
- SYNC L79（O-1）：「僅確認成功頁用詞…併入 E-7／E-11」。
- 三處互相指向，**沒有任何一列明寫 epics Story 4.7 L1310「在預約成功頁加上『前往付款』」要改成『立即付款』**。MEMO L87 已決定成功頁用「立即付款」。
- SYNC L75 小節標題「D．開放項目（未決定，不可同步）」，L15 摘要列「開放項目（不可同步）」，L4 狀態定義只有 pending／open／no change。但 O-1 已 decided，且 L79 用了未定義的狀態值 `decided`。
- **Fix**：E-11「必要修改」直接寫「Story 4.7 前端：預約成功頁按鈕改『立即付款』；預約紀錄、報名紀錄、首頁待繳費區維持『前往付款』」，E-7 與 O-1 引用 E-11。D 節改名「已決定的用詞項目」，狀態改 pending 或在 L4 補 `decided` 定義，並更新 L15 摘要列與 L17 的合計（43／40）。

---

## Medium

### M-1　殘留 live `[ASSUMPTION]` 標記（MEMO L90、EXP L17／L547 都說已全數移除）
- EXP L275（時段格列尾）：「『不開放』原因…不細分顯示 [ASSUMPTION]」。同檔 L17 與 L547 卻宣稱「目前文件內已無未確認的假設標記」。
- MV L143（程式註解）：`/* 不開放（原因不細分）[ASSUMPTION] */`。
- SCR L14／L16／L32–L64：約 17 列仍標 `[ASSUMPTION 文案]`；L14 同時說這些已整批採用。
- SYNC L8：「[ASSUMPTION] 絕大多數確認」，與 MEMO L83／L85「全部確認」不一致。
- **Fix**：EXP L275 刪標記，改引用 L549「已確認小項」。MV L143 註解改「原因不細分（已確認）」。SCR 把標記改成「提案文案（已採用）」，或在 L16 說明標記代表「提案出處」而非未決。SYNC L8 改「全數確認」。

### M-2　規則參數數字寫死的標準不一（只對 `{cap_hours}` 嚴格）
- 規則參數清單（digest-ABCD L312：手續費比例、候補截止小時、取消退費期限、停權門檻、預約窗口天數、每日上限、繳費期限）都可由營運主管調整。
- EXP 卻把下列數字寫進文案：「24 小時」（L135、L387、L393 附近，包含「繳費期限最長約 24 小時」）、「2 小時」（L242 `WAITLIST_CLOSED`、L280、L315）、「15 分鐘」（L139、L232 點交窗與未到場副行）、停權「30 天」（L418）。
- SYNC L37（E-13）卻寫「分鐘數取規則參數值」。EXP 與 SYNC 對點交窗是否為參數互相矛盾；digest L312 也把它列為待確認。
- **Fix**：二擇一並寫進 EXP Voice。(a) 全部文案用佔位符（如 `{checkin_window_minutes}`、`{waitlist_cutoff_hours}`、`{payment_deadline_hours}`）；(b) 明寫「僅每日上限為可調且給前端；其餘為固定常數，文案可寫死」，並刪 SYNC E-13「取規則參數值」。

### M-3　會員端 mock 使用「你」，違反 Voice「您」規則
- MH L138：「瑜珈入門等你來，剩餘名額即時顯示。」
- MH L178：「瑜珈入門等你來。」
- EXP L118 規定會員端第二人稱用「您」。
- **Fix**：改「瑜珈入門歡迎您報名」或改成無人稱句。

### M-4　Flow 3 顏色與狀態字典不符
- EXP L417：「徽章由橘色『待繳費』換成綠色『已報名』」。
- 狀態字典 EXP L147–L148 與 DES L342：待繳費＝warning（琥珀）。「橘」是 `member-primary`（主按鈕色），讀者會把狀態與主色混淆。
- **Fix**：改為「琥珀色『待繳費』」。

### M-5　DES 說 warning-tint「僅 ClockPanel 使用」，實際 3 處以上共用
- DES L345：「開發用琥珀 `warning-tint`：僅 ClockPanel 使用」。
- 但 `inline-hint-warning`（L225–L231）、`pending-payment-panel`（L263–L270）、`badge-warning`（L130）都用同一組色。DES L436 Do's 又要求「讓展示者一眼看出這是非正式功能」。
- 影響：待繳費區與 ClockPanel 同色，辨識靠虛線與標題，而不是色彩；規則自相矛盾。
- **Fix**：L345 改為「ClockPanel 以琥珀＋虛線邊＋標題『開發用工具』辨識（琥珀成對色也用於警示與待繳費，不單靠色）」，並在 `clock-panel` token 補 `borderStyle: dashed`（L258–L262 缺，L433 與 L445 寫虛線）。

### M-6　DES 同一句繳費期限的字重互相矛盾
- DES L332：繳費期限句「`{typography.body}` 粗體」。
- DES L291–L294（`pending-payment-deadline-text`）：「字重 400」、用 `body-staff`；MH L75 實作為 400。
- 其他位置（預約成功頁、確認步驟）無字重規格。
- **Fix**：定一個全域規則（建議：期限時間點粗體、其餘 400，或全部 400）並統一 L332 與 L291。

### M-7　Flow 6 的按鈕字「確認停用」對應的是「維修中」
- EXP L443：「按『確認停用』，清單更新為『維修中』」。L287 的受影響清單對話也只寫「確認停用／確認停課」。
- G-7（MEMO L54、EXP L479）已決定維修中與停用同流程。Flow 標題 L439「停用維修場地」也混用兩詞。
- **Fix**：按鈕依目標狀態命名（「確認改為維修中」「確認停用」），Flow 6 標題改「系統管理員將場地改為維修中」。

### M-8　MH 與 EXP 的首頁內容、導覽項目不同步
- MH L117／MV L93 的桌面導覽有「首頁」，EXP L69 桌面導覽列沒列「首頁」，但選單矩陣 L43 與預設落地頁 L65 有。
- MH L142–L143 的首頁有「我的預約」卡，附點交白話說明。EXP L80 首頁內容為「三張入口卡、近期課程、在場人數、待繳費區」，沒有此卡；EXP L139 的點交說明顯示位置也只列「預約成功並付款後的頁面、我的紀錄預約分頁」。
- MH L141 的 section 標了 `aria-label="近期課程"` 卻放「我的預約」。
- **Fix**：或在 EXP L69／L80／L139 補入「首頁」導覽與「我的預約」卡；或 mock 移除該卡。決定後兩邊對齊。

### M-9　逾期後預約狀態的說法前後不一
- EXP L314：已逾期顯示「已逾期」並重新取得清單，預約變「已取消（逾時未繳費）」。
- EXP L135 與 L228（`PAYMENT_DEADLINE_PASSED` 附註）：逾期付款回 422，預約仍為待繳費、尚待排程或惰性取消（Story 4.7）。
- 同一情境一處說「變已取消」，一處說「不聲稱已取消」。
- **Fix**：L314 改為「已逾期顯示『已逾期』並重新取得清單；預約狀態以後端為準（可能仍為待繳費，待排程取消）」。

### M-10　EXP 篇幅膨脹，決策被重複彙整（prose bloat）
EXP 約 572 行／80 KB，下列內容在同一份文件內重複。
- G-1～G-17 在「缺口與矛盾」表（L471–L489）完整寫一次，又在「已決定事項」表（L513–L528）逐條再寫一次；Q1–Q10、點交時間窗、虛構場地、改選場地等在 L491–L512 又與內文各處重複。
- 同一事實 3～5 處重述：
  - 待繳費區：L80、L292、DES L432。
  - 通知無未讀＋可點擊：L48、L69、L88、L160、L293、L320、L462。
  - 櫃台卡片動作：L52、L99、L294、L485。
- L17 的前言 blockquote 約 700 字，其實是變更日誌。
- 內文行內「（決策 Q4／Q5，2026-11-12）」「（2026-11-12 確認）」等溯源標記數十處，干擾閱讀；溯源本該只在決策表。
- L545–L552「已確認小項」與 L554–L556「O-1」都是已結案歷史，L556 又與 L539 重複。
- **Fix**：保留一份決策表（建議留 G 表，刪 L513–L528 的逐條 G 重複，Q 表留最少量）；內文只留規格，移除行內日期溯源；L17 精簡為 3 行；L545–L556 併入決策表或刪除。預估可縮 25–30%。

### M-11　SCR 內部說法已過時
- SCR L16：「⚠…已在 EXPERIENCE.md 暫停顯示或改為純資訊，待使用者決定」。目前只剩 #40，其餘已解決。
- SCR L81（附註 C）：「如使用者要採原句，請確認是否接受…」，但 MEMO L41 已決定採完整時間窗。
- SCR L79–L80（附註 A、B）仍寫「待使用者確認」，MEMO L42 已接受。
- **Fix**：附註 A／B／C 改為「已接受（日期）」，L16 的 ⚠ 說明改為只針對 #40。

---

## Low

### L-1　同一人物共用會員編號（資料一致性）
- EXP L401：M000123＝陳志明（Flow 2）。
- EXP L451：Flow 7 的「阿杰」也是 M000123。
- MS L128–L132：M000311 同時是「點交完成」的示例（MS L149）與歷史列「查無可點交」（MS L132），且 MS L150 說「M000311 今天沒有『已確認』的預約」，與成功示例互斥。
- **Fix**：阿杰改用 M000208 或另一組編號，或 Flow 7 註明借用示範編號；MS 的 L150 失敗示例改用其他編號（如 M000457）。

### L-2　點交窗主訊息文字漂移
- EXP L232：「（開始前 15 分鐘至開始後 15 分鐘）」。
- SCR L53（#30）：「（開始前後 15 分鐘）」。MEMO L41 決定使用完整時間窗寫法。
- **Fix**：SCR 對齊 EXP。

### L-3　`too_early` 建議行用「後」與兩端含規則衝突
- EXP L232、SYNC L36（E-12）、SCR L53：「請於 {window_start} 後再辦理」。
- FR 2.6 的點交窗兩端含（SCR 自己寫 18:45–19:15 兩端含），在 18:45 當下已可辦理。
- **Fix**：改「請於 {window_start} 起再辦理」。

### L-4　停權文案的日期格式與全站規則不同
- EXP L130：「停權至 2026-12-05」。
- EXP L135 的期限格式是 `MM/DD HH:mm`，其餘畫面都是 `MM/DD`。
- 跨年與停權結束日需要年份，但沒有明定。
- **Fix**：在 Voice 補一條日期格式規則：同年不顯示年、跨年或停權結束日顯示完整 `YYYY/MM/DD`，並統一 L130、L316、L217（`{end_date}`）。

### L-5　候補用詞兩種寫法
- 狀態字典 EXP L148：「候補・順位 N」。
- EXP L280、L414：「候補順位 N」。
- **Fix**：統一一種（建議「候補順位 N」，字典同步改）。

### L-6　「已預約／已被預約」並存
- DES L429：「已被預約＝灰底、格內文字『已預約』」。
- MV L107 圖例用「已被預約」，格內用「已預約」。
- 「已預約 N 小時」（EXP L261）又是另一個意思。
- 三者都叫已預約，讀者可能混淆。
- **Fix**：圖例與格內統一「已預約」，每日上限句保持「已預約 N 小時」並確保不與格內文字同頁混淆。

### L-7　MV 的「當日此類場地預約時數」用詞不精確
- MV L122：標籤「當日此類場地預約時數」。
- EXP L82、L261 是「{MM/DD} {場地類型}已預約 N 小時／上限 {cap_hours} 小時」；SYNC L34（E-10）特別要求把「今日／此類場地」改成「使用日／場地類型」。
- **Fix**：標籤改「{場地類型}已預約時數」或直接用完整句。

### L-8　`slot-cell-selected` 沒有 token
- DES L429：「已選取＝橘底白字」；EXP L275 也依賴。
- DES components（L232–L247）只有 `-available／-booked／-closed`，MV L68 的 `.cell.sel` 是自行定義。
- **Fix**：DES 補 `slot-cell-selected`。

### L-9　DES L417 同句自相矛盾
- 「圓角方塊內置簡化的運動符號（logo 圖形尚未設計，先用文字標記『運動中心』＋青綠方塊佔位…）」。
- **Fix**：改成單純敘述佔位：青綠圓角方塊＋文字標，運動符號待設計。

### L-10　mock 的 class 與 DES token 名稱只部分對應
- MH L66 註解稱「一一對應」，但 MH 新增 `.pending-payment-title-row`、`-row-main`、`-row-mobile`、`-view-all-mobile`，DES 無對應 token。
- MV 使用 `.warn`／`.sug`／`.okbox`／`.note`（對應 `inline-hint-warning`／`suggestion-line`），名稱與 DES 不同。
- MH L64–L65 的 `.alert` 為已不使用的舊臨時 CSS；MEMO L91 要求不留臨時 CSS。
- **Fix**：刪 `.alert`；其餘 class 加註解標示對應的 DES token，或調整註解措辭為「對應（非逐字）」。

### L-11　mock 文字小錯與樣式缺口
- MH L169：手機待繳費列「羽球場A　11/0514:00–15:00」缺空格或日期分隔（應為「11/05 14:00–15:00」）。
- 手機版列省略類型 badge（DES L432 規定每列有 badge-neutral），且候補遞補標記方式不同：桌面為 badge（MH L129）、手機為標題括號（MH L170）。
- **Fix**：手機列補上類型標示，統一遞補標記方式。

### L-12　mock 示範時間不一致
- EXP Flow 1、MV L139：固定示範時間 11/05 10:00，24 小時期限對應「剩約 24 小時」。
- MH L128–L130：「14:00 前剩約 3 小時」「18:30 剩約 7 小時」「11/06 10:00 剩約 23 小時」，反推現在為 11:00。
- EXP L118 的 Voice 範例「11/05 14:00（剩約 3 小時）」同樣隱含 11:00。
- **Fix**：統一示範時間（改 MH 的剩餘時間為 4／8／24，或 Voice 範例註明時間）。

### L-13　MV 註解沒更新到 G-15
- MV L8／L137／L174 只寫 Q10「用 SYS_NOW，不用瀏覽器 Date.now」。EXP L369 的最終機制是 `server_now` 時差（offset），MH L126 已寫 G-15。
- 影響：開發者看 MV 會以為前端有「系統時間」常數。
- **Fix**：註解補「正式實作以 `server_now`－瀏覽器時間的 offset 計算（G-15）」。

### L-14　非 DES／EXP 字典的徽章或用詞出現在 mock
- MH L146：「額滿・可加入候補」不在狀態字典；EXP L84 只定「額滿顯示『加入候補』」。
- MH L150：「現在場內人數」，EXP 與 DES 稱「在場人數」。
- **Fix**：字典補「額滿」（場次）、卡片標題用「在場人數」。

### L-15　其他小項
- EXP L110：「畫面骨架參考：`mockups/`（尚未產出）」，三份 mock 已存在於 `.working/`。改為指向 `.working/mock-*.html`。
- MS L152：「請先代為註冊（見下方連結）」，EXP L188、L408 為「（附連結）」「請先代為註冊」。統一一種。
- EXP L386、L393：範例直接寫「上限 2 小時」，雖有註解，但沒標明「示範值」；EXP L434（Flow 5 改為 3）顯示它可調。建議在 L386 附近加「（示範預設值）」。

---

## 已通過項目

- **(a)** 點交：全文無「報到」（出現處皆為「無報到」的說明）。離場：無「出場」（僅在 EXP L131 的 Don't）。「前往付款」與「立即付款」：DES L432、EXP L83／L87／L279／L292／L387／L556、MV L129、MH 全部符合 MEMO L87 分工。狀態詞：除 M-4、L-5、L-6、L-14 外與字典一致。
- **(b)** 15 個使用日：EXP L81／L123／L185／L274／L504，MV L103／L105／L148／L150，SYNC E-25 全部一致（今天 11/05 至 11/19）。點交窗 ±15 分、未到場＝開始後 15 分：EXP L139／L232／L478，SCR，SYNC B-2／E-13 一致。43／60：Flow 2（L400–L404）、MS L145–L147、MH 一致。`{cap_hours}` 在規格模板（L82／L222／L261／L262／L265／L276）都是佔位符。繳費期限 24 小時：Flow 1、MV 的計算邏輯、EXP L135 一致。
- **(c)** DES 元件與 token 在 EXP 引用的名稱（`occupancy-chip／-more／-popover／-button-mobile`、`suggestion-line`、`inline-hint-warning`、`pending-payment-*`、`scan-result-*`、`qr-card`、`clock-panel`、`number-lg`、`typography.suggestion`）全數存在。缺口只有 L-8、L-10。
- **(d)** EXP 錯誤碼表與 SCR 的建議行逐句比對，除 L-2、L-3 外一致，包含 `DAILY_CAP_EXCEEDED`（不建議換場地）、`VENUE_CLOSED` 入場無建議行、`RESERVATION_NOT_CONFIRMED`、`CHECKIN_WINDOW_CLOSED`、`ACCOUNT_DISABLED` 不放建議。MS 的建議行與 EXP 一致。
- **(e)** MEMO 決定落實：不做未讀徽章（無殘留，僅決策說明提及）、`GET /sessions` 擴充（`/manager/sessions` 只出現在「覆蓋先前提案」的說明）、「不連續」只用於同一場地（EXP L275／L311／L312、MV L190）、`server_now` 取代「瀏覽器時間」（EXP L135／L369，無殘留的舊作法）、`GET /venues include_inactive`（403）、`GET /coaches`、`/counter/members/{member_no}/reservations`。SYNC 的列數合計（28＋3＋8＋1＋3＝43；pending 28＋3＋8＋0＋1＝40）算式正確。
- **(f)** 沒有表情符號（目視檢查三份 mock 與四份 md，▾／・為排版符號）。會員端除 M-3 外使用「您」。畫面文案不含錯誤碼，也無 UC／FR／R 編號；mock 頁尾的「以 DESIGN.md / EXPERIENCE.md 為準」為草圖標註。員工端 mock 無寒暄、動詞開頭、結果先於說明。

## 檢查方法

通讀 DES、EXP、SYNC、SCR、MEMO 與三份 mock 全文；以 grep 針對：報到、出場、未讀、`/manager/sessions`、瀏覽器、`ASSUMPTION`、立即付款、前往付款、14 天內、不連續、倒數、你、客服、`上限 2`、候補順位、確認停用、M000123 做殘留與一致性查核；核對 `backend/app/platform/permissions.py` 的權限鍵（H-1）；核對 digest-ABCD 對規則參數與點交窗的說明（M-2）；手算 SYNC 摘要列數；確認 MV 日期窗（11/05–11/19）與星期（11/05 為週四）。
