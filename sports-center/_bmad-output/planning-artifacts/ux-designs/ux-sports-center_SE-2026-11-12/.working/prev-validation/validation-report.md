# Validation Report — 運動中心整合管理系統（Sports Center）

- **DESIGN.md:** `_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/DESIGN.md`
- **EXPERIENCE.md:** `_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/EXPERIENCE.md`
- **Run at:** 2026-11-12T09:17:47+08:00

## Overall verdict
規格的承重決策（token、狀態詞、錯誤碼文案、流程骨架）大致完整且彼此可解析：兩份 YAML 皆可解析，所有 token 參照解析成功（0 個壞參照），35 個顏色全為 hex，對比重算與文件數值完全一致。主要缺口集中在：（1）示範流程 B、C（Flow 2、3）沒有完整涵蓋 Epic 10 的驗收步驟；（2）視覺參考尚未連結；（3）EXPERIENCE.md 約 21% 篇幅是決策歷程，與 G 表重複。

額外審閱把畫面從「文件完整度」推向「實作時會出事的地方」：無障礙審閱指出時段格鍵盤模型與焦點管理（critical，預約主流程對鍵盤使用者不可用）、焦點框在深色面板不及格、live region 寫法；一致性審閱找到一處與程式現況相反的權限鍵描述、DESIGN 與 EXPERIENCE 對 <1 小時警示樣式的衝突；來源審閱確認規則數字全部對得上，但 Flow 4 候補人數、「逐字」表一列、規則參數寫死需修。多數問題屬「修一輪即可定稿」，其中約 10 項需要使用者先做決定（見「建議處理批次」B1）。

去重後共 88 項（critical 1／high 11／medium 39／low 37），由四份審閱檔共 107 條原始發現合併而成（R 32／C 29／A 30／S 16）。本報告不給總評等級。

## Category verdicts
- Flow coverage — adequate
- Token completeness — adequate
- Component coverage — adequate
- State coverage — adequate
- Visual reference coverage — thin
- Bloat & overspecification — thin
- Inheritance discipline — adequate
- Shape fit — strong

## Findings by severity
> 標記格式：`[審閱者] 原始 ID`。去重後每項列出所有提出的審閱者 ID，ID 對應各 `review-*.md` 內的同號發現（R-n 為 review-rubric.md 內依序編號；C-H／C-M／C-L 為 H-／M-／L-；S-X／S-F／S-S 為 X／F／S）。批次欄對應文末「建議處理批次」。

### Critical (1)

**[accessibility] A-01 · A-03** — 時段格鍵盤模型與焦點管理未定義（mock 每次選取整格重繪，焦點丟失）（EXPERIENCE.md Component Patterns「時段格」；mock-member-venue-booking.html render()）〔無障礙審閱（Accessibility）｜B1〕
選一格即重建整個 grid，焦點落回 body，鍵盤／讀屏使用者每按一次都得重新 Tab，預約流程等於不可用。規格只寫「可點選」，沒有方向鍵、roving tabindex，約 42 個按鈕全進 Tab 順序；點中間格取消時靜默無反應。
Fix: 規格定案鍵盤模型（建議 roving tabindex＋方向鍵移動＋空白／Enter 切換），選取後焦點留在原格，只更新該格屬性；中間格取消以 aria-live 提示「只能從兩端取消」。見 B1-D1。

### High (11)

**[rubric／source-alignment] R-1 · S-X3** — Flow 2 缺 Story 10.2 的「線上購買計次卡」與「閉館 22:00 在場人數歸零」（EXPERIENCE.md Key Flows → Flow 2）〔Flow coverage｜B1〕
Flow 2 從刷卡入場（剩餘 9 次）開始，購票只剩櫃台變體；22:00 歸零只出現在 ClockPanel 快轉點。Spine 自稱 Flow 1～3 對應 Epic 10 三條端到端示範，實際範圍縮減且未列入同步清單。
Fix: 於 Flow 2 前加「線上購票」步驟，失敗／延伸分支補「快轉 22:00 → 0／60」，或明列為刻意縮減並登記 sync list（見 B1-D3、B6）。

**[rubric／source-alignment] R-2 · S-X3** — Flow 3 缺 Story 10.3 的「退費」與「缺席→停權→撤銷」因果鏈（EXPERIENCE.md Flow 3 步驟 5；Flow 4）〔Flow coverage｜B1〕
缺：持計次卡（剩 5 次）申請退費並顯示可退金額；大偉「累積 3 點」憑空出現，沒有教練點名缺席→記點→達 3 點→停權；工作人員撤銷違規→停權取消→可再預約。
Fix: Flow 3 補三段，或另立 Flow 8（退費）並讓 Flow 3 第 5 步銜接 Flow 4 的缺席點名（見 B1-D3）。

**[consistency] C-H1** — 權限鍵缺漏方向寫反（EXP 與 SYNC、程式現況矛盾）（EXPERIENCE.md L474（G-2 後果欄）、L294；epics-sync-list L39；backend/app/platform/permissions.py L32）〔文字一致性審閱（Consistency）｜B2〕
EXP 寫「現有 permissions.py 無 cancel_reservation_for_member、須補」，實際該鍵已存在，真正缺的是 epics Story 6.2 引用的 `cancel_reservation`。EXP 自己 L294 也把前者當現有鍵。開發者會重複新增、漏掉真正缺的鍵。
Fix: EXP L474 改為「`cancel_reservation_for_member` 已存在；`cancel_reservation` 不存在，須補鍵或改寫 epics」。

**[consistency／accessibility] C-H2 · A-22** — 剩餘時間 <1 小時的警示樣式：DESIGN 與 EXPERIENCE 衝突（DESIGN.md pending-payment-remaining-urgent、L432；EXPERIENCE.md L135、L314）〔文字一致性審閱（Consistency）｜B1〕
DESIGN 定義 danger 膠囊，EXP 寫「改用 badge-warning 加強」；待繳費容器本身即琥珀色，warning 徽章疊在 warning 底上幾乎無法辨識。MEMO 只說「警示色」未指定 token。
Fix: 定案 danger 膠囊（DESIGN 已有對比驗算），EXP L135／L314 改引用 `{components.pending-payment-remaining-urgent}`（見 B1-D5）。

**[consistency／source-alignment] C-H3 · S-S2** — SYNC 的 O-1／E-7／E-11 付款用詞循環指向，未寫出最終要改的字（epics-sync-list L31、L35、L79、L4、L15、L17；epics Story 4.7 L1310）〔文字一致性審閱（Consistency）｜B6〕
三列互相指向，沒有任何一列明寫 Story 4.7「預約成功頁『前往付款』」要改為「立即付款」；D 節標題「未決定，不可同步」與 O-1 已 decided 相反，且 `decided` 不在狀態定義內。同步時會漏。
Fix: E-11「必要修改」直接寫明；D 節改名「已決定的用詞項目」、補 `decided` 狀態並更新 L15／L17 合計（43／40）。

