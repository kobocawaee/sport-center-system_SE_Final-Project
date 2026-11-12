# 修正落地抽查報告（D1～D10）

抽查日：2026-11-12。唯讀檢查，未修改任何 spine。範圍：EXPERIENCE.md、DESIGN.md、mockups、epics-sync-list.md、decisions.md；對照 epics.md Story 10.2／10.3。

## 一、判定總表

| 決定 | 判定 |
|---|---|
| D1 時段格 grid／roving | 已落地 |
| D2 Toast | 已落地 |
| D3 Flow 2／Flow 8 依 Story 10.2／10.3 | 已落地（附小注） |
| D4 對比與焦點框 | 部分 |
| D5 <1h 用 danger 膠囊 | 已落地 |
| D6 佔位符與示範預設值 | 已落地 |
| D7 導覽「首頁」與「我的預約」卡 | 已落地 |
| D8 FR 3.4／掃描槍／相機掃碼 | 已落地 |
| D9 在場人數 chip 無 live region | 已落地 |
| D10 640px 以上不橫向捲動 | 已落地 |

計數：已落地 9、部分 1、未落地 0、與其他處矛盾 0。

## 二、逐項

### D1 時段格鍵盤模型
- 決定：role="grid"＋roving tabindex；方向鍵；空白／Enter 切換；選取後焦點留原格、就地更新；點中間格以 aria-live 播報。
- 落地：EXPERIENCE.md L290（Component Patterns 時段格）、L369（Accessibility Floor 鍵盤）；mock-member-venue-booking.html L10、L119–120（`#ncLive role="status"`、`role="grid"`）。
- 判定：已落地。
- 證據：L290「整個時段區為 `role="grid"` … 採 roving tabindex——整區只有一個 Tab 停點；方向鍵移動焦點 … Space 或 Enter 切換選取；選取後焦點留在原格，只就地更新 … 點中間格時不動作並由常駐 live 區播報「只能從兩端取消已選格，以維持連續」」。

### D2 Toast
- 決定：資訊型約 6 秒、hover／focus 暫停；錯誤型不自動消失、附關閉鈕；手機置於底部分頁之上。
- 落地：EXPERIENCE.md L299、L358（Interaction 反饋）、L348、L478；mock-member-venue-booking.html L173–177（6000ms，mouseenter 暫停）。
- 判定：已落地。
- 證據：L299「資訊型 … 約 6 秒後消失，滑鼠移入或鍵盤聚焦時暫停計時。錯誤型：不自動消失，附「關閉」按鈕，並同時在原處就地顯示錯誤」。
- 備註：「手機置於底部分頁之上」未在上列 L299／L358 的節錄中逐字核對（L299 後半被截斷）；mock 的 toast 為桌面置中底部。不影響判定。

### D3 Flow 2 依 Story 10.2；Flow 8 依 Story 10.3
- 決定：Flow 2 數字與情境完全依 Story 10.2；補齊線上購買、22:00 歸零、售票變體、退費、缺席→停權→撤銷；另立 Flow 8。
- 落地：EXPERIENCE.md Flow 2（L433–450）、Flow 3（L452）、Flow 8（L496–508）、L410 引言；mock-staff-frontdesk.html L160–165；epics-sync-list.md L17（X1 已刪）。
- 判定：已落地。
- 證據（Flow 2，對 Story 10.2 逐條）：
  - 線上購買 10 次計次卡、剩餘 10 次、到期日＝購買日＋有效天數−1：L435。
  - 入場後 1／60、剩餘 9 次：L441「「計次卡，剩餘 9 次」「目前 1／60」；頁首同步變為 1／60」。
  - 離場後 0／60、剩餘仍 9：L442「停留未滿 1 小時，扣 0 次」「目前 0／60」。
  - 59 人→第一位 60／60、第二位人數已滿：L443「以 seed 預先填入 59 人 … 第一位刷入 → 綠（60／60）；下一位 → 紅「人數已滿」「目前 60／60」」。
  - 22:00 tick 歸零：L445「在場人數回到「0／60」」。
  - 長者售票 NT$ 500、櫃台現場付款：L446。
  - 起始頁首「健身房 0／60」：L437。
  - 舊 Q7 的 43／60、42 在 EXPERIENCE／DESIGN／mock 皆已無殘留（grep 無命中）。
