# 無障礙審閱（第二輪，WCAG 2.2 AA 務實子集）

審閱範圍：DESIGN.md、EXPERIENCE.md（Component Patterns、State Patterns、Interaction、Accessibility Floor、Responsive、ClockPanel、Flow 9）、`mockups/` 四張草圖。唯讀；僅寫本檔（覆蓋）。舊版備份在 `.working/prev-validation/review-accessibility.md`。

標記：【規格】＝spine 缺或寫錯；【mock】＝只是草圖；【兩者】。嚴重度：high／medium／low（本輪無 critical）。

## 結論

**通過（附條件）。** 前次 critical 與 high 項目（時段格、焦點框、live region、在場人數播報、reflow）已確實落進 spine 與 mock，彼此沒有矛盾。剩下的主要缺口集中在「本輪新增的 Flow 9 確認對話」與「對話關閉後的焦點去處」，以及少數 token 與 mock 落差。數量：high 0、medium 7、low 9。

## 一、對比重算（`uv run python`，色值取自 DESIGN.md frontmatter）

DESIGN.md 對比表所列 40 餘個配對，我逐一重算，**全部吻合**（17.85、16.81、7.58、7.12、7.28、5.18、4.88、5.47、5.14、7.58、14.48、13.67、5.02、6.47、6.49、6.37、6.80、7.15、7.14、6.81、6.20、6.21、6.15、7.73、6.94、6.09、6.08、4.48、4.47、4.76、8.40、16.03、1.93、6.70、6.31、6.30、9.90、4.21、2.66、9.37、8.83、16.77），沒有任何文字配對低於 4.5:1。

表內沒有、我補算的配對：

| 配對 | 比值 | 判定 |
|---|---|---|
| `focus-ring` / `warning-tint`、`success-tint`、`danger-tint`、`info-tint`、`neutral-tint` | 6.02、6.10、5.49、5.49、5.44 | 通過（對話內提示底） |
| `focus-ring` / `member-primary` | **1.29** | 不得貼著橘底；僅在 `outline-offset` ≥2px 且外側是白／米底時成立，見 AC-05 |
| `focus-ring` / `ink`（深色 Toast 底） | **2.66** | 不及格，見 AC-06 |
| `focus-ring-on-dark` / `ink` | 9.90 | 通過 |
| `ink` / `danger`（雙層焦點框的外圈，若落在紅面板內） | 2.76 | 外圈單獨不足 3:1，但白內圈對 `danger` 為 6.47，焦點指示仍成立（見 AC-12） |
| `member-primary` / `warning-tint`、`danger` / `warning-tint` | 4.65、5.81 | 通過 |
| `border-input` / `neutral-tint` | 3.86 | 通過（≥3 非文字） |
| `success` / `success-tint`、`success` / `staff-background` | 4.57、4.71 | 通過 |
| `staff-sidebar-foreground` / `staff-sidebar-active` | 6.15 | 通過 |
| `ink` / `success`、`ink` / `danger` | 3.56、2.76 | 面板文字維持白字，不得改 ink |
| `member-primary` / `member-accent` | 3.96 | 維持「不得當文字」 |

## 二、前次修正抽查（D1、D2、D4、D9、D10）

| 項 | 是否落進 spine | 是否落進 mock | 互相矛盾？ |
|---|---|---|---|
| D1 時段格 grid | 是（Component Patterns「時段格」：`role=grid`、欄頭／列頭、roving tabindex、方向鍵、Space／Enter、選取後焦點留原格、格名稱＝場地＋時段＋狀態＋金額、中間格提示走 live 區） | 是（`mock-member-venue-booking`：`role=grid/row/columnheader/rowheader/gridcell`、`build()` 只建一次、`paintCell()` 就地更新、`setFocus()` roving） | 否 |
| D2 Toast | 是（資訊型約 6 秒、hover／focus 暫停；錯誤型不消失附關閉；手機在底部分頁上方 ≥80px；常駐容器） | 部分（6 秒、`mouseenter` 暫停、常駐 `#toastLive`；沒有 focus 暫停、沒有錯誤型） | 否，但見 AC-08、AC-06 |
| D4 焦點框 | 是（DESIGN token `focus-ring-on-dark`、面板雙層、對比表補列；Floor 句子已更正） | 是（`.side a:focus-visible` 用 on-dark；`.res a:focus-visible` 白＋ink 雙層） | 否 |
| D9 在場人數播報 | 是（chip／彈出清單不設 live；只在已滿／解除／更新失敗寫入殼層常駐 polite 區；Floor 同） | 部分：`mock-staff-frontdesk` 有 `#occLive`（sr-only、先清空再寫）；兩張會員 mock 沒有該區（沒有 `aria-live` 殘留，符合） | 否 |
| D10 reflow | 是（Floor 與 Responsive 都寫 640px 以上不得整頁橫向捲動） | 是（已移除舊 `min-width:1024／1100`） | 否，但見 AC-09 |