**[accessibility] A-02** — 時段格沒有可辨識名稱，grid 無表格語意（mock-member-venue-booking.html render()；DESIGN.md Components「時段格」）〔無障礙審閱（Accessibility）｜B3〕
格內只有「NT$ 100」／「已選 NT$ 100」／「已預約」，讀屏聽不到場地與時間；div grid 無 role。
Fix: 規格加「時段格名稱＝場地＋時段＋狀態＋金額」；每格 aria-label，grid 用 role=grid 或 table（場地欄頭、時間列頭為 th）。

**[accessibility] A-04** — 焦點框在深色側欄與實色結果面板對比不足 3:1，Floor 卻宣稱「所有提案配色皆通過」（EXPERIENCE.md Accessibility Floor L338；DESIGN.md Colors 對比表；mock-staff-frontdesk.html .side a、.res a）〔無障礙審閱（Accessibility）｜B1〕
`focus-ring` #1D4ED8 對側欄 2.66、側欄作用中 1.13、成功面板 1.34、拒絕面板 1.04。櫃台以鍵盤為核心卻看不見焦點。文字對比全數 ≥4.5:1，僅此一類不過。
Fix: 新增 `focus-ring-on-dark`（例如 #93C5FD）或統一雙層（白＋深色）焦點框；更正 Floor 該句並補入對比表（見 B1-D4）。

**[accessibility] A-05** — live region 以 display:none↔block 切換，多半不會被播報（mock-member-venue-booking.html #nc、#toast、#warn、#ok；EXPERIENCE.md Interaction「反饋」、State Patterns）〔無障礙審閱（Accessibility）｜B3〕
規格只寫 aria-live，沒寫 region 必須常駐 DOM。相同文字連續出現也不會重報。
Fix: 規格寫明 region 常駐、只改文字；Toast 用 shadcn（Radix）勿自製，視覺隱藏不用 display:none；重複訊息先清空再寫入。

**[accessibility] A-06** — 在場人數 aria-live=polite 套在每 5 秒輪詢上，整段反覆重讀（EXPERIENCE.md Accessibility Floor、Component Patterns；三張 mock .occwrap）〔無障礙審閱（Accessibility）｜B1〕
外層包住兩個 chip＋按鈕＋彈出清單，數字每變就整段重讀。
Fix: chip 不設 live region；僅在「變已滿／解除已滿」或「更新失敗」時播報（見 B1-D9）。

**[accessibility] A-07** — 在場人數彈出清單：role、焦點、按鈕名稱皆不正確（三張 mock .pop、#more、#mocc；EXPERIENCE.md 在場人數列）〔無障礙審閱（Accessibility）｜B3〕
role=dialog 卻無 aria-modal／焦點移動／回焦；規格寫「點外部關閉」mock 未實作；按鈕名稱只有「+1」，手機含「▾」。
Fix: 桌面用非模態 Popover（Esc 關閉並回焦）；手機 Sheet 用真正 modal；補 aria-label，「▾」加 aria-hidden；規格補上這些行為。

**[accessibility] A-08** — 縮放 200% 與 reflow：mock 設死最小寬度，規格無保證（mock-member-venue-booking.html body min-width:1024px；mock-staff-frontdesk.html min-width:1100px；EXPERIENCE.md Floor、Responsive 表）〔無障礙審閱（Accessibility）｜B1〕
1280px 視窗放大 200% ＝ 640 CSS px，落在「640–1023 不特別優化」層級，會橫向捲動（WCAG 1.4.10）。員工端「不支援手機」不等於不支援 200% 縮放。
Fix: 規格寫「640px 以上不得橫向捲動（表格內部除外）」並納入驗收；mock 移除 min-width 或註明為草圖限制（見 B1-D10）。

### Medium (39)

**[rubric／source-alignment] R-5 · S-X1** — Flow 2 在場人數（42→43／60，Q7）與 Story 10.2 驗收（0→1／60）不一致，且未列入同步清單（EXPERIENCE.md Flow 2 步驟 1、3、4；epics Story 10.2 L2890～2915）〔Flow coverage｜B1〕
照 Flow 2 演示需要「42 人在場」的 seed，與 Story 10.2 種子不同；E-27 只處理了重量訓練室與 59→60。下游測試與示範腳本會對不上。
Fix: 預設保留 Q7，並在 sync list 新增一條要求 Story 10.2 seed 同步（見 B1-D3、B6）。

**[rubric] R-3** — Flow 1「付款後點交」「逾時被取消」塞在失敗分支，點交（in_use）沒有編號步驟（EXPERIENCE.md Flow 1 失敗分支第 3 點）〔Flow coverage｜B3〕
點交是流程 A 的終點，除 Climax 外沒有確認畫面步驟（「使用中」徽章）。
Fix: 新增步驟 9「快轉 17:50 → 櫃台點交 → 會員見『使用中』」，逾期取消標為加分分支。

**[rubric] R-4** — 取消預約／票券退費（FR 6.2、6.3，須先顯示可退金額）無任何 Key Flow（EXPERIENCE.md Key Flows；表面閉合檢查）〔Flow coverage｜B1〕
只有 Component Patterns「確認步驟」一列；表面閉合表未涵蓋會員自行取消。
Fix: 補短流程，可與 R-2 的退費合併為 Flow 8（見 B1-D3）。

**[source-alignment] S-F1** — Flow 4 候補人數與 FR 4.4／R5 矛盾（12／15 不可能有候補；課前 20 分鐘已過截止）（EXPERIENCE.md Flow 4 step 2；B FR 4.4、epics Story 8.4 L2520～2525）〔來源一致性審閱（Source Alignment）｜B2〕
候補只在額滿時產生，截止（開始前 2 小時）後仍候補者已由系統取消。
Fix: 改為「已報名 15／名額 15、候補 0」或不顯示候補數，點名合計同步改 15。

**[rubric] R-8** — `number-xl` 的 28px 員工端沒有 token（DESIGN.md typography.number-xl）〔Token completeness｜B3〕
note 寫 32px 會員端／28px 員工端，只定義了 32px，程式碼無法由 spine 還原。
Fix: 新增 `number-xl-staff` 或移除 28px 說法。

**[rubric／consistency] R-9 · C-M6** — 繳費期限句樣式三處說法不一（粗體 vs 字重 400；body vs body-staff）（DESIGN.md Brand & Style L332 vs components.pending-payment-deadline-text L291；mock-member-home.html L75；Voice）〔Token completeness｜B2〕
L332 寫「`{typography.body}` 粗體」，token 為 body-staff、字重 400；其他位置（成功頁、確認步驟）無字重規格。
Fix: 定一條全域規則（建議：期限時間點粗體、其餘 400）並統一三處。

