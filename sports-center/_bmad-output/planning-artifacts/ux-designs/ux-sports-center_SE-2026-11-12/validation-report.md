# Validation Report — 運動中心整合管理系統（Sports Center）

- **DESIGN.md:** `_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/DESIGN.md`
- **EXPERIENCE.md:** `_bmad-output/planning-artifacts/ux-designs/ux-sports-center_SE-2026-11-12/EXPERIENCE.md`
- **Run at:** 2026-11-12T12:41:21+08:00

## 待使用者確認的問題清單

跨審閱員重複的問題已合併為一項並註明各來源；依嚴重度排序（critical 0／high 1／medium 20／low 10，共 31 項）。「需決定＝是」共 10 項：P-2、P-3、P-7、P-11、P-16、P-18、P-19、P-20、P-21、P-29。其餘為「否」，附建議預設，可直接採用。

| ID | 嚴重度 | 標題 | 需使用者決定 |
|---|---|---|---|
| P-1 | high | 確認對話的放棄鈕「取消」與執行鈕「確認取消」同字根，且確認／放棄鈕沒有集中命名規則 | 否（採建議（放棄鈕＝「返回」）） |
| P-2 | medium | 取消預約／取消報名／退費在確認前沒有試算端點，「金額一律後端值」缺機制（N2） | 是（照建議新增第 5 項 NOTE 並擴充 E-22（UX 不自行設計端點）） |
| P-3 | medium | 新增員工的初始密碼應由管理員自行輸入，不是系統產生一次性顯示（N1） | 是（照來源（管理員自行輸入）） |
| P-4 | medium | Flow 9 最後一則失敗分支「營運主管看會員卡片」不可達，且與流程開頭設定自相矛盾 | 否（採建議改寫） |
| P-5 | medium | Flow 9 步驟 2「關閉前二次確認」與「初始密碼顯示」的核取方塊規則不一致 | 否（採建議） |
| P-6 | medium | Flow 9 寫死可調規則參數（手續費 10%、使用日前一天 23:59:59），示範預設值清單也沒列 | 否（採建議（參數化）） |
| P-7 | medium | Flow 9 的卡片展開預約清單、取消／退費對話沒有元件、狀態與焦點規格 | 是（依建議；進行中預約維持「列出、由後端拒絕」（與你剛補的失敗分支一致）；若要改為列出但停用選取請告知） |
| P-8 | medium | 取消／退費確認對話的型別、後果行朗讀與視覺 token 沒有指定 | 否（採建議） |
| P-9 | medium | 「經手人員」與「經手員工」用詞並存，且付款紀錄畫面規格沒有此欄位 | 否（採建議） |
| P-10 | medium | 會員卡片動作清單與權限鍵在 IA、員工畫面清單、Component Patterns 三處不一致 | 否（採建議） |
| P-11 | medium | 退費失敗分支漏「單次票曾入場不退」，且非有效票券的退費情境在卡片上走不到 | 是（分支改寫為單次票或月票；卡片只列有效票券並刪除「非有效」分支；錯誤碼主文是否擴寫請決定） |
| P-12 | medium | 確認對話首行文案格式不統一（可退金額、不退款、待繳費三類） | 否（採建議；「（全額）」一律不加） |
| P-13 | medium | 逾期待繳費的「已逾期」說法在 State Patterns、Voice、錯誤碼三處不一 | 否（採建議） |
| P-14 | medium | 初始密碼 AlertDialog 的初始焦點與通則衝突，停用的「完成」鈕沒有說明 | 否（採建議） |
| P-15 | medium | 焦點框未規定 `outline-offset`，貼著實色主色底會不及格 | 否（採建議） |
| P-16 | medium | Toast 沒有配色 token（mock 為深色 ink 底，焦點框僅 2.66:1），錯誤型播報方式未定 | 是（淺色 Toast（沿用 `focus-ring`，改 mock）） |
| P-17 | medium | 結果面板「單一區、兩種 role」在執行期切換不可靠 | 否（採建議） |
| P-18 | medium | Flow 9 的 4 項 NOTE FOR UX 仍待決，且通知對照引用錯位置、前言「不新增後端行為」不精確 | 是（帶著缺口定稿（不阻擋），E-22 追蹤；文字修正照建議） |
| P-19 | medium | (C-1) 「會員自行取消預約」無獨立 Flow——來源審閱結論：可接受（附註記），請確認 | 是（接受（不新增 Flow），照 (a)(b)(c) 補） |
| P-20 | medium | (C-2) 「營運主管 CRUD（價格規則、票種、課程與場次）」無獨立 Flow——來源審閱結論：可接受（附 2 個小補），請確認 | 是（接受（不新增 Flow），照 (a)(b) 補） |
| P-21 | medium | (C-3) 「系統管理員員工帳號 CRUD」無獨立 Flow——來源審閱結論：可接受，但須先修正 P-3，請確認 | 是（接受（不新增 Flow），以 P-3 修正為前提） |
| P-22 | low | 決策編號「G-13」殘留在 EXPERIENCE.md，mock 內仍有「決策 Q1／Q2」註解 | 否（採建議） |
| P-23 | low | 代註冊沒有失敗分支，且送出後／對話關閉後的落點未定 | 否（採建議；對話關閉後落點待 NOTE 第 4 項決定） |
| P-24 | low | 受影響清單對話的退款說明不適用於「停課」 | 否（採建議） |
| P-25 | low | 儀表板統計缺「總營收」與定義，區塊數與清單不符 | 否（採建議） |
| P-26 | low | Flow 2／3／8 與 Story 10.2／10.3 驗收的 4 個銜接小缺口，及 Flow 3 日期臨界 | 否（選擇性修補，不阻擋定稿） |
| P-27 | low | mock 與 spine 衝突 6 處（衝突時以 spine 為準） | 否（mock 對齊 spine） |
| P-28 | low | Voice 與文案小項：兩層結構範例、英文縮寫例外、前端字典現況描述 | 否（採建議） |
| P-29 | low | Flow 9、登入頁、營運儀表板沒有對應草圖；員工資料表格／儀表板無視覺參考 | 是（註明「無草圖，依 Component Patterns 實作」） |
| P-30 | low | Bloat 與命名小項：14 個 DESIGN token 未以名稱出現在 EXPERIENCE、待繳費區 7 個 token 過細、DESIGN 說明與 D4 措辭 | 否（選擇性） |
| P-31 | low | 無障礙小項 9 則（圖示導覽名稱、24px 目標、mock 標題順序、雙層焦點框表列、grid 細節、ClockPanel Esc、mock live 區、登入貼上） | 否（選擇性，可併入下次 Update） |

### High (1)

