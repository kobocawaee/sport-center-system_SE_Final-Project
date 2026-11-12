# UX 導向摘要：epics.md ＋ PRD ＋ Architecture Spine ＋ 現有 frontend

產出日期：2026-11-12。權威來源為 `_bmad-output/planning-artifacts/epics.md`（status: final，範圍 FR 1.1～6.5、共 44 項 FR）；PRD（`prds/prd-sports-center_SE-2026-10-30/prd.md`、`addendum.md`）與 `ARCHITECTURE-SPINE.md` 僅供背景，衝突時以 epics 為準。本檔只整理來源已寫的內容，並標註「來源未定」的項目，未自行補設計。引用格式：`Story x.y`、`FR x.y`、`R n`、`AR-n`、`AD-n`、`NFR-n`。

---

## 0. 一眼看懂

- epics.md 明寫：**無 UX 設計文件、無 UX-DR 區段**（第 18、136～138 行）。因此沒有任何既定的視覺設計、資訊架構、元件規格；只有散落在 Story「分工：前端」與 AC 中的畫面描述。
- 使用者角色共 6 種：訪客、會員（身分別：一般／長者／身障／在地居民）、工作人員（`front_desk`）、教練（`coach`）、營運主管（`ops_manager`）、系統管理員（`sys_admin`）。員工只能擇一角色（FR 1.6）。
- 前端形態：React SPA、桌面 Chrome／Edge 為主；**唯一明確要求手機版的畫面是會員 QR code 個人頁**（NFR-4、Story 2.3、Story 10.4）。
- 所有付款為「模擬付款」：畫面只有「付款成功」「付款失敗」兩顆按鈕（FR 5.1、Story 3.2）。
- 刷卡＝輸入會員編號或掃描 QR code 模擬，鏡頭掃描為「可選」（Story 4.9、5.5；ARCHITECTURE-SPINE 亦列為前端自行決定）。
- 展示（demo）依賴時間快轉面板與「觸發 tick」按鈕，已有雛形（見第 7、9 節）。

---

## 1. 角色 × 畫面總表（由各 Story「分工：前端」彙整）

標記：`[已存在]`＝frontend/src 目前已有程式；其餘均未建。括號為來源 Story。

### 1.1 訪客（未登入）
| 畫面 | 來源 |
| --- | --- |
| 首頁（含「在場人數」元件，格式「42／60」，每 5 秒輪詢） | Story 5.9 |
| 會員註冊頁（欄位驗證；依 `error.code` 顯示 `EMAIL_TAKEN`、`WEAK_PASSWORD`） | Story 2.1 |
| 會員登入頁／員工登入頁（epics 寫「兩個」登入頁；現有 `LoginPage` 以同頁下拉切換「會員（Email）／員工（帳號）」） `[已存在，單頁版]` | Story 2.2、1.6 |

公開（免登入）端點白名單只有：`health`、會員註冊、兩個登入端點、即時在場人數（Story 2.8）。

### 1.2 會員
| 畫面 | 來源 | 備註 |
| --- | --- | --- |
| 個人頁：資料表單（電話、Email 可改；姓名、生日唯讀）、改密碼、身分別與申請狀態區塊、駁回原因、違規點數與停權結束日、QR code | Story 2.3、2.7、7.4 | 手機寬度（約 390px）QR 須完整顯示 |
| 身分別申請表單（選身分別、選檔、大小與格式預檢） | Story 2.6 | JPG／PNG／PDF、≤5 MB |
| 站內通知列表頁、導覽列未讀提示 | Story 2.9 | 見第 10 節：通知無已讀欄位 |
| 查空檔頁：日期選擇器（僅窗口內）＋場地×小時格子，點格子進預約流程 | Story 4.4 | 格子狀態 `available`／`booked`／`closed`，每格顯示依身分別折後金額 |
| 預約確認步驟（場地、時段、實付金額、繳費期限、「今日此類場地已預約 N 小時／上限 2 小時」） | Story 4.5、4.6 | |
| 預約成功頁（待繳費狀態＋期限＋「前往付款」） | Story 4.5（先不放按鈕）、4.7（加按鈕） | |
| 模擬付款頁 `PaymentPage`（來源類型、項目、實付金額、「付款成功」「付款失敗」、送出中停用） | Story 3.2 | 三種來源共用 |
| 我的場地預約頁（狀態字典、待繳費顯示期限＋「前往付款」、取消按鈕＋確認對話顯示可退金額、空狀態） | Story 4.10、6.2 | |
| 票券商店頁（上架票種、折後價）→ 付款畫面 | Story 5.3 | |
| 我的會員票券與入場紀錄頁（票種、剩餘次數／月票「不限」、啟用日、到期日、狀態「有效／失效」；最近入場紀錄表；「退費」按鈕＋試算與確認；空狀態含「購買票券」連結） | Story 5.10、6.3 | |
| 課程場次清單與報名流程（接付款畫面；額滿時詢問是否「加入候補」） | Story 8.3、8.4 | |
| 我的報名頁（狀態字典、候補順位、待繳費期限＋「前往付款」、出缺席標示、「取消報名」＋確認顯示可退金額） | Story 8.9、8.5、8.6 | |
| 我的付款紀錄頁（空狀態「尚無付款紀錄」） | Story 3.3 | |
| 我的違規紀錄頁（含已撤銷標示與撤銷原因） | Story 7.3 | |
| 被拒絕時顯示停權結束日（預約、報名、候補） | Story 7.2 | |

### 1.3 工作人員（`front_desk`）
| 畫面 | 來源 |
| --- | --- |
| 會員查詢頁＋結果卡片（依會員編號／姓名／電話；基本資料、身分別、有效票券、違規點數、停權結束日）＋編輯／重設密碼 | Story 2.5、5.10、7.4 |
| 代註冊表單＋「初始密碼僅顯示一次」提示 | Story 2.5 |
| 身分別待審清單、證明文件預覽、通過／駁回（駁回原因必填） | Story 2.7 |
| 場地點交頁（會員編號或掃碼欄位；候選預約清單；「點交」按鈕） | Story 4.9 |
| 櫃台售票頁（會員編號／掃描→顯示姓名與身分別→選票種→顯示折後金額→「確認收款」；找不到會員時提示並連到代註冊） | Story 5.4 |
| 刷卡入場頁／刷卡離場頁（同一版型，可切換入場／離場；選場地；綠色放行／紅色拒絕大字結果、顯示原因、剩餘次數、「目前 60／60」；離場次數不足時顯示還差幾小時並連到櫃台售票） | Story 5.5、5.6、5.7 |
| 代取消場地預約入口、代辦票券退費入口 | Story 6.2、6.3 |
| 違規查詢與撤銷對話（原因必填） | Story 7.3 |
| 付款查詢頁（篩選：會員、日期區間、來源類型；表格） | Story 3.3 |

