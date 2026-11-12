# Spine Pair Review — 運動中心整合管理系統（Sports Center）

審查對象：`DESIGN.md`（500 行）＋ `EXPERIENCE.md`（546 行，約 82 KB）。來源：`source-docs/` A–D、`epics.md`、`backend/app/platform/permissions.py`（核對權限鍵）。視覺參考：`mockups/` 4 張草圖。決策歷程（`decisions.md`、`epics-sync-list.md`）不屬 spine，不計入 bloat。唯讀審查，未修改任何 spine 檔案。對照上一輪（`.working/prev-validation/review-rubric.md`，33 項）。

## Overall verdict

整體已接近可定稿：機械檢查全數通過（98 個 token、DESIGN 內文 72 個與 EXPERIENCE 21 個 `{token}` 參照 0 個壞參照；36／36 顏色皆為 6 位 hex；兩份 spine 的 sources 皆可解析），上一輪的兩個 high（Flow 2 缺購票、Flow 3 缺退費／缺席／停權鏈）與視覺參考未連結、歷程重複、`number-xl-staff` 缺 token、`sources` 指向暫存檔等問題均已修正。新增的 Flow 9 具備命名主角、編號步驟、Climax、六項失敗分支，引用的 3 個權限鍵、4 個錯誤碼皆存在於 spine 與後端；但有 1 處與既有元件規格矛盾（售票模式輸入欄不收姓名）與 1 處不可達的失敗情境（營運主管看不到會員卡片），其餘元件／狀態缺口為中低度。無 critical、無 high。

## 1. Flow coverage — adequate

檢查：從 epics Story 10.1～10.3 與來源 UC／FR 抽出需求，對照 9 條 Key Flow。Flow 1–3、8 對應 Epic 10；Flow 4–7 為角色流程；Flow 9 對應 Story 2.5、6.2、6.3 前端。9 條皆有具名主角、編號步驟、Climax、失敗分支（Flow 7 失敗分支僅一則但屬適用）。
Flow 9 逐項驗證：主角＝林雅婷／周美華／吳淑貞；步驟 1–6；Climax＝步驟 5（代辦退費）；失敗分支 6 則（當天取消不退款、`CANCEL_AFTER_START`、已入場月票、`TICKET_NOT_REFUNDABLE`、待繳費代取消、無權限鍵）。計算驗算：1,000×5÷10×(1−10%)＝450，與 Story 6.3 一致；「使用日前一天 23:59:59」與 FR 5.3／R6 一致。權限鍵 `register_member`、`cancel_reservation_for_member`、`refund_ticket_for_member` 在 `permissions.py` 皆存在且屬 `front_desk`。

### Findings
- **medium** Flow 9 步驟 1 寫在「售票」模式「輸入她的編號（或姓名）」，但 Component Patterns「會員編號輸入欄」只收 `M`＋6 碼（姓名格式會被擋為「會員編號格式為 M 加 6 碼數字」），姓名／電話查詢只存在於「會員查詢」；且新客根本沒有編號，與 Flow 2 失敗分支（輸入不存在的編號）重疊。（EXPERIENCE.md Flow 9 步驟 1；Component Patterns 會員編號輸入欄）*Fix:* 改為「輸入（或在會員查詢找不到）」，直接寫「雅婷在會員查詢以姓名／電話查無此人，點『代註冊』」，或明說售票模式僅收編號。
- **medium** Flow 9 最後一則失敗分支「營運主管看會員卡片 → 按鈕不顯示」不可達：角色與選單矩陣中「會員查詢」只有工作人員，營運主管只有「付款紀錄」「違規查詢」，看不到會員卡片。（Flow 9 失敗分支末項；IA 角色與選單矩陣）*Fix:* 刪除此例，或改為「教練／營運主管直接開啟會員查詢網址 → 『您沒有權限檢視此頁面』」。
- **low** 代註冊沒有失敗分支（`EMAIL_TAKEN`、`VALIDATION_ERROR`、`WEAK_PASSWORD` 等在錯誤碼表已有文案，但 Flow 內未提「代註冊 Email 已被使用」）。*Fix:* 補一條失敗分支指向 `EMAIL_TAKEN`「請改用其他 Email」。
- **low** Flow 9 步驟 2 寫初始密碼「關閉前二次確認」，Component Patterns 寫法是勾選核取方塊後才能按「完成」、且不另開第二層對話；用詞「二次確認」易被誤解為第二個 Dialog。*Fix:* 改「勾選『我已將密碼交給會員』後才能關閉」。
- **low** Flow 9 確認對話寫死「手續費 10%」「使用日前一天 23:59:59」，但這兩者是可調規則參數（`R3`／取消退費期限）；檔首第 410 行的「示範預設值」清單未列手續費與取消退費期限。*Fix:* 清單補上，並在 Flow 9 文案改用 ‹fee_rate›、‹refund_deadline›。
- **low** Flow 9 的 [NOTE FOR UX] 4 項（試算來源、代取消是否通知、是否填原因、代註冊後是否帶回售票）已誠實標示並同步到 epics-sync-list E-22，為已知缺口，非缺陷；提醒定稿前須有人決策，否則 Flow 9 步驟 4／5 的行為仍是假設。