#### P-1　確認對話的放棄鈕「取消」與執行鈕「確認取消」同字根，且確認／放棄鈕沒有集中命名規則
- **來源審閱員：** 一致性 H-2；無障礙 AC-03（取消鈕歧義）；rubric §3
- **嚴重度：** high
- **位置：** EXPERIENCE.md 「Dialog／Popover／Sheet 焦點規則」列（約 L300）、「確認步驟」列（約 L291）、Flow 9 步驟 4、5（L515、L516、L520）
- **問題：** 取消預約的確認對話裡，放棄操作的按鈕叫「取消」、執行取消的按鈕叫「確認取消」，兩者並列，且焦點預設落在「取消」。讀屏使用者與緊張的櫃台人員都容易誤解（取消預約？還是取消這個對話？）。「確認取消」「確認退費」只在 Flow 9 與 IA 出現，Component Patterns 與 Voice 沒有定義。
- **建議修法：** 在「確認步驟」列補命名規則：執行鈕＝「確認＋動作」（確認取消、確認退費、確認撤銷）；放棄鈕一律叫「返回」（不叫「取消」），焦點落在「返回」。把焦點規則列的範例「取消」改為「返回」。
- **是否需要使用者決定：** 否（建議預設：採建議（放棄鈕＝「返回」））

### Medium (20)

#### P-2　取消預約／取消報名／退費在確認前沒有試算端點，「金額一律後端值」缺機制（N2）
- **來源審閱員：** 來源審閱 N2；rubric §1（NOTE 1）；來源審閱 NOTE 1 驗證
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 前言「金額一律是後端回傳值」、步驟 4、5、NOTE 第 1 項；Flow 8 步驟 5；epics-sync-list E-22；Story 3.2 L948、6.2、6.3、8.5
- **問題：** 確認前要顯示可退金額，但取消預約只有 `POST /reservations/{id}/cancel`（Story 6.2），沒有試算端點；`GET /payments/preview` 是「付款前」試算且角色只有會員（Story 3.2），不是退款試算。取消報名（Story 8.5「確認（顯示可退金額）」）、會員本人取消預約、Flow 8 步驟 5 同樣需要。目前只有代辦退費標了 NOTE，「後端值」的說法沒有機制支撐，也與 Foundation「前端不含商業規則」有張力。不影響 Flow 9 的數字。
- **建議修法：** 新增第 5 項 NOTE（取消預約與取消報名的可退金額在確認前由哪個端點取得，來源未定）；把 NOTE 1 改寫為「所有取消／退費確認前的試算來源」；E-22 ① 同步擴充；Flow 8 步驟 5 註記同一缺口。
- **是否需要使用者決定：** 是（建議預設：照建議新增第 5 項 NOTE 並擴充 E-22（UX 不自行設計端點））

#### P-3　新增員工的初始密碼應由管理員自行輸入，不是系統產生一次性顯示（N1）
- **來源審閱員：** 來源審閱 N1（並影響 (C) 員工帳號 CRUD 結論）
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Component Patterns「初始密碼顯示」列（L307，使用處仍含「新增員工」）；來源 B FR 1.6 L863、epics Story 2.4 AC L662
- **問題：** 元件把「新增員工」列為初始密碼顯示的使用處（系統產生、只顯示一次）。來源是系統管理員在表單自行輸入初始密碼（`Abc12345` 送出），只有會員代註冊與重設會員密碼才是 Story 2.5 的「回傳僅顯示一次」。照現況實作會誤導。已 grep 確認此處尚未修正。
- **建議修法：** 把「新增員工」從「初始密碼顯示」使用處移除；員工新增表單加必填「初始密碼」欄（WEAK_PASSWORD 就地驗證）。
- **是否需要使用者決定：** 是（建議預設：照來源（管理員自行輸入））

#### P-4　Flow 9 最後一則失敗分支「營運主管看會員卡片」不可達，且與流程開頭設定自相矛盾
- **來源審閱員：** rubric §1；一致性 M-3；來源審閱 N6
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 失敗分支末項（現況仍為「雅婷帳號沒有該權限鍵（例如營運主管看會員卡片）」）；IA 角色與選單矩陣 L55、L63 起
- **問題：** 營運主管沒有「會員查詢」入口（`maintain_member` 只有 `front_desk`），不會看到會員卡片；且「雅婷帳號沒有該權限鍵」與 Flow 開頭「雅婷同時有三把鍵」互相否定。
- **建議修法：** 改寫為「若某位工作人員帳號缺少其中一把鍵（例：沒有 `refund_ticket_for_member`）→ 對應按鈕不顯示（伺服器仍會拒絕）；營運主管、教練沒有會員查詢入口」。
- **是否需要使用者決定：** 否（建議預設：採建議改寫）

#### P-5　Flow 9 步驟 2「關閉前二次確認」與「初始密碼顯示」的核取方塊規則不一致
- **來源審閱員：** rubric §1；一致性 M-2；無障礙 AC-01；來源審閱 N7
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 步驟 2（L513）；Component Patterns「初始密碼顯示」（L307）
- **問題：** Flow 寫「二次確認」，但被沿用的元件規則是：對話內勾選「我已將密碼交給會員」後才能按「完成」，且「不另開第二層確認對話」。實作者可能疊第二個 Dialog，違反「Dialog 上不疊 Dialog」。已 grep 確認仍未修正。
- **建議修法：** 改為「對話內須勾選『我已將密碼交給會員』後才能按『完成』」。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-6　Flow 9 寫死可調規則參數（手續費 10%、使用日前一天 23:59:59），示範預設值清單也沒列
- **來源審閱員：** 一致性 M-5、L-2；來源審閱 N4；rubric §1、§6
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 步驟 4、5、失敗分支第 1 項；Voice L127、Key Flows 前言 L410（示範預設值清單）
- **問題：** 手續費比例與取消全額退款期限是營運主管可調的規則參數（B L330、L732；Story 6.2、6.3 取自 RuleParams），Voice 規定文案一律用佔位符；但 Flow 9 直接寫死，L127、L410 清單也沒列。「23:59:59」另與 Voice `HH:mm` 時間格式不符。步驟 4、5 同時重述 R3 公式與 FR 5.3 計算句（來源重述）。已 grep 確認仍存在。
- **建議修法：** L127、L410 的示範預設值清單補「手續費 10%、取消全額退款期限（使用日前一天結束前）」；Flow 9 文案改用 ‹fee_rate›、‹refund_deadline›，括號註明示範值；對話說明改「使用日前一天結束前取消，全額退款」（不顯示秒）；規則依據一句帶過並指向 FR 5.3／5.4，保留金額範例。
- **是否需要使用者決定：** 否（建議預設：採建議（參數化））

#### P-7　Flow 9 的卡片展開預約清單、取消／退費對話沒有元件、狀態與焦點規格
- **來源審閱員：** rubric §3、§4；無障礙 AC-07；一致性 L-1、L-3；來源審閱 N8（殘留部分）
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Component Patterns「會員卡片動作」「確認步驟」、State Patterns；DESIGN.md Components（無會員卡片列）；Flow 9 步驟 4、5
- **問題：** (a) 展開的預約清單：單選或按鈕、載入／空／失敗、鍵盤與焦點、`aria-expanded`／`aria-controls` 皆未定；(b) 「有效票券」欄無票券、會員無可取消預約、送出中／失敗（對話內就地顯示、成功後卡片局部更新）沒有狀態列；(c) 確認成功後觸發元素已變「已取消」或消失，「回焦觸發元素」會落空、焦點掉到 body；(d) 同頁多顆「代辦退費」「代取消預約」按鈕沒有可區分名稱；(e) DESIGN.md 沒有會員卡片的視覺列。進行中預約是否列出並停用，現行 Flow 9 失敗分支採「仍列出、由後端回 `RESERVATION_NOT_CANCELLABLE`」。
- **建議修法：** 展開鈕 `aria-expanded`，清單用 `radiogroup`（每項名稱含日期、場地、時段、金額），選取後才啟用下一步；State Patterns 增「會員無可取消預約」「會員無有效票券」「卡片動作送出中／失敗（對話內就地顯示，卡片保持開啟）」；對話關閉後觸發元素已不存在則焦點移到會員卡片標題（`tabindex=-1`）；成功以資訊型 Toast 含金額；按鈕 `aria-label` 帶票種／預約資訊；DESIGN.md Components 補會員卡片列（沿用 `card-staff`）。
- **是否需要使用者決定：** 是（建議預設：依建議；進行中預約維持「列出、由後端拒絕」（與你剛補的失敗分支一致）；若要改為列出但停用選取請告知）