**[rubric／consistency] R-10 · C-L8** — 缺狀態 token：slot-cell-selected、按鈕 hover／pressed／disabled、送出中停用（DESIGN.md components；Components 節時段格；mock-member-venue-booking.html .cell.sel）〔Token completeness｜B3〕
正文已寫「已選取＝橘底白字」但無 token，slot-cell-* 也無尺寸。
Fix: 補 `slot-cell-selected` 與按鈕狀態，或明說沿用 shadcn 預設。

**[rubric] R-13** — 有視覺規格、無行為規格列：導覽、按鈕、狀態徽章（EXPERIENCE.md Component Patterns）〔Component coverage｜B3〕
member-top-bar／bottom-tabs／staff-sidebar（作用中、「更多」Sheet、QR 凸顯鈕、角色選單過濾）、badge-*、button-* 的行為散在別處。
Fix: 增「導覽」「按鈕」「狀態徽章」三列並指向既有段落。

**[rubric] R-14** — 有行為規格、無視覺規格：會員編號輸入欄、儀表板區塊等（DESIGN.md Components）〔Component coverage｜B3〕
會員編號輸入欄（櫃台核心元件）、儀表板 CSS 長條、受影響清單對話、初始密碼顯示、證明文件預覽、日期選擇器、登入分頁籤；多為 shadcn 預設可接受，但前兩者至少需一行視覺規則。
Fix: 補會員編號輸入欄與儀表板長條各一行視覺規則，其餘註明沿用 shadcn。

**[rubric] R-16** — 櫃台工作台缺：未選服務場地的初始態、刷卡請求網路失敗／逾時（重送防重複入場）、尚無結果的空面板（EXPERIENCE.md Component Patterns 結果面板、會員編號輸入欄；State Patterns）〔State coverage｜B3〕
Flow 2 只寫「記住上次選擇」，首次登入沒有定義。
Fix: State Patterns 補三條。

**[rubric] R-17** — 缺空狀態：課程場次、票券商店、查空檔（全未開放／全滿）、身分別審核、員工端 CRUD 清單（EXPERIENCE.md State Patterns）〔State coverage｜B3〕
State Patterns 只有「查詢無結果」「教練課表」。
Fix: 補一張空狀態表，每類一行文案與動作。

**[rubric／consistency] R-20 · C-L15** — 三個 mock 未在 spine 內嵌連結；EXP「mockups/ 尚未產出」已與事實不符（EXPERIENCE.md IA 末、L110；DESIGN.md 全文）〔Visual reference coverage｜B3〕
草圖已在 `.working/`，spine 零連結、DESIGN 無視覺參考指標。C-L15 另指出 MS「見下方連結」與 EXP「附連結」用語不一。
Fix: Finalize 移至 `mockups/` 後於各畫面段與 DESIGN.md Components（在場人數、時段格、待繳費區、刷卡結果）逐一連結並寫明說明。

**[rubric] R-21** — 關鍵畫面缺草圖：手機 390px QR 頁（NFR-4 硬性驗收畫面）、拒絕態、登入頁、儀表板（mock 目錄 `.working/`）〔Visual reference coverage｜B4〕
Flow 7 Climax 與 NFR-4 唯一硬性驗收畫面沒有任何草圖。
Fix: 至少補 QR 頁草圖。

**[rubric／consistency] R-23 · R-25 · R-27 · R-31 · C-M10** — EXPERIENCE.md 約 21% 為決策歷程，G 表與「已決定事項」表重複，並有行內溯源標記、700 字檔首引言、PM 內容混入（EXPERIENCE.md L455～573（約 119 行）、L17、L513～528、L545～556）〔Bloat & overspecification｜B5〕
G-1～G-17 寫兩次（16 列重複），同一事實 3～5 處重述（待繳費區、通知無未讀、櫃台卡片動作）；內文數十處「（決策 Q4／2026-11-12）」；L17 為變更日誌；「待確認／缺口」「加分項」屬專案管理內容。兩處措辭差異有矛盾風險。DESIGN.md 亦有 Q2／Q8／Q10 標註。
Fix: spine 只留「對下游的後果」；歷程移至獨立 `decisions.md`（見 B5）。預估可縮 25～30%。

**[rubric／consistency] R-24 · C-M11** — 失敗訊息文案兩處維護（EXP 錯誤碼表 vs suggestion-copy-review.md），且 review 內說法已過時（EXPERIENCE.md 錯誤碼表（約 70 列）；suggestion-copy-review.md L16、L79～81）〔Bloat & overspecification｜B5〕
附註 A／B／C 仍寫「待使用者確認」，MEMO 已決定；⚠ 說明只剩 #40 未決。
Fix: 以 EXP 為單一真相，review 檔標為歷史紀錄；附註改「已接受（日期）」。

**[rubric] R-28** — `sources` 指向會被清理的 `.working/` digest，且 source-docs 為資料夾非具體檔（EXPERIENCE.md frontmatter sources）〔Inheritance discipline｜B2〕
定稿清理後即失效。
Fix: 改列 A～D 四份實際檔名；digest 不列為來源或定稿時移為附件。

**[consistency] C-M1** — 殘留 `[ASSUMPTION]` 標記，與「已全數移除」宣稱矛盾（EXPERIENCE.md L275 vs L17／L547；mock-member-venue-booking.html L143；suggestion-copy-review.md 約 17 列；SYNC L8）〔文字一致性審閱（Consistency）｜B2〕
SYNC L8「絕大多數確認」與 MEMO「全部確認」不一致。
Fix: EXP L275 刪標記；MV 註解改「已確認」；SCR 標記改「提案文案（已採用）」；SYNC L8 改「全數確認」。

**[consistency／source-alignment] C-M2 · S-F2** — 規則參數數字寫死在文案（24 小時、2 小時、15 分鐘、30 天），只對 `{cap_hours}` 嚴格（EXPERIENCE.md L135、L139、L232、L242、L280、L315、L387、L418；SYNC E-13；digest-ABCD L312；epics L297）〔文字一致性審閱（Consistency）｜B1〕
點交窗、候補截止、停權等為可調規則參數，SYNC E-13 寫「取規則參數值」，EXP 卻寫死；Q4 只對每日上限要求不寫死。
Fix: 二擇一寫進 EXP Voice（見 B1-D6）。

**[consistency] C-M3** — 會員端 mock 使用「你」，違反 Voice「您」規則（mock-member-home.html L138、L178；EXPERIENCE.md L118）〔文字一致性審閱（Consistency）｜B4〕
「瑜珈入門等你來」。
Fix: 改「瑜珈入門歡迎您報名」或無人稱句。

**[consistency／rubric] C-M4 · R-6** — Flow 3 稱「橘色『待繳費』」，狀態字典為 warning 琥珀（橘是 member-primary）（EXPERIENCE.md L417；字典 L147–148；DESIGN.md L342）〔Flow coverage｜B2〕
讀者會把狀態與主色混淆。
Fix: 改「琥珀色『待繳費』」或「待繳費徽章」。