### 1.4 教練（`coach`）
| 畫面 | 來源 |
| --- | --- |
| 課表頁（只含自己的場次） | Story 8.7 |
| 報名名單頁（名單含已報名、已出席、缺席；摘要：已報名人數、名額、候補人數） | Story 8.7 |
| 點名頁（逐一標記出席／缺席；窗口：開始前 30 分鐘至當日 23:59:59） | Story 8.8 |

### 1.5 營運主管（`ops_manager`）
| 畫面 | 來源 |
| --- | --- |
| 價格規則表（場地×時段類型）、折扣設定表 | Story 4.3 |
| 票種清單與表單（選票種類型後動態顯示「次數」欄） | Story 5.1 |
| 課程清單與新增／編輯表單（教練、教室下拉）、下架按鈕 | Story 8.1 |
| 場次排定表單、場次清單與停課確認（顯示受影響人數與退款總額） | Story 8.2 |
| 營運儀表板（期間選擇器、四區塊：即時在場人數、使用率、滿班率、營收） | Story 9.1 |
| 規則參數頁（顯示說明與範圍、儲存後提示） | Story 9.2 |
| 付款查詢頁、違規查詢與撤銷（與工作人員同） | Story 3.3、7.3 |

### 1.6 系統管理員（`sys_admin`）
| 畫面 | 來源 |
| --- | --- |
| 員工清單、新增／編輯表單（角色下拉）、停用按鈕與確認 | Story 2.4 |
| 場地清單與新增／編輯表單（場地類型為「選既有或輸入新類型」下拉）、狀態切換 | Story 4.1 |
| 維護場地頁的狀態變更確認對話（列出受影響預約與退款總額） | Story 6.4 |

### 1.7 全員共用
- 導覽選單依 `/auth/me` 顯示（見第 5 節）；各角色頁首放「在場人數」元件（Story 5.9）。
- 改密碼頁（會員與員工皆可，Story 2.2）。
- 登出。

---

## 2. Epic ／ Story 清單與 UI 影響（精簡版）

標記：F＝有前端工作；B＝純後端／測試（無畫面）。「對應 FR」見 epics。

**Epic 1 專案骨架**
- 1.1 docker compose 與前後端空殼 F：縮到手機寬度版面不破（NFR-4 骨架）。
- 1.2 Alembic B；1.5 排程 tick 骨架 F（dev 面板加「觸發 tick」按鈕）；1.7 規則參數讀取 B；1.8 CLI create-admin／seed-demo B。
- 1.3 API 錯誤格式與 OpenAPI 型別 F：前端依 `code` 分支、狀態→中文字典骨架。
- 1.4 Clock 與 dev 路由 F：demo 用時間控制小面板（僅 dev tools 啟用時顯示）。
- 1.6 認證與權限骨架 F：`AuthProvider`、路由守衛（依權限隱藏選單，**不當安全邊界**）、API client 帶 cookie。

**Epic 2 會員與身分**：2.1 註冊 F；2.2 登入／登出／改密碼 F；2.3 個人資料與 QR F；2.4 員工帳號管理 F；2.5 代註冊與會員維護 F；2.6 申請身分別 F；2.7 審核身分別 F；2.8 權限矩陣測試（前端另有「各角色選單項目」元件測試）；2.9 站內通知 F。

**Epic 3 付款**：3.1 帳本 B；3.2 模擬付款畫面 F；3.3 付款紀錄查詢 F。

**Epic 4 場地預約**：4.1 維護場地 F；4.2 計價純函式 B；4.3 價格規則與折扣維護 F；4.4 查空檔 F；4.5 預約 F；4.6 每日上限 F（確認步驟顯示已預約時數）；4.7 預約付款 F；4.8 逾時自動取消 F（狀態字典）；4.9 場地點交 F；4.10 預約紀錄 F；4.11 並行測試 B。

**Epic 5 票券與入場**：5.1 票種維護 F；5.2 票券有效狀態 B；5.3 線上購票 F；5.4 櫃台售票 F；5.5 刷卡入場 F；5.6 在場人數上限（併入入場結果面板）F；5.7 刷卡離場 F；5.8 閉館自動離場 B（dev 快轉到 22:00 可見人數歸零）；5.9 即時在場人數 F；5.10 會員票券與入場紀錄 F；5.11 並行測試 B。

**Epic 6 取消與退費**：6.1 退款核心 B；6.2 取消預約與退費 F；6.3 票券退費 F；6.4 場地停用取消既有預約 F。

**Epic 7 違規停權**：7.1、7.2 B（7.2 前端：被拒絕時顯示停權結束日）；7.3 違規查詢與撤銷 F；7.4 個人頁／會員查詢顯示點數與停權 F。

**Epic 8 課程與候補**：8.1 課程維護 F；8.2 場次與停課 F；8.3 瀏覽與報名 F；8.4 候補 F；8.5 取消報名 F；8.6 遞補與逾期（前端：待繳費列「前往付款」）F；8.7 教練課表與名單 F；8.8 點名 F；8.9 我的報名 F；8.10 並行測試 B。

**Epic 9 儀表板與參數**：9.1 儀表板 F；9.2 規則參數 F。

**Epic 10 驗收**：10.1～10.3 流程 A／B／C 端到端與示範腳本（`docs/demo/flow-a|b|c.md`）；10.4 規則覆蓋、Chrome／Edge／手機 Chrome 手動驗收、`hey` 負載測試。UX 的直接相關性：三條 Demo 流程決定「畫面要能一路走通」。