#### P-8　取消／退費確認對話的型別、後果行朗讀與視覺 token 沒有指定
- **來源審閱員：** 無障礙 AC-03、AC-04；一致性 M-9；rubric §2
- **嚴重度：** medium
- **位置：** EXPERIENCE.md「確認步驟」列、Interaction「確認策略」；DESIGN.md L475（`button-destructive` 用途清單）、Components（`inline-hint-warning`）；Flow 9 失敗分支第 1、5 項
- **問題：** 沒寫用 AlertDialog 還是 Dialog；首行後果（「取消後可退回 NT$ 200」）未規定成為對話的 `aria-describedby`，讀屏開啟時可能漏念金額；「警示樣式」未指向 token；「確認取消」「確認退費」該用 `button-destructive` 還是 `button-staff-primary` 未定（DESIGN 破壞性按鈕清單不含退費、撤銷違規）。
- **建議修法：** 金額或不可逆確認一律 AlertDialog，標題＝動作，`aria-describedby` 指向後果行與計算式；金額為 0 時沿用 `inline-hint-warning`＋警示圖示（`aria-hidden`）＋完整句子；DESIGN L475 清單改為「取消預約（含代取消）、退費、撤銷違規、停課、停用」，確認鈕用 `button-destructive`。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-9　「經手人員」與「經手員工」用詞並存，且付款紀錄畫面規格沒有此欄位
- **來源審閱員：** 一致性 M-6；rubric §7；來源審閱（Story 3.3、NFR-9、FR 3.3）
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 步驟 6（L517）；IA 付款紀錄列（L105、L166）；來源 B L1333、L1355
- **問題：** 來源用「經手員工（如有）」，Flow 9 用「經手人員」；IA 付款紀錄只寫篩選＋表格，沒列經手員工欄，但 Flow 9 步驟 6 要在付款紀錄看到。已 grep 確認仍存在。
- **建議修法：** 統一為「經手員工」，並在付款紀錄列補「欄位含經手員工（如有）」。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-10　會員卡片動作清單與權限鍵在 IA、員工畫面清單、Component Patterns 三處不一致
- **來源審閱員：** 一致性 M-4；rubric §3
- **嚴重度：** medium
- **位置：** EXPERIENCE.md L55、L103（編輯、重設密碼、售票、代辦退費、違規撤銷、代取消預約、代註冊）、L312（只列 4 個動作與 4 把鍵）
- **問題：** L312 少了「編輯」「重設密碼」「代註冊」，權限鍵漏 `maintain_member`、`register_member`（Flow 9 步驟 2 引用）；L55 的 Story 欄沒有售票對應的 5.x。
- **建議修法：** L312 動作清單與 L103 逐項對齊並補兩把鍵；L55 Story 欄補 5.4 起（或註明售票沿用 Story 5.4）。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-11　退費失敗分支漏「單次票曾入場不退」，且非有效票券的退費情境在卡片上走不到
- **來源審閱員：** 一致性 M-7
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 失敗分支（已入場月票、`TICKET_NOT_REFUNDABLE`）；IA L103（卡片只顯示有效票券）；L203（`TICKET_USED_NOT_REFUNDABLE`「已使用的月票不可退費」）；B R13（L1365）
- **問題：** R13：單次票與月票曾入場都不退，但分支與錯誤碼主文只提月票；另「已過期、次數用完、已退費」的票券要退，但卡片只列有效票券，櫃台按不到。注意：來源審閱判定已入場的單次票也走 `TICKET_NOT_REFUNDABLE`，與一致性審閱的看法不同，需人工裁決。
- **建議修法：** 分支改「已入場過的單次票或月票」；錯誤碼主文是否擴為「已使用的票券不可退費」並同步 epics-sync-list；卡片若列出全部票券則非有效者的「代辦退費」停用並顯示狀態，若只列有效票券則刪除此分支。
- **是否需要使用者決定：** 是（建議預設：分支改寫為單次票或月票；卡片只列有效票券並刪除「非有效」分支；錯誤碼主文是否擴寫請決定）

#### P-12　確認對話首行文案格式不統一（可退金額、不退款、待繳費三類）
- **來源審閱員：** 一致性 M-1
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Voice L136；Flow 9 L515、L516、L520、L522、L524
- **問題：** 可退金額有的附「（全額）」、有的不附；不退款有「取消後不退款」「超過可退期限，取消後不退款」等多種；你剛把待繳費改成「尚未付款，無需退款」，又形成另一種寫法；L520 說明句與首行幾乎相同。
- **建議修法：** 在 Voice 或「確認步驟」定義三式：可退「取消後可退回 NT$ ‹金額›」；不退「取消後不退款」＋原因行（超過可退期限／使用日當天取消不退款）；待繳費「尚未付款，無需退款」（已採用）；退費「退費後可退回 NT$ ‹金額›」。Flow 9 與 Voice Do 引用同一組。
- **是否需要使用者決定：** 否（建議預設：採建議；「（全額）」一律不加）