**[consistency] C-M5** — DESIGN 說 warning-tint「僅 ClockPanel 使用」，實際至少 3 處共用（DESIGN.md L345、L225–231、L263–270、L130、L433、L445、clock-panel token）〔文字一致性審閱（Consistency）｜B2〕
inline-hint-warning、pending-payment-panel、badge-warning 同色；規則自相矛盾，clock-panel token 也缺 `borderStyle: dashed`。
Fix: L345 改為「以琥珀＋虛線邊＋標題『開發用工具』辨識」，token 補 borderStyle。

**[consistency／source-alignment] C-M7 · S-F6** — Flow 6 按鈕「確認停用」用於「維修中」，標題混用兩詞（EXPERIENCE.md L443、L439、L287；G-7）〔文字一致性審閱（Consistency）｜B2〕
G-7 已決定維修中與停用同流程。
Fix: 按鈕依目標狀態命名（「確認改為維修中」「確認停用」），標題改「將場地改為維修中」。

**[consistency] C-M8** — mock 與 EXP 的首頁內容、桌面導覽項目不同步（「首頁」導覽、「我的預約」卡）（mock-member-home.html L117、L141–143；mock-member-venue-booking.html L93；EXPERIENCE.md L43、L65、L69、L80、L139）〔文字一致性審閱（Consistency）｜B1〕
mock 桌面導覽有「首頁」與「我的預約」卡（含點交白話說明），EXP 桌面導覽列未列、首頁內容無此卡；aria-label 標「近期課程」卻放我的預約。
Fix: 決定後兩邊對齊（見 B1-D7）。

**[consistency／source-alignment] C-M9 · S-F10** — 逾期後預約狀態說法前後不一（變「已取消」vs 仍待繳費待排程取消）（EXPERIENCE.md L314 vs L135、L228；epics Story 4.7 L1320）〔文字一致性審閱（Consistency）｜B2〕
同一情境一處說已取消、一處說不聲稱。
Fix: L314 改「已逾期，系統將取消此預約；狀態以後端為準」。

**[source-alignment] S-F3** — 「來源逐字（12 條）」表中「付款未完成，沒有扣款。」並非來源逐字（EXPERIENCE.md 錯誤碼節；B UC-19 4a-1 L1793）〔來源一致性審閱（Source Alignment）｜B2〕
其餘 11 條逐字屬實；此條只有「可以重新購買」為來源。
Fix: 移至提案文案表，或標註僅部分逐字。

**[accessibility] A-09** — 預約摘要 aside 整張 aria-live 並內嵌 role=alert，雙重播報（mock-member-venue-booking.html L112、L124）〔無障礙審閱（Accessibility）｜B4〕
每次選取整張摘要重讀。
Fix: 外層不設 aria-live；僅合計時數與超額警示各設一個 region，警示用 role=status。

**[accessibility] A-10** — 「更多」是 `<a href=#>`＋role=menu，焦點不進入也不回來（mock-member-home.html L183–184）〔無障礙審閱（Accessibility）｜B4〕
開關面板應為 button；role=menu 要求方向鍵導覽。
Fix: 改 `<button aria-expanded>`，面板用 Sheet（modal），內容為 nav 內 ul；Interaction「導覽」補一句。

**[accessibility] A-11** — 手機底部分頁與浮起 QR 鍵：焦點框不重合、名稱只有「QR」、缺 aria-current（mock-member-home.html .tabs a.qr span；DESIGN.md member-bottom-tabs）〔無障礙審閱（Accessibility）｜B3〕
圓形按鈕突出 24px，父層 overflow:hidden 可能裁切；桌面頂欄同樣缺 aria-current；分頁文字 12px。
Fix: 焦點框畫在圓形上，aria-label=「我的 QR 碼」，作用中加 aria-current=page。

**[accessibility] A-12** — 三個相同「前往付款」連結名稱，無上下文（mock-member-home.html L128–130、L169–171）〔無障礙審閱（Accessibility）｜B4〕
手機整列下方全寬鈕脫離上下文（2.4.4）。
Fix: aria-label=「前往付款：羽球場A 11/05 14:00–15:00」。

**[accessibility] A-13** — 待繳費區塊 role=status 套在靜態區塊，標題層級倒置（mock-member-home.html L127、L168）〔無障礙審閱（Accessibility）｜B4〕
status 蓋掉 region 地標，剩餘時間更新可能反覆播報；h2 出現在 h1 之前。
Fix: 改 section＋aria-labelledby＋列表，不當 live region；DOM 順序 h1→h2。

**[accessibility] A-14** — 固定元件遮蔽焦點（WCAG 2.4.11）：底欄、ClockPanel、Toast（mock-member-home.html .tabs；ClockPanel；Toast bottom:32px）〔無障礙審閱（Accessibility）｜B3〕
手機 Toast 落在底欄之後，規格沒寫手機位置；ClockPanel 桌面蓋住送出鈕等。
Fix: 規格加 scroll-padding-bottom ≥72px；ClockPanel 預設收合且可 Esc 收合；手機 Toast 置於底欄之上並避開 ClockPanel。

**[accessibility] A-15** — Toast 時長：資訊型 3 秒偏短且不暫停；規格 3／4 秒不一致；錯誤「僅 Toast」與「失敗用就地訊息」矛盾（EXPERIENCE.md State Patterns「改選另一場地」、Interaction「反饋」；mock-member-venue-booking.html setTimeout 3000）〔無障礙審閱（Accessibility）｜B1〕
Fix: 資訊型 5～7 秒且 hover／focus 暫停，錯誤型不自動消失附關閉鈕，統一數字（見 B1-D2）。

**[accessibility] A-16** — 初始密碼顯示對話：焦點、複製回饋、二次確認疊層衝突（EXPERIENCE.md Component Patterns L289）〔無障礙審閱（Accessibility）｜B3〕
二次確認是第二層對話，與 Interaction「疊層不超過一層」衝突；密碼只顯示一次。
Fix: 用 AlertDialog；開啟時焦點到密碼或複製鈕，複製以 role=status 播報；二次確認改就地勾選「我已交給會員」。

**[accessibility] A-17** — 表單驗證缺 aria-invalid、送出失敗焦點移動規則、會員編號格式錯誤樣態（EXPERIENCE.md State Patterns「表單驗證」）〔無障礙審閱（Accessibility）｜B3〕
Fix: 補一列規格：aria-invalid＋aria-describedby，失敗焦點移到第一個錯誤欄，錯誤文字含修正方式。

**[accessibility] A-18** — 刷卡結果區：實作只能有單一結果區，重複結果不會重報（mock-staff-frontdesk.html L120、L122）〔無障礙審閱（Accessibility）｜B3〕
mock 預先渲染 ok／ng 兩塊。
Fix: 規格寫「單一結果區，每次先清空再寫入」，拒絕用 role=alert，結果作為一整句播報。