### 2.1 三條 Demo 流程（Epic 10）對畫面的要求
- **流程 A**（Story 10.1）：訪客註冊→會員登入→申請長者身分別（上傳 PDF）→工作人員核准→查 2026-11-06 羽球場空檔（平日 18:00 格顯示 **100**，原價 200×0.5）→預約 1 小時→付款畫面選成功→時鐘快轉到 17:50→工作人員點交。另需展示：選「付款失敗」再重試成功；另一會員逾期被取消（加分展示）。固定 NOW＝2026-11-05 10:00。
- **流程 B**（Story 10.2）：線上購買 10 次計次卡（1000）→會員票券頁顯示剩餘 10 次與到期日→工作人員刷卡入場（剩 9 次，公開在場人數「1／60」）→刷卡離場（回「0／60」，停留未滿 1 小時仍 9 次）→展示用健身房已 59 人，第一位成功（60／60）、第二位顯示「人數已滿」及 60／60→快轉到 22:00 觸發 tick 回 0／60；櫃台售票變體：長者會員金額 500、付款方式櫃台現場付款。
- **流程 C**（Story 10.3）：會員 C 報名得 `SESSION_FULL`→加入候補（順位 1）→他人取消（距開始 >24h，全額退款）→C 變待繳費並收到通知→付款成功為已報名→教練點名標缺席→D 達 3 點停權 30 天並收到通知；停權中預約被拒（`SUSPENDED`）但可刷卡入場→工作人員撤銷違規→停權取消→10 次卡剩 5 次退費（依公式，票券變已退費）。

---

## 3. 各功能的畫面行為與規則（來源明文，供畫面文案與狀態設計）

### 3.1 身分別與折扣（FR 1.4／1.5、R2、R11、Story 2.6／2.7）
- 申請：選一種身分別（長者 senior、身障 disability、在地居民 local_resident）、上傳 JPG／PNG／PDF ≤5 MB（5,242,880 位元組可、+1 不可）。狀態 `pending`（審核中），**審核前計價不變**；同時只能有一筆審核中。
- 目前為 `senior` 可申請 `disability`（變更）；申請同身分別或 `general` 回 422 `INVALID_TARGET_CATEGORY`。
- 審核：通過立即生效；駁回須填原因（空白→`REASON_REQUIRED`）；駁回原因顯示在會員個人頁，會員可再送新申請。
- 預設折扣：一般 1.0、長者 0.5、身障 0.5、在地居民 0.8；折扣不疊加。

### 3.2 場地預約（FR 2.3／2.4／2.7、R1、R9、R10、R16）
- 空檔：日期可選範圍＝今天（第 0 天）至第 14 天，共 15 天；第 15 天以後與昨天不可選（Story 4.4 AC，前端日期選擇器）。窗口外 API 回 422 `OUT_OF_WINDOW`。
- 格子狀態：`booked`（已被預約；`pending_payment`、`confirmed`、`in_use`、`completed` 都算）、`available`、`closed`（開放時間外、已開始或已過去、維修中場地、無價格規則）。逾期的待繳費預約該格視為 `available`。
- 預約以 1 小時為單位，可一次選同一場地連續多個時段；每日同場地類型上限 2 小時（可由參數調整）。
- 建立成功為「待繳費」，顯示實付金額與繳費期限（建立後 24 小時且不晚於使用開始；剛好到期視為逾期）。例：NOW＝11-05 10:00 預約當天 14:00 起 2 小時，期限為 11-05 14:00；預約 11-07（週六）10:00，期限為 11-06 10:00，價格為假日價 400。
- 時段類型：週六日＝假日、其餘＝平日；國定假日不另行處理。例示價格：羽球場A 平日 200／假日 400。
- 取消：`pending_payment` 取消不退款並釋出；`confirmed` 在使用日前一天 23:59:59 以前取消全額退，使用日當天（開始前）可取消但不退款；開始後不可取消（`CANCEL_AFTER_START`）。取消確認對話須顯示可退金額（Story 6.2）。
- 狀態字典需涵蓋：`pending_payment`、`confirmed`、`in_use`（使用中）、`completed`（已完成）、`no_show`、`cancelled`；取消原因 `payment_timeout`（顯示「已取消（逾時未繳費）」）、`member_cancelled`、`staff_cancelled`、`venue_closed`。
- 場地改為維修中／停用：先列出未來待繳費與已確認預約並要求確認（`VENUE_HAS_FUTURE_RESERVATIONS`，帶 `confirm=true` 才執行）；已確認者全額退、待繳費不退、通知每位會員、不記點。Story 4.5 AC 註記：Story 6.4 前的暫時行為為直接拒絕。

### 3.3 場地點交（FR 2.6、Story 4.9）
- 工作人員輸入會員編號或掃碼→列出該會員**當日**已確認預約及是否在可點交時間內→按「點交」。
- 可點交時間：開始前 15 分鐘至開始後 15 分鐘，兩端含（19:00 開始為 18:45:00～19:15:00）；時間以整筆預約開始時間計，2 小時預約也一樣。
- 無候選：404 `NO_CHECKIN_CANDIDATE`，訊息「查無可點交的場地預約」。

### 3.4 票券與入場（FR 3.x、R3、R4、R12、R14）
- 票種：單次票、計次卡、月票；到期日＝啟用日＋有效天數−1（到期日當天仍可入場）。
- 票券顯示狀態（讀取時判定）：有效／失效（`active`｜`expired`｜`exhausted`｜`refunded` 皆以「有效／失效」中文字典呈現，Story 5.10 AC）；月票剩餘次數顯示「不限」。
- 刷卡入場檢查順序（也是拒絕原因優先序）：找得到會員 `NOT_FOUND`→場地開放且在開放時間內 `VENUE_CLOSED`（details 含 `open_time`、`close_time`）→不在場內 `ALREADY_INSIDE`→容量 `VENUE_FULL`（details 含 `current`、`capacity`）→票券（`NO_VALID_TICKET`／`TICKET_EXPIRED`／`TICKET_EXHAUSTED`）。
- 選票順序：月票→到期日最早計次卡→單次票；計次卡／單次票入場扣 1 次、月票不扣。
- 結果畫面（Story 5.5）：綠色放行／紅色拒絕大字，顯示原因、剩餘次數；入場結果面板顯示「目前 60／60」（Story 5.6）。
- 離場（Story 5.7）：每次可用 1 小時，不滿 1 小時以 1 小時計；多出時數依實際時數再扣，次數不足扣到 0 並**顯示還差幾小時**，連到櫃台售票；月票不顯示差額；無在場紀錄 404 `NO_ENTRY_RECORD`「查無在場紀錄」。
- 閉館自動離場（FR 3.6）無畫面；展示靠 dev 快轉。
- 即時在場人數：首頁與各角色頁首元件、格式「42／60」；每 5 秒輪詢；只列 `usage_mode=entry` 且 `open` 的場地（健身房容量 60、泳池 40 為 seed 值）。