#### P-13　逾期待繳費的「已逾期」說法在 State Patterns、Voice、錯誤碼三處不一
- **來源審閱員：** 一致性 M-10（舊 M-9 殘留）
- **嚴重度：** medium
- **位置：** EXPERIENCE.md L343（「已逾期，系統將取消此預約」）、L143、L238（`PAYMENT_DEADLINE_PASSED` 預約仍為待繳費）
- **問題：** 同一情境三種寫法；L343 只提預約，但待繳費列也含課程報名；狀態以後端為準，不宜寫成已取消。
- **建議修法：** 統一顯示「已逾期」，另一行小字「系統將取消這筆預約（報名）」；狀態以後端為準。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-14　初始密碼 AlertDialog 的初始焦點與通則衝突，停用的「完成」鈕沒有說明
- **來源審閱員：** 無障礙 AC-02
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Component Patterns「初始密碼顯示」列、「Dialog／Popover／Sheet 焦點規則」列
- **問題：** 焦點「落在密碼文字（或複製鈕）」與 AlertDialog 通則（最安全按鈕）不同且用「或」；密碼文字不可聚焦；勾選前「完成」用原生 `disabled` 不可聚焦，讀屏使用者不知為何；Esc 例外只寫在元件列。
- **建議修法：** 定案：焦點落「複製」鈕；密碼以 `aria-describedby` 連到對話，用一般可選取文字（不用 `type=password`、不做圖片）；「完成」鈕用 `aria-disabled="true"`＋`aria-describedby` 指向「請先勾選確認」；通則列補「初始密碼 AlertDialog 為 Esc／外部點擊不關閉的例外」；「已複製」status 區常駐於對話 DOM。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-15　焦點框未規定 `outline-offset`，貼著實色主色底會不及格
- **來源審閱員：** 無障礙 AC-05
- **嚴重度：** medium
- **位置：** DESIGN.md frontmatter `focus-ring`；EXPERIENCE.md Accessibility Floor「對比」
- **問題：** `focus-ring` 對 `member-primary` 僅 1.29:1、對 `success` 1.34:1；目前只有 mock 自行寫 `outline-offset:2px`，spec 沒寫。
- **建議修法：** Floor 補「焦點框 2px、`outline-offset` ≥2px，畫在元件外側，不得畫在實色填色內側」。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-16　Toast 沒有配色 token（mock 為深色 ink 底，焦點框僅 2.66:1），錯誤型播報方式未定
- **來源審閱員：** 無障礙 AC-06、AC-14
- **嚴重度：** medium
- **位置：** DESIGN.md Components（無 toast token）；EXPERIENCE.md Component Patterns「資訊型／錯誤型 Toast」；`mock-member-venue-booking.html` `.toast`
- **問題：** `focus-ring` 對 `ink` 底只有 2.66:1，不及格；規格說用 shadcn Toast（預設淺色），與 mock 不一致；錯誤型是否 assertive 未寫；規格寫「聚焦暫停」但資訊型 Toast 內沒有可聚焦元素，屬空承諾。
- **建議修法：** DESIGN 新增 toast token 二選一：淺色（白底＋ink 字＋border，沿用 `focus-ring`）或深色（`ink` 底，焦點框用 `focus-ring-on-dark` 9.90:1），mock 對齊；規格補「錯誤型 assertive、資訊型 polite」；Toast 規則改為「錯誤型不消失；資訊型 hover 暫停」。
- **是否需要使用者決定：** 是（建議預設：淺色 Toast（沿用 `focus-ring`，改 mock））

#### P-17　結果面板「單一區、兩種 role」在執行期切換不可靠
- **來源審閱員：** 無障礙 AC-08
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Component Patterns「結果面板」列；`mock-staff-frontdesk.html` `#result role=status`
- **問題：** 同一節點執行期更換 `role`，讀屏常不處理；mock 目前固定 `status`，拒絕時沒有 `alert`。
- **建議修法：** 改為兩個常駐空容器（`status` 與 `alert`），提交後先清空兩者再把整句寫入其一；視覺面板可共用；mock 對齊。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-18　Flow 9 的 4 項 NOTE FOR UX 仍待決，且通知對照引用錯位置、前言「不新增後端行為」不精確
- **來源審閱員：** rubric §1、§6、§8；一致性 M-8；來源審閱 N5、NOTE 1～4 驗證；落地抽查 §四
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Flow 9 前言與 NOTE 區（L510、L527 起）；epics-sync-list E-22；Voice／「通知事件 → 對應頁面」表（L168–L182）
- **問題：** 4 項 NOTE（試算來源、代取消是否通知、是否填原因、代註冊後是否帶回售票）經 grep 證實都是來源缺口，須有人決策，否則 Flow 9 步驟 4、5 行為仍是假設。另：NOTE 2 說「通知字典（Voice）無條目」，實為「通知事件 → 對應頁面」表（7 個 `event_type`，無代取消）；前言「本流程不新增任何後端行為」與新增的 `GET /counter/members/{member_no}/reservations`（E-15）並存；標題漏列 Story 5.4；步驟 4 沒寫會員日後看到的原因「櫃台代為取消」；NOTE 區與 E-22 重複維護、位置突兀。
- **建議修法：** 是否帶著缺口定稿請決定；其餘文字修正：NOTE 2 改「『通知事件 → 對應頁面』表目前無對應 `event_type`」；前言改「除 G-2 的查詢端點與下列 NOTE 外，不新增後端行為」；標題補 5.4；步驟 4 補「淑貞日後在我的紀錄看到『已取消』＋原因『櫃台代為取消』」；NOTE 區縮為指向 E-22 的單行或改為 Surface Coverage 後的「待決」小節。
- **是否需要使用者決定：** 是（建議預設：帶著缺口定稿（不阻擋），E-22 追蹤；文字修正照建議）

#### P-19　(C-1) 「會員自行取消預約」無獨立 Flow——來源審閱結論：可接受（附註記），請確認
- **來源審閱員：** 來源審閱 (C) 第 1 列；N2
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Surface Coverage 表（會員自行取消預約列）；我的紀錄／場地預約；Story 6.2、8.5
- **問題：** Flow 9 步驟 4 與失敗分支已走過同一個取消確認對話（全額、當天 0、待繳費、已開始）；但入口規則（哪些狀態顯示「取消」）未寫，且「取消報名」（Story 8.5）在表中完全未列。
- **建議修法：** 接受不新增 Flow：(a) 表面閉合表該列改為「見 Flow 9 步驟 4（同一取消對話）」；(b) 我的紀錄／場地預約補入口規則（僅 `pending_payment`、`confirmed` 顯示「取消」）；(c) 表中補「取消報名」一行，並在 Flow 3 步驟 2 帶過。
- **是否需要使用者決定：** 是（建議預設：接受（不新增 Flow），照 (a)(b)(c) 補）

#### P-20　(C-2) 「營運主管 CRUD（價格規則、票種、課程與場次）」無獨立 Flow——來源審閱結論：可接受（附 2 個小補），請確認
- **來源審閱員：** 來源審閱 (C) 第 2 列；N9
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Surface Coverage 表；員工畫面清單；Story 4.3、5.1、8.1、8.2
- **問題：** 風險低；已有資料表格、空狀態、表單驗證、受影響清單對話與錯誤字典。可能被忽略三處：票種表單依類型動態顯示次數欄、價格規則是「場地×時段類型」表、停課對話文字（見 P-24）。
- **建議修法：** 接受不新增 Flow：(a) 員工畫面清單補一句票種與價格規則表單的欄位規則；(b) 修正停課對話文案（P-24）。若希望有第二條 Flow，優先建議「停課」（牽涉退款總額與通知）。
- **是否需要使用者決定：** 是（建議預設：接受（不新增 Flow），照 (a)(b) 補）

#### P-21　(C-3) 「系統管理員員工帳號 CRUD」無獨立 Flow——來源審閱結論：可接受，但須先修正 P-3，請確認
- **來源審閱員：** 來源審閱 (C) 第 3 列；N1
- **嚴重度：** medium
- **位置：** EXPERIENCE.md Surface Coverage 表；Interaction「確認策略」；Story 2.4
- **問題：** 已有停用確認、`LAST_ADMIN`／`USERNAME_TAKEN`／`ACCOUNT_DISABLED` 訊息、401 路由處理、空狀態；風險在 P-3（初始密碼規格與來源衝突）；停用目前登入者後的畫面行為只在 401 處理中間接涵蓋。
- **建議修法：** 先修 P-3；修正後不需要獨立 Flow。
- **是否需要使用者決定：** 是（建議預設：接受（不新增 Flow），以 P-3 修正為前提）