另外確認：先前 A-05（常駐 live）、A-07（Popover 非模態、手機 Sheet modal）、A-10（「更多」改 button＋Sheet）、A-14（scroll-padding、ClockPanel Esc）、A-15（Toast 數字統一）、A-16（AlertDialog＋核取方塊）、A-17、A-19（完整 Tabs）、A-20、A-21、A-22（danger 膠囊）、A-23 均已在 spine 落地。

## 三、Flow 9 無障礙行為

| Flow 9 情境 | 規範位置 | 判定 |
|---|---|---|
| 代註冊後初始密碼 | Component Patterns「初始密碼顯示」列（AlertDialog、焦點、「已複製」status、勾選核取方塊才可完成、Esc／外部不關） | 有規範，但 Flow 9 步驟 2 仍寫「關閉前**二次確認**」，與該列的核取方塊作法不一致（AC-01）；初始焦點與 AlertDialog 通則不同（AC-02） |
| 代取消預約確認對話 | 「確認步驟」列、「Dialog／Popover／Sheet 焦點規則」列、Interaction「確認策略」 | 只有通則；沒指定 AlertDialog、沒指定後果行如何被朗讀、取消鈕名稱有歧義（AC-03） |
| 代辦退費確認對話 | 同上 | 同 AC-03；計算式為純文字（Flow 9 步驟 5）可被讀出，OK |
| 警示樣式「不退款」 | 「確認步驟」列寫「金額為 0 時用警示樣式明說『不退款』」；DESIGN 有 `inline-hint-warning`（琥珀成對色、完整句子） | 文字本身有，不只靠顏色；但「警示樣式」沒有對應 token，實作者可能自行發揮（AC-04） |
| 卡片展開預約清單、操作完成後的焦點 | 無 | 缺口（AC-07） |
| 結果面板「前往代註冊」連結 | 結果面板列（雙層焦點框）、換頁焦點移到 `h1` | 已涵蓋 |
| 權限不足不顯示按鈕 | 會員卡片動作列 | 已涵蓋 |

## 四、發現

### Medium

**AC-01【規格】Flow 9 步驟 2 的「二次確認」措辭與規格矛盾**
- 位置：EXPERIENCE Flow 9 第 2 步「關閉前二次確認（沿用 Component Patterns『初始密碼顯示』）」；對照 Component Patterns「初始密碼顯示」列與 decisions「其他驗證修正」。
- 問題：實作者讀 Flow 可能再疊一層確認 Dialog，違反「Dialog 上不疊 Dialog」；規格本意是對話內核取方塊。
- 修法：Flow 9 第 2 步改為「對話內勾選『我已將密碼交給會員』後才能按『完成』」。嚴重度：medium。

**AC-02【規格】初始密碼 AlertDialog 的初始焦點與通則衝突，且停用鈕無說明**
- 位置：Component Patterns「初始密碼顯示」列（焦點「落在密碼文字（或『複製』鈕）」）對照「Dialog／Popover／Sheet 焦點規則」列（AlertDialog 落在最安全的按鈕）。
- 問題：（1）兩列說法不同，「或」讓實作可選；（2）密碼文字不是可聚焦元素，需 `tabindex="-1"`；（3）「完成」鈕勾選前停用，原生 `disabled` 不可聚焦，螢幕閱讀器使用者不知道為何無法完成；（4）「已複製」的 status 區必須在對話 DOM 內常駐；（5）Esc 例外只寫在該列，通則列沒有註明。
- 修法：定案為「焦點落在『複製』鈕；密碼以 `aria-describedby` 連到對話；密碼用一般文字（`user-select` 可選取，不用 `type=password`、不做成圖片）」；「完成」鈕用 `aria-disabled="true"`＋`aria-describedby` 指向「請先勾選確認」；通則列補「初始密碼 AlertDialog 為 Esc／外部點擊不關閉的例外」。嚴重度：medium。

**AC-03【規格】取消／退費確認對話：未指定對話型別、後果行朗讀、取消鈕名稱歧義**
- 位置：Component Patterns「確認步驟」列、Flow 9 步驟 4、5 與失敗分支；Interaction「確認策略」。
- 問題：（1）沒寫用 AlertDialog 還是 Dialog；（2）對話「首行後果」（「取消後可退回 NT$ 200（全額）」「取消後不退款」）沒規定成為對話的 `aria-describedby`，螢幕閱讀器開啟時只念標題與預設焦點按鈕，可能漏掉金額；（3）預設焦點的「安全鈕」在代取消情境叫「取消」，與動作「取消預約」同字，易誤按（3.3.4 精神）。
- 修法：金額或不可逆的確認對話一律 AlertDialog，標題＝動作（「確認取消預約」），`aria-describedby` 指向含後果行與計算式的區塊；安全鈕改名「返回」或「先不取消」，動作鈕「確認取消」「確認退費」；沿用 `button-destructive`。嚴重度：medium。