### 3.5 付款與退款（FR 5.x、AD-6）
- 付款畫面：每次開啟產生一個 UUID 作 `Idempotency-Key`；送出中停用按鈕；連點只送 1 個請求或同一 key（Story 3.2 元件測試）。
- 付款失敗：回 200（結果 failed），不寫任何列，來源維持原狀，可再付。
- 錯誤碼：`ALREADY_PAID`（409）、`IDEMPOTENCY_KEY_REQUIRED`（400）、`PAYMENT_DEADLINE_PASSED`（422）、`RESERVATION_NOT_PAYABLE`（422）、`TICKET_TYPE_UNAVAILABLE`（422）。
- 付款紀錄：會員看本人；指定他人回 403；員工可依會員、日期（台北日期）、來源類型篩選；欄位含時間、會員、來源類型、來源編號、類型（付款／退款）、金額、經手員工。無修改、刪除畫面。
- 票券退費試算（Story 6.3）：先 `GET /payments/preview` 顯示計算方式。計次卡：付款×剩餘÷總次數×(1−手續費 10%)，四捨五入整數；單次票／月票：未曾入場全退、曾入場不退（`TICKET_USED_NOT_REFUNDABLE`「已使用的月票不可退費」）；非有效票 `TICKET_NOT_REFUNDABLE`。
- 課程退款：已報名者開始前 24 小時（含剛好）取消全額退，之後不退；取消候補／待繳費不退款（Story 8.5）。

### 3.6 課程與候補（FR 4.x、R5）
- 場次清單只列：課程未下架、狀態開課、尚未開始的場次；含教練、教室、時間、剩餘名額、依身分別算的實付金額（Story 8.3）。
- 報名＝付款成功的同一動作確認名額；額滿 `SESSION_FULL`（409）→無付款→前端詢問是否加入候補。
- 候補：不需先付款；順位為派生值（依加入時間），前面有人離開自動前移；距開始 ≤2 小時（含剛好 2 小時）不開放加入（`WAITLIST_CLOSED`）；尚有名額時加入候補回 `SESSION_NOT_FULL`；截止仍候補者自動取消並通知。
- 遞補：距開始 >2 小時才遞補；候補第 1 位改待繳費，期限＝min(遞補後 24 小時, 場次開始)；收到通知（含期限）；逾期自動取消（不記點）並由下一位遞補；遞補時若該會員停權中則取消並跳過。
- 待繳費報名占名額；已取消不占。
- 我的報名狀態：`enrolled`、`waitlisted`（顯示順位）、`pending_payment`（顯示期限＋「前往付款」，目標為 `enrollment_id`）、`attended`、`absent`、`cancelled`。
- 點名窗口：`ROLL_CALL_NOT_OPEN`（開始前 30 分鐘前）、`ROLL_CALL_CLOSED`（次日 00:00 起）；標缺席記 1 點；當日內缺席改出席自動撤銷（原因「點名更正」）；當日結束仍未點名維持已報名、不記點；對 cancelled／waitlisted 點名整筆回滾 `ENROLLMENT_NOT_ROLLCALLABLE`。

### 3.7 違規與停權（FR 6.x、R7）
- 未到場：預約過了開始後 15 分鐘仍為 `confirmed`，排程改 `no_show` 並記 1 點；逾時未繳費取消不記點。
- 3 點自動停權 30 天（結束日含當天）；停權中不能預約、報名、加入候補（`SUSPENDED`，details 含結束日）；可刷卡入場、可取消既有預約或報名；停權前已建立的預約與報名維持有效；期滿自動解除（不靠排程）。
- 個人頁與工作人員會員卡片顯示 `violation_points`、`suspension_end_date`（無停權為 null）。
- 員工撤銷須填原因（`REASON_REQUIRED`）；已撤銷 `ALREADY_REVOKED`；撤銷計入門檻的違規會立即取消停權。

### 3.8 儀表板與規則參數（FR 6.4／6.5、Story 9.1／9.2）
- 儀表板四端點：`/dashboard/occupancy`、`/utilization`、`/fill-rate`、`/revenue`；期間 `from`／`to`，預設本月（台北）。
- 定義：預約制場地使用率＝（`confirmed`＋`in_use`＋`completed` 時數）÷ 開放時數；入場制場地回入場人次與尖峰在場人數（相對容量）；滿班率＝（`enrolled`＋`attended`＋`absent`）÷ 名額合計；營收＝付款−退款，三種來源分列加總。
- 規則參數可調：計次卡手續費比例（0～1）、候補截止、取消退費期限、停權門檻點數、停權天數、預約窗口天數、每日預約上限、繳費期限（整數 >0）；超出回 `RULE_PARAMETER_OUT_OF_RANGE`（422）；修改只影響之後的交易；身分別折扣不在此頁（在 Story 4.3 折扣設定表，生效日早於今天回 `PAST_EFFECTIVE_DATE`）。

### 3.9 站內通知（FR 1.9、Story 2.9）
- 事件類型登錄表（7 種）：`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`、`reservation_venue_closed`、`violation_recorded`、`suspension_started`。
- 列表依時間新到舊，每則含事件類型與內容。只有站內通知，無 Email／簡訊／推播（FR 1.9、PRD 8.3）。

---

## 4. API 錯誤格式與前端處理（AR-12／AD-12，Story 1.3）

- 格式：`{"error":{"code":"UPPER_SNAKE","message":"<繁中>","details":{...}}}`。
- 狀態碼：400 格式錯誤（含 FastAPI 驗證錯誤，code `VALIDATION_ERROR`、details 列出欄位）、401 未登入、403 無權限、404 不存在（含查他人資源，不洩漏存在性）、409 衝突（重疊、額滿、重複）、422 違反商業規則。
- 前端規則：**依 `code` 分支，不比對 `message`**；未知 code 顯示通用訊息不崩潰；列舉值英文 snake_case，中文只在前端字典；時間為 ISO 8601 帶 `+08:00`、純日期 `YYYY-MM-DD`、場地時間 `HH:MM`。
- 401／403／404 回應不含任何資源資料。
- 登入錯誤：Email 不存在與密碼錯誤皆回 401 `INVALID_CREDENTIALS`，訊息「帳號或密碼錯誤」；停用員工 403 `ACCOUNT_DISABLED`；會員與員工互用對方登入端點皆 401 `INVALID_CREDENTIALS`。
- epics 並未逐碼規定繁中訊息文字；僅明寫四處：「帳號或密碼錯誤」、「查無可點交的場地預約」、「查無在場紀錄」、「已使用的月票不可退費」，另 Story 5.4 前端「請先代為註冊」與 Story 10.2「人數已滿」。其餘訊息文案需 UX 決定（見第 10 節）。