### Low (10)

#### P-22　決策編號「G-13」殘留在 EXPERIENCE.md，mock 內仍有「決策 Q1／Q2」註解
- **來源審閱員：** 落地抽查 §三；rubric §6
- **嚴重度：** low
- **位置：** EXPERIENCE.md Flow 9 前言（L510）；mock-member-home.html L125、L133、L170、L189（HTML 註解）
- **問題：** G-13 僅 decisions.md 可解析，對下游實作無助；mock 註解提到已移出 spine 的決策編號。
- **建議修法：** L510 改為「沿用既有權限鍵與確認對話」；清掉 mock 的決策註解。E-22 引用可留。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-23　代註冊沒有失敗分支，且送出後／對話關閉後的落點未定
- **來源審閱員：** rubric §1、§4
- **嚴重度：** low
- **位置：** EXPERIENCE.md Flow 9 步驟 2、失敗分支；State Patterns
- **問題：** `EMAIL_TAKEN`、`VALIDATION_ERROR`、`WEAK_PASSWORD` 在錯誤碼表已有文案，Flow 未提；初始密碼對話關閉後卡片是否顯示新會員、焦點回哪裡未定（與 NOTE 第 4 項相關）；對話內送出失敗時焦點移到錯誤訊息未寫。
- **建議修法：** 補失敗分支「代註冊 Email 已被使用 → `EMAIL_TAKEN`『請改用其他 Email』」；State Patterns 補對話內送出失敗時焦點移到錯誤訊息。
- **是否需要使用者決定：** 否（建議預設：採建議；對話關閉後落點待 NOTE 第 4 項決定）

#### P-24　受影響清單對話的退款說明不適用於「停課」
- **來源審閱員：** 來源審閱 N9
- **嚴重度：** low
- **位置：** EXPERIENCE.md Component Patterns L305；來源 B FR 4.2 L1208
- **問題：** 停用場地與停課共用「已確認者全額退款、待繳費者不退款」；來源對停課是「已報名者全額退款，候補與待繳費者沒有付款，不需退款」，報名沒有「已確認」狀態。
- **建議修法：** 停課另寫「已報名者全額退款；候補與待繳費者沒有付款，不需退款；將通知每位會員」。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-25　儀表板統計缺「總營收」與定義，區塊數與清單不符
- **來源審閱員：** 來源審閱 N10（舊 F5 殘留）
- **嚴重度：** low
- **位置：** EXPERIENCE.md 員工畫面清單（營運儀表板）；來源 B FR 6.4 L1450
- **問題：** 營收只寫三種服務各自營收，缺總營收與「營收＝付款−退款」；寫「四區塊」卻列 5 項。
- **建議修法：** 補「與總營收（付款 − 退款）」，區塊數與清單一致。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-26　Flow 2／3／8 與 Story 10.2／10.3 驗收的 4 個銜接小缺口，及 Flow 3 日期臨界
- **來源審閱員：** 來源審閱 N11 a～d（X3 結案）；一致性 L-7
- **嚴重度：** low
- **位置：** EXPERIENCE.md Flow 2 步驟 4、Flow 3 步驟 2、Flow 8 步驟 3～4
- **問題：** (a) 訪客首頁同步顯示 1／60 未寫；(b) 取消者的取消報名畫面與可退金額對話只在敘述帶過；(c) 大偉是 S1 兩位已報名者之一、入場時持有有效票券未寫；(d) 撤銷後「再預約場地成功」只以結果句帶過；Flow 3 未註明 S1＝11/07（六）10:00，「11/06 取消」臨界。
- **建議修法：** (a) Flow 2 步驟 4 加一句；(b) Flow 3 步驟 2 補取消報名一列（對話寫「取消後可退回 NT$ ‹全額›」）；(c) Flow 8 補述；(d) Flow 8 步驟 4 加「大偉再預約場地成功」；Flow 3 開頭註明 S1 日期並寫成「11/06 10:00 前取消」。
- **是否需要使用者決定：** 否（建議預設：選擇性修補，不阻擋定稿）

#### P-27　mock 與 spine 衝突 6 處（衝突時以 spine 為準）
- **來源審閱員：** 一致性 L-8～L-13
- **嚴重度：** low
- **位置：** mock-member-home（水中有氧列徽章、待繳費類型徽章、瑜珈入門剩餘名額與教練）；mock-staff-frontdesk（結果面板文字）；mock-member-venue-booking（日期 `11/6` 不補零）；mock-member-qr-mobile（h1、身分別／停權徽章詞彙）
- **問題：** 額滿徽章與「可加入候補」徽章並列；待繳費類型寫「課程報名・候補遞補」；瑜珈入門「剩 2 名」「王教練」與 Flow 3／4／8 不同；售票成功面板大字「確認收款」是按鈕詞、「點交完成」未入 spine；日期未補零；「一般」「停權中」徽章不在狀態字典。
- **建議修法：** mock 改為與 spine 一致（額滿徽章＋「加入候補」按鈕、補零日期等）；spine 補「點交完成」成功文案、身分別（一般／長者／身障／在地居民）與「停權中」徽章詞彙。
- **是否需要使用者決定：** 否（建議預設：mock 對齊 spine）

#### P-28　Voice 與文案小項：兩層結構範例、英文縮寫例外、前端字典現況描述
- **來源審閱員：** 一致性 L-4、L-5、L-6
- **嚴重度：** low
- **位置：** EXPERIENCE.md Voice L137、L138、L118、L147、L267；MQ 停權文案
- **問題：** Voice Do 範例把「主要原因」與「建議」寫同一行；「不用英文縮寫」卻用 QR code、NT$、Email；L267「目前前端字典只有 8 個碼」是未標日期的現況描述。
- **建議修法：** 範例旁註明「同一行為示意」；規則改為「但 QR code、Email、NT$ 為例外」（或 L147 改「QR 碼」）；L267 移到 SYNC 或標日期。
- **是否需要使用者決定：** 否（建議預設：採建議）

#### P-29　Flow 9、登入頁、營運儀表板沒有對應草圖；員工資料表格／儀表板無視覺參考
- **來源審閱員：** rubric §5
- **嚴重度：** low
- **位置：** EXPERIENCE.md 員工端畫面清單「會員查詢」列；DESIGN.md Components
- **問題：** `mock-staff-frontdesk.html` 只一處提及會員查詢，未涵蓋卡片動作與確認對話；屬低風險。
- **建議修法：** 補一張「會員查詢卡片＋退費確認對話」草圖，或在該列註明「無草圖，依 Component Patterns 實作」。
- **是否需要使用者決定：** 是（建議預設：註明「無草圖，依 Component Patterns 實作」）