**AC-04【規格】「警示樣式『不退款』」沒有對應 token**
- 位置：Component Patterns「確認步驟」列；Flow 9 失敗分支第 1、5 項；DESIGN.md Components（只有 `inline-hint-warning`）。
- 問題：金額為 0 的對話首行要用什麼底色、有無圖示、字級，沒定義。若實作者只換色，就違反「不只靠顏色」。
- 修法：明寫「沿用 `inline-hint-warning`（琥珀成對色，6.37:1）＋警示圖示（`aria-hidden`）＋完整句子『取消後不退款（原因）』」，且位於對話首行、被 `aria-describedby` 涵蓋；確認鈕文字不變。嚴重度：medium。

**AC-05【規格】焦點框未規定 `outline-offset`，貼著主色底會不及格**
- 位置：DESIGN.md frontmatter `focus-ring`；Accessibility Floor「對比」；mock 皆自行寫 `outline-offset:2px`。
- 問題：`focus-ring` 對 `member-primary` 只有 1.29:1、對 `success` 1.34:1。若按鈕或選取格的焦點框沒有外移，藍框貼在橘底上看不到。目前只有 mock 寫了 offset，spec 沒有。
- 修法：Floor 補「焦點框 2px、`outline-offset` ≥2px，畫在元件外側（不得畫在實色填色內側）；實色面板以外的元件一律如此」。嚴重度：medium。

**AC-06【規格】錯誤型 Toast 的「關閉」鈕焦點框；DESIGN 沒有 Toast 配色**
- 位置：Component Patterns「資訊型／錯誤型 Toast」；DESIGN.md 無 toast token；`mock-member-venue-booking` 的 `.toast` 用 `ink` 底白字。
- 問題：若採 mock 的深色 Toast，`focus-ring` 對 `ink` 只有 2.66:1（不及格）；規格只說「用 shadcn Toast」，shadcn 預設為淺色底，但 mock 與規格不一致。錯誤型也沒說用 assertive（`role=alert`）。
- 修法：DESIGN 新增 toast token，二選一：淺色（白底＋ink 字＋border，沿用 `focus-ring`）或深色（`ink` 底，焦點框用 `focus-ring-on-dark` 9.90:1）；mock 對齊；規格補「錯誤型 Toast 以 assertive 播報、資訊型 polite」。嚴重度：medium。

**AC-07【規格】卡片內展開預約清單與操作後焦點去處**
- 位置：Flow 9 步驟 4（卡片展開預約清單）、步驟 5（票券變「已退費」）；「Dialog 焦點規則」列「關閉後焦點回到觸發元素」。
- 問題：（1）「代取消預約」展開清單沒有 `aria-expanded`／`aria-controls`、清單項目是 radio 還是按鈕未定；（2）確認成功後，觸發的預約列已變「已取消」或消失、票券列重新渲染，「回焦觸發元素」會落空，焦點掉到 `body`；（3）預約變已取消、票券變已退費的就地更新沒有播報規則。
- 修法：展開用 `button aria-expanded`，清單用 `radiogroup`（每項名稱含日期、場地、時段、金額），選取後才啟用「下一步」；對話關閉後若觸發元素已不存在，焦點移到該會員卡片標題（`tabindex=-1`）；成功訊息沿用資訊型 Toast，內文含金額（「已取消，退回 NT$ 200」「已退費 NT$ 450」）。嚴重度：medium。

**AC-08【規格＋mock】結果面板「單一區、兩種 role」在執行期切換不可靠**
- 位置：Component Patterns「結果面板」列（成功 `role=status`、拒絕 `role=alert`，且「單一結果區」「常駐」）；`mock-staff-frontdesk` 的 `#result role=status`。
- 問題：同一個節點在執行期更換 `role`，螢幕閱讀器常不處理；mock 目前固定 `status`，拒絕時並未 `alert`。
- 修法：規格改為兩個常駐空容器（一個 `status`、一個 `alert`），提交後先清空兩者，再把整句寫入其一；視覺面板可共用同一個。mock 對齊。嚴重度：medium。

### Low

**AC-09【規格】640–1023px 的圖示化導覽沒有可存取名稱**：Responsive 表「會員頂部導覽收成圖示＋選單；員工側欄收成圖示」。圖示按鈕需 `aria-label`，且文字提示不得只靠 hover（WCAG 1.4.13）。修法：補一句「圖示導覽項目帶 `aria-label`，並提供鍵盤聚焦可見的文字提示或展開選單」。