### 4.1 錯誤碼清單（依畫面彙整，狀態碼以 Story 所寫為準；未寫者留白）
| 畫面 | 錯誤碼（HTTP） |
| --- | --- |
| 註冊／改密碼 | `EMAIL_TAKEN`（409）、`WEAK_PASSWORD`（422）、`VALIDATION_ERROR`（400）、`FIELD_NOT_EDITABLE`（422，姓名／生日） |
| 登入 | `INVALID_CREDENTIALS`（401）、`ACCOUNT_DISABLED`（403）、`UNAUTHENTICATED`（401）、`FORBIDDEN`（403） |
| 員工管理 | `USERNAME_TAKEN`（409）、`LAST_ADMIN`（422） |
| 身分別 | `FILE_TOO_LARGE`、`FILE_TYPE_NOT_ALLOWED`（422）、`APPLICATION_PENDING`（409）、`INVALID_TARGET_CATEGORY`（422）、`REASON_REQUIRED`（422）、`ALREADY_REVIEWED`（409） |
| 付款 | `ALREADY_PAID`（409）、`IDEMPOTENCY_KEY_REQUIRED`（400）、`PAYMENT_DEADLINE_PASSED`（422）、`RESERVATION_NOT_PAYABLE`（422） |
| 場地維護 | `VENUE_HAS_FUTURE_RESERVATIONS`（409，details 列出預約）、`VENUE_NOT_RESERVABLE`（422） |
| 價格／折扣 | `PRICE_RULE_EXISTS`（409）、`PAST_EFFECTIVE_DATE`（422）、`NO_PRICE_RULE` |
| 空檔／預約 | `OUT_OF_WINDOW`、`VENUE_CLOSED`、`INVALID_SLOT`、`OUTSIDE_OPENING_HOURS`、`SLOT_IN_PAST`、`DAILY_CAP_EXCEEDED`、`SUSPENDED`（皆 422）、`RESERVATION_OVERLAP`（409） |
| 取消 | `CANCEL_AFTER_START`、`RESERVATION_NOT_CANCELLABLE`（422） |
| 點交 | `NO_CHECKIN_CANDIDATE`（404）、`CHECKIN_WINDOW_CLOSED`、`RESERVATION_NOT_CONFIRMED`（422）、`NOT_FOUND`（404） |
| 票種／購票 | `TICKET_VENUE_NOT_ENTRY`、`TICKET_TYPE_UNAVAILABLE`（422） |
| 刷卡入場／離場 | `NOT_FOUND`（404）、`VENUE_CLOSED`、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED`（422）、`ALREADY_INSIDE`（409）、`VENUE_FULL`（409）、`NO_ENTRY_RECORD`（404） |
| 退費 | `TICKET_USED_NOT_REFUNDABLE`、`TICKET_NOT_REFUNDABLE`、`REFUND_EXCEEDS_PAYMENT`、`NO_PAYMENT_TO_REFUND`（422） |
| 違規 | `REASON_REQUIRED`（422）、`ALREADY_REVOKED`（409） |
| 課程維護 | `INVALID_COACH`、`COURSE_VENUE_NOT_CLASSROOM`、`SEAT_LIMIT_EXCEEDS_CAPACITY`（422）、`COURSE_SCHEDULE_CONFLICT`（409，details 列出衝突場次）、`OUTSIDE_OPENING_HOURS`（422）、`SESSION_ALREADY_CANCELLED`（409） |
| 報名／候補 | `SESSION_FULL`（409）、`ALREADY_ENROLLED`（409）、`COURSE_INACTIVE`、`SESSION_NOT_OPEN`、`SESSION_STARTED`、`SESSION_NOT_FULL`、`WAITLIST_CLOSED`、`ENROLLMENT_NOT_CANCELLABLE`（422） |
| 點名 | `ROLL_CALL_NOT_OPEN`、`ROLL_CALL_CLOSED`、`ENROLLMENT_NOT_ROLLCALLABLE`（422） |
| 規則參數 | `RULE_PARAMETER_OUT_OF_RANGE`（422） |

---

## 5. 認證、工作階段、角色選單

- 機制（AR-10、AD-10、Story 1.6／2.2）：簽章 token 放 HttpOnly＋SameSite=Lax cookie；每請求重查 DB 帳號狀態；員工停用後下一請求即 401；**前端不自管 token**（`credentials: "include"`）。前端與 API 同源（Vite dev proxy `/api`），不開 CORS。
- 端點：`POST /api/v1/auth/member/login`（Email）、`/auth/staff/login`（員工帳號）、`/auth/logout`、`GET /auth/me`、`/auth/change-password`；會員登入與員工登入是兩個端點。
- 登出：cookie 清除，之後 `/auth/me` 回 401。
- 路由守衛與選單：依登入者權限顯示／隱藏；**隱藏按鈕不是安全邊界**（Story 1.6、2.8 AC 明文）；各角色選單只顯示該角色權限內的項目（2.8 前端元件測試）。
- 訪客只有：註冊、登入、即時在場人數。
- 員工為單一角色（`front_desk`｜`coach`｜`ops_manager`｜`sys_admin`），會員無角色。
- **角色功能對照（取自 PRD FR 1.7 權限表，epics Story 1.6／2.8 引用為 (b) 的 FR 1.7 表）**：
  - 全員：即時在場人數。
  - 會員：個人資料、場地預約、購買票券、報名、退費（本人）、付款紀錄（本人）。
  - 工作人員：代註冊、會員資料維護、身分別審核、櫃台售票、刷卡入場／離場、場地點交、代取消預約、代辦票券退費、違規撤銷、付款紀錄（全部）。
  - 教練：自己的課表、報名名單、點名。
  - 營運主管：價格規則與折扣、票種、課程與場次、規則參數、儀表板、違規撤銷、付款紀錄（全部）。
  - 系統管理員：場地維護、員工帳號管理。
- 現有後端權限鍵（`backend/app/platform/permissions.py`）：`view_occupancy`、`edit_profile`、`reserve`、`buy_ticket`、`enroll`、`request_refund`、`register_member`、`maintain_member`、`review_category`、`sell_ticket`、`entry_scan`、`venue_checkin`、`cancel_reservation_for_member`、`refund_ticket_for_member`、`revoke_violation`、`view_own_schedule`、`view_roster`、`take_attendance`、`manage_price`、`manage_ticket_type`、`manage_course`、`manage_rule_params`、`view_dashboard`、`manage_venue`、`manage_staff`、`view_own_payments`、`view_all_payments`。
- `/auth/me` 現況（後端已實作）：回 `{kind, id, role, permissions: string[]}`；前端 `can(me, key)` 直接檢查 `permissions`。epics Story 2.2 AC 寫的回傳形狀是 `{kind:"member", id, member_no}`／`{kind:"staff", role}`，與實作不同（見第 8 節）。

---

## 6. QR code 與刷卡行為

- QR code 內容＝`member_no`（格式 `M` ＋ 6 位數字，`^M\d{6}$`；FR 1.3、Story 2.3；AR-16）。**只顯示於會員個人頁**；前端單元測試需能解碼出恰為 `member_no`。
- 手機版 Chrome（約 390px 寬）個人頁 QR code 須完整顯示、不被截斷（手動驗收，Story 2.3、10.4）；Story 10.4 另要求「可被另一台裝置掃描解出 `member_no`」。
- 工作人員端的使用方式：會員出示 QR，工作人員掃描或輸入會員編號；用於點交（Story 4.9）、櫃台售票（5.4）、刷卡入場／離場（5.5、5.7）。掃描鏡頭為**可選**，核心是輸入欄；後端只認 `member_no`（ARCHITECTURE-SPINE 亦註明相機掃描 vs 手動輸入由前端決定）。
- 找不到會員：`NOT_FOUND`；售票時前端提示「請先代為註冊」並連結代註冊。
- 不串接實體刷卡機或閘門（PRD 1.4 外部邊界、8.3）。

---

## 7. 時間／時鐘模擬與 dev 工具（AD-4、AD-5、Story 1.4、1.5）

- 所有時間以台北時間（UTC+8）為準（NFR-8）；前端顯示台北時間。
- 後端 dev 路由：`POST /api/dev/clock`（`set`／`advance`／`reset`）、`GET /api/dev/clock`、`POST /api/dev/scheduler/tick`；僅 `APP_ENV` 為 `dev`／`test`／`demo` 時註冊，production 回 404（三層機制：不註冊、啟動即擋、時鐘不可改）。dev tools 啟用時只能單一 worker。
- 前端面板（Story 1.4、1.5 已列為前端範圍）：時間控制小面板，**僅 dev tools 啟用時顯示**；加「觸發 tick」按鈕。
- 現有 `ClockPanel`（`frontend/src/features/devtools/ClockPanel.tsx`）：以 `GET /api/dev/clock` 探測，404 即整個面板不渲染；顯示系統時間（每秒前端推算，每 30 秒與伺服器重同步）；`datetime-local` 輸入＋「設定」、輸入分鐘數＋「快轉（分鐘）」、「重設為真實時間」、「觸發 tick」（顯示各 job 的處理／失敗數，或「tick 略過：已有其他實例執行中」）。目前只掛在首頁。
- 展示會用到的快轉點：預約期限（Story 4.8）、點交時間（10.1，快轉到 17:50）、閉館 22:00 在場人數歸零（5.8、10.2）、未到場／停權（7.1、7.2）、遞補期限（8.6）。
- 測試固定時間：`NOW = 2026-11-05（週四）10:00 +08:00`；11-07 週六、11-08 週日。

---

## 8. PRD／Architecture 與 epics 的衝突與落差（以 epics 為準）

### 8.1 規則編號不同（最容易讓畫面文案出錯）
PRD 與 ARCHITECTURE-SPINE 使用舊編號（R1～R18，含 R17／R18）；epics 依 (b) 重編為 R1～R16。對照：

| 內容 | epics（權威） | PRD／ARCH 舊編號 |
| --- | --- | --- |
| 身分別計價 | R2 | R3 |
| 計次卡與月票 | R3 | R4 |
| 即時人數上限 | R4 | R5 |
| 課程候補遞補 | R5 | R6 |
| 取消退費 | R6 | R7 |
| 違規停權 | R7 | R8 |
| 名額並行 | R8 | R9 |
| 預約窗口 | R9 | R10 |
| 每日預約上限 | R10 | R11 |
| 身分別折扣適用範圍 | R11 | R13 |
| 月票使用 | R12 | R14 |
| 單次票與月票退費 | R13 | R15 |
| 人數上限適用場地 | R14 | R16 |
| 閉館自動離場 | R15 | R17 |
| 繳費期限 | R16 | R18 |

UX 文件若引用規則編號，請用 epics 編號；畫面文案建議不要顯示 R 編號。

### 8.2 其他落差
1. **FR 編號與名稱**：PRD 用 `FR 2.11`（場地停用取消既有預約），epics 用 `FR 2.8`；PRD 將 FR 2.7／3.8／4.9 命名為「我的場地預約」「我的會員票券」「我的報名」，epics 命名為「查詢場地預約紀錄」「查詢會員票券與入場紀錄」「查詢報名紀錄」。畫面標題由 UX 決定，兩邊都指同一頁。
2. **規則階段**：PRD 把規則與 FR 標 `[期中]／[期末]`（期中 25 項、期末 19 項）；epics 不分期中期末，Epic 1～10 為完整範圍。UX 若要規劃優先序，PRD 的期中／期末標記僅供參考。
3. **ARCH AD-15 的檢查順序**：寫「停權 R8 → 窗口 R10 → … → 每日上限 R11」，epics 為 R7／R9／R10（內容順序相同：場地開放→營業時間內→停權→窗口→時段尚未開始→重疊→每日上限）。
4. **`/auth/me` 回傳**：epics Story 2.2 AC 寫 `{kind:"member", id, member_no}`、`{kind:"staff", role}` 並稱「前端選單依 kind／role 顯示」；已實作的後端回 `{kind, id, role, permissions[]}`，前端已改為依 `permissions` 判斷，**不含 `member_no`**。若個人頁以外的畫面（如頁首）要顯示會員編號，需另由 `GET /members/me` 取得。
5. **權限鍵命名**：epics 後續 Story 使用的鍵（`manage_venue`、`manage_price`、`manage_ticket_type`、`manage_staff`、`review_category`、`sell_ticket`、`entry_scan`、`venue_checkin`、`revoke_violation`、`manage_course`、`manage_rule_params`、`view_dashboard`、`view_all_payments`、`cancel_reservation_for_member`）與 `permissions.py` 相符；但 Story 6.2 寫的 `cancel_reservation`、Story 8.7／8.8 寫的 `coach_roster` 在 `permissions.py` 中不存在（實作為 `view_own_schedule`／`view_roster`／`take_attendance`；會員自行取消沿用 `reserve`？來源未寫）。純屬後端命名，但前端 `Can permission=` 要對實作鍵。
6. **登入頁數量**：epics Story 2.2 寫「會員登入頁、員工登入頁」兩頁；現有前端為單頁下拉切換。
7. **FR 3.7 更新時效**：FR 要求「10 秒內更新」；epics／ARCH 以每 5 秒輪詢實作，兩者不衝突，但畫面應以 5 秒為準。
8. **ARCH 的 `frontend/src/features/<module>/`**：ARCH 與 epics 皆說前端依後端模組命名；已實作的 `features/auth/`、`features/devtools/` 與 epics Story 2.1 寫的 `features/identity/` 命名不一致（auth 在 identity 模組內）。僅為目錄命名，不影響 UX。
9. **ARCH 預設前端元件庫／表單庫**：ARCH 明示「前端 UI 元件庫、路由守衛細節、表單函式庫由前端負責人於開工時選定」，亦即**尚未決定**；現有 package.json 未安裝任何 UI 元件庫（見第 9 節）。
10. **PRD 已標示過時的部分**：PRD 第 0 節自述 2026-11-05 已依 (b) 同步，刪除抽籤（R2、R12、NFR-6、FR 2.8～2.10、UC-15～17）；UX 不應出現抽籤畫面。

---

## 9. 現有 frontend 狀態（`sports-center/frontend`，截至本次檢視）

### 9.1 技術棧（package.json 實裝）
- 建置：Vite `^8.3.8`、`@vitejs/plugin-react ^6.3.0`、TypeScript `~5.9.3`（`tsc --noEmit && vite build`）。
- 執行期：`react ^19.3.1`、`react-dom ^19.3.1`、`react-router-dom ^7.18.5`、`@tanstack/react-query ^5.105.0`、`openapi-fetch ^0.17.0`。
- 型別產生：`openapi-typescript ^7.13.0`，`npm run gen:api`（`scripts/gen-api.mjs`）、`npm run check:api`。
- 測試：`vitest ^5.1.0`、`@testing-library/react ^16.3.3`、`jsdom ^31.0.0`。
- **沒有**：UI 元件庫（MUI、Ant、shadcn、Tailwind 等）、表單函式庫、QR code 產生／解碼函式庫、圖表函式庫、日期選擇器函式庫、i18n 函式庫。QR code 元件、儀表板圖表、空檔格子等都需另選或自刻（epics 要求 QR 前端單元測試能解碼，需要解碼測試用套件）。
- 樣式：僅一支 `src/shared/layout.css`（全域；`.page` 最大寬 960px 置中、`.card` 白底圓角 8px 邊框 `#d9e2ec`、`.row` flex 換行、`h1` 以 `clamp` 縮放；背景 `#f5f7fa`、字體 system-ui／Noto Sans TC／Microsoft JhengHei）。`index.html` 為 `lang="zh-Hant"`，viewport meta 已設。
- 同源：dev proxy `/api` → `API_PROXY_TARGET`（預設 `http://localhost:8000`）。dev 埠 5173。