#### P-30　Bloat 與命名小項：14 個 DESIGN token 未以名稱出現在 EXPERIENCE、待繳費區 7 個 token 過細、DESIGN 說明與 D4 措辭
- **來源審閱員：** rubric §3、§6、§2；落地抽查 D4
- **嚴重度：** low
- **位置：** DESIGN.md Components（`pending-payment-*`、`logo-mark`、`highlight-number`、`member-secondary-text`、`card-member`、`card-staff`）；EXPERIENCE.md L368
- **問題：** 「我的紀錄」待繳費列與首頁 `pending-payment-row` 易混；`pending-payment-*` 可折疊為 panel／row／urgent 三個；L368 仍寫「對比表所列配色皆通過」而表內有一列禁用組合「不通過」。
- **建議修法：** 元件欄寫 token 名或註明沿用關係；折疊 `pending-payment-*`；L368 改為「對比表所列『採用』組合皆通過；禁用組合已標示」。
- **是否需要使用者決定：** 否（建議預設：選擇性）

#### P-31　無障礙小項 9 則（圖示導覽名稱、24px 目標、mock 標題順序、雙層焦點框表列、grid 細節、ClockPanel Esc、mock live 區、登入貼上）
- **來源審閱員：** 無障礙 AC-09～AC-13、AC-15～AC-17
- **嚴重度：** low
- **位置：** Responsive 表；Accessibility Floor；DESIGN.md 對比表「雙層焦點框」列；mock-member-home（h2 早於 h1）；時段格 grid；ClockPanel
- **問題：** 640–1023px 圖示導覽無 `aria-label`／鍵盤可見提示；全站 24×24 目標底線未寫、`occupancy-more`／`pending-payment-view-all` 無高度；mock 待繳費 `h2` 在 `h1` 之前；雙層焦點框列的 `ink / staff-background` 與實際位置（`ink / success`、`ink / danger`）不符；時段格 grid 缺 `aria-multiselectable`、名稱與可見字不連續；ClockPanel Esc 範圍；兩張會員 mock 缺常駐 polite 區；登入／改密碼欄位不得禁止貼上並帶 `autocomplete`。
- **建議修法：** 逐項依無障礙審閱 AC-09～AC-17 的 Fix 修補。
- **是否需要使用者決定：** 否（建議預設：選擇性，可併入下次 Update）

### 已處理（使用者已手動修正，不再列為待辦）

- **Flow 9 步驟 1「輸入編號（或姓名）」與櫃台輸入欄規格矛盾**（來源：一致性 H-1；rubric §1 medium；來源審閱 N3）— EXPERIENCE.md Flow 9 步驟 1 現已改為：沒有帳號就沒有編號，雅婷不在工作台輸入欄找人，直接到「會員查詢」按「代註冊」；並註明輸錯編號才會走到 Flow 2 失敗分支。與 Flow 2 失敗分支一致。
- **待繳費預約代取消的對話首行寫「取消後不退款（尚未付款）」**（來源：一致性 M-1（部分））— Flow 9 失敗分支現為「對話首行『尚未付款，無需退款』，成功後時段釋出」。備註：此寫法讓首行格式多出一種，納入 P-12 統一定義。
- **缺 `RESERVATION_NOT_CANCELLABLE` 失敗分支（進行中預約不可取消）**（來源：來源審閱 N8；一致性 L-1（部分））— Flow 9 現已有該分支：進行中（`in_use`）或其他不可取消狀態 → 顯示「這筆預約目前無法取消」，清單仍列出該筆，對話保持開啟並就地顯示訊息。「清單是否停用進行中項目」併入 P-7。

## Overall verdict

整體已接近可定稿：機械檢查全數通過（98 個 token、DESIGN 72 個與 EXPERIENCE 21 個 `{token}` 參照 0 個壞參照；36／36 顏色皆為 6 位 hex；兩份 spine 的 sources 皆可解析），上一輪的兩個 high（Flow 2 缺購票、Flow 3 缺退費／缺席／停權鏈）與視覺參考未連結、歷程重複、`number-xl-staff` 缺 token、`sources` 指向暫存檔等問題均已修正。新增的 Flow 9 具備命名主角、編號步驟、Climax 與失敗分支，引用的權限鍵與錯誤碼皆存在於 spine 與後端；殘留缺口多半是 Flow 9 新增面積造成的元件／狀態規格不足。rubric 本身無 critical、無 high。

額外審閱改變了幾個觀點：（1）一致性審閱把「確認／放棄鈕命名」升為 high（P-1）——放棄鈕「取消」與執行鈕「確認取消」並列、焦點預設落在「取消」，是下游實作最容易誤用的地方，rubric 只當成元件缺口；（2）來源審閱找出 rubric 沒發現的兩個 medium：新增員工的初始密碼與來源衝突（P-3），以及「金額一律後端值」對取消預約／取消報名沒有試算端點支撐（P-2，範圍比 NOTE 1 大）；（3）無障礙審閱確認前次 critical／high 已落地、對比全數吻合，但 Flow 9 確認對話、初始密碼對話、Toast 與結果面板仍有 8 項 medium；（4）落地抽查 D1～D10 已落地 9 項，只剩 D4 措辭小項。三處使用者剛手動修正的項目（Flow 9 步驟 1、待繳費代取消文案、`RESERVATION_NOT_CANCELLABLE` 分支）已核實，不再列為待辦。去重後待確認 31 項（high 1／medium 20／low 10），其中 10 項需要使用者決定。本報告不給總評等級。

## Category verdicts
- Flow coverage — adequate
- Token completeness — strong
- Component coverage — adequate
- State coverage — adequate
- Visual reference coverage — adequate
- Bloat & overspecification — adequate
- Inheritance discipline — adequate
- Shape fit — strong

## Findings by severity

以下為各審閱員原始發現，依嚴重度分組並對照到上方 P 編號（P 清單為去重合併後的處理單位）。

### Critical (0)
（無）
### High (2)
**[一致性審閱]** — H-1 Flow 9 步驟 1「輸入編號（或姓名）」與輸入欄規格矛盾（L512；L303）  
對應：已處理

**[一致性審閱]** — H-2 放棄鈕「取消」與「確認取消」同字根，無集中命名規則（L300；L515、L520）  
對應：P-1

### Medium (25)
**[rubric：Flow coverage]** — Flow 9 步驟 1 在售票模式輸入姓名，與會員編號輸入欄規格矛盾（Flow 9 步驟 1）  
對應：已處理（見下方「已處理」）

**[rubric：Flow coverage]** — Flow 9 失敗分支「營運主管看會員卡片」不可達（Flow 9 失敗分支末項）  
對應：P-4

**[rubric：Component coverage]** — Flow 9 核心互動（展開預約清單、取消／退費對話）沒有元件規格，DESIGN 無會員卡片列（會員卡片動作；確認步驟）  
對應：P-7、P-8

**[rubric：State coverage]** — Flow 9 會員卡片子區塊沒有狀態定義（空清單、無票券、送出中／失敗）（State Patterns；Flow 9 步驟 4–5）  
對應：P-7

**[一致性審閱]** — M-1 確認對話首行格式不一致（L136；L515–L524）  
對應：P-12

**[一致性審閱]** — M-2 「關閉前二次確認」與核取方塊規則不一致（L513；L307）  
對應：P-5

**[一致性審閱]** — M-3 「營運主管看會員卡片」與選單矩陣矛盾（L525；L55）  
對應：P-4

