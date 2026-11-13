# Spine Pair Review — 運動中心整合管理系統（Sports Center）

審查對象：`DESIGN.md`（約 27 KB）＋ `EXPERIENCE.md`（約 80 KB）。來源：`epics.md`、`source-docs/` A–D、`.working/source-digest-*.md`。視覺參考：`.working/mock-*.html`（3 個，尚未移至 `mockups/`）。唯讀審查，未修改任何檔案。

## Overall verdict

規格的承重決策（token、狀態詞、錯誤碼文案、流程骨架）大致完整且彼此可解析：兩份 YAML 皆可解析，所有 token 參照全數解析成功（0 個壞參照），35 個顏色全為 hex，抽驗 16 組對比數值與重新計算完全一致。主要缺口集中在：（1）示範流程 B、C 沒有完整涵蓋 Epic 10 的驗收步驟（B 缺「線上購買計次卡」，C 缺「退費」與「缺席→停權→撤銷」鏈）；（2）視覺參考尚未連結（mockups 尚未升級、且現有說明「尚未產出」已與事實不符）；（3）EXPERIENCE.md 約 20% 篇幅是決策歷程，與 G 表重複。無 critical 問題；屬於「可定稿前修一輪」的等級。

## 1. Flow coverage — adequate

檢查：從 epics Story 10.1～10.3 與 FR/UC 抽出流程 A/B/C 的步驟，對照 Key Flows。7 條 Flow 皆有具名主角（淑芬、雅婷／志明、小蓉／大偉、陳教練、周經理、吳管理員、阿杰）、編號步驟、Climax 與失敗分支。Flow 1 對應 10.1，Flow 2 對應 10.2，Flow 3 對應 10.3。

### Findings
- **high** Flow 2（流程 B）缺 Story 10.2 第一個驗收情境「線上購買 10 次計次卡並選付款成功，票券頁顯示剩餘 10 次、到期日＝購買日＋有效天數−1」。Flow 2 直接從刷卡入場開始（志明已是「剩餘 9 次」），購票只有「售票」櫃台變體；「閉館 22:00 在場人數歸零」只出現在 ClockPanel 展示快轉點，不在 Flow 內。（EXPERIENCE.md Key Flows → Flow 2）*Fix:* 於 Flow 2 前加「志明線上購票」步驟（票券商店→模擬付款→我的紀錄／票券與入場），並在失敗／延伸分支補「快轉 22:00 → 0／60」。
- **high** Flow 3（流程 C）缺 Story 10.3 的「退費」與「缺席→停權→撤銷」鏈：(a) 沒有會員持計次卡（剩 5 次）申請退費、顯示可退金額與計算方式的流程；(b) 大偉「累積 3 點」憑空出現，未呈現教練點名標缺席→記點→達 3 點→停權的因果（Flow 4 只提到「缺席改出席撤銷違規」）；(c) 工作人員撤銷違規→停權取消→可再預約整段缺漏。（EXPERIENCE.md Flow 3 步驟 5；Flow 4）*Fix:* Flow 3 補足三段，或另立 Flow 8（退費）並讓 Flow 3 第 5 步由 Flow 4 的缺席點名銜接。
- **medium** Flow 1 的「付款後點交」「逾時未繳費被取消」被塞在「失敗分支」最後一點與括號內，不是編號步驟；點交（Story 10.1 的 `in_use` 結果）為流程 A 的終點卻沒有步驟與 Climax 之外的確認畫面（「使用中」徽章）。（Flow 1 失敗分支第 3 點）*Fix:* 把「時鐘快轉 17:50 → 櫃台點交 → 會員看到『使用中』」列為步驟 9，逾期取消標為加分展示分支。
- **medium** 「取消場地預約／會員票券退費」（FR 6.2、6.3；取消確認須先顯示可退金額）沒有任何 Key Flow，只有 Component Patterns「確認步驟」一列；「表面閉合檢查」表只標了代取消、代辦退費、違規撤銷、代註冊無獨立 Flow，未涵蓋會員自行取消。（Key Flows；待確認／缺口 → 表面閉合檢查）*Fix:* 補短流程（可併入上述退費 Flow）。
- **medium** Flow 2 的在場人數數字（42→43→42／60，決策 Q7）與 Story 10.2 驗收（「1／60」「0／60」）不一致；`epics-sync-list.md` 未見對應同步項（grep 無 42／1／60 相關條目）。下游測試與示範腳本會對不上。（Flow 2 步驟 1、3、4）*Fix:* 在 epics-sync-list 補一條，或讓 Flow 2 標明是「示範資料另備 42 人」並同步 10.2。
- **low** Flow 3 寫「橘色『待繳費』」，但 `badge-warning` 是琥珀色、會員主色才是橘（Flow 3 步驟 4）。*Fix:* 改「琥珀色」或直接稱「待繳費徽章」。
- **low** Flow 5、Flow 6 的失敗分支偏薄（僅「輸入 0」「關閉對話」），可補伺服器端錯誤或權限被拒的一例。