## 2. Token completeness — strong

檢查：解析 DESIGN.md YAML（98 個 token：colors 36、typography 10、rounded 5、spacing 12、components 36 之結構統計見下），解析所有 `{path.to.token}`。
- DESIGN.md：內文與 YAML 共 72 個不重複參照，0 個壞參照；EXPERIENCE.md：21 個不重複參照，0 個壞參照（含 `components.slot-cell-*`、`suggestion-line`、`clock-panel`、`number-xl-staff`、`focus-ring-on-dark` 等）。
- 顏色 36／36 皆為 6 位 hex；暗色模式聲明為 non-goal，故不需 light／dark 配對。
- 對比表涵蓋所有承重組合（含 hover／pressed、雙層焦點框、關閉時段格虛線、待繳費各元件）；上一輪的缺口（按鈕狀態、`slot-cell-selected`、`number-xl-staff`、未說明用途的色票）皆已補。

### Findings
- **low** Flow 9 新增的確認對話（取消、退費）未指定視覺 token：「警示樣式」「取消後不退款」沿用哪個元件（`inline-hint-warning`？）、「確認取消」「確認退費」按鈕用 `button-destructive` 還是 `button-staff-primary`，皆未寫。（Component Patterns 確認步驟；DESIGN.md Components）*Fix:* 在確認步驟列一句：退款金額為 0 時用 `inline-hint-warning`；「確認取消」「確認退費」用 `button-destructive`。
- **low** 無陰影以外的 elevation token、無 `card-staff` 內「動作區」尺寸；屬 shadcn 預設可接受。

## 3. Component coverage — adequate

檢查：36 個 DESIGN components token 對照 EXPERIENCE Component Patterns。`badge-*`、`button-*`、導覽、儀表板區塊、時段格、結果面板、待繳費區等兩邊皆有規則，上一輪「導覽／按鈕／狀態徽章列缺漏」「會員編號輸入欄無視覺」「儀表板長條無規格」已補。

### Findings
- **medium** Flow 9 的核心互動沒有對應元件規格：(a) 會員卡片內「代取消預約」展開的預約清單（單選、載入／空／失敗、鍵盤與焦點行為、清單項目欄位）；(b) 取消／退費確認對話（首行後果、計算方式區、按鈕命名「確認取消」「確認退費」）——現有「確認步驟」只講取消與退費要先顯示可退金額，「受影響清單對話」則專指停用場地／停課，兩者都不涵蓋此對話；DESIGN.md 亦無「會員卡片」視覺列（只有通用 `card-staff`）。（Component Patterns 會員卡片動作、確認步驟；DESIGN.md Components）*Fix:* 在「會員卡片動作」列補展開清單與對話行為（焦點落點建議落在「取消」鈕，沿用 AlertDialog 規則），並在 DESIGN.md Components 加一行會員卡片（沿用 `card-staff`，動作區按鈕排列）。
- **low** 「會員卡片動作」列的權限鍵只列 4 個（`sell_ticket`、`refund_ticket_for_member`、`revoke_violation`、`cancel_reservation_for_member`），未含「代註冊」（`register_member`，Flow 9 步驟 2 使用）、「編輯／重設密碼」（`maintain_member`）；IA 的會員查詢列卻列出這些動作。*Fix:* 補齊鍵名，使 Flow 9 所引用的鍵都能在 Component Patterns 找到。
- **low** 命名未完全對齊：DESIGN.md 有 14 個 token 名稱未直接出現在 EXPERIENCE.md（`badge-*` 以通配符 `badge-*` 代表可接受；`logo-mark`、`highlight-number`、`member-secondary-text`、`card-member`、`card-staff`、`pending-payment-row／-deadline-text／-action／-view-all` 僅以中文描述）。EXPERIENCE 中「待繳費列」（我的紀錄）與 `pending-payment-row`（首頁）易混。*Fix:* 元件欄寫 token 名，或在 DESIGN 註明「我的紀錄的待繳費列另沿用 `badge-warning`＋文字」。