**[一致性審閱]** — M-4 會員卡片動作清單三處不一致（L55、L103、L312）  
對應：P-10

**[一致性審閱]** — M-5 手續費與取消退費期限寫死、示範預設值清單漏列（L127、L410、L515–L520）  
對應：P-6

**[一致性審閱]** — M-6 「經手人員」與付款紀錄缺欄（L517；L105）  
對應：P-9

**[一致性審閱]** — M-7 退費失敗分支漏單次票曾入場；非有效票券走不到（L522–L523；L103）  
對應：P-11

**[一致性審閱]** — M-8 NOTE 把通知對照指向錯的位置（L529；L168–L182）  
對應：P-18

**[一致性審閱]** — M-9 確認／取消按鈕樣式 token 未規定（DES L475）  
對應：P-8

**[一致性審閱]** — M-10 「已逾期」說法三處不一（L343、L143、L238）  
對應：P-13

**[無障礙審閱]** — AC-01 Flow 9 步驟 2「二次確認」與規格矛盾（Flow 9 步驟 2）  
對應：P-5

**[無障礙審閱]** — AC-02 初始密碼 AlertDialog 焦點與通則衝突、停用鈕無說明（初始密碼顯示列）  
對應：P-14

**[無障礙審閱]** — AC-03 取消／退費對話未指定型別、後果行朗讀、取消鈕歧義（確認步驟列）  
對應：P-1、P-8

**[無障礙審閱]** — AC-04 「警示樣式『不退款』」沒有對應 token（確認步驟列；DESIGN）  
對應：P-8

**[無障礙審閱]** — AC-05 焦點框未規定 `outline-offset`（DESIGN focus-ring；Floor）  
對應：P-15

**[無障礙審閱]** — AC-06 Toast 沒有配色 token，深色 Toast 焦點框不及格（DESIGN；Toast 列）  
對應：P-16

**[無障礙審閱]** — AC-07 卡片展開清單與操作後焦點去處（Flow 9 步驟 4–5）  
對應：P-7

**[無障礙審閱]** — AC-08 結果面板單區兩 role 執行期切換不可靠（結果面板列；mock）  
對應：P-17

**[來源文件一致性審閱]** — N1 新增員工的初始密碼顯示與來源衝突（Component Patterns L307）  
對應：P-3

**[來源文件一致性審閱]** — N2 可退金額來源機制比 NOTE 1 更廣，取消預約未標 NOTE（Flow 9 前言、步驟 4、5）  
對應：P-2

**[來源文件一致性審閱]** — (C) 三個「無獨立 Flow」列結論待使用者確認（Surface Coverage）  
對應：P-19、P-20、P-21

### Low (55)
**[rubric：Flow coverage]** — 代註冊沒有失敗分支（Flow 9 步驟 2）  
對應：P-23

**[rubric：Flow coverage]** — 「二次確認」用詞與核取方塊規則不一致（Flow 9 步驟 2）  
對應：P-5

**[rubric：Flow coverage]** — 手續費 10%、23:59:59 寫死，示範預設值清單未列（Flow 9 步驟 4、5；L410）  
對應：P-6

**[rubric：Flow coverage]** — 4 項 NOTE FOR UX 為已知缺口，定稿前須有人決策（Flow 9 末）  
對應：P-18

**[rubric：Token completeness]** — Flow 9 確認對話未指定視覺 token（警示樣式、確認鈕）（確認步驟；DESIGN Components）  
對應：P-8

**[rubric：Token completeness]** — 無陰影以外的 elevation token、無 `card-staff` 動作區尺寸（shadcn 預設可接受）（DESIGN.md）  
對應：不處理

**[rubric：Component coverage]** — 會員卡片動作列權限鍵只列 4 個，缺 `register_member`、`maintain_member`（Component Patterns）  
對應：P-10

**[rubric：Component coverage]** — 14 個 DESIGN token 名稱未直接出現在 EXPERIENCE；待繳費列易混（DESIGN／EXPERIENCE）  
對應：P-30

**[rubric：State coverage]** — 代註冊送出後與對話關閉後的落點未定（Flow 9 步驟 2）  
對應：P-23

**[rubric：State coverage]** — 對話內送出失敗時焦點移到錯誤訊息未寫（Component Patterns）  
對應：P-23

**[rubric：Visual reference coverage]** — Flow 9、登入頁、營運儀表板沒有對應草圖（員工端畫面清單「會員查詢」列）  
對應：P-29

**[rubric：Visual reference coverage]** — 員工端資料表格、儀表板無視覺參考（DESIGN Components）  
對應：P-29

**[rubric：Bloat & overspecification]** — Flow 9 步驟 4、5 重述 R3 公式與 FR 5.3 計算句（Flow 9）  
對應：P-6

**[rubric：Bloat & overspecification]** — NOTE FOR UX 4 項與 E-22 重複列出（Flow 9 末）  
對應：P-18

**[rubric：Bloat & overspecification]** — 待繳費提醒區拆成 7 個 token 過細（DESIGN Components）  
對應：P-30

**[rubric：Bloat & overspecification]** — Flow 9 出現決策編號「G-13」（Flow 9 前言）  
對應：P-22

**[rubric：Inheritance discipline]** — 「經手人員」與「經手員工」並存，付款紀錄列未列此欄（Flow 9 步驟 6；IA 付款紀錄）  
對應：P-9

**[rubric：Inheritance discipline]** — 代取消的原因詞「櫃台代為取消」未呈現於 Flow 9（Flow 9 步驟 4）  
對應：P-18

**[rubric：Inheritance discipline]** — `cancel_reservation`、`coach_roster` 後端不存在，已誠實標注（E-15、E-19）（權限鍵）  
對應：不處理

**[rubric：Shape fit]** — [NOTE FOR UX] 是待決事項而非體驗規格，位置略突兀（Key Flows 末）  
對應：P-18

**[一致性審閱]** — L-1 清單含進行中預約但進行中不能取消（L515、L521）  
對應：P-7（失敗分支已處理）

**[一致性審閱]** — L-2 「23:59:59」與時間格式不符（L515）  
對應：P-6

**[一致性審閱]** — L-3 同頁多顆同字按鈕缺可區分名稱（L312）  
對應：P-7

**[一致性審閱]** — L-4 Voice 範例把原因與建議寫同一行（L137–L138）  
對應：P-28

**[一致性審閱]** — L-5 「不用英文縮寫」與 QR code、NT$ 衝突（L118、L147）  
對應：P-28

**[一致性審閱]** — L-6 前端字典現況描述未標日期（L267）  
對應：P-28

**[一致性審閱]** — L-7 Flow 3 缺 S1 日期（L454、L457）  
對應：P-26

**[一致性審閱]** — L-8 mock：額滿徽章與「可加入候補」徽章並列（MH）  
對應：P-27

**[一致性審閱]** — L-9 mock：待繳費類型徽章寫成「課程報名・候補遞補」（MH）  
對應：P-27

**[一致性審閱]** — L-10 mock：瑜珈入門剩餘名額與教練與 Flow 不同（MH）  
對應：P-27

**[一致性審閱]** — L-11 mock：結果面板文字與 spine 不同（MS）  
對應：P-27