**[accessibility] A-19** — 員工端分頁（入場／離場／點交／售票）不是完整 tabs 模式（mock-staff-frontdesk.html L112–114）〔無障礙審閱（Accessibility）｜B3〕
有 tablist／tab 無 tabpanel、aria-controls、方向鍵與 roving tabindex。
Fix: 採 shadcn Tabs 完整實作或改分段控制；規格補「切換後焦點回會員編號欄」。

**[accessibility] A-20 · A-30** — 員工端側欄用 aside 而非 nav，作用中缺 aria-current，帳號選單用 span（mock-staff-frontdesk.html L91、L94）〔無障礙審閱（Accessibility）｜B4〕
作用中僅底色＋字重，對比通過但無程式語意。
Fix: 改 nav aria-label=主選單、aria-current=page、帳號選單用 button。

**[accessibility] A-21** — SPA 導覽：頁面標題、換頁後焦點、跳到主要內容皆未寫（全部規格未提）〔無障礙審閱（Accessibility）｜B3〕
（WCAG 2.4.1、2.4.2）
Fix: 每路由唯一 title；換頁焦點移到 h1（tabindex=-1）；殼層首個可聚焦元素為「跳到主要內容」。

**[accessibility] A-23** — 日期選擇器名稱無年份／「今天」、停用日只用 title、群組無名稱（mock-member-venue-booking.html L104、L148–151）〔無障礙審閱（Accessibility）｜B4〕
選取態只有底色加 aria-pressed。
Fix: 容器 role=group aria-label；今天加文字；停用說明改 aria-describedby；已選加圖示或粗體。

### Low (37)

**[rubric] R-7** — Flow 5、Flow 6 失敗分支偏薄（Key Flows）〔Flow coverage｜B3〕
僅「輸入 0」「關閉對話」。
Fix: 補伺服器錯誤或權限被拒各一例。

**[rubric] R-11** — 未被引用的色票：brand-foreground、member-primary-strong、member-accent-foreground、member-muted（DESIGN.md colors）〔Token completeness｜B3〕
全文無用途說明。
Fix: 補用途或刪除。

**[rubric] R-12** — 「會員卡片可帶極淺陰影」無陰影 token（DESIGN.md Elevation & Depth）〔Token completeness｜B3〕
僅文字。
Fix: 補 shadow token 或刪句。

**[rubric] R-15** — 元件命名漂移：待繳費區（三種叫法）、在場人數（元件／徽章／chip／按鈕）、結果面板 vs scan-result-*（DESIGN.md、EXPERIENCE.md Component Patterns）〔Component coverage｜B2〕
Fix: 「元件」欄統一寫 token 名＋中文名。

**[rubric] R-18** — 儀表板：期間內無資料、單一區塊載入失敗未定（EXPERIENCE.md State Patterns）〔State coverage｜B3〕
Fix: 補部分失敗與全 0 狀態。

**[rubric] R-19** — Dialog／Popover／Sheet 關閉後焦點返回、檔案上傳進度狀態未寫（EXPERIENCE.md Accessibility Floor）〔State coverage｜B3〕
與 A-07、A-10 相關。
Fix: Floor 補焦點返回與上傳進度規則。

**[rubric] R-22** — 「spine 與 mock 衝突以 spine 為準」僅在檔首長引言與 IA 末句，DESIGN 未說明（EXPERIENCE.md、DESIGN.md）〔Visual reference coverage｜B2〕
Fix: DESIGN 與 EXP 各於視覺參考處明寫一次。

**[rubric] R-26** — 一個提醒區用 10 個 pending-payment-* token，過細（DESIGN.md components）〔Bloat & overspecification｜B5〕
Fix: 折成一個容器＋變體。

**[rubric] R-29** — `sources` 未列 prds／architecture（EXPERIENCE.md frontmatter）〔Inheritance discipline｜B2〕
Fix: 確認有引用則補列。

**[rubric] R-30** — 複製佔位符 `{deadline}` 等（約 75～82 處）與 token 語法 `{colors.x}` 同形（兩份 spine）〔Inheritance discipline｜B2〕
工具或讀者易混淆。
Fix: 改用 ‹deadline› 或文首說明。

**[rubric] R-32** — DESIGN frontmatter 含 status／created 等與 components 內 note、border 等非標準鍵（DESIGN.md frontmatter）〔Shape fit｜B2〕
無害。
Fix: 文中說明為擴充。

**[consistency] C-L1** — 同一會員編號 M000123 同時是志明（Flow 2）與阿杰（Flow 7）；M000311 在 mock 同時成功與查無可點交（EXPERIENCE.md L401、L451；mock-staff-frontdesk.html L128–L152）〔文字一致性審閱（Consistency）｜B2〕
Fix: 阿杰改 M000208；MS 失敗示例改 M000457。

**[consistency] C-L2** — 點交窗主訊息措辭漂移（開始前 15 分至開始後 15 分 vs 開始前後 15 分）（EXPERIENCE.md L232；suggestion-copy-review L53）〔文字一致性審閱（Consistency）｜B2〕
Fix: SCR 對齊 EXP。

**[consistency] C-L3** — `too_early` 建議行「請於 {window_start} 後再辦理」與點交窗兩端含衝突（EXPERIENCE.md L232；SYNC E-12；SCR L53）〔文字一致性審閱（Consistency）｜B2〕
18:45 當下已可辦理。
Fix: 改「起」。

**[consistency] C-L4** — 停權日期格式與全站規則不同（YYYY-MM-DD vs MM/DD），跨年規則未定（EXPERIENCE.md L130、L135、L316、L217）〔文字一致性審閱（Consistency）｜B3〕
Fix: Voice 補日期規則：同年 MM/DD，跨年或停權結束日 YYYY/MM/DD。

**[consistency] C-L5** — 候補用詞兩種寫法（候補・順位 N vs 候補順位 N）（EXPERIENCE.md L148、L280、L414）〔文字一致性審閱（Consistency）｜B2〕
Fix: 統一「候補順位 N」。

**[consistency] C-L6** — 「已預約／已被預約」並存，另有「已預約 N 小時」（DESIGN.md L429；mock-member-venue-booking.html L107；EXPERIENCE.md L261）〔文字一致性審閱（Consistency）｜B2〕
Fix: 圖例與格內統一「已預約」。

**[consistency] C-L7** — mock 標籤「當日此類場地預約時數」用詞不精確（mock-member-venue-booking.html L122；SYNC E-10）〔文字一致性審閱（Consistency）｜B4〕
Fix: 改「{場地類型}已預約時數」。

**[consistency] C-L9** — DESIGN 同句自相矛盾（圓角方塊內置運動符號 vs logo 尚未設計）（DESIGN.md L417）〔文字一致性審閱（Consistency）｜B2〕
Fix: 改為單純敘述佔位。

**[consistency] C-L10** — mock class 與 DESIGN token 只部分對應；.alert 為舊臨時 CSS（mock-member-home.html L64–66；mock-member-venue-booking.html）〔文字一致性審閱（Consistency）｜B4〕
MEMO 要求不留臨時 CSS。
Fix: 刪 .alert，其餘註明對應 token 或改措辭為「對應（非逐字）」。