## 4. State coverage — adequate

檢查：逐一走訪會員 12 個、員工 11 個畫面。State Patterns 已含載入、各空狀態（課程場次、票券商店、查空檔全未開放／全滿、身分別審核、員工 CRUD、查詢無結果、儀表板無資料／單區塊失敗）、櫃台三態（未選場地、尚無結果、請求逾時）、表單驗證、上傳中、送出中、停權、權限不足、401、輪詢失敗、404、並行失敗、期限逼近／逾期；上一輪缺口大多已補。

### Findings
- **medium** Flow 9 涉及的「會員卡片」子區塊沒有狀態定義：(a) 代取消清單的載入中、該會員「沒有未來或進行中的預約」的空狀態；(b) 卡片的「有效票券」欄無票券時的空狀態與「代辦退費」按鈕行為；(c) 取消／退費送出失敗（網路、後端 4xx 已有文案，但對話內顯示位置、送出中停用、成功後卡片局部更新與焦點回位）。（State Patterns；Flow 9 步驟 4–5）*Fix:* State Patterns 增 2–3 列：「空：會員無可取消預約」「空：會員無有效票券」「卡片動作送出中／失敗（對話內就地顯示，卡片保持開啟）」。
- **low** 代註冊表單送出後、初始密碼對話關閉後的落點（卡片是否顯示新會員、焦點回到哪裡）未定；與 Flow 9 的 [NOTE FOR UX] 第 4 項相關。
- **low** 一般 Dialog 關閉後的焦點返回已寫在 Component Patterns，但「對話內送出失敗時焦點移到錯誤訊息」未寫（表單驗證列只涵蓋欄位）。

## 5. Visual reference coverage — adequate

檢查：`mockups/` 有 4 檔（`mock-member-home.html`、`mock-member-venue-booking.html`、`mock-staff-frontdesk.html`、`mock-member-qr-mobile.html`）；`wireframes/`、`imports/` 不存在。4 檔皆在 EXPERIENCE.md（IA 畫面清單、Component Patterns、Responsive）與 DESIGN.md（Brand & Style、Components）內嵌連結並說明所對應元件，無孤兒檔、無無法解析連結；「與 spine 衝突以 spine 為準」在 DESIGN.md Brand & Style 與 EXPERIENCE.md IA 各寫一次（EXPERIENCE 檔首另有一次簡述）。上一輪 3 項 medium／1 項 low 皆已解決。

### Findings
- **low** Flow 9（會員查詢卡片、代取消清單、取消／退費確認對話）、登入頁、營運儀表板沒有對應草圖；`mock-staff-frontdesk.html` 僅 1 處提及「會員查詢」（未確認是否涵蓋卡片動作）。（EXPERIENCE.md 員工端畫面清單「會員查詢」列）*Fix:* 至少補「會員查詢卡片＋退費確認對話」一張草圖，或在該列註明「無草圖，依 Component Patterns 實作」。
- **low** DESIGN.md Components 之「刷卡結果」「在場人數」「待繳費區」已連結，但「員工端資料表格」「儀表板」無視覺參考；屬低風險。

## 6. Bloat & overspecification — adequate

決策歷程已移至 `decisions.md`／`epics-sync-list.md`（不計）；上一輪的重複 G 表、檔首長引言、`suggestion-copy-review.md` 雙重維護（現已標明 EXPERIENCE 錯誤碼節為單一真相）均已消除。EXPERIENCE.md 仍約 82 KB，但大宗為錯誤碼對照（約 70 列，下游必讀）與 Component Patterns 長列，屬承重內容。

### Findings
- **low** Flow 9 步驟 4、5 內重述 R3 公式與 FR 5.3 取消退費規則的完整計算句（「付款 NT$ 1,000 × 剩餘 5 ÷ 總次數 10 ×（1 − 手續費 10%）」「使用日前一天 23:59:59 以前取消，全額退款」），屬來源重述；Flow 8 步驟 5 也有退費。*Fix:* 保留金額範例，規則依據一句帶過並指向 FR 5.3／5.4。
- **low** Flow 9 末的 [NOTE FOR UX] 4 項與 `epics-sync-list.md` E-22 重複列出；spine 保留一行指向 E-22 即可，避免兩處維護。
- **low** DESIGN.md 仍把待繳費提醒區拆成 7 個 `pending-payment-*` token（含 `heightMobile`、緊急態、查看全部），過細；可折疊為 panel＋row＋urgent 三個。
- **low** Flow 9 內出現決策編號「G-13」（僅 `decisions.md` 可解析），對下游實作無助。*Fix:* 改為「沿用既有權限鍵與確認對話」。