### 9.2 src 樹與內容
```
src/
  main.tsx            QueryClientProvider > BrowserRouter > AuthProvider > App
  App.tsx             路由：/（Home：後端狀態卡、AccountBar、ClockPanel）、/login
  api/                client.ts（openapi-fetch，credentials: include）、schema.d.ts（由 OpenAPI 產生，勿手改）
  features/
    auth/             AuthProvider(+test)、LoginPage、RequireAuth（含 Can 元件）、permissions.ts(+test)
    devtools/         ClockPanel、clockMath(+test)
  shared/             errors.ts(+test)、statusLabels.ts（空骨架）、layout.css
```
- 已生成的 API 路徑（`schema.d.ts`）只有：`/api/v1/health`、`/api/v1/auth/member/login`、`/auth/staff/login`、`/auth/logout`、`/auth/me`、`/api/dev/clock`、`/api/dev/scheduler/tick`。後續 Epic 的端點尚未存在。
- `errors.ts`：`ApiError(code,status,details)`、`ERROR_MESSAGES` 字典目前只有 8 個碼：`VALIDATION_ERROR`（輸入的資料格式不正確）、`UNAUTHENTICATED`（請先登入）、`INVALID_CREDENTIALS`（帳號或密碼錯誤）、`FORBIDDEN`（您沒有權限執行此操作）、`NOT_FOUND`（找不到指定的資料）、`METHOD_NOT_ALLOWED`、`HTTP_ERROR`、`INTERNAL_ERROR`；未知碼回「發生未預期的錯誤，請稍後再試」；回應不是 error 格式時退為 `INTERNAL_ERROR`。**`ACCOUNT_DISABLED` 尚未在字典內。**
- `statusLabels.ts`：`STATUS_LABELS[kind][value]` 字典，空骨架；`statusLabel(kind, value)` 查不到回原值。
- `permissions.ts`：`Me = {kind, id, role|null, permissions[]}`、`can(me, permission)`。
- `RequireAuth`：未登入導向 `/login`（帶 `state.from`）；有 `permission` 但沒權限顯示「您沒有權限檢視此頁面」；`Can` 元件依權限隱藏元素。
- `LoginPage`：單頁，身分下拉（會員（Email）／員工（帳號））、帳號、密碼；失敗顯示字典訊息；已登入會導回原頁或 `/`。
- 首頁 AccountBar：「已登入：會員／員工（role）」＋登出按鈕；尚無導覽選單、版型、頁首。
- 前端結構現況為「純 HTML 預設樣式」的骨架，沒有任何設計系統。