**[consistency／accessibility] C-L11 · A-25** — 手機待繳費列日期缺空格（11/0514:00）、缺類型 badge、候補遞補標記方式與桌面不同（mock-member-home.html L169–170、L129）〔文字一致性審閱（Consistency）｜B4〕
讀屏會念成「11/0514」。
Fix: 補成「11/05（四）14:00–15:00」，補類型標示並統一遞補標記。

**[consistency] C-L12** — mock 示範時間不一致（EXP 10:00 vs MH 隱含 11:00）（EXPERIENCE.md Flow 1、L118；mock-member-venue-booking.html L139；mock-member-home.html L128–130）〔文字一致性審閱（Consistency）｜B4〕
Fix: MH 剩餘時間改 4／8／24，或 Voice 範例註明時間。

**[consistency] C-L13** — MV 註解未更新到 G-15（仍寫 SYS_NOW）（mock-member-venue-booking.html L8、L137、L174）〔文字一致性審閱（Consistency）｜B4〕
Fix: 註解補 server_now offset。

**[consistency] C-L14** — mock 出現字典外用詞：「額滿・可加入候補」「現在場內人數」（mock-member-home.html L146、L150）〔文字一致性審閱（Consistency）｜B4〕
Fix: 字典補「額滿」，標題用「在場人數」。

**[source-alignment] S-X2** — 櫃台以輸入會員編號為核心、相機掃碼停用，屬刻意偏離來源但未記錄（EXPERIENCE.md Foundation、Component Patterns；B L255、UC-20 L1824）〔來源一致性審閱（Source Alignment）｜B1〕
輸入編號符合「掃描或輸入模擬」，實質可接受。
Fix: 記錄為刻意偏離並登記 sync list（見 B1-D8、B6）。

**[source-alignment] S-F4** — Foundation「一律以後端為準」與 G-11／Q5 前端推導矛盾（EXPERIENCE.md Foundation L24）〔來源一致性審閱（Source Alignment）｜B2〕
Fix: 加註「純顯示輔助判斷例外，最終以後端為準」。

**[source-alignment] S-F5** — 儀表板遺漏入場人次與尖峰在場人數、三種服務各自營收（EXPERIENCE.md 員工畫面清單；B FR 6.4）〔來源一致性審閱（Source Alignment）｜B2〕
Fix: 補上。

**[source-alignment] S-F7** — `INVALID_SLOT` 文案未帶開放時間（EXPERIENCE.md 錯誤字典；B UC-12 4f L1722）〔來源一致性審閱（Source Alignment）｜B2〕
Fix: 跨閉館一律走 OUTSIDE_OPENING_HOURS，並於 E-9 AC 明寫。

**[source-alignment] S-F8** — 錯誤對照表缺 HTTP 狀態；全域 401 導回登入須區分 UNAUTHENTICATED 與 INVALID_CREDENTIALS（EXPERIENCE.md 錯誤碼節、State；C L787）〔來源一致性審閱（Source Alignment）｜B3〕
否則登入失敗訊息被吃掉。
Fix: 補註並至少為 409／422 各碼加 HTTP 欄。

**[source-alignment] S-F11** — `booked_hours` 計算範圍未明寫（SYNC E-6／E-10／C-6；B R10 L348）〔來源一致性審閱（Source Alignment）｜B6〕
Fix: 補「依 R10 四種狀態合計」。

**[source-alignment] S-F12** — NFR-4 引用不精確（390px 出自 Story 2.3）（EXPERIENCE.md Foundation／Responsive）〔來源一致性審閱（Source Alignment）｜B2〕
Fix: 改「NFR-4；390px 見 Story 2.3」。

**[source-alignment] S-S1** — E-24「目前文字」引文為節錄改寫，與「已 grep 對照原文」宣稱不符（SYNC E-24；epics Story 3.2 L948）〔來源一致性審閱（Source Alignment）｜B6〕
Fix: 改為原文或標註節錄。

**[accessibility] A-24** — 未開放格 aria-label 掛在無角色的 div 上（mock-member-venue-booking.html）〔無障礙審閱（Accessibility）｜B4〕
Fix: 改 role=img 或完整 aria-label。

**[accessibility] A-26** — QR 替代文字過長且與下方編號重複（EXPERIENCE.md Floor）〔無障礙審閱（Accessibility）｜B3〕
Fix: alt 簡短為「會員 QR 碼」，用 img／role=img。

**[accessibility] A-27** — 未提及 prefers-reduced-motion（EXPERIENCE.md Interaction「禁用」）〔無障礙審閱（Accessibility）｜B3〕
目前幾乎無動畫，風險低。
Fix: 補一句尊重偏好。

**[accessibility] A-28** — 小字 12px（.upd、底部分頁、.lbl）（三張 mock）〔無障礙審閱（Accessibility）｜B4〕
Fix: 至少 13px 或限非關鍵資訊。

**[accessibility] A-29** — 在場人數 chip 沒有「已滿」文字狀態（mock-member-home.html .full）〔無障礙審閱（Accessibility）｜B4〕
規格明寫達容量附「已滿」。
Fix: mock 補。

## Reviewer files
- `review-rubric.md`
- `review-consistency.md`
- `review-accessibility.md`
- `review-source-alignment.md`

## 建議處理批次

下列批次涵蓋全部去重後發現（每項只歸入一個主要批次；跨批次關聯以文字註明）。建議順序：先請使用者決定 B1，之後 B2～B6 可由我直接處理。

| 批次 | 說明 | 項數 |
|---|---|---|
| B1 | 需要使用者決定（規則／產品／互動模型） | 13 |
| B2 | 可直接修正的文字／一致性錯誤 | 25 |
| B3 | 需補規格（無障礙缺口、token、狀態與元件行為） | 27 |
| B4 | 僅 mock 缺陷 | 17 |
| B5 | 篇幅精簡 | 3 |
| B6 | sync list 增補 | 3 |

### B1 需要使用者決定（規則／產品／互動模型）（13 項）

決策項目與建議預設值：