## 2. Token completeness — adequate

檢查：以腳本解析 YAML 並解析所有 `{path.to.token}`。
- **DESIGN.md frontmatter**：解析成功；`colors` 35、`typography` 9、`rounded` 5、`spacing` 11、`components` 35。35 個顏色全為 6 位 hex（0 個缺 hex）。YAML 內部參照 134 次（41 個不重複）全數解析。
- **DESIGN.md 內文**：token 參照 81 次（49 個不重複），0 個壞參照。
- **EXPERIENCE.md**：token 參照 7 次（7 個不重複），0 個壞參照。
- **對比**：抽驗 16 組（ink/白、白/橘、橘/米、白/青綠、success/danger/warning 成對、border-input、focus-ring 等）與文件數值逐項吻合（含 warning 邊線 1.93:1 已明示僅裝飾）。暗色模式聲明為 non-goal，故不需 light/dark 配對。

### Findings
- **medium** `number-xl` 的 note 寫「32px/700 會員端、28px/700 員工端」，但只定義一個 `fontSize: 32px`，員工端 28px 沒有 token；程式碼無法由 spine 還原。（DESIGN.md typography.number-xl）*Fix:* 新增 `number-xl-staff`，或移除 28px 說法。
- **medium** 期限句樣式三處說法不一：Brand & Style 寫「`{typography.body}` 粗體」，`pending-payment-deadline-text` token 為 `body-staff`（14px）、字重 400，Voice 又要求「時間點與剩餘時間並列」。（DESIGN.md Brand & Style 第三段 vs components.pending-payment-deadline-text）*Fix:* 擇一並同步。
- **medium** 缺狀態 token：`slot-cell-selected`（正文已寫「已選取＝橘底白字」）、按鈕的 hover／pressed／disabled、送出中停用態都沒有 token；slot-cell-* 也沒有尺寸。（components；Components 節時段格）*Fix:* 補 `slot-cell-selected` 與按鈕狀態（或明說沿用 shadcn 預設）。
- **low** 未被任何 `{token}` 引用或用途說明的色票：`brand-foreground`、`member-primary-strong`（全文無用途）、`member-accent-foreground`、`member-muted`（僅出現在對比表）。*Fix:* 補用途或刪除。
- **low** 「會員卡片可帶極淺陰影 shadow-sm」無陰影 token（Elevation & Depth 僅文字）。

## 3. Component coverage — adequate

檢查：DESIGN.md.components 35 個 token（徽章 5、按鈕 3、導覽 3、卡片 3、在場人數 4、提示 2、時段格 3、刷卡結果 2、ClockPanel、待繳費 9 個等）對照 EXPERIENCE.md Component Patterns 與 DESIGN.md Components 散文。