**AC-10【規格】目標尺寸 24px（WCAG 2.5.8）沒有明確全站底線**：Floor 只寫「會員手機頁按鈕 ≥44px」。DESIGN 的 `occupancy-more`（桌面「+N」）與 `pending-payment-view-all`（桌面）沒寫高度；員工端按鈕 36px 已達標，但資料表內連結、核取方塊（初始密碼對話）未規定。修法：Floor 補「所有可點擊目標 ≥24×24 CSS px（行內文字連結除外）；核取方塊與其標籤整列可點」，並為上述兩個 token 補 `height`（建議 ≥32px）。已確認達標：時段格 44px、日期鈕 56px、手機按鈕 44px、底部分頁 44px。

**AC-11【mock】`mock-member-home` 待繳費區 `h2` 在 `h1` 之前（DOM 順序）**：桌面第 134 行（`h2`）早於第 140 行（`h1`），手機第 175 行早於第 181 行；與 EXPERIENCE「頁面 h1 先於區塊 h2」「視覺上可置於問候語之上」不一致。修法：DOM 把 `h1` 放前面，面板用 CSS（`order`）移到視覺上方。

**AC-12【規格】DESIGN 對比表「雙層焦點框」列的 `ink` / `staff-background` 16.77 與實際位置不符**：雙層焦點框的外圈畫在實色面板內側時是 `ink` / `success`（3.56）或 `ink` / `danger`（2.76），並非對 `staff-background`。視覺指示仍成立（白內圈對面板 5.02／6.47），但表列應改為「白 / `success`、白 / `danger`」並註明「外圈 `ink` 僅輔助，不計入 3:1」。

**AC-13【規格】時段格 grid 的細節**：（1）可延伸選取，建議在 `role=grid` 加 `aria-multiselectable="true"`；（2）已選格可見文字「已選 NT$ 100」，但 mock 的 `aria-label` 為「已選取，NT$ 100」，可見字詞不是名稱的連續子字串（WCAG 2.5.3 label in name）；（3）mock 用 `display:contents` 做列，僅在 Chromium／Edge（目標平台）可靠，註記即可。修法：名稱改為含「已選 NT$ 100」連續字樣。

**AC-14【mock】Toast 沒有 focus 暫停；資訊型 Toast 內沒有可聚焦元素**：`mock-member-venue-booking` 只有 `mouseenter`。規格寫「聚焦暫停」，但資訊型 Toast 本身無可聚焦元素，此規則只對錯誤型（有關閉鈕）有意義，建議規格改寫為「錯誤型不消失；資訊型 hover 暫停」，避免空承諾。

**AC-15【規格】ClockPanel 的 Esc 作用範圍**：Floor 與 ClockPanel 節寫「可用 Esc 收合」。需註明僅在焦點位於面板內時生效，否則在 Dialog 內按 Esc 可能同時收合面板。

**AC-16【mock】兩張會員 mock 沒有殼層常駐 polite 區**：規格要求「變成已滿／解除／更新失敗」寫入殼層常駐 polite 區，只有 `mock-staff-frontdesk` 有 `#occLive`。不影響規格；若要示範，補上同樣的空容器。

**AC-17【規格】登入頁（WCAG 2.2 的 3.3.8 無障礙驗證）**：ClockPanel 示範帳號只帶入帳號，沒有阻擋貼上。修法：Floor 補「登入與改密碼欄位不得禁止貼上、需帶正確的 `autocomplete`（`username`、`current-password`、`new-password`）」。

## 五、逐項檢查清單

| 項目 | 結果 |
|---|---|
| 色彩對比 | 全部文字 ≥4.5:1；非文字焦點框見 AC-05、AC-06 |
| 焦點可見 | 淺色底、深色側欄、實色面板皆有規則；補 offset 與 Toast（AC-05、AC-06） |
| 鍵盤 | 時段格 grid、Tabs、Popover、Sheet、Dialog 皆有規則；Flow 9 展開清單缺（AC-07） |
| 時段格 `role=grid` | spine 與 mock 一致（D1），僅 AC-13 細節 |
| live region | 常駐、只改文字、先清空再寫入已定；結果面板 role 切換見 AC-08 |
| 確認對話／AlertDialog 焦點 | 通則已定；Flow 9 具體對話見 AC-02、AC-03、AC-07 |
| 目標尺寸 24px | 實際達標；全站底線未明寫（AC-10） |
| 錯誤辨識與建議 | `aria-invalid`／`aria-describedby`、失敗後焦點移到第一個錯誤欄、建議行兩層結構皆已定，通過 |
| 不只靠顏色 | 徽章、時段格、已滿、刷卡結果、不退款皆有文字；「不退款」缺 token（AC-04） |
| reflow／縮放 | D10 已落實；圖示導覽名稱見 AC-09 |
| 頁面標題／跳過連結／地標 | 已定且 mock 皆有（`lang`、`<title>`、skip link、`nav`、`main`）；標題層級見 AC-11 |