- 證據（Flow 8，對 Story 10.3 的缺席／停權／撤銷／退費）：L498–506 涵蓋 D 已有 2 點→第 3 點停權 30 天並通知、預約被拒（SUSPENDED 語意）但仍可入場、撤銷後停權取消可再預約、10 次卡剩 5 次依 R3 退費變「已退費」。候補遞補在 Flow 3（L452–458）。數字一致（9−4＝5；Flow 9 退費 1000×5÷10×0.9＝450）。
- 小注：Flow 8 L507 失敗分支、Flow 2 之外的 Story 10.3「通知」皆已覆蓋，無缺項。

### D4 對比與焦點框
- 決定：新增 focus-ring-on-dark #93C5FD；實色面板雙層焦點框；更正 Accessibility Floor「全數通過」說法並補對比表。
- 落地：DESIGN.md L25、L212、L304／L310、L424–426（對比表）；EXPERIENCE.md L368、L302；mock-staff-frontdesk.html L41。
- 判定：部分。
- 已落地證據：DESIGN L25「focus-ring-on-dark: '#93C5FD'」；L425「focus-ring（#1D4ED8）/ staff-sidebar（不得用於深色側欄）| 2.66 | 不通過，故另設」；EXPERIENCE L368 已寫明「`{colors.focus-ring}` 在深色側欄只有 2.66:1，不得使用」並規定雙層框。
- 未完全到位：EXPERIENCE L368 仍寫「DESIGN.md.Colors 對比表所列配色皆通過」，而同一對比表（DESIGN L425）含一列「不通過」。雖然該列是「禁用組合」的說明，措辭仍與「更正全數通過」不夠一致，建議改為「對比表所列『採用』的組合皆通過；禁用組合已標示」。
- 未核對：實色結果面板在 mock 中的雙層焦點框 CSS（只確認了側欄焦點框用 on-dark token）。

### D5 <1 小時警示膠囊
- 落地：DESIGN.md L341–344（`pending-payment-remaining-urgent`，danger 成對色）；EXPERIENCE.md L343（State Patterns）。
- 判定：已落地。
- 證據：EXPERIENCE L343「<1 小時改用 `{components.pending-payment-remaining-urgent}`（danger 成對色膠囊）」；DESIGN L342「警示色＝danger；不使用 badge-warning」。

### D6 佔位符與示範預設值
- 落地：EXPERIENCE.md L127（規則參數與示範預設值）、L147（點交白話）、L242、L252、L273–274、L295；Key Flows 引言 L410。
- 判定：已落地。
- 證據：L127「文案一律用佔位符（‹checkin_window_minutes›、‹waitlist_cutoff_hours›、‹cap_hours›），不寫死數字；…（點交窗 15 分鐘、候補截止 2 小時、每日上限 2 小時、繳費期限 24 小時、停權 30 天）都是示範預設值」；L410 同樣標示。錯誤碼表與元件列均用佔位符。Flow 內的 24 小時、30 天、2 小時屬情境示範，已由 L410 聲明。

### D7 EXPERIENCE 對齊 mock（導覽「首頁」、「我的預約」卡）
- 落地：EXPERIENCE.md L72（會員殼導覽「Logo｜首頁｜預約場地｜…」）、L46、L84、L147；mock-member-home.html L124（導覽「首頁」）、L148–149（「我的預約」卡）。
- 判定：已落地。
- 證據：L84「問候、三張入口卡 … 「我的預約」卡（最近一筆已確認預約，附點交白話說明）」。

### D8 FR 3.4：兩種輸入皆允許；條碼掃描槍；相機掃碼後續功能、保留按鈕
- 落地：EXPERIENCE.md L303（會員編號輸入欄）、L439（Flow 2 步驟 3）、L102；mock-staff-frontdesk.html L133–134（停用的「相機掃碼」＋「即將推出」）；epics-sync-list.md L17（X2 已刪）；decisions.md D8。
- 判定：已落地。
- 證據：L303「符合 FR 3.4（… L1095：「掃描會員 QR code 或輸入會員編號」，兩種方式皆為來源允許，因此以輸入會員編號為核心不是偏離）… 支援條碼掃描槍 … 輸入欄收到後自動送出 … 相機掃碼為已規劃的後續功能：輸入欄右側保留「相機掃碼」按鈕，目前停用並標「即將推出」」。mock L134 `<button class="btn" disabled aria-label="相機掃碼（即將推出）">`。