### Findings
- **medium** 有視覺規格、無行為規格列：`member-top-bar`／`member-bottom-tabs`／`staff-sidebar`（作用中狀態、「更多」Sheet、QR 凸顯鈕、角色選單過濾的行為散在 IA 版面框架與 Interaction Primitives）、`badge-*`、`button-*`（送出中文字、停用規則只在 State Patterns）。（EXPERIENCE.md Component Patterns）*Fix:* 增「導覽」「按鈕」「狀態徽章」三列，指向既有段落即可。
- **medium** 有行為規格、無視覺規格：「會員編號輸入欄」（櫃台核心元件）、「儀表板區塊」（CSS 長條，無色票與尺寸規則）、「受影響清單對話」、「初始密碼顯示」、「證明文件預覽」、「日期選擇器」、登入分頁籤。多為 shadcn 預設可接受，但儀表板長條與會員編號輸入欄需至少一行視覺規則。（DESIGN.md Components）
- **low** 命名漂移：待繳費區在文件中稱「待繳費提醒區」（DESIGN.md、IA 畫面清單）、「首頁待繳費區」（Component Patterns）、「待繳費列」（紀錄頁，另一元件）；在場人數稱「元件」「徽章」「chip」「按鈕」；刷卡結果稱「結果面板」vs `scan-result-*`。*Fix:* Component Patterns 的「元件」欄統一寫 token 名＋中文名。

## 4. State coverage — adequate

檢查：逐一走訪 IA 畫面清單（會員 12 個、員工 11 個）。已涵蓋：載入、各主要空狀態、表單驗證、送出中、停權、權限不足、401、輪詢失敗、404、並行失敗、期限逼近／逾期、時段格各態。

### Findings
- **medium** 櫃台工作台缺：(a) 尚未選「目前服務場地」的初始狀態（Flow 2 只寫「記住上次選擇」，首次登入呢）；(b) 刷卡請求送出時網路失敗／逾時（避免重複入場的重送行為）；(c) 尚無任何結果時的空面板。（EXPERIENCE.md Component Patterns 結果面板、會員編號輸入欄；State Patterns）
- **medium** 缺空狀態：課程場次清單、票券商店（無上架票種）、查空檔（當日所有場地皆「未開放」或全滿）、身分別審核（無待審）、員工端 CRUD 清單（票種／課程／價格規則／員工等為空）。State Patterns 只有「查詢無結果」「教練課表」。
- **low** 儀表板：期間內無資料（全為 0）、四區塊其中一區載入失敗的部分失敗處理未定。
- **low** 焦點管理：Dialog／Popover／Sheet 關閉後焦點返回、檔案上傳中進度狀態未寫（Accessibility Floor 只有 aria-live 與標籤）。

## 5. Visual reference coverage — thin

檢查：`.working/` 內 3 個草圖 `mock-member-home.html`（含桌面與手機版）、`mock-member-venue-booking.html`、`mock-staff-frontdesk.html`；`mockups/`、`wireframes/`、`imports/` 皆不存在。兩份 spine 內文均無任何對 mock 檔名的內嵌連結。

### Findings
- **medium** 三個 mock 完全未在 spine 內嵌連結並說明各自展示什麼；EXPERIENCE.md 只有一句通稱「畫面骨架參考：`mockups/`（尚未產出；Finalize 時依關鍵畫面補）」，與事實不符（草圖已存在於 `.working/`）。DESIGN.md 無任何視覺參考指標。（EXPERIENCE.md Information Architecture 末；DESIGN.md 全文）*Fix:* Finalize 移至 `mockups/` 後，於 IA 各畫面段與 DESIGN.md Components（在場人數、時段格、待繳費區、刷卡結果）逐一連結並寫明說明。
- **medium** 關鍵畫面缺草圖：手機 390px QR 頁（NFR-4 唯一硬性驗收畫面，Flow 7 Climax）、刷卡結果面板拒絕態（若 staff mock 未含）、登入頁、儀表板。*Fix:* 至少補 QR 頁草圖。
- **low** 「spine 與 mock 衝突以 spine 為準」僅出現於 EXPERIENCE.md 開頭引言與 IA 末句，且在文件開頭長引言中容易被忽略；DESIGN.md 未說明。

## 6. Bloat & overspecification — thin