- **D1 時段格鍵盤模型與焦點管理**（A-01、A-03（另 A-02））— 建議預設：roving tabindex＋role=grid；方向鍵移動、空白／Enter 切換；選取後焦點留原格、就地更新屬性不重建 DOM；點中間格取消時以 aria-live 提示「只能從兩端取消」。
- **D2 Toast 時長與錯誤訊息型態**（A-15）— 建議預設：資訊型 6 秒且 hover／focus 暫停；錯誤型不自動消失、附關閉鈕並同時就地顯示；Interaction 與 State Patterns 統一為此數字；手機置於底欄之上。
- **D3 Flow 2／3 與 Story 10.2／10.3 的內容落差**（R-1、R-2、R-3、R-4、R-5、S-X1、S-X3）— 建議預設：Flow 補齊：Flow 2 前加「線上購票」並在延伸分支補快轉 22:00 歸零；Flow 3 補退費與「缺席→停權→撤銷」鏈（銜接 Flow 4）；另立短 Flow 8（取消預約／退費）。在場人數保留 Q7（42→43／60），於 sync list 新增一條要求 Story 10.2 seed 同步（B6）。
- **D4 深色面板上的焦點框顏色**（A-04）— 建議預設：新增 `focus-ring-on-dark`（#93C5FD）用於側欄與深色面板；成功／拒絕實色結果面板用白＋深色雙層焦點框；更正 Floor「所有提案配色皆通過」並補對比表。
- **D5 剩餘時間 <1 小時的樣式衝突**（C-H2、A-22）— 建議預設：採 DESIGN 的 danger 膠囊（`pending-payment-remaining-urgent`，已有對比驗算）；EXP L135、L314 改引用該 token，並註明「警示色＝danger」。
- **D6 寫死的規則參數 vs 佔位符**（C-M2、S-F2）— 建議預設：點交窗與候補截止改用佔位符（`{checkin_window_minutes}`、`{waitlist_cutoff_hours}`，後端於 details／規則參數回傳，與 E-13 一致），繳費期限 24 小時與停權 30 天於 Flow 標為「示範預設值」；規則寫進 EXP Voice。
- **D7 首頁導覽項目與「我的預約」卡**（C-M8）— 建議預設：EXP 對齊 mock：桌面導覽補「首頁」，首頁內容補「我的預約」卡（含點交白話說明）；mock 的 aria-label 改為對應區塊名稱。
- **D8 櫃台以輸入會員編號取代掃碼**（S-X2）— 建議預設：維持輸入編號為核心（符合「掃描或輸入模擬」），於 Foundation 與 sync list 記錄為刻意偏離。
- **D9 在場人數 5 秒輪詢的播報策略**（A-06）— 建議預設：chip 與彈出清單不設 live region；僅「變已滿／解除已滿」與「更新失敗」時以 polite 播報。
- **D10 縮放 200% 與最小寬度保證**（A-08）— 建議預設：規格寫「640px 以上不得橫向捲動（表格內部除外）」，會員端與員工端皆納入驗收；員工端仍不支援手機版面。

本批涵蓋的發現：
- A-01 · A-03（Critical）時段格鍵盤模型與焦點管理未定義（mock 每次選取整格重繪，焦點丟失）
- R-1 · S-X3（High）Flow 2 缺 Story 10.2 的「線上購買計次卡」與「閉館 22:00 在場人數歸零」
- R-2 · S-X3（High）Flow 3 缺 Story 10.3 的「退費」與「缺席→停權→撤銷」因果鏈
- C-H2 · A-22（High）剩餘時間 <1 小時的警示樣式：DESIGN 與 EXPERIENCE 衝突
- A-04（High）焦點框在深色側欄與實色結果面板對比不足 3:1，Floor 卻宣稱「所有提案配色皆通過」
- A-06（High）在場人數 aria-live=polite 套在每 5 秒輪詢上，整段反覆重讀
- A-08（High）縮放 200% 與 reflow：mock 設死最小寬度，規格無保證
- R-5 · S-X1（Medium）Flow 2 在場人數（42→43／60，Q7）與 Story 10.2 驗收（0→1／60）不一致，且未列入同步清單
- R-4（Medium）取消預約／票券退費（FR 6.2、6.3，須先顯示可退金額）無任何 Key Flow
- C-M2 · S-F2（Medium）規則參數數字寫死在文案（24 小時、2 小時、15 分鐘、30 天），只對 `{cap_hours}` 嚴格
- C-M8（Medium）mock 與 EXP 的首頁內容、桌面導覽項目不同步（「首頁」導覽、「我的預約」卡）
- A-15（Medium）Toast 時長：資訊型 3 秒偏短且不暫停；規格 3／4 秒不一致；錯誤「僅 Toast」與「失敗用就地訊息」矛盾
- S-X2（Low）櫃台以輸入會員編號為核心、相機掃碼停用，屬刻意偏離來源但未記錄

### B2 可直接修正的文字／一致性錯誤（25 項）

- C-H1（High）權限鍵缺漏方向寫反（EXP 與 SYNC、程式現況矛盾）
- S-F1（Medium）Flow 4 候補人數與 FR 4.4／R5 矛盾（12／15 不可能有候補；課前 20 分鐘已過截止）
- R-9 · C-M6（Medium）繳費期限句樣式三處說法不一（粗體 vs 字重 400；body vs body-staff）
- R-28（Medium）`sources` 指向會被清理的 `.working/` digest，且 source-docs 為資料夾非具體檔
- C-M1（Medium）殘留 `[ASSUMPTION]` 標記，與「已全數移除」宣稱矛盾
- C-M4 · R-6（Medium）Flow 3 稱「橘色『待繳費』」，狀態字典為 warning 琥珀（橘是 member-primary）
- C-M5（Medium）DESIGN 說 warning-tint「僅 ClockPanel 使用」，實際至少 3 處共用
- C-M7 · S-F6（Medium）Flow 6 按鈕「確認停用」用於「維修中」，標題混用兩詞
- C-M9 · S-F10（Medium）逾期後預約狀態說法前後不一（變「已取消」vs 仍待繳費待排程取消）
- S-F3（Medium）「來源逐字（12 條）」表中「付款未完成，沒有扣款。」並非來源逐字
- R-15（Low）元件命名漂移：待繳費區（三種叫法）、在場人數（元件／徽章／chip／按鈕）、結果面板 vs scan-result-*
- R-22（Low）「spine 與 mock 衝突以 spine 為準」僅在檔首長引言與 IA 末句，DESIGN 未說明
- R-29（Low）`sources` 未列 prds／architecture
- R-30（Low）複製佔位符 `{deadline}` 等（約 75～82 處）與 token 語法 `{colors.x}` 同形
- R-32（Low）DESIGN frontmatter 含 status／created 等與 components 內 note、border 等非標準鍵
- C-L1（Low）同一會員編號 M000123 同時是志明（Flow 2）與阿杰（Flow 7）；M000311 在 mock 同時成功與查無可點交
- C-L2（Low）點交窗主訊息措辭漂移（開始前 15 分至開始後 15 分 vs 開始前後 15 分）
- C-L3（Low）`too_early` 建議行「請於 {window_start} 後再辦理」與點交窗兩端含衝突
- C-L5（Low）候補用詞兩種寫法（候補・順位 N vs 候補順位 N）
- C-L6（Low）「已預約／已被預約」並存，另有「已預約 N 小時」
- C-L9（Low）DESIGN 同句自相矛盾（圓角方塊內置運動符號 vs logo 尚未設計）
- S-F4（Low）Foundation「一律以後端為準」與 G-11／Q5 前端推導矛盾
- S-F5（Low）儀表板遺漏入場人次與尖峰在場人數、三種服務各自營收
- S-F7（Low）`INVALID_SLOT` 文案未帶開放時間
- S-F12（Low）NFR-4 引用不精確（390px 出自 Story 2.3）