### D9 在場人數 chip 不設 live region
- 落地：EXPERIENCE.md L372（Accessibility Floor）、L288；mock-staff-frontdesk.html L114、L118、L187。
- 判定：已落地。
- 證據：L372「在場人數輪詢不設 live region，只在變已滿／解除已滿／更新失敗時播報」；mock L187 僅在 `full!==lastFull` 時寫入 `#occLive`。

### D10 640px 以上不得整頁橫向捲動
- 落地：EXPERIENCE.md L378（Accessibility Floor 縮放與 reflow）、L389、L390。
- 判定：已落地。
- 證據：L378「640px 以上寬度不得出現整頁橫向捲動（資料表格內部可橫向捲動除外），會員端與員工端皆納入驗收；員工端仍不支援手機版面」。

## 三、decisions.md 搬出後的殘留檢查

EXPERIENCE.md 內的決策歷程標記，grep 結果：

| 位置 | 內容 | 評估 |
|---|---|---|
| L510（Flow 9 引言） | 「所有動作都走 G-13 的原權限鍵與確認對話」 | 殘留舊溯源標記。G-13 在 decisions.md 存在（可追溯），但 EXPERIENCE 內已無缺口表，讀者無從對照。建議改為「走原權限鍵」。不阻擋定稿，但屬明確要清理的項目。 |
| L528（NOTE FOR UX 第 1 項） | 「對應 epics-sync-list E-22」 | 指向存在的內容（epics-sync-list.md L46 有 E-22），非失效連結；屬溯源標記，可留可刪。 |
| L20、L545 | 提到「G／Q 表、已決定事項、變更日誌」「缺口決定表（G-1～G-17）」並連到 decisions.md | 指標性說明，連結目標存在，可接受。 |
| L15、L20、L545 連結 | decisions.md、epics-sync-list.md、suggestion-copy-review.md | 三檔皆存在。 |
| L12–13 連結 | prd、architecture 目錄 | 目錄皆存在。 |
| 內文連結 | mockups 四個 html | 四檔皆存在。 |

其他：
- EXPERIENCE.md 無 Q1～Q10、O-1、D1～D10、變更日誌段落殘留；無「已決定」「小項確認」表。
- DESIGN.md 只有 L14、L364 指向 decisions.md，無殘留。
- mockups（不屬 EXPERIENCE）仍有 HTML 註解「決策 Q1／Q2」：mock-member-home.html L125、L170、L189，以及 L133「2026-11-12 審閱決定」。這是註解，不顯示，建議一併清掉。
- 無指向已不存在內容的連結或章節。

## 四、EXPERIENCE.md 未解的 [ASSUMPTION]／[NOTE FOR UX]

[ASSUMPTION]：無（全文 grep 無命中）。

[NOTE FOR UX]（L20 為定義說明，L527 起為實際項目，共 4 項，皆在 Flow 9 末，L527–531）：

| # | 內容 | 是否阻擋定稿 |
|---|---|---|
| 1 | 工作人員代辦退費的試算來源：`GET /payments/preview` 是否允許 `refund_ticket_for_member` 持有者代為試算、需帶何參數（對應 E-22） | 不阻擋 UX 定稿；屬來源（Story 6.3）缺口，需後端／產品在 epics 同步時決定，本文已標明不自行設計。需使用者確認可帶著缺口定稿。 |
| 2 | 代取消後是否通知會員、通知內文／event_type | 同上，不阻擋；通知字典目前無條目，實作前須決定。 |
| 3 | 代取消是否需填原因 | 同上，不阻擋；本文確認對話不設原因欄。 |
| 4 | 代註冊完成後是否自動帶回售票模式並預填新會員 | 同上，不阻擋；僅影響便利性。 |

另：L20 的「標 [NOTE FOR UX] 者為來源缺口或矛盾提示」與 L535（Surface Coverage 表）中「標 [NOTE FOR UX]」為指引文字，不是待解項。

## 五、清單

未落地：無。
與其他處矛盾：無。
部分：D4（EXPERIENCE L368「所有…皆通過」措辭與對比表含「不通過」列不完全一致；實色面板雙層焦點框在 mock 中未逐行核對）。
建議清理（非阻擋）：L510 的「G-13」；mocks 內「決策 Q1／Q2」註解；L528 的「E-22」可留。