### Findings
- **medium** EXPERIENCE.md 第 455～573 行（約 119 行，近 21%）為決策歷程：G-1～G-17 在「缺口與矛盾」表與「已決定事項」表各寫一次（G-1～G-15、G-17 共 16 列重複），另有「已確認的原 [ASSUMPTION] 小項」「付款用詞 O-1」。這些屬於 `.memlog.md`／`epics-sync-list.md`，下游讀 spine 的人不需要，且兩處措辭差異（例如 G-3 標「覆蓋先前 `/manager/sessions`」）會造成矛盾風險。*Fix:* spine 只保留「對下游的後果」（API／文案變更清單）並指向 epics-sync-list；歷程留 memlog。
- **medium** 失敗訊息文案兩處維護：EXPERIENCE.md 錯誤碼表（約 70 列）與 `suggestion-copy-review.md`（約 16 KB）都逐句列建議行，且 spine 說明「每一句的規則依據見 review」；修改一處易漏另一處。*Fix:* 以 spine 為單一真相，review 檔標為歷史紀錄或併入。
- **low** 檔首引言一行近 700 字，塞入全部審閱歷程（EXPERIENCE.md 第 17 行）。
- **low** 一個提醒區用了 10 個 `pending-payment-*` 元件 token（含 mobile 變體、緊急態、查看全部），過細；多數可折疊成一個容器＋變體。
- **low** DESIGN.md 的 token note 與散文多處附「決策 Q2／Q8／Q10」「2026-11-12 確認」等歷程標註；DESIGN.md 可保留編輯性語氣，但決策編號對視覺實作無助。

## 7. Inheritance discipline — adequate

檢查：`sources` 6 個路徑（`../../source-docs/`、`../../epics.md`、`./DESIGN.md`、`./.memlog.md`、兩份 digest）皆可解析；狀態詞彙（「點交」「離場」「已確認」「待繳費」「候補順位」）與來源一致，並明確禁用「報到」；EXPERIENCE.md 引用的 7 個 DESIGN token 名稱皆存在；Story／UC 編號僅作對照。

### Findings
- **medium** `sources` 指向 `.working/` 暫存摘要（digest），定稿後若清理即失效；且 `../../source-docs/` 為資料夾而非具體 A～D 檔。*Fix:* 改列四份實際檔名；digest 不列為來源，或定稿時移為附件。
- **low** 未列 `prds/`、`architecture/`（digest 名稱含 prd-arch，內容可能引用），來源清單不完整。
- **low** 內容中的複製佔位符（`{deadline}`、`{remaining}`、`{cap_hours}` 等，約 75～82 處）與 token 參照語法 `{colors.x}` 同形，工具或讀者易混淆。*Fix:* 約定另一種佔位語法（如 `‹deadline›`）或在文首說明。

## 8. Shape fit — strong

DESIGN.md 段落順序正確（Brand & Style → Colors → Typography → Layout & Spacing → Elevation & Depth → Shapes → Components → Do's and Don'ts），八段齊全。EXPERIENCE.md 必備八段（Foundation、Information Architecture、Voice and Tone、Component Patterns、State Patterns、Interaction Primitives、Accessibility Floor、Key Flows）皆在；Responsive & Platform 有觸發原因（NFR-4）故成立；Inspiration 未觸發（memlog 無參考產品或排除項）故省略合理。自創的「開發用時鐘面板」有存在理由（展示依賴時間快轉）。

### Findings
- **low** 「待確認／缺口」「加分項／未來工作」兩節是專案管理內容而非體驗規格，且放在 Key Flows 之後；與第 6 項合併處理即可。
- **low** DESIGN.md frontmatter 帶 `status／created／updated／sources`，且 components 內有 `note`、`border`、`borderStyle`、`divider`、`gap`、`activeIndicator` 等非標準鍵；與官方 spec 略有出入但無害，建議在文中說明為擴充。

## Mechanical notes

- YAML：DESIGN.md、EXPERIENCE.md frontmatter 皆解析成功。
- token 參照：DESIGN.md YAML 134 次／41 個不重複；DESIGN.md 內文 81 次／49 個不重複；EXPERIENCE.md 7 次／7 個不重複；壞參照合計 0。
- 顏色 hex：35／35 合格；對比抽驗 16 組全部吻合重算值。
- DESIGN.md 35 個 component token 中 20 個未被 `{components.x}` 形式引用（僅以名稱出現於散文或完全未提），非缺陷。
- 命名：見第 3 項（待繳費區、在場人數、結果面板）；狀態詞與來源一致。
- 跨檔：mocks 3 個、spine 連結 0 個；`mockups/` 不存在。
- Mermaid：兩份 spine 皆無，不適用。
- 無 critical；high 2、medium 16、low 15，共 33 項。