## 7. Inheritance discipline — adequate

檢查：`sources` — DESIGN.md 與 EXPERIENCE.md 的 `source-docs/A～D`、`epics.md`、`./EXPERIENCE.md`／`./DESIGN.md`、`./decisions.md` 皆可解析；EXPERIENCE.md 另列 `prds/.../prd.md`、`architecture/architecture-sports-center_SE-2026-11-01`（目錄存在），暫存 digest 已移除（上一輪 medium 已修）。狀態詞（點交、離場、已確認、待繳費、候補順位）與來源一致；Flow 9 使用的錯誤訊息文字（「已開始，無法取消」「這張票券目前無法退費」「已使用的月票不可退費」「請先代為註冊」「查無可用的會員」）與錯誤碼表逐字一致；`GET /counter/members/{member_no}/reservations` 在 IA、會員卡片動作、Flow 9、E-15 四處一致。EXPERIENCE 的 token 參照全部解析。

### Findings
- **low** 「經手人員」（Flow 9 步驟 6、NFR-9）與「經手員工」（IA 付款紀錄的 API 欄位、FR 3.3）兩詞並存；IA 的付款紀錄列也未列「經手員工」欄，但 Flow 9 步驟 6 要在付款紀錄看到。*Fix:* 統一為來源的「經手員工」，並在付款紀錄列補該欄。
- **low** 代取消的狀態詞：Flow 9 步驟 4 用「已取消」（正確）；詞彙表原因為「櫃台代為取消」，但 Flow 9 未呈現該原因文字，建議在步驟 4 補「原因：櫃台代為取消」使會員紀錄一致。
- **low** 權限鍵：`cancel_reservation`、`coach_roster` 在後端不存在，spine 已誠實標注並指向 E-15、E-19（待補鍵）；Flow 9 引用的 3 個鍵皆存在，無缺漏。

## 8. Shape fit — strong

DESIGN.md 段落順序正確（Brand & Style → Colors → Typography → Layout & Spacing → Elevation & Depth → Shapes → Components → Do's and Don'ts），八段齊全；擴充欄位已在 frontmatter 註解說明（上一輪 low 已修）。EXPERIENCE.md 必備八段（Foundation、Information Architecture、Voice and Tone、Component Patterns、State Patterns、Interaction Primitives、Accessibility Floor、Key Flows）齊全；Responsive & Platform 有觸發原因（NFR-4）；Inspiration 未觸發省略合理；自創的「開發用時鐘面板」「Surface Coverage」皆有存在理由（展示依賴時間快轉；驗證角色需求閉合，且已更新含 Flow 9）。

### Findings
- **low** Key Flows 末的 [NOTE FOR UX] 是待決事項而非體驗規格，放在流程與 Surface Coverage 之間略突兀；可改為 Surface Coverage 之後的「待決」小節，或僅指向 E-22。

## Mechanical notes

- YAML：兩份 frontmatter 皆可解析；DESIGN.md 共 98 個 token 條目（含 36 個 components），顏色 36／36 為 6 位 hex。
- token 參照：DESIGN.md 72 個不重複、EXPERIENCE.md 21 個不重複，壞參照 0。
- DESIGN.md components 36 個名稱中，14 個未以名稱出現在 EXPERIENCE.md（見第 3 項 low）；6 個（`badge-success／danger／info`、`slot-cell-available／booked／closed`）以通配符形式（`badge-*`、`slot-cell-*`）出現於 DESIGN 內文，非缺陷。
- Flow 9 引用核對：權限鍵 3／3 存在（`permissions.py`）；錯誤碼 `CANCEL_AFTER_START`、`TICKET_NOT_REFUNDABLE`、`TICKET_USED_NOT_REFUNDABLE`、`EMAIL_TAKEN`、`NOT_FOUND`（售票情境）皆在錯誤碼表；元件「初始密碼顯示」「確認步驟」「會員卡片動作」存在；示範人物清單與 Flow 9 一致；Surface Coverage 已列 Flow 9。
- 上一輪 33 項（high 2、medium 16、low 15）：high 2 全修；原 medium 大多修畢（購票／缺席鏈、mockups 連結、歷程分離、sources、`number-xl-staff`、空狀態、櫃台三態、導覽／按鈕／徽章列）；本輪殘留多為 Flow 9 新增面積造成的缺口。
- Mermaid：兩份 spine 皆無，不適用。
- 計數：critical 0、high 0、medium 4、low 20（共 24 項）。