### B3 需補規格（無障礙缺口、token、狀態與元件行為）（27 項）

- A-02（High）時段格沒有可辨識名稱，grid 無表格語意
- A-05（High）live region 以 display:none↔block 切換，多半不會被播報
- A-07（High）在場人數彈出清單：role、焦點、按鈕名稱皆不正確
- R-3（Medium）Flow 1「付款後點交」「逾時被取消」塞在失敗分支，點交（in_use）沒有編號步驟
- R-8（Medium）`number-xl` 的 28px 員工端沒有 token
- R-10 · C-L8（Medium）缺狀態 token：slot-cell-selected、按鈕 hover／pressed／disabled、送出中停用
- R-13（Medium）有視覺規格、無行為規格列：導覽、按鈕、狀態徽章
- R-14（Medium）有行為規格、無視覺規格：會員編號輸入欄、儀表板區塊等
- R-16（Medium）櫃台工作台缺：未選服務場地的初始態、刷卡請求網路失敗／逾時（重送防重複入場）、尚無結果的空面板
- R-17（Medium）缺空狀態：課程場次、票券商店、查空檔（全未開放／全滿）、身分別審核、員工端 CRUD 清單
- R-20 · C-L15（Medium）三個 mock 未在 spine 內嵌連結；EXP「mockups/ 尚未產出」已與事實不符
- A-11（Medium）手機底部分頁與浮起 QR 鍵：焦點框不重合、名稱只有「QR」、缺 aria-current
- A-14（Medium）固定元件遮蔽焦點（WCAG 2.4.11）：底欄、ClockPanel、Toast
- A-16（Medium）初始密碼顯示對話：焦點、複製回饋、二次確認疊層衝突
- A-17（Medium）表單驗證缺 aria-invalid、送出失敗焦點移動規則、會員編號格式錯誤樣態
- A-18（Medium）刷卡結果區：實作只能有單一結果區，重複結果不會重報
- A-19（Medium）員工端分頁（入場／離場／點交／售票）不是完整 tabs 模式
- A-21（Medium）SPA 導覽：頁面標題、換頁後焦點、跳到主要內容皆未寫
- R-7（Low）Flow 5、Flow 6 失敗分支偏薄
- R-11（Low）未被引用的色票：brand-foreground、member-primary-strong、member-accent-foreground、member-muted
- R-12（Low）「會員卡片可帶極淺陰影」無陰影 token
- R-18（Low）儀表板：期間內無資料、單一區塊載入失敗未定
- R-19（Low）Dialog／Popover／Sheet 關閉後焦點返回、檔案上傳進度狀態未寫
- C-L4（Low）停權日期格式與全站規則不同（YYYY-MM-DD vs MM/DD），跨年規則未定
- S-F8（Low）錯誤對照表缺 HTTP 狀態；全域 401 導回登入須區分 UNAUTHENTICATED 與 INVALID_CREDENTIALS
- A-26（Low）QR 替代文字過長且與下方編號重複
- A-27（Low）未提及 prefers-reduced-motion

### B4 僅 mock 缺陷（17 項）

- R-21（Medium）關鍵畫面缺草圖：手機 390px QR 頁（NFR-4 硬性驗收畫面）、拒絕態、登入頁、儀表板
- C-M3（Medium）會員端 mock 使用「你」，違反 Voice「您」規則
- A-09（Medium）預約摘要 aside 整張 aria-live 並內嵌 role=alert，雙重播報
- A-10（Medium）「更多」是 `<a href=#>`＋role=menu，焦點不進入也不回來
- A-12（Medium）三個相同「前往付款」連結名稱，無上下文
- A-13（Medium）待繳費區塊 role=status 套在靜態區塊，標題層級倒置
- A-20 · A-30（Medium）員工端側欄用 aside 而非 nav，作用中缺 aria-current，帳號選單用 span
- A-23（Medium）日期選擇器名稱無年份／「今天」、停用日只用 title、群組無名稱
- C-L7（Low）mock 標籤「當日此類場地預約時數」用詞不精確
- C-L10（Low）mock class 與 DESIGN token 只部分對應；.alert 為舊臨時 CSS
- C-L11 · A-25（Low）手機待繳費列日期缺空格（11/0514:00）、缺類型 badge、候補遞補標記方式與桌面不同
- C-L12（Low）mock 示範時間不一致（EXP 10:00 vs MH 隱含 11:00）
- C-L13（Low）MV 註解未更新到 G-15（仍寫 SYS_NOW）
- C-L14（Low）mock 出現字典外用詞：「額滿・可加入候補」「現在場內人數」
- A-24（Low）未開放格 aria-label 掛在無角色的 div 上
- A-28（Low）小字 12px（.upd、底部分頁、.lbl）
- A-29（Low）在場人數 chip 沒有「已滿」文字狀態

### B5 篇幅精簡（3 項）

建議做法：新增獨立 `decisions.md`（置於同一 ux-designs 資料夾），搬入 EXPERIENCE.md L455～573 的 G-1～G-17 決策表、Q1～Q10、「已確認小項」、O-1、L17 變更日誌與行內溯源標記（內文只留規格結論）；EXPERIENCE.md 只保留「對下游的後果」並以一行指向 `decisions.md` 與 `epics-sync-list.md`。DESIGN.md 的 Q2／Q8／Q10 標註同理移除。「待確認／缺口」「加分項」兩節一併移入。suggestion-copy-review.md 標為歷史紀錄，EXPERIENCE 錯誤碼表為單一真相。預估 EXPERIENCE.md 縮減 25～30%。

本批涵蓋的發現：
- R-23 · R-25 · R-27 · R-31 · C-M10（Medium）EXPERIENCE.md 約 21% 為決策歷程，G 表與「已決定事項」表重複，並有行內溯源標記、700 字檔首引言、PM 內容混入
- R-24 · C-M11（Medium）失敗訊息文案兩處維護（EXP 錯誤碼表 vs suggestion-copy-review.md），且 review 內說法已過時
- R-26（Low）一個提醒區用 10 個 pending-payment-* token，過細

### B6 sync list 增補（3 項）

增補項目：X1（Story 10.2 在場人數 seed，R-5／S-X1）、X2（掃碼停用偏離，S-X2）、X3（Flow 2／3 範圍縮減，S-X3／R-1／R-2）、S1（E-24 引文，S-S1）、S2（O-1 循環／成功頁改「立即付款」，C-H3／S-S2）；另補 `booked_hours` 範圍（S-F11）。B1-D3、D8 決定後同步登記。

本批涵蓋的發現：
- C-H3 · S-S2（High）SYNC 的 O-1／E-7／E-11 付款用詞循環指向，未寫出最終要改的字
- S-F11（Low）`booked_hours` 計算範圍未明寫
- S-S1（Low）E-24「目前文字」引文為節錄改寫，與「已 grep 對照原文」宣稱不符