### 9.3 示範帳密（README，僅 dev／demo；密碼皆 `Demo1234`）
`demo_front_desk`、`demo_coach`、`demo_ops`、`demo_admin`（員工帳號），會員 `demo.member@example.com`；管理員可由 `create-admin` 建立（README 範例 `admin` / `Admin1234`）。Story 4.3／5.1／8.x／10.x 後續會在 seed-demo 追加：羽球場A／B、桌球室、健身房（容量 60）、泳池（容量 40）、單次票、10 次計次卡、30 天月票、課程「瑜珈入門」（韻律教室容量 20、教練 C01、名額 2、價格 400）等。

---

## 10. 開放問題（給 UX 決定，或需回頭請 PM／後端確認）

來源**未規定**、設計時需要定案的事項：

1. **整體資訊架構**：未規定導覽結構（側欄／頂欄）、首頁內容、各角色登入後的預設落地頁。epics 只說「依角色顯示選單」「首頁與各角色頁首放在場人數元件」。
2. **登入入口**：會員與員工入口是一頁切換（現狀）還是兩頁（epics 字面）？訪客首頁上如何同時呈現「註冊」「登入」「在場人數」？
3. **通知「未讀」**：Story 2.9 要求「導覽列未讀提示」，但 `notification` 欄位只有 `member_id`、`event_type`、`content`、`created_at`，**沒有已讀狀態，也沒有標已讀的端點**。未讀提示的定義（例如以上次開啟時間存在 localStorage？只顯示數量？）需決定或回頭改後端。
4. **通知內容呈現**：`content` 為後端產生文字還是前端依 `event_type`＋`payload` 組字？epics 只說「每則含事件類型與內容」。通知是否要連到對應畫面（例如遞補通知→「前往付款」）未規定。
5. **付款畫面導流**：成功／失敗後各自導向哪裡？epics 只明寫：預約付款成功→回預約列表顯示「已確認」；購票→回「我的票券」頁；失敗→維持原狀可重付。報名付款成功與遞補付款成功的落點未寫。
6. **空檔頁互動**：點格子後是否可多選連續時段（R9 可一次預約同場地多個連續時段）、如何顯示每日上限剩餘、`closed` 的各原因是否要區分顯示（已過去／開放時間外／維修／無價格）？epics 只給格子三態與金額。
7. **工作人員代取消預約的入口**：Story 6.2 寫「工作人員代取消入口」，但沒有列出「依會員查預約」的員工端端點（`GET /reservations/me` 僅會員；`/counter/checkin-candidates` 只回當日已確認預約）。員工如何找到要取消的預約？需與後端確認。
8. **營運主管的場次清單**：Story 8.2 前端要有「場次清單與停課確認」，但 `GET /sessions` 在 Story 8.3 定義為「會員」用（只列未下架、開課、尚未開始）。營運主管如何看見已停課／已過去場次？需確認端點。
9. **課程維護畫面所需的資料來源**：教練與教室下拉需要「啟用中的教練清單」；員工清單為系統管理員權限（Story 2.4），營運主管如何取得教練選項，epics 未寫。
10. **系統管理員的場地清單**：Story 4.1 說 `GET /venues` 對已登入者只回 `status=open` 的場地；系統管理員要在清單切換維修中／停用、再切回開放，需要看到非開放場地。端點行為（例如管理員看全部）未寫。
11. **員工端的違規查詢流程**：Story 7.3 前端寫「員工的違規查詢與撤銷對話」，後端為 `GET /violations`（工作人員、營運主管可依會員查詢）；入口是會員查詢結果卡片還是獨立頁，未規定。
12. **付款紀錄的「來源編號」顯示**：員工查詢表格顯示 `source_type`／`source_id`，是否要連到對應預約／票券／報名未規定。
13. **每一個錯誤碼的繁中文案**：第 4 節僅 6 個文案由 epics 明寫；其餘由 UX 定案，並需補進前端 `ERROR_MESSAGES`（含 `ACCOUNT_DISABLED`）。同時 `details` 的使用（例如 `VENUE_CLOSED` 的開放時間、`SUSPENDED` 的結束日、`VENUE_FULL` 的 current／capacity、`COURSE_SCHEDULE_CONFLICT` 的衝突清單、`VENUE_HAS_FUTURE_RESERVATIONS` 的預約清單）要設計成可讀的呈現。
14. **狀態中文詞彙**：epics 只指定少數用語（「待繳費」、「已確認」、「使用中」、「已完成」、「審核中」、「已取消（逾時未繳費）」、「有效／失效」、「不限」、「已退費」）；`no_show`、`attended`、`absent`、`waitlisted`、`pending_payment`（報名）、取消原因等中文詞需統一（PRD §2 名詞解釋為唯一用語，建議 UX 對照 PRD 第 2 章用詞，但注意編號以 epics 為準）。
15. **手機版範圍**：epics 只要求 QR 頁在手機 Chrome 可用，且 Story 1.1 要求首頁縮到手機寬度「版面不破」；其他畫面（尤其刷卡入場、點交等櫃台畫面）要不要最佳化觸控或平板，未規定（PRD 8.3：不做手機 App，只提供網頁版）。
16. **刷卡入場頁的快速連續操作**：大字綠紅結果面板是否自動清除、輸入框是否自動聚焦、是否顯示最近幾筆結果？epics 只給綠／紅大字與原因、剩餘次數、「目前 60／60」。
17. **儀表板視覺化**：epics 只列四個區塊與指標定義，未規定要表格還是圖表；也無圖表函式庫。
18. **無障礙與語言**：未規定。僅有 `lang="zh-Hant"` 與繁體中文介面（錯誤 message 為繁中）。
19. **代註冊的「初始密碼僅顯示一次」呈現方式**（複製、列印、關閉前警示）未規定。
20. **證明文件預覽**：Story 2.7 寫「證明文件預覽」，檔案為 JPG／PNG／PDF，需經需登入端點讀取（`GET /category-applications/{id}/certificate`）；PDF 預覽方式（內嵌或另開）未規定。
21. **角色切換 demo 流程**：三條 Demo 流程需在同一瀏覽器切換會員／員工身分（Chrome 與 Edge 各跑一次）；是否需要「快速切換示範帳號」的 dev 輔助，來源未提（README 已列示範帳密）。
22. **meta**：epics 無「教練」註冊或查詢會員的畫面；教練在系統內只有課表、名單、點名三個功能。

---

## 11. 來源索引

- `_bmad-output/planning-artifacts/epics.md`：Requirements Inventory（第 24～139 行）、FR Coverage Map（140～187）、Epic List（189～236）、Story 1.1～10.4（238～3003）。
- `_bmad-output/planning-artifacts/prds/prd-sports-center_SE-2026-10-30/prd.md`：§1.3 使用者類型、§1.4 系統邊界、§3 商業規則（舊編號）、§4.2 FR 1.2／1.3／1.7（權限表）／1.9／3.7／6.4／6.5、§6 NFR、§8.3 不在範圍。
- `.../addendum.md`：使用案例圖原始碼（UC-01～UC-37 與參與者）、與參考作品 B 的格式對照、建議技術。
- `_bmad-output/planning-artifacts/architecture/architecture-sports-center_SE-2026-11-01/ARCHITECTURE-SPINE.md`：AD-4（Clock 與 dev 路由）、AD-5（排程）、AD-10（認證）、AD-12（API 格式）、AD-15（檢查順序）、Consistency Conventions、技術版本、容器與環境、Deferred（前端元件庫未定）。
- `sports-center/frontend/package.json`、`src/**`、`sports-center/backend/app/platform/permissions.py`、`auth.py`、`README.md`（示範帳密）。