**[一致性審閱]** — L-12 mock：日期不補零（MV）  
對應：P-27

**[一致性審閱]** — L-13 mock：標題與徽章詞彙未入 spine（MQ）  
對應：P-27

**[無障礙審閱]** — AC-09 圖示化導覽沒有可存取名稱（Responsive 表）  
對應：P-31

**[無障礙審閱]** — AC-10 全站 24px 目標底線未明寫（Floor；DESIGN）  
對應：P-31

**[無障礙審閱]** — AC-11 mock-member-home 的 h2 在 h1 之前（mock）  
對應：P-31

**[無障礙審閱]** — AC-12 對比表雙層焦點框列的配對與實際位置不符（DESIGN 對比表）  
對應：P-31

**[無障礙審閱]** — AC-13 時段格 grid 細節（aria-multiselectable、label in name）（時段格）  
對應：P-31

**[無障礙審閱]** — AC-14 Toast 聚焦暫停對資訊型為空承諾（Toast 列；mock）  
對應：P-16

**[無障礙審閱]** — AC-15 ClockPanel Esc 作用範圍（Floor；ClockPanel）  
對應：P-31

**[無障礙審閱]** — AC-16 兩張會員 mock 沒有殼層常駐 polite 區（mock）  
對應：P-31

**[無障礙審閱]** — AC-17 登入頁不得禁止貼上、需 `autocomplete`（Floor）  
對應：P-31

**[來源文件一致性審閱]** — N3 步驟 1「編號（或姓名）」自行發明（Flow 9 步驟 1）  
對應：已處理

**[來源文件一致性審閱]** — N4 寫死可調規則參數（Flow 9 步驟 4、5）  
對應：P-6

**[來源文件一致性審閱]** — N5 前言「不新增任何後端行為」與標題不精確（Flow 9 前言與標題）  
對應：P-18

**[來源文件一致性審閱]** — N6 營運主管看會員卡片的例子不成立（Flow 9 失敗分支末項）  
對應：P-4

**[來源文件一致性審閱]** — N7 步驟 2「二次確認」與元件規格不同（Flow 9 步驟 2）  
對應：P-5

**[來源文件一致性審閱]** — N8 進行中預約的不可取消路徑沒寫（Flow 9 失敗分支）  
對應：已處理（失敗分支）；清單是否停用併入 P-7

**[來源文件一致性審閱]** — N9 受影響清單對話的退款說明不適用停課（Component Patterns L305）  
對應：P-24

**[來源文件一致性審閱]** — N10 儀表板缺總營收、區塊數不符（員工畫面清單）  
對應：P-25

**[來源文件一致性審閱]** — N11 a～d Flow 2／3／8 銜接小缺口（Flow 2、3、8）  
對應：P-26

**[修正落地抽查]** — D4 部分落地：L368「對比表所列配色皆通過」與表內一列「不通過」措辭不一；實色面板雙層焦點框 CSS 未逐行核對（EXPERIENCE L368；DESIGN L425）  
對應：P-30

**[修正落地抽查]** — 決策編號 G-13 殘留於 Flow 9 前言（EXPERIENCE L510）  
對應：P-22

**[修正落地抽查]** — mock 內殘留「決策 Q1／Q2」HTML 註解（mock-member-home L125、L133、L170、L189）  
對應：P-22

**[修正落地抽查]** — 4 項 NOTE FOR UX 仍待決（可帶著缺口定稿，需使用者確認）（EXPERIENCE L527–L531）  
對應：P-18

## Category notes

- **Flow coverage（adequate）** — 9 條 Key Flow 皆有具名主角、編號步驟、Climax、失敗分支；Flow 9 的金額驗算（1,000×5÷10×(1−10%)＝450）、3 個權限鍵、4 個錯誤碼皆與來源與後端一致。上一輪兩個 high（Flow 2 缺購票、Flow 3 缺退費／缺席／停權鏈）已修。
- **Token completeness（strong）** — DESIGN.md 98 個 token、DESIGN 72 個與 EXPERIENCE 21 個 `{token}` 參照 0 個壞參照；36／36 顏色皆 6 位 hex；對比表涵蓋所有承重組合。
- **Component coverage（adequate）** — 36 個 DESIGN components 對照 Component Patterns，導覽、按鈕、徽章、儀表板區塊、時段格等兩邊皆有規則；缺口集中在 Flow 9 新增面積。
- **State coverage（adequate）** — 會員 12 個、員工 11 個畫面的載入、空、錯誤、停權、權限不足、401、輪詢失敗、404、並行失敗等狀態大多已補。
- **Visual reference coverage（adequate）** — 4 張 mockups 皆內嵌連結並說明對應元件，無孤兒檔；「以 spine 為準」已寫。
- **Bloat & overspecification（adequate）** — 決策歷程已移出；EXPERIENCE.md 約 82 KB，大宗為錯誤碼對照與 Component Patterns 長列，屬承重內容。
- **Inheritance discipline（adequate）** — `sources` 皆可解析；狀態詞與錯誤訊息文字與來源一致；`GET /counter/members/{member_no}/reservations` 四處一致。
- **Shape fit（strong）** — DESIGN.md 段落順序正確、EXPERIENCE.md 必備八段齊全；Responsive 有觸發原因、自創段落皆有存在理由。

## Mechanical notes
- YAML：兩份 frontmatter 皆可解析；DESIGN.md 98 個 token 條目（含 36 個 components），顏色 36／36 為 6 位 hex。
- token 參照：DESIGN.md 72 個不重複、EXPERIENCE.md 21 個不重複，壞參照 0（一致性審閱以另一種計法為 80 個，亦 0 壞參照）。
- 對比：DESIGN 對比表 43 組與補算配對全部吻合，沒有文字配對低於 4.5:1；`focus-ring` 對 `ink` 2.66:1、對 `member-primary` 1.29:1 屬非文字焦點框問題（P-15、P-16）。
- 權限鍵：Flow 9 引用的 `register_member`、`cancel_reservation_for_member`、`refund_ticket_for_member` 在 `permissions.py` 皆存在；`cancel_reservation`、`coach_roster` 不存在，已列入 E-15、E-19。
- epics-sync-list：計數核實無誤（30＋3＋8＋1＋3＝45，pending 42）；E-22 與 Flow 9 的 4 項 NOTE 一一對應。
- Mermaid：兩份 spine 皆無，不適用。
- 對照基準：`.working/prev-validation/` 的上一輪（rubric 33 項）；本輪 rubric 計數 critical 0／high 0／medium 4／low 20。
- 已 grep EXPERIENCE.md 確認使用者剛手動修正的三點（Flow 9 步驟 1、待繳費代取消文案、`RESERVATION_NOT_CANCELLABLE` 失敗分支）已落地；其餘 P 項經 grep 仍存在於現行檔案（G-13、二次確認、經手人員、手續費 10%、23:59:59、新增員工、營運主管看會員卡片）。

## Reviewer files
- `review-rubric.md`
- `review-consistency.md`
- `review-accessibility.md`
- `review-source-alignment.md`
- `review-landing.md`
- 上一輪：`.working/prev-validation/`（validation-report、review-*）
