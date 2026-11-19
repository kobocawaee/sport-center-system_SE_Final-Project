---
status: final
stepsCompleted: ['step-01-validate-prerequisites', 'step-02-design-epics', 'step-03-create-stories']
scope: 全系統（FR 1.1～6.5，共 44 項功能、34 個 Use Case）
inputDocuments:
  - docs/A-軟體專案管理規劃文件-運動中心整合管理系統目錄頁碼修正.docx
  - docs/B-軟體需求分析文件-運動中心整合管理系統.docx
  - docs/C-軟體設計文件.docx
  - docs/D-物件設計文件.docx
---

# 運動中心整合管理系統（sports-center_SE）— Epic 與 Story 拆解

## Overview

本文件依 (a) 軟體專案管理規劃文件、(b) 軟體需求分析文件、(c) 軟體設計文件、(d) 物件設計文件（四份 .docx，位於 `docs/`），拆成可實作的 Epic 與 Story，範圍涵蓋 (b) 的全部 44 項功能需求。需求與規則**只以 (a)(b)(c)(d) 為準**；本文件不參照 (a)～(d) 以外的其他規劃文件。

- (a)(b)(c)(d) 沒有 UX 設計文件，故無 UX-DR 區段。
- 命名：沿用 (b) 的「FR 1.1」「NFR-1」「R1」編號，不另編流水號。**規則編號以 (b) 第貳、二節 R1～R16 為準**（R1 場地時段衝突、R2 身分別計價、R3 計次卡與月票、R4 即時人數上限、R5 候補遞補、R6 取消退費、R7 違規停權、R8 名額限制（並行）、R9 預約窗口、R10 每日預約上限、R11 身分別折扣適用範圍、R12 月票使用、R13 單次票與月票退費、R14 人數上限適用場地、R15 閉館自動離場、R16 繳費期限）。
- 架構決策編號沿用 (c) 第陸章 AD-1～AD-15（無 AD-13）；本文件的 AR-1～AR-16 是把 (c)(d) 的決定整理成可驗收的條目。
- 場地預約狀態以 (b)(c) 為準：`pending_payment`／`confirmed`／`in_use`（使用中）／`completed`（已完成）／`no_show`／`cancelled`；取消原因 `payment_timeout`／`member_cancelled`／`staff_cancelled`／`venue_closed`。
- 與 (a)(b)(c)(d) 不一致時，一律以文件為準，並回頭修正本文件。

## Requirements Inventory

### Functional Requirements（44 項）

**1.0 會員與身分管理**
- FR 1.1 會員註冊：訪客自行註冊，工作人員可代註冊（產生初始密碼，會員登入後可自行修改）；必填姓名、生日、電話、Email、密碼；Email 不可重複；密碼符合 NFR-3；註冊後產生會員編號，身分別預設「一般」。
- FR 1.2 登入與登出：會員以 Email、員工以員工帳號登入；錯誤訊息不透露是哪一項錯；停用的員工帳號不可登入；登入後只顯示可用功能。
- FR 1.3 個人資料與會員 QR code：會員可改電話、Email、密碼（姓名與生日只能由工作人員改，FR 1.8）；QR code 內容為會員編號；顯示身分別與申請狀態；另顯示違規點數與停權結束日（Story 7.4 補上）。
- FR 1.4 身分別申請：選一種身分別、上傳證明（JPG／PNG／PDF，≤5 MB）；狀態「審核中」，審核前計價不變；同時只能有一筆審核中；可申請變更（R11）。
- FR 1.5 身分別審核：工作人員檢視申請與文件，通過（立即生效、已付款交易不重算）或駁回（須填原因）；記錄審核員工與時間（NFR-9）。
- FR 1.6 員工帳號管理：系統管理員新增、查詢、修改、停用員工；單一角色；不可刪除；停用立即失效；至少保留一個啟用中的系統管理員。
- FR 1.7 角色權限控管：伺服器端依 FR 1.7 權限表檢查每次操作（NFR-5）；未授權拒絕且不回資料。
- FR 1.8 會員資料維護：工作人員依會員編號／姓名／電話查詢；查詢結果顯示基本資料、身分別與狀態為有效的會員票券（有效票券於 Story 5.10 加入；違規點數與停權結束日於 Story 7.4 加入）；可改姓名、生日、電話、重設密碼；會員資料不能刪除。
- FR 1.9 查看站內通知：事件發生時對會員送出站內通知（課程：候補遞補含繳費期限、遞補逾期取消、候補截止取消、課程場次停課；場地：場地維修中或停用取消預約（通知內文寫明原因）；違規：記點、停權開始）；通知列表依時間排序；通知與業務同交易；只有站內通知。

**2.0 場地預約**
- FR 2.1 維護場地：系統管理員新增、查詢、修改、停用場地；非「開放」場地不可預約／入場；改為維修中或停用時，系統列出未來的待繳費與已確認預約並要求確認，確認後自動取消（原因 `venue_closed`）、已確認者全額退款（不受 R6 限制）、通知會員且不記違規點數（FR 2.8）。
- FR 2.2 價格規則與身分別折扣維護：營運主管設定場地×時段類型×每小時價格×生效日；折扣預設 長者 0.5／身障 0.5／在地居民 0.8／一般 1.0；時段類型（週六日＝假日、其餘＝平日，國定假日不適用假日費率）；實付金額先加總後四捨五入一次（R2、R11）。
- FR 2.3 查詢場地空檔：依場地類型與使用日查時段狀態（可預約／已被預約／不開放）與該會員實付金額；窗口外不可選（R2、R9、R11）。
- FR 2.4 預約場地：依序檢查 場地開放 → 營業時間內 → 會員不在停權期間（R7）→ R9 窗口 → 時段未開始 → R1 不重疊 → R10 每日上限；成功為「待繳費」並顯示實付金額與繳費期限（R16）；付款後「已確認」；並行只有一人成功（R8）。
- FR 2.5 待繳費逾時取消：排程取消逾期待繳費預約，原因 `payment_timeout`，立即釋出時段，不記違規點數（R16）。
- FR 2.6 場地點交：工作人員以 QR／會員編號找出當日已確認預約，開始前 15 分鐘至開始後 15 分鐘可點交（兩端都算，例如 19:00 開始為 18:45:00～19:15:00），改為「使用中」（`in_use`），到了結束時間由系統排程改為「已完成」（`completed`）；無可點交者顯示「查無可點交的場地預約」。
- FR 2.7 查詢場地預約紀錄：列出場地、使用日、時段、實付金額、狀態；待繳費者顯示繳費期限與「前往付款」。
- FR 2.8 場地停用時取消既有場地預約：系統管理員將場地改為維修中或停用時，先列出所有未來的待繳費與已確認預約並要求確認；確認後改為已取消（原因 `venue_closed`）；已確認者全額退款（不受 R6 限制），待繳費者不退款；通知每位受影響會員；不記違規點數。

**3.0 票券與入場**
- FR 3.1 票種維護：營運主管新增、查詢、修改、下架票種（單次票／計次卡／月票）；下架不影響已售出；改價不影響已售出。
- FR 3.2 線上購買會員票券：實付金額＝票種價格×身分別折扣（R11）；付款成功才建立會員票券；到期日＝啟用日＋有效天數−1；剩餘次數依票種類型。
- FR 3.3 櫃台售票：工作人員找到會員後代購，櫃台現場付款，記錄經手員工；實付金額同 FR 3.2。
- FR 3.4 刷卡入場：只採用適用該場地、有效（含到期日當天）、有剩餘次數的票；多張依 月票 → 到期日最早計次卡 → 單次票；檢查容量依 R4、R14；依序檢查 找得到會員 → 場地開放且在開放時間內 → 不在場內 → 容量 → 票券；計次卡／單次票入場扣 1 次，月票不扣（R12）；明確拒絕原因；差 1 人容量並行不超額（R8）。
- FR 3.5 刷卡離場：填離場時間、人數減 1；單次票與計次卡每次可用 1 小時，依實際時數計算（不滿 1 小時以 1 小時計），入場已扣 1 次，每多 1 小時再扣 1 次，月票不扣；次數不足時扣到 0 並顯示還差幾小時，由工作人員現場補票（FR 3.3），不影響離場；無在場紀錄顯示「查無在場紀錄」；不退次數。
- FR 3.6 閉館自動離場：閉館時間到時補登離場時間（＝閉館時間），並依實際時數扣次，次數不足時只扣到 0、不追繳；在場人數歸零（R15）。
- FR 3.7 即時在場人數查詢：訪客可看；「在場人數／容量」；10 秒內更新。
- FR 3.8 查詢會員票券與入場紀錄：列票種、剩餘次數（月票「不限」）、啟用日、到期日、狀態（讀取時判定失效）；最近入場紀錄（場地、入場時間、離場時間）。

**4.0 團體課程與候補**
- FR 4.1 課程維護：營運主管新增、查詢、修改、下架課程；必填名稱、教練、教室、名額、價格、說明；名額不可超過教室容量；教練須為啟用中的教練角色；教室須為課程制場地；改教練或教室時未來場次一併更新，與其他場次衝突則整筆拒絕並列出；下架後不能報名，已排定場次不受影響。
- FR 4.2 課程場次排定與停課：同一教室、同一教練的場次不可重疊（頭尾相接不算）；場次須落在教室開閉館時間內；停課時所有有效報名改為已取消，已報名者全額退款，候補與待繳費者不需退款，並通知受影響會員（R1）。
- FR 4.3 瀏覽與報名課程：停權中不能報名；同一場次只能有一筆有效報名；實付金額＝課程價格×身分別折扣（R11）；只有課程未下架、狀態開課且尚未開始的場次可報名；付款成功的同一動作中確認名額並建立「已報名」，額滿則付款不成立、不產生付款紀錄並詢問是否加入候補；100 人搶最後名額只有 1 人成功（R8、NFR-1）。
- FR 4.4 額滿候補與候補截止：候補不需先付款，順位依加入時間；距開始 2 小時以內（含剛好 2 小時）不開放加入候補；候補截止時仍為候補者自動改為已取消並通知（R5）。
- FR 4.5 取消報名：開始前可取消；已報名者開始 24 小時前（含剛好 24 小時）取消全額退款，之後不退款（R6）；取消候補或待繳費不退款，其餘候補順位前移；取消已報名或待繳費後依 R5 觸發遞補。
- FR 4.6 候補自動遞補：距開始超過 2 小時才遞補；候補第 1 位改為待繳費並保留名額，期限為遞補後 24 小時且不晚於開始時間（R16）；金額依遞補當下身分別折扣；付款成功改為已報名；逾期改為已取消（不記點）並由下一位遞補；遞補時停權者改為已取消並跳過；遞補後通知會員；多個名額釋出時逐一遞補，不重複遞補同一人。
- FR 4.7 教練課表與報名名單：教練只看到自己授課的場次；名單顯示已報名人數、名額與候補人數。
- FR 4.8 課程點名：場次當天、開始前 30 分鐘至當日結束可點名；標缺席觸發記點（FR 6.1）；當日結束前可修改，缺席改出席時撤銷對應違規紀錄；當日結束仍未點名者維持已報名、不記點。
- FR 4.9 查詢報名紀錄：列出課程、場次時間與狀態；候補者顯示目前順位；待繳費者顯示繳費期限與「前往付款」。

**5.0 付款與退費**
- FR 5.1 模擬付款：畫面顯示來源／項目／金額，選「付款成功」或「付款失敗」；成功建付款紀錄並更新來源，失敗不建立；同一來源不可重複付款成功。
- FR 5.2 付款紀錄查詢：會員看本人（指定其他會員時回 403），工作人員／營運主管依會員、日期、來源類型查全部；紀錄不可修改刪除（NFR-7）。
- FR 5.3 取消場地預約與退費：會員取消自己的預約，工作人員可代取消；待繳費取消不退款並釋出時段；已確認者在使用日前一天結束前（23:59:59 以前）取消全額退款，使用日當天可取消但不退款（R6）；只有使用開始前可取消；代取消且有退款時記錄經手員工。
- FR 5.4 會員票券退費：僅狀態為有效的票券可退費；計次卡退款＝原付款金額×剩餘次數÷總次數×(1−手續費比例)，四捨五入到整數元，手續費預設 10%（R3）；單次票與月票曾入場不退、未曾入場全額退（R13）；退費後票券狀態為已退費；代辦時記錄經手員工。
- FR 5.5 退款紀錄：退款以新增「退款」類型的付款紀錄完成，來源與付款方式同原付款；同一來源退款合計不超過付款合計；退款立即完成（模擬）。

**6.0 違規管理與營運儀表板**
- FR 6.1 未到場判定與記點：場地預約過了可點交時間（開始後 15 分鐘）仍為已確認，由排程改為未到場並建立違規紀錄；報名被標缺席時建立違規紀錄；每筆記錄時間、原因與來源並送出站內通知；同一來源同時只能有一筆未撤銷違規紀錄。
- FR 6.2 自動停權：違規點數達 3 點自動停權 30 天；停權期間不能預約、報名，但可刷卡入場並可取消既有預約或報名；點數只計停權開始後的違規，停權開始時歸零；停權期間再記點照常建立但不延長；停權依結束日判定、期滿自動解除；停權前已建立的預約與報名維持有效；開始時通知並含結束日（R7）。
- FR 6.3 違規紀錄查詢與撤銷：會員查看自己的違規紀錄；申訴成立時由工作人員或營運主管撤銷，須填原因並記錄員工；撤銷後重算點數，若被撤銷者計入目前停權的門檻點數則立即取消停權；教練更正點名（缺席改出席）時自動撤銷，原因「點名更正」、操作者為該教練。
- FR 6.4 檢視營運儀表板：營運主管看各入場制場地即時在場人數與容量；可選統計期間（預設本月）；顯示預約制場地使用率、入場制場地入場人次與尖峰在場人數、各課程滿班率、三種服務各自營收與總營收（營收＝付款−退款）；統計須與明細一致。
- FR 6.5 規則參數設定：營運主管可調整計次卡手續費比例、候補截止、取消退費期限、停權門檻點數與天數、預約窗口天數、每日預約上限、繳費期限；身分別折扣不在此調整（見 FR 2.2）；比例介於 0 到 1、天數／小時／點數為大於 0 的整數，否則拒絕；修改只影響之後的交易；每次修改記錄修改人、時間與前後值（NFR-9）。

### Business Rules

| 規則 | 內容 |
| --- | --- |
| R1 | 場地時段衝突：同一場地中待繳費、已確認、使用中、已完成的預約不可重疊；頭尾相接不算衝突 |
| R2 | 身分別計價：長者、身障 5 折，在地居民 8 折；平日、假日分開定價 |
| R3 | 計次卡與月票：入場扣 1 次，每次可用 1 小時，超過時離場依時數再扣；用完或過期不可入場；計次卡未用次數按比例退費、扣 10% 手續費 |
| R4 | 即時人數上限：在場人數達上限拒絕入場；離場釋出名額 |
| R5 | 課程候補遞補：額滿進候補不需先付款；有人取消時候補第 1 位自動遞補並通知，保留名額 24 小時（不晚於開課），逾期由下一位遞補；開課前 2 小時停止遞補 |
| R6 | 取消退費：場地預約前 1 天全退、當天不退；課程開課 24 小時前全退 |
| R7 | 違規停權：預約或課程未到一次記 1 點；累積 3 點停權 30 天（停權期間不能預約與報名，但可刷票入場） |
| R8 | 名額限制：100 人同時搶最後 1 個場地時段或課程名額，只有 1 人成功 |
| R9 | 預約窗口：可預約今天（第 0 天）至第 14 天，共 15 個使用日；1 小時為單位，可一次預約同一場地多個連續時段 |
| R10 | 每日預約上限：同會員、同使用日、同場地類型的待繳費、已確認、使用中、已完成預約合計最多 2 小時 |
| R11 | 身分別折扣適用範圍：R2 的折扣同樣適用於會員票券與報名；每位會員同時只有一個有效身分別，折扣不疊加 |
| R12 | 月票使用：有效期間內不限次數與時數，入場不扣次；到期日當天仍可入場 |
| R13 | 單次票與月票退費：一經入場即不退費；未曾入場者全額退 |
| R14 | 人數上限適用場地：R4 同樣適用泳池；健身房與泳池各自依場地容量判斷 |
| R15 | 閉館自動離場：閉館時間到，未離場的入場紀錄補登離場時間（＝閉館時間），依實際時數扣次，在場人數歸零 |
| R16 | 繳費期限：待繳費的場地預約為送出後 24 小時且不晚於使用開始時間；課程遞補後 24 小時且不晚於場次開始時間；剛好到期視為逾期，自動取消並釋出 |

### Non-Functional Requirements

- NFR-1 並行正確性：場地預約同時段、入場人數只差 1 人容量，100 個並行請求只有 1 個成功，失敗者不被扣款（適用場地預約、課程場次名額、入場人數只差 1 人就達容量三處）。
- NFR-2 效能：300 人同時使用時，95% 的請求在極短時間內回應；以 hey 工具做負載測試。
- NFR-3 密碼：≥8 碼、含英文與數字，不得明文儲存。
- NFR-4 相容性：最新版 Chrome 與 Edge 桌面版；會員 QR code 頁面須能在手機版 Chrome 正常顯示（手動驗證）。
- NFR-5 權限：所有檢查在伺服器端；會員只能存取自己的資料。
- NFR-7 付款紀錄只能新增，不可修改或刪除；退款以新增退款紀錄完成，同一來源退款合計不超過付款合計。
- NFR-8 時間：所有日期時間以台北時間（UTC+8）為準。
- NFR-9 可稽核性：身分別審核、櫃台售票、代辦退費、違規紀錄撤銷、規則參數修改都記錄經手人員與時間（`reviewer_id`／`reviewed_at`、`payment.staff_id`、`revoked_by`、`changed_by`）。
- NFR-10 可測試性：測試環境可模擬系統時間；規則參數集中管理。

### Additional Requirements（來自 (c) 軟體設計文件與 (d) 物件設計文件）

- AR-1（AD-1）模組擁有資料，跨模組只走公開 Service；依賴無環。
- AR-2（AD-2）一個請求一個交易，副作用同交易；跨模組呼叫的 Service 第一參數為 `uow`；Router 與 Repository 不得 commit。
- AR-3（AD-3）並行由 DB 保證：`reservation` EXCLUDE 約束（`btree_gist`，納入 `pending_payment`／`confirmed`／`in_use`／`completed`）；鎖會員列後統計 R10；鎖 venue 列後計在場人數；鎖 `member_ticket` 列後扣次；`payment` partial unique index；刷卡離場加扣次數時同樣鎖 `member_ticket` 列；固定鎖順序 member → venue → 來源列 → payment。
- AR-4（AD-4）時間只經 Clock（`Asia/Taipei`）；`/api/dev/clock`、`/api/dev/scheduler/tick` 三層關閉機制；`APP_ENV` 缺省 `production`；dev 路由開啟時單一 worker；必有測試以 production 啟動斷言 `/api/dev/*` 為 404、`ENABLE_DEV_TOOLS=true` 時啟動失敗。
- AR-5（AD-5）排程為 tick 模型 `run_due_jobs(now)`，job 冪等、`FOR UPDATE SKIP LOCKED`、advisory lock；APScheduler 每 30 秒呼叫；預約建立前惰性取消逾期待繳費。job 清單：`expire_pending_reservations`、`complete_finished_reservations`、`auto_exit_at_closing`、`mark_no_show`、`expire_pending_enrollments`、`cancel_waitlist_at_cutoff`）。
- AR-6（AD-6）單一 Payment 帳本，來源以 `PayableSource` 協定註冊；`pay` 要求 `Idempotency-Key`；`payment` 以 trigger 拒絕 UPDATE／DELETE；付款失敗不寫任何列；會員票券在 `apply_paid` 才建立。
- AR-7（AD-7）唯一計價入口 `domain/pricing.py`；金額整數、折扣 `NUMERIC(3,2)`；價格規則取「使用日已生效最晚」，折扣取「建立交易當天已生效最晚」；`amount_payable` 寫入交易列。
- AR-8（AD-8）派生值不落欄位：在場人數 `access.occupancy`、票券失效 `member_ticket_effective` view。
- AR-9（AD-9）規則參數集中於 `rule_parameter`，經 `RuleParams.get` 讀取；預設值由 migration 植入；修改須檢查範圍並同交易寫 `rule_parameter_log`（FR 6.5）。
- AR-10（AD-10）會員／員工分表、HttpOnly cookie token、每請求重查帳號狀態、argon2；權限表只在 `platform/permissions.py`；本人資料檢查在 Service；CLI `create-admin`、`seed-demo`；只有員工有帳號狀態（`staff.status`）。
- AR-11（AD-11）`Notifier` 協定與業務變更同交易；NFR-9 不另設稽核表，由各表的經手人員欄位對應。
- AR-12（AD-12）REST `/api/v1`；OpenAPI 為契約唯一來源，前端型別由其產生；錯誤格式 `{"error":{"code","message","details"}}`；狀態碼 400／401／403／404／409／422；列舉值英文 snake_case，中文僅在前端字典；時間帶 `+08:00`。
- AR-13（AD-14）schema 只經 Alembic（含 extension、EXCLUDE、trigger、partial index、預設參數）；狀態以 CHECK 限制；測試連真 PostgreSQL（`sports_test`），不用 SQLite；並行測試用多執行緒、獨立連線。
- AR-14（AD-15）預約規則檢查為依 FR 2.4 順序的 check 清單（含 R7 停權檢查）；各表欄位依 (b) 實體關聯圖一次到位（含 `cancel_reason` 的 `venue_closed`）。
- AR-15 技術棧：PostgreSQL 18.6、Python ≥3.12、FastAPI、SQLAlchemy 2.1＋Alembic、psycopg 3、APScheduler 3.x、argon2-cffi、pytest；React 19＋Vite＋React Router＋TanStack Query、Node 24 LTS；docker compose（postgres[dev,test]＋api＋web）。**無 starter template**；Epic 1 自行建骨架。
- AR-16 慣例：主鍵 `BIGINT IDENTITY`、對外識別碼 `member_no`（`M`＋6 位數字）；欄位 `*_at`／`*_date`／`amount_*`；`venue_type` 存入前正規化；證明文件存 `storage/certificates/`、UUID 檔名、只經需登入端點讀取；JSON 結構化日誌；測試分 `unit`／`integration`／`concurrency` 並以 `R<n>` 標記。

### UX Design Requirements

無（沒有 UX 設計文件）。

### FR Coverage Map

FR 1.1: Epic 2 - 會員註冊（含工作人員代註冊）
FR 1.2: Epic 2 - 登入／登出（會員、員工分端點）
FR 1.3: Epic 2 - 個人資料與會員 QR code
FR 1.4: Epic 2 - 身分別申請與證明文件上傳
FR 1.5: Epic 2 - 身分別審核
FR 1.6: Epic 2 - 員工帳號管理
FR 1.7: Epic 1（權限表與 `require()` 骨架）＋Epic 2（逐項驗證）
FR 1.8: Epic 2 - 會員資料維護
FR 2.1: Epic 4 - 維護場地（Epic 5 的入場制場地依賴）
FR 2.2: Epic 4 - 價格規則與身分別折扣
FR 2.3: Epic 4 - 查詢場地空檔
FR 2.4: Epic 4 - 預約場地
FR 2.5: Epic 4 - 待繳費逾時取消
FR 2.6: Epic 4 - 場地點交
FR 2.7: Epic 4 - 查詢場地預約紀錄
FR 3.1: Epic 5 - 票種維護
FR 3.2: Epic 5 - 線上購買會員票券
FR 3.3: Epic 5 - 櫃台售票
FR 3.4: Epic 5 - 刷卡入場
FR 3.5: Epic 5 - 刷卡離場
FR 3.6: Epic 5 - 閉館自動離場
FR 3.7: Epic 5 - 即時在場人數查詢
FR 3.8: Epic 5 - 查詢會員票券與入場紀錄
FR 5.1: Epic 3 - 模擬付款（核心、冪等、PayableSource）
FR 5.2: Epic 3 - 付款紀錄查詢
FR 1.9: Epic 2 - 站內通知（Story 2.9；各事件的送出由觸發它的 Story 負責）
FR 2.8: Epic 6 - 場地停用時取消既有場地預約
FR 4.1: Epic 8 - 課程維護
FR 4.2: Epic 8 - 課程場次排定與停課
FR 4.3: Epic 8 - 瀏覽與報名課程
FR 4.4: Epic 8 - 額滿候補與候補截止
FR 4.5: Epic 8 - 取消報名
FR 4.6: Epic 8 - 候補自動遞補
FR 4.7: Epic 8 - 教練課表與報名名單
FR 4.8: Epic 8 - 課程點名
FR 4.9: Epic 8 - 查詢報名紀錄
FR 5.3: Epic 6 - 取消場地預約與退費
FR 5.4: Epic 6 - 會員票券退費
FR 5.5: Epic 6 - 退款紀錄
FR 6.1: Epic 7 - 未到場判定與記點
FR 6.2: Epic 7 - 自動停權
FR 6.3: Epic 7 - 違規紀錄查詢與撤銷
FR 6.4: Epic 9 - 檢視營運儀表板
FR 6.5: Epic 9 - 規則參數設定

橫切需求歸屬：NFR-1／R8 → Epic 4、5、8 各一張並行 story；NFR-2 → Epic 10（負載測試）；NFR-3 → Epic 2；NFR-5 → Epic 1＋各 Epic 的權限 AC；NFR-7 → Epic 3（trigger 在 Epic 1 migration）、Epic 6（退款合計）；NFR-8、10 → Epic 1；NFR-9 → 使用經手人員欄位的 Story 2.7、5.4、6.2、6.3、7.3、9.2；NFR-4 → Epic 1（前端骨架）＋Epic 10（手動驗收）。

## Epic List

### Epic 1: 專案骨架與共用基礎
開發團隊能以 `docker compose up` 啟動 postgres、api、web，並有 migration、Clock、排程 tick、認證／權限、規則參數、API 錯誤格式、OpenAPI 型別產生與 CLI，其餘 Epic 在此之上平行開發。
**FRs covered:** FR 1.7（骨架）；NFR-4（骨架）、5、8、10；AR-1～AR-16

### Epic 2: 會員與身分管理（identity）
訪客能註冊、登入、取得 QR code 並申請身分別；工作人員能審核身分別與維護會員；系統管理員能管理員工帳號與角色；會員端有符合 UX 定稿的版型（member 主題與會員殼），既有會員頁面統一改用 shadcn（Story 2.10）。
**FRs covered:** FR 1.1～1.9　**NFR:** 3、4（會員端版型）、5、9（身分別審核）

### Epic 3: 模擬付款與付款紀錄（payments）
任何服務（場地預約、會員票券、課程報名）都能經同一個模擬付款流程完成付款、防止重複付款，並查詢不可竄改的付款紀錄。
**FRs covered:** FR 5.1、5.2　**NFR:** 7　**依賴：** Epic 1、2

### Epic 4: 場地預約（booking）
系統管理員與營運主管能維護場地與價格；會員能查空檔、依身分別折扣預約場地並付款，逾時自動釋出；工作人員能完成場地點交；100 人搶同一時段只有 1 人成功。
**FRs covered:** FR 2.1～2.7　**規則：** R1、R2、R8、R9、R10、R11、R16　**依賴：** Epic 1、2、3

### Epic 5: 票券與入場（access）
營運主管能維護票種；會員或工作人員能購買票券；工作人員能刷卡入場／離場並控管人數；閉館自動離場；任何人能看即時在場人數；容量只差 1 人時並行不超額。
**FRs covered:** FR 3.1～3.8　**規則：** R3（扣次與到期）、R4、R8、R11、R12、R14、R15　**依賴：** Epic 1、2、3，以及 Story 4.1（維護場地）

### Epic 6: 取消與退費（refunds）
會員或工作人員能取消場地預約、申請會員票券退費，系統依規則算出退款並以不可改寫的退款紀錄保存；場地停用時自動取消受影響預約並全額退款。
**FRs covered:** FR 5.3、5.4、5.5、2.8　**規則：** R3（計次卡退費）、R6、R13　**NFR:** 7、9　**依賴：** Epic 2、3、4、5

### Epic 7: 違規與停權（compliance）
場地預約未到場與課程缺席自動記點，累積達門檻自動停權；會員看得到自己的違規紀錄與停權結束日，員工能在申訴成立時撤銷。
**FRs covered:** FR 6.1、6.2、6.3　**規則：** R7、R16（逾時不記點）　**NFR:** 9　**依賴：** Epic 2、4

### Epic 8: 團體課程與候補（courses）
營運主管能維護課程與場次；會員能報名、額滿時候補、取消與查詢；系統自動遞補並限時付款；教練能查名單與點名；100 人搶最後名額只有 1 人成功。
**FRs covered:** FR 4.1～4.9　**規則：** R1、R5、R6、R8、R11、R16　**依賴：** Epic 2、3、4（讀 venue）、6、7

### Epic 9: 營運儀表板與規則參數（reporting／platform）
營運主管能看即時在場人數、場地使用率、滿班率與營收，並在範圍檢查與修改紀錄保護下調整規則參數。
**FRs covered:** FR 6.4、6.5　**NFR:** 9　**依賴：** Epic 1～8

### Epic 10: 整體驗收與規則覆蓋
團隊能在畫面上走完主要 Demo 流程，並有 R1～R16 每條規則的自動化測試對照表與瀏覽器相容性、效能驗收。
**FRs covered:** 無新增 FR；驗收 NFR-1、2、4 與 R1～R16　**依賴：** Epic 1～9

> **Story 撰寫約定（全文適用）**
> - 每張 Story 標頭的「對應」列出 FR、規則（R）、架構決策（AD）、NFR；「分工」寫明後端／前端各做什麼，兩邊以 OpenAPI 契約（AD-12）為界，可平行開發。
> - 固定測試時間 `NOW = 2026-11-05（週四）10:00 +08:00`，除非另有說明。11-07 為週六、11-08 為週日。
> - 例示價格：羽球場A 平日 200／假日 400；折扣 一般 1.0／長者 0.5／身障 0.5／在地居民 0.8。
> - 資料表只在第一個需要它的 Story 建立（Alembic revision 隨 Story 增加）；各表欄位依 (b) 第參、五節「實體關聯圖」一次到位（AD-15）。
> - 前端新增會員頁面的 Story（Epic 3 起），須把入口加進會員殼（`frontend/src/features/member/MemberShell.tsx`）；新增員工頁面則加進 `StaffShell.tsx`。
> - 所有「測試」皆指自動化測試，落在 `tests/unit`、`tests/integration` 或 `tests/concurrency`，並以 `R<n>` 標記對應規則。

## Epic 1: 專案骨架與共用基礎

開發團隊能以 `docker compose up` 啟動 postgres、api、web，並有 migration、Clock、排程 tick、認證／權限、規則參數、API 錯誤格式、OpenAPI 型別產生與 CLI，其餘 Epic 在此之上平行開發。

### Story 1.1: docker compose 三容器與前後端空殼

As a 開發組員,
I want 一行指令啟動 postgres、api、web 並能互相連線,
So that 四個人的本機環境一致，不會因環境差異耽誤開發。

**對應：** AR-15、AR-16｜AD-14｜NFR-4（骨架）
**分工：** 後端：FastAPI 專案（`backend/app/main.py`、`platform/settings.py`、`platform/db.py`）、`GET /api/v1/health`、JSON 結構化日誌（含 `request_id`、`principal`、`now`）。前端：Vite＋React＋TypeScript＋React Router＋TanStack Query 空殼，dev proxy 把 `/api` 轉給 api（同源，不開 CORS）。環境（誰有空誰做）：`docker-compose.yml`（postgres 18 含 `sports_dev`、`sports_test` 兩個資料庫＋api＋web）、`.env.example`、README 啟動說明。

**Acceptance Criteria:**

**Given** 全新 clone 且只有 Docker
**When** 執行 `docker compose up`
**Then** postgres、api、web 三個容器皆正常運行
**And** 瀏覽器開啟 web 首頁，經 proxy 呼叫 `GET /api/v1/health` 得到 `{"status":"ok"}` 與 DB 連線成功

**Given** postgres 容器首次啟動
**When** 檢查資料庫清單
**Then** `sports_dev` 與 `sports_test` 都存在

**Given** `Settings` 從環境變數載入
**When** 未設定 `APP_ENV`
**Then** `Settings.app_env == "production"`（安全預設）
**And** `APP_ENV` 只接受 `dev|test|demo|production`，其他值啟動失敗

**Given** 任一 API 請求
**When** 查看 stdout
**Then** 每行是 JSON，含 `request_id`、`now`
**And** 密碼與 token 不出現在日誌中（以登入請求驗證，測試於 Story 2.2 補）

**Given** 前端以 Chrome 或 Edge 桌面版開啟首頁
**When** 縮到手機寬度（DevTools 手機模擬）
**Then** 版面不破（NFR-4 骨架，正式驗收在 Story 10.4）

### Story 1.2: Alembic 基線與資料庫約束

As a 後端組員,
I want schema 只由 Alembic migration 產生並有測試資料庫夾具,
So that 每個人的資料庫結構一致，並行與約束測試打的是真 PostgreSQL。

**對應：** AR-3、AR-13｜AD-14、AD-9｜NFR-10
**分工：** 後端：Alembic 設定；revision `0001`：`CREATE EXTENSION btree_gist`、`rule_parameter`、規則參數預設值（`rule_parameter_log` 於 Story 9.2 建立）；pytest `conftest`（測試 session 開始時對 `sports_test` 跑 `alembic upgrade head`，每個測試隔離）；多執行緒測試用的「各自獨立連線」工廠。前端：無。

**Acceptance Criteria:**

**Given** 空的 `sports_test`
**When** 執行 `alembic upgrade head`，再 `downgrade base`，再 `upgrade head`
**Then** 三次皆成功，無殘留物件

**Given** migration 完成
**When** 查詢 `pg_extension`
**Then** 有 `btree_gist`

**Given** `rule_parameter` 預設資料
**When** 讀取所有 key
**Then** 至少包含：預約窗口 14 天、每日預約上限 2 小時、繳費期限 24 小時、點交前後 15 分鐘、手續費比例 10%、停權門檻 3 點、停權天數 30、取消退費期限（場地預約：使用日前 1 天；課程：開始前 24 小時）、候補截止 2 小時
**And** 值與型別與 (b) 第貳、二節商業規則及 (c) AD-9 一致

**Given** 專案程式碼
**When** 搜尋 `create_all` 與 `sqlite`
**Then** 無任何出現（AD-14；以一個測試 grep 原始碼斷言）

**Given** 測試夾具
**When** 兩個測試各自寫入資料
**Then** 彼此看不到對方資料（隔離）
**And** 夾具可產生 N 條獨立連線供並行測試使用

### Story 1.3: API 錯誤格式與 OpenAPI 型別產生

As a 前端組員,
I want 所有錯誤長得一樣、型別由 OpenAPI 自動產生,
So that 我不用手寫 API 型別，也能依錯誤碼而不是文字做分支。

**對應：** AR-12｜AD-12
**分工：** 後端：`platform/errors.py`（`DomainError(code, details)`）、全域 exception handler、各模組 `errors.py` 慣例、狀態碼對照（400／401／403／404／409／422）；FastAPI 驗證錯誤也轉成同格式（400）。前端：`npm run gen:api` 從 `/openapi.json` 產生 `frontend/src/api/` 型別與 client；`shared/` 的錯誤處理（依 `code` 分支）與狀態值→中文字典骨架。

**Acceptance Criteria:**

**Given** 一個測試路由丟出 `DomainError("RESERVATION_OVERLAP", {...})` 且對應 409
**When** 呼叫它
**Then** 回應為 `{"error":{"code":"RESERVATION_OVERLAP","message":"<繁中>","details":{...}}}`，HTTP 409

**Given** 請求缺必填欄位
**When** 呼叫
**Then** HTTP 400，格式同上，`code` 為 `VALIDATION_ERROR`，`details` 列出欄位

**Given** 未登入呼叫需登入路由、已登入但角色不符、查他人資源
**When** 呼叫
**Then** 分別回 401、403、404
**And** 回應不含任何資源資料

**Given** 後端回傳日期時間
**When** 檢查 JSON
**Then** 時間為 ISO 8601 帶 `+08:00`，純日期為 `YYYY-MM-DD`

**Given** 後端 API 有變
**When** 前端執行 `npm run gen:api`
**Then** `frontend/src/api/` 型別更新且 `tsc --noEmit` 通過
**And** 檢查腳本在型別過期時失敗（以重新產生後 `git diff --exit-code` 偵測）

**Given** 前端收到 `error.code`
**When** 以字典顯示
**Then** 未知 `code` 顯示通用訊息而不崩潰；程式中不比對 `message` 字串

### Story 1.4: Clock 與 dev 路由

As a 開發組員,
I want 時間只經一個 Clock、並能在非正式環境快轉時間,
So that 時間觸發的規則能以固定時間測試，展示時也能快轉。

**對應：** NFR-8、NFR-10｜AD-4｜R15、R16（可測試性基礎；R5、R7 沿用）
**分工：** 後端：`platform/clock.py`（`Clock` 協定、`SystemClock`、`OffsetClock`、`FixedClock` 供測試）、`taipei_date(dt)`；`dev_router`（`POST /api/dev/clock` 的 `set|advance|reset`）依三層機制條件註冊；`Settings` 驗證器；單 worker 啟動檢查。前端：demo 用時間控制小面板（僅 dev tools 啟用時顯示）。

**Acceptance Criteria:**

**Given** `FixedClock(2026-11-05T10:00+08:00)`
**When** 呼叫 `Clock.now()`
**Then** 回傳 aware datetime，時區為 `Asia/Taipei`

**Given** UTC 2026-11-04T16:30
**When** 以 `taipei_date()` 換算
**Then** 結果為 2026-11-05（NFR-8 單元測試：跨日邊界）

**Given** `APP_ENV=production` 且未設 `ENABLE_DEV_TOOLS`
**When** 啟動應用並呼叫 `POST /api/dev/clock`
**Then** 回 404（路由不存在）

**Given** `APP_ENV=production` 且 `ENABLE_DEV_TOOLS=true`
**When** 啟動應用
**Then** 啟動失敗並丟錯

**Given** `APP_ENV=production`
**When** 檢查應用內的 Clock 實例
**Then** 是唯讀 `SystemClock`，且 `OffsetClock` 未被建立

**Given** `APP_ENV` 為 `dev`、`test` 或 `demo`
**When** `POST /api/dev/clock` 以 `set` 設為 2026-11-05T10:00+08:00，再 `advance` 90 分鐘
**Then** `Clock.now()` 為 2026-11-05T11:30+08:00
**And** `reset` 後回到系統時間

**Given** `dev_tools_enabled` 為真且以多 worker 啟動
**When** 啟動檢查
**Then** 拒絕啟動

**Given** 原始碼（service、domain、scheduler）
**When** 以測試掃描 `datetime.now(`、`date.today(`、SQL `now()`、`CURRENT_DATE`
**Then** 除 `clock.py` 外無出現（AD-4 守門測試）

### Story 1.5: 排程 tick 骨架

As a 後端組員,
I want 單一排程入口 `run_due_jobs(now)` 與 job 註冊機制,
So that 之後的逾時取消、閉館離場等排程只要註冊 job，並可用固定時間測試而不必真等。

**對應：** NFR-10｜AD-5、AD-2｜R15、R16（承接）
**分工：** 後端：`platform/scheduler.py`：job registry、`run_due_jobs(now)`、每個待處理項目各開一個交易、`FOR UPDATE SKIP LOCKED` 輔助函式、PostgreSQL advisory lock、APScheduler 每 30 秒呼叫 `run_due_jobs(Clock.now())`、`POST /api/dev/scheduler/tick`（與 Story 1.4 同樣三層開關）；先註冊三個空 job 名稱 `expire_pending_reservations`、`complete_finished_reservations`、`auto_exit_at_closing`。前端：dev 面板加「觸發 tick」按鈕。

**Acceptance Criteria:**

**Given** 註冊一個測試 job，處理 3 個項目，其中第 2 個丟例外
**When** `run_due_jobs(NOW)`
**Then** 第 1、3 個已提交，第 2 個回滾
**And** 例外被記錄而 tick 不中斷（AD-2 逐項交易）

**Given** 同一個到期項目
**When** 連續呼叫 `run_due_jobs(NOW)` 兩次
**Then** 第二次沒有任何副作用（冪等）

**Given** 兩個執行緒同時呼叫 `run_due_jobs(NOW)`
**When** 其中一個持有 advisory lock
**Then** 另一個直接略過，不重複處理

**Given** 兩條連線同時處理同一批到期項目
**When** 使用 `SKIP LOCKED`
**Then** 每個項目只被處理一次

**Given** `APP_ENV=production`
**When** 呼叫 `POST /api/dev/scheduler/tick`
**Then** 回 404
**And** APScheduler 的 30 秒自動計時仍已註冊（檢查排程器 job 間隔）

**Given** 測試環境
**When** 直接呼叫 `run_due_jobs(fixed_now)`
**Then** 不需 APScheduler 即可驅動 job（NFR-10）

### Story 1.6: 認證與權限骨架

As a 後端與前端組員,
I want 現成的 Principal、token、`require(permission)` 與前端路由守衛,
So that 後續每個 Story 只要宣告權限鍵，就自動獲得伺服器端檢查。

**對應：** FR 1.7（骨架）｜AR-10｜AD-10｜NFR-3（雜湊）、NFR-5
**分工：** 後端：Alembic revision 建 `member`、`staff` 基本表（email／username 唯一、員工 `status` CHECK、`password_hash`、`member_no` 唯一；會員沒有帳號狀態欄位）；`platform/auth.py`（argon2、簽章 token 放 HttpOnly＋SameSite=Lax cookie、`current_principal` 依賴，每請求重查 DB 帳號狀態）；`platform/permissions.py`（**完整的 FR 1.7 權限表**，權限鍵含 `reserve`、`entry_scan`、`sell_ticket`、`review_category`、`manage_staff`、`manage_venue`、`manage_price`、`manage_ticket_type`、`view_all_payments` 等）；`require(permission)`；Service 層「本人檢查」輔助函式。前端：`AuthProvider`、路由守衛（依權限隱藏選單，但不當安全邊界）、API client 帶 cookie。

**Acceptance Criteria:**

**Given** 一個只掛 `require("manage_venue")` 的測試路由
**When** 以訪客、會員、工作人員、營運主管、系統管理員各呼叫一次
**Then** 訪客 401、會員／工作人員／營運主管 403、系統管理員 200
**And** 401／403 回應無資料

**Given** 已登入的員工 token
**When** 該員工在資料庫被改為停用後再發請求
**Then** 該請求回 401（每請求重查，立即失效）

**Given** 密碼 `Abc12345`
**When** 雜湊後儲存
**Then** `password_hash` 以 `$argon2` 開頭，不等於明文
**And** 驗證正確密碼為真、錯誤密碼為假

**Given** 會員 A 的 token
**When** 呼叫以 `member_id` 為路徑的測試端點並帶會員 B 的 id
**Then** 回 404（本人檢查在 Service 層，不洩漏存在性）

**Given** `permissions.py`
**When** 以測試逐格比對 FR 1.7 權限表
**Then** 每個（權限鍵 × 角色）結果與 (b) FR 1.7 權限表一致
**And** 權限表只出現在這一個檔案（grep 斷言）

**Given** 登入回應
**When** 檢查 Set-Cookie
**Then** 含 `HttpOnly` 與 `SameSite=Lax`

### Story 1.7: 規則參數讀取層與交易骨架

As a 後端組員,
I want `RuleParams.get` 與 `uow` 現成可用,
So that 之後的功能能共用同一個交易，且規則數字不寫死在程式裡。

**對應：** NFR-10｜AD-9、AD-11、AD-2
**分工：** 後端：`platform/rule_params.py`（`RuleParams.get(key)` 含型別轉換；修改與範圍檢查 `RULE_PARAMETER_OUT_OF_RANGE` 見 Story 9.2）；`platform/notify.py` 的 `Notifier` 協定與 no-op 實作（Story 2.9 由 identity 的 `NotificationService` 實作）；`uow` 物件與「Router／Repository 不得 commit」守門測試。前端：無。

**Acceptance Criteria:**

**Given** 一個 Service 函式先寫入資料再丟 `DomainError`
**When** 呼叫
**Then** 交易回滾後該筆資料不存在（AD-2）

**Given** `RuleParams.get("reservation_daily_cap_hours")`
**When** 讀取
**Then** 回傳整數 2
**And** 測試夾具把參數改為 3 後同一呼叫回 3，無需改程式

**Given** 原始碼
**When** 掃描 `router.py` 與 `repository.py` 內的 `commit(`
**Then** 無出現（AD-2 守門測試）

### Story 1.8: CLI create-admin 與 seed-demo

As a 系統管理員,
I want 用指令建立第一個管理員並植入示範資料,
So that 系統剛架好就能登入，展示時也不用手動改資料庫。

**對應：** FR 1.6（前置）｜AD-10｜NFR-3
**分工：** 後端：`python -m app.cli create-admin`（旗標指定帳號、姓名、密碼；密碼須符合 NFR-3）；`python -m app.cli seed-demo`（冪等；以「seed registry」讓後續各 Epic 追加自己的示範資料）。本 Story 只植入四種角色各一個員工帳號與一個示範會員。前端：無。兩者都不是 HTTP 端點。

**Acceptance Criteria:**

**Given** 空資料庫
**When** 執行 `create-admin --username admin --name 管理員 --password Admin1234`
**Then** `staff` 有一筆角色 `sys_admin`、狀態啟用、`password_hash` 為 argon2

**Given** 密碼 `admin`（太短且無數字）
**When** 執行 `create-admin`
**Then** 指令失敗、退出碼非 0，不建立帳號

**Given** 已有同名帳號
**When** 再次執行 `create-admin`
**Then** 指令失敗並提示帳號已存在

**Given** 空資料庫
**When** 連續執行 `seed-demo` 兩次
**Then** 兩次都成功，資料筆數不變（冪等）
**And** 四種角色員工與示範會員的帳密記載於 README（登入端點於 Story 2.2 後驗證）

**Given** `APP_ENV=production`
**When** 執行 `seed-demo`
**Then** 拒絕執行並提示

**Given** 專案路由表
**When** 搜尋 create-admin、seed-demo 的 HTTP 端點
**Then** 不存在


## Epic 2: 會員與身分管理（identity）

訪客能註冊、登入、取得 QR code 並申請身分別；工作人員能代註冊、審核身分別與維護會員；系統管理員能管理員工帳號與角色；會員端有符合 UX 定稿的版型（member 主題與會員殼），既有會員頁面統一改用 shadcn（Story 2.10）。

### Story 2.1: 會員線上註冊

As a 訪客,
I want 在線上註冊成為會員,
So that 我能預約場地與購買票券。

**對應：** FR 1.1（線上）｜NFR-3｜AD-10、AD-12、AD-14
**分工：** 後端：`POST /api/v1/members`（訪客自行註冊；代註冊見 Story 2.5。identity：`router.py`／`service.py`／`repository.py`／`schemas.py`／`errors.py`）；`domain` 密碼規則純函式；`member_no` 產生（`M`＋6 位數字，由資料庫 sequence 產生，唯一）；`member` 表補欄位（生日 `birth_date`、電話、身分別 `category` 預設 `general`）。前端：`features/identity/` 註冊頁，欄位驗證，依 `error.code` 顯示 `EMAIL_TAKEN`、`WEAK_PASSWORD`。

**Acceptance Criteria:**

**Given** 訪客填入姓名、生日、電話、Email、密碼 `Abc12345`
**When** 送出註冊
**Then** 回 201，建立會員：`member_no` 符合 `^M\d{6}$`、`category=general`
**And** 密碼以 argon2 儲存

**Given** 密碼候選值 `Ab12345`（7 碼）、`12345678`（純數字）、`abcdefgh`（純英文）、`Abc12345`（合格）
**When** 以 NFR-3 規則驗證（單元測試）
**Then** 前三者拒絕（`WEAK_PASSWORD`，HTTP 422）、最後一個通過

**Given** 已存在 Email `a@x.com`
**When** 另一人以 `a@x.com` 註冊（含大小寫不同 `A@X.com`）
**Then** 回 409 `EMAIL_TAKEN`，不建立帳號

**Given** 兩個請求同時以相同 Email 註冊
**When** 同時送出
**Then** 恰有一個成功（資料庫唯一約束保證），另一個得 409

**Given** 任一必填欄位缺漏
**When** 送出
**Then** 回 400 `VALIDATION_ERROR`，`details` 列出缺漏欄位

**Given** 連續註冊 3 位會員
**When** 檢查 `member_no`
**Then** 三者互不相同

### Story 2.2: 登入、登出與修改密碼

As a 會員或員工,
I want 用帳號密碼登入與登出,
So that 我只能看到並使用屬於我身分的功能。

**對應：** FR 1.2、1.7（登入後功能）｜AD-10｜NFR-3、NFR-5
**分工：** 後端：`POST /api/v1/auth/member/login`（Email）、`POST /api/v1/auth/staff/login`（員工帳號）、`POST /api/v1/auth/logout`、`GET /api/v1/auth/me`（供前端依 kind／role 顯示選單）、`POST /api/v1/auth/change-password`；設定／清除 HttpOnly cookie。前端：單一登入頁 `/login`，分頁籤「會員（以 Email）」「員工（以員工帳號）」，登入後依角色導向各自首頁與選單（後端兩個登入端點不變）；會員登入後另查 `GET /api/v1/members/me`（TanStack Query 快取，頁首與 QR 頁共用；`/auth/me` 不改）；dev tools 啟用時，登入頁底部顯示可收合的示範帳號清單（只帶入帳號、不帶密碼）；登出、依 `me` 的 kind／role 顯示選單、改密碼頁。

**Acceptance Criteria:**

**Given** 已註冊的會員與正確密碼
**When** 會員登入
**Then** 回 200、Set-Cookie 含 HttpOnly，`GET /auth/me` 回 `{kind:"member", id, member_no}`

**Given** Email 不存在，或 Email 存在但密碼錯誤
**When** 登入
**Then** 兩者都回 401 `INVALID_CREDENTIALS`，message 相同且為「帳號或密碼錯誤」，無法區分是哪一項錯

**Given** 狀態為停用的員工使用正確密碼
**When** 登入
**Then** 回 403 `ACCOUNT_DISABLED`，且不發 cookie

**Given** 已登入的員工，角色為 `front_desk`
**When** 呼叫 `GET /auth/me`
**Then** 回 `{kind:"staff", role:"front_desk"}`
**And** 前端選單只出現該角色可用的項目

**Given** 會員用員工登入端點、或員工用會員登入端點
**When** 登入
**Then** 皆回 401 `INVALID_CREDENTIALS`（會員與員工分表）

**Given** 已登入
**When** 登出
**Then** cookie 被清除，之後呼叫 `/auth/me` 回 401

**Given** 已登入的會員或員工
**When** 呼叫 `change-password`（舊密碼正確、新密碼符合 NFR-3）
**Then** 成功，之後以新密碼才能登入
**And** 舊密碼錯誤或新密碼不合格時回錯誤，密碼不變

**Given** 登入請求的日誌
**When** 檢查 stdout
**Then** 不含密碼與 token（補 Story 1.1 的日誌驗證）

### Story 2.3: 個人資料與會員 QR code

As a 會員,
I want 查看並修改自己的資料，並在手機上顯示我的 QR code,
So that 工作人員能掃描我的 QR code 完成入場或點交。

**對應：** FR 1.3、1.4（顯示申請狀態）｜AD-10｜NFR-4、NFR-5
**分工：** 後端：`GET /api/v1/members/me`、`PATCH /api/v1/members/me`（電話、Email）；改密碼沿用 Story 2.2 端點；回應含目前身分別與最近一筆身分別申請的狀態與駁回原因。前端：個人頁（資料表單、改密碼、身分別與申請狀態區塊）、QR code 元件（內容為 `member_no`，版面在手機寬度可用）。

**Acceptance Criteria:**

**Given** 已登入會員
**When** `GET /members/me`
**Then** 回自己的姓名、生日、電話、Email、`member_no`、`category`

**Given** 會員修改電話與 Email 為合法新值
**When** `PATCH /members/me`
**Then** 回 200 並持久化

**Given** 會員新 Email 已被他人使用
**When** `PATCH /members/me`
**Then** 回 409 `EMAIL_TAKEN`，原值不變

**Given** 請求本文含 `name` 或 `birthday`
**When** `PATCH /members/me`
**Then** 回 422 `FIELD_NOT_EDITABLE`，姓名與生日不變

**Given** 個人頁顯示的 QR code
**When** 以 QR 解碼（前端單元測試）
**Then** 解出的內容恰為該會員的 `member_no`

**Given** 會員 A 已登入
**When** 嘗試讀取或修改會員 B 的資料（任何帶他人 id 的端點）
**Then** 回 404（NFR-5）

**Given** 手機版 Chrome 寬度（約 390px）
**When** 開啟個人頁
**Then** QR code 完整顯示、不被截斷（手動驗收，納入 Story 10.4 清單）

### Story 2.4: 員工帳號管理

As a 系統管理員,
I want 新增、查詢、修改與停用員工帳號並指定角色,
So that 工作人員、教練、營運主管能以各自權限登入工作。

**對應：** FR 1.6、1.7｜AD-10｜NFR-3、NFR-5
**分工：** 後端：`POST /api/v1/staff`、`GET /api/v1/staff`、`PATCH /api/v1/staff/{id}`（含修改角色與停用，`status=disabled`），權限鍵 `manage_staff`。前端：系統管理員的員工清單、新增／編輯表單（角色下拉）、停用按鈕與確認。

**Acceptance Criteria:**

**Given** 系統管理員已登入
**When** 新增員工（姓名、角色 `front_desk`、電話、帳號 `fd01`、初始密碼 `Abc12345`）
**Then** 回 201，員工可用該帳密登入

**Given** 已有帳號 `fd01`
**When** 再新增帳號 `fd01`
**Then** 回 409 `USERNAME_TAKEN`

**Given** 角色值為 `waiter`（不在 `front_desk|coach|ops_manager|sys_admin`）
**When** 新增員工
**Then** 回 400 `VALIDATION_ERROR`

**Given** 一位啟用中的員工（已登入、持有有效 cookie）
**When** 系統管理員停用該員工
**Then** 該員工下一個請求立即回 401，且無法再登入
**And** 該員工列仍存在（不可刪除；沒有刪除端點）

**Given** 系統中只剩一個啟用中的系統管理員
**When** 嘗試停用他，或把他的角色改成非 `sys_admin`
**Then** 回 422 `LAST_ADMIN`，帳號與角色不變

**Given** 系統中有兩個啟用中的系統管理員
**When** 停用其中一個
**Then** 成功

**Given** 工作人員、教練、營運主管、會員、訪客
**When** 呼叫任一 `/staff` 端點
**Then** 訪客 401，其餘 403，且不回資料（NFR-5）

**Given** 修改員工姓名、電話或角色
**When** 提交
**Then** 持久化

### Story 2.5: 工作人員代註冊與會員資料維護

As a 工作人員,
I want 替現場非會員註冊，並查詢、修改會員,
So that 現場民眾能立即使用服務，會員資料有誤時我能更正。

**對應：** FR 1.1（代註冊）、1.8、1.7｜AD-1、AD-10｜NFR-5
**分工：** 後端：`POST /api/v1/members`（由工作人員呼叫時為代註冊，回傳**僅顯示一次**的初始密碼）、`GET /api/v1/members?q=`（會員編號／姓名／電話；(c) API 清單為 `GET /members`）、`PATCH /api/v1/members/{id}`（姓名、生日、電話）、`POST /api/v1/members/{id}/reset-password`（重設密碼；依 (c)「動作以子資源動詞」慣例命名）；公開函式 `find_member_by_no_or_qr(member_no)` 供 Epic 4、5 的刷卡與櫃台售票使用。前端：工作人員的會員查詢頁、結果卡片、編輯／重設密碼、代註冊表單與初始密碼提示。會員查詢卡片內可直接發動售票、代辦退費、撤銷違規、代取消預約；各操作走原權限鍵與確認對話，無權限者不顯示按鈕；無新增後端。

**Acceptance Criteria:**

**Given** 工作人員已登入
**When** 代為註冊（姓名、生日、電話、Email）
**Then** 回 201，產生會員與合格的隨機初始密碼
**And** 該初始密碼只在這次回應出現，資料庫只存雜湊

**Given** 以初始密碼登入的會員
**When** 登入後呼叫 `change-password`
**Then** 可自行修改密碼（Story 2.2）

**Given** 資料庫有會員 M000001（王小明、0912345678）
**When** 工作人員分別以 `M000001`、`王小`、`0912345678` 查詢
**Then** 三種查詢都找到該會員，結果含基本資料與身分別

**Given** 找到會員
**When** 工作人員修改姓名、生日、電話，並重設密碼
**Then** 修改持久化
**And** 重設後產生新初始密碼、舊密碼失效

**Given** 會員路由表
**When** 檢查
**Then** 沒有刪除或停用會員的端點（FR 1.8）

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `GET /members` 或 `PATCH /members/{id}`
**Then** 一律被拒絕（401／403），不回資料
**And** 說明：Epic 5 Story 5.10 會讓此查詢結果加上有效會員票券

### Story 2.6: 申請身分別與上傳證明文件

As a 會員,
I want 上傳證明文件申請長者、身障或在地居民身分別,
So that 通過後我能享有折扣。

**對應：** FR 1.4｜R11｜AD-10｜NFR-5（檔案存取）、AR-16
**分工：** 後端：Alembic 建 `category_application`（含 `member_id`、`category`、`document_path`、`status`、`reviewer_id`、`reviewed_at`、`reject_reason`；partial unique `(member_id) WHERE status='pending'`）；`POST /api/v1/category-applications`（multipart）、`GET /api/v1/category-applications/{id}/certificate`（需登入；會員僅限自己的、工作人員可讀全部，依 (c) 第柒章「檔案上傳」慣例）；會員自己的申請狀態與駁回原因由 `GET /members/me` 回傳（Story 2.3），(c) API 清單沒有 `/category-applications/me`；檔案存 `storage/certificates/<uuid>.<ext>`，DB 存相對路徑，不以靜態目錄對外提供。前端：申請表單（選身分別、選檔、大小與格式預檢）、申請狀態顯示。

**Acceptance Criteria:**

**Given** 一般會員
**When** 選「長者」並上傳 2 MB 的 PDF
**Then** 回 201，申請狀態 `pending`，檔案存於 `storage/certificates/` 且檔名為 UUID
**And** 會員 `category` 仍為 `general`（審核前計價不變）

**Given** 檔案大小分別為 5 MB（5,242,880 位元組）與 5 MB＋1 位元組
**When** 上傳
**Then** 前者接受，後者回 422 `FILE_TOO_LARGE`

**Given** 副檔名 `.exe`，或副檔名 `.png` 但內容不是 PNG
**When** 上傳
**Then** 回 422 `FILE_TYPE_NOT_ALLOWED`，不寫入檔案

**Given** 會員已有一筆 `pending` 申請
**When** 再送出第二筆
**Then** 回 409 `APPLICATION_PENDING`
**And** 同時送出兩筆時恰有一筆成功（資料庫約束）

**Given** 會員目前身分別為 `senior`
**When** 申請 `disability`
**Then** 成功建立（變更申請，R11）；申請 `senior` 或 `general` 則回 422 `INVALID_TARGET_CATEGORY`

**Given** 會員 A 的證明文件
**When** 會員 B、教練、營運主管、訪客請求下載
**Then** 會員 B 得 404，教練與營運主管得 403，訪客得 401
**And** 會員 A 本人與工作人員得 200

**Given** 應用程式的靜態檔設定
**When** 直接以 URL 請求 `/storage/certificates/<uuid>.pdf`
**Then** 回 404（不對外提供靜態目錄）

### Story 2.7: 工作人員審核身分別

As a 工作人員,
I want 檢視身分別申請與證明文件並決定通過或駁回,
So that 符合資格的會員能享有折扣，不符者知道原因。

**對應：** FR 1.5、1.7｜R2、R11｜AD-7（折扣查詢）、AD-10｜NFR-9（`reviewer_id`、`reviewed_at`）
**分工：** 後端：`GET /api/v1/category-applications?status=pending`、`POST /api/v1/category-applications/{id}/review`（`decision: approve|reject`，駁回需 `reason`），權限鍵 `review_category`；Alembic 建 `category_discount`（unique `(category, effective_date)`，預設 `general 1.0／senior 0.5／disability 0.5／local_resident 0.8`，生效日 `2000-01-01`）；identity 公開函式 `get_discount_rate(uow, category, on_date)`（取「`on_date` 已生效且生效日最晚」一筆）。前端：工作人員的待審清單、證明文件預覽、通過／駁回（駁回原因必填）；會員個人頁顯示駁回原因。

**Acceptance Criteria:**

**Given** 一筆 `pending` 的長者申請
**When** 工作人員核准
**Then** 申請狀態 `approved`，`reviewer_id` 與 `reviewed_at` 記錄審核員工與時間（NFR-9）
**And** 會員 `category` 立即變為 `senior`

**Given** 一筆 `pending` 申請
**When** 工作人員駁回但 `reason` 為空或全空白
**Then** 回 422 `REASON_REQUIRED`，申請狀態不變

**Given** 一筆 `pending` 申請
**When** 工作人員駁回並填 `reason="證件模糊"`
**Then** 狀態 `rejected`、會員 `category` 不變
**And** 會員的 `GET /members/me` 與個人頁可看到「證件模糊」
**And** 會員可再送新申請（舊的已非 pending）

**Given** 已核准的申請
**When** 再次核准或駁回
**Then** 回 409 `ALREADY_REVIEWED`

**Given** 會員原為 `senior`，改申請 `local_resident` 且被核准
**When** 查詢會員
**Then** `category` 為 `local_resident`，舊身分別被取代、折扣不疊加（R11）

**Given** `category_discount` 預設資料與另一筆 `senior` 0.6、生效日 2026-12-01
**When** `get_discount_rate("senior", 2026-11-30)` 與 `get_discount_rate("senior", 2026-12-01)`
**Then** 分別回 0.50 與 0.60（單元測試：生效日邊界；R11 等價類別各身分別一例）

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫審核端點
**Then** 一律被拒絕（401／403），不回資料

### Story 2.8: 角色權限矩陣整合測試

As a 專案組員,
I want 一個自動檢查「每個端點 × 每個角色」的測試,
So that 任何新端點漏掛權限都會在合併前被發現，滿足 NFR-5。

**對應：** FR 1.7｜AD-10｜NFR-5
**分工：** 後端：`tests/integration/test_permission_matrix.py`，從 `/openapi.json` 列舉所有路由；每個路由須宣告所需權限鍵（或明列為公開），否則測試失敗；參數化跑訪客／會員／工作人員／教練／營運主管／系統管理員，與 `permissions.py` 的預期比對。前端：路由守衛的元件測試（各角色看到的選單項目與 `permissions` 一致）。

**Acceptance Criteria:**

**Given** 目前所有已註冊路由
**When** 測試列舉
**Then** 每個路由都有宣告權限鍵或被列入公開白名單（`health`、會員註冊、兩個登入端點、即時在場人數）

**Given** 某受保護路由與一個不在其允許角色內的角色
**When** 以該角色呼叫
**Then** 回 403（訪客為 401）
**And** 回應本文不含該資源的任何欄位值（逐欄位斷言）

**Given** 某路由新增但未宣告權限
**When** 執行測試
**Then** 測試失敗並指出該路由（以暫時加入的假路由驗證守門有效）

**Given** FR 1.7 權限表中的每個功能範圍
**When** 逐格比對
**Then** 與 `permissions.py` 一致（與 Story 1.6 相同來源，不另寫第二份表）

**Given** 前端以各角色登入
**When** 檢查選單
**Then** 只顯示該角色權限內的項目（元件測試）；且文件註明「隱藏按鈕不是安全邊界」

**Given** 後續 Epic 3、4、5 新增端點
**When** 執行本測試
**Then** 需同步補齊各端點的角色期望（各 Story 的權限 AC 即為此矩陣的資料列）


### Story 2.9: 站內通知

As a 會員,
I want 在系統中查看與我有關的通知,
So that 遞補、場地停用、記點與停權等影響我權益的事件，不必一直查詢也能即時知道。

**對應：** FR 1.9｜AD-11、AD-10、AD-2｜NFR-5
**分工：** 後端：Alembic 建 `notification`（`member_id`、`event_type`、`content`、`created_at`）；identity 的 `NotificationService` 實作 platform 的 `Notifier` 協定並於啟動時註冊（`notification` 只由 identity 寫入）；`GET /api/v1/notifications/me`（依時間新到舊）；`event_type` 登錄表（`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`、`reservation_venue_closed`、`violation_recorded`、`suspension_started`）。前端：通知列表頁（不做未讀徽章）；每則可點擊，前端依 `event_type` 連到對應頁面：`waitlist_promoted`、`promotion_expired`、`waitlist_cancelled`、`session_cancelled`→我的紀錄／課程報名；`reservation_venue_closed`→我的紀錄／場地預約；`violation_recorded`、`suspension_started`→我的紀錄／違規；未知 `event_type` 維持純文字。各事件由觸發它的 Story 呼叫 `Notifier.notify(uow, member_id, event_type, payload)`。

**Acceptance Criteria:**

**Given** 某 Service 在交易內呼叫 `Notifier.notify` 後丟出 `DomainError`
**When** 交易回滾
**Then** `notification` 沒有新增列（通知與業務同生共死）

**Given** 會員 A 有 3 則通知（不同時間）
**When** A 呼叫 `GET /notifications/me`
**Then** 回 3 則，依時間新到舊排序，每則含事件類型與內容

**Given** 會員 B 有通知
**When** 會員 A 呼叫 `GET /notifications/me`
**Then** 看不到 B 的任何通知（NFR-5）

**Given** 訪客、員工
**When** 呼叫 `GET /notifications/me`
**Then** 訪客 401、員工 403，不回資料

**Given** 原始碼
**When** 掃描 `notification` 表的 INSERT
**Then** 只出現在 identity 模組（AD-1 守門測試）

**Given** 系統內的通知事件
**When** 檢查 `event_type` 登錄表
**Then** 只包含 (b) FR 1.9 列出的事件，且無 Email、簡訊、推播的任何實作


### Story 2.10: 會員端版型與既有頁面改用 shadcn

As a 會員（含尚未登入的訪客）,
I want 註冊、登入、個人頁與通知等畫面套用 UX 定稿的會員端外觀與導覽,
So that 手機與桌面都能順手使用，而且後續 Epic 新增的會員頁面有一致的殼與樣式可接。

**對應：** 無新增 FR（落實 FR 1.1～1.9 既有畫面的 UX 規格）｜DESIGN.md（member 主題）、EXPERIENCE.md「版面框架」「會員端畫面清單」｜NFR-4
**依賴：** Story 2.1～2.9（改寫其前端頁面）、Story 2.4（Tailwind 4＋shadcn 與 staff 主題）。建議先於 Story 3.2。
**分工：** 後端：無（不新增端點、錯誤碼、權限鍵、migration；不跑 `gen:api`）。前端：
1. **member 主題 token**：在 `src/index.css` 依 DESIGN.md 建立 member 主題（`member-primary`、`member-primary-foreground`、`member-primary-strong`、`member-background`、`member-accent`、`member-accent-foreground`、`member-muted`，以及共用的 ink／border／border-input／focus-ring／狀態色；圓角 `lg` 16／`xl` 24／`full`；字型 `display-member`、`body` 16px、`number-xl`），值直接取自 DESIGN.md，不自行調色。定義在 `[data-theme="member"]`，與 Story 2.4 的 staff 主題（`:root`）並存；會員殼與登入／註冊／訪客頁掛載時把 `data-theme="member"` 設在 `<html>`，使 Dialog、Select 等掛在 `body` 的 Portal 也吃到主題。shadcn 元件（Button 等）依主題 token 取色與圓角，不為會員端另複製一份元件；會員主要按鈕為膠囊形、高 44px、hover／pressed 用 `member-primary-strong`、disabled／送出中用 `neutral-tint` 底（文字「處理中…」，不降低透明度）。
2. **會員殼**（`features/member/MemberShell.tsx`，取代 `AccountBar`）：桌面（≥640px）頂部導覽列：Logo｜通知｜QR｜帳號選單（顯示「姓名（member_no）」，內含個人頁、改密碼、登出）；手機（<640px）頂部只放 Logo，底部分頁「QR（置中凸顯）」「更多」，「更多」清單含：通知、個人頁、改密碼、登出。**只放目前已存在的頁面入口**；通知入口為純文字／圖示，不含未讀徽章。殼層含「跳到主要內容」連結、`nav`（`aria-label="主選單"`）與 `main` 地標，內容最大寬 `content-max-member`（1120px），gutter 手機 16px／桌面 24px。訪客頁首為 Logo＋「登入」「註冊」。員工仍走 `StaffShell`。
   **後續 Epic 新增會員頁面時，須把入口加進會員殼**（桌面頂部導覽列與手機底部分頁／「更多」清單；項目順序依 EXPERIENCE.md「版面框架」：首頁｜預約場地｜課程｜購買票券｜我的紀錄｜通知｜QR｜帳號；底部分頁為 首頁／預約／QR／我的紀錄／更多，QR 維持置中）。
3. **既有會員頁面改用 shadcn 元件與 Tailwind**：註冊（`RegisterPage`）、登入（`LoginPage`，含會員／員工分頁籤與示範帳號清單）、個人頁（`ProfilePage`：QR 置頂的 `MemberQr`、資料表單、身分別與申請 `CategoryApplication`）、改密碼（`ChangePasswordPage`）、通知（`NotificationsPage`）。重用 `components/ui/*`，缺的元件（如 `Tabs`、`DropdownMenu`、`Card`、`Badge`）以 shadcn 方式新增。**純樣式改寫：不改 API 呼叫、驗證規則、錯誤碼處理、路由與文案**；`autocomplete`、欄位旁行內錯誤、失敗後焦點移到第一個錯誤欄等既有行為維持。
4. **清除舊樣式與 preflight**：所有頁面遷移完成後，載入 Tailwind preflight（`base` layer），刪除 `legacy` layer 與 `src/shared/layout.css` 中不再使用的規則；`/` 首頁（`App.tsx` `Home`）與 `features/devtools/ClockPanel.tsx`（Epic 1 程式）仍引用 layout.css 的部分，本 Story **明確授權**僅調整其 className／樣式至 Tailwind，不改行為與測試斷言。檢視 `components/ui/*` 內為沒有 preflight 而補的重置（按鈕邊框、表格 collapse）是否仍需要。layout.css 若仍有被引用的規則，逐條確認後保留並在 `deferred-work.md` 記錄原因，不得整檔留著不管。

**Acceptance Criteria:**

**Given** 實作完成
**When** 在 `docker compose exec web npm test` 與 `docker compose exec api pytest -q` 執行既有測試
**Then** 前端與後端既有功能測試全數通過（只允許因 className／元件替換而調整選取方式，不得改動或刪除功能斷言）

**Given** `src/index.css`
**When** 檢查 member 與 staff 主題
**Then** member 主題各 token 的值與 DESIGN.md 一致；staff 主題的值與 Story 2.4 完成時相同；員工端三頁（會員查詢、身分別審核、員工帳號）外觀與行為無回歸

**Given** 會員登入後在桌面寬度（1280px）
**When** 開啟任一已存在的會員頁
**Then** 顯示頂部導覽列（Logo、通知、QR、帳號選單），帳號選單含個人頁、改密碼、登出，且鍵盤可操作（Esc 關閉、焦點可見）；導覽列只出現目前已存在的頁面入口

**Given** 會員登入後在手機寬度（390px）
**When** 開啟任一已存在的會員頁
**Then** 底部顯示分頁「QR（置中凸顯）」「更多」，「更多」清單含通知、個人頁、改密碼、登出；QR 在任何頁面一次點擊可達個人頁 QR 區

**Given** 手機寬度 390px
**When** 開啟個人頁
**Then** QR code 完整顯示（四邊都在視窗內、未被裁切、不需橫向捲動即可掃描），QR 卡內會員編號與姓名不溢出

**Given** 註冊、登入、個人頁、改密碼、通知、訪客 `/` 與員工端三頁
**When** 分別在 390px 與 1280px 寬度檢視
**Then** 每頁都沒有橫向捲動（`document.documentElement.scrollWidth <= clientWidth`）；檢查結果記錄於 Dev Agent Record

**Given** 個人頁、登入頁
**When** 檢查 Dialog、Select 等 Portal 元件
**Then** 取用會員主題（主要按鈕為 `member-primary`、圓角為會員端規格），且主要按鈕對比、焦點框（`focus-ring`）符合 DESIGN.md／EXPERIENCE.md 無障礙底線

**Given** 原始碼
**When** 掃描 `src/shared/layout.css` 與 `legacy` layer
**Then** 檔案已刪除，或僅剩逐條說明理由並登記於 `deferred-work.md` 的規則；Tailwind preflight 已載入（若評估後退回，須於 `deferred-work.md` 記錄原因與剩餘項目）

**Given** 原始碼
**When** 檢查本 Story 的修改範圍
**Then** 後端、`schema.d.ts`、`permissions.py`、Alembic 皆無異動；Epic 1 檔案僅有上述授權的 `Home` 與 `ClockPanel` 樣式調整

**Given** 後續 Epic 要新增會員頁面
**When** 閱讀本 Story 說明
**Then** 明確寫有「新增會員頁面時，須把入口加進會員殼」


## Epic 3: 模擬付款與付款紀錄（payments）

任何服務（場地預約、會員票券、課程報名）都能經同一個模擬付款流程完成付款、防止重複付款，並查詢不可竄改的付款紀錄。本 Epic 用測試用的假來源驗證，真實來源由 Epic 4、5、8 註冊。

### Story 3.1: 付款帳本與 PayableSource 協定

As a 後端組員,
I want 一個唯一寫入 `payment` 的付款核心與可註冊的來源協定,
So that 場地預約、會員票券、課程報名都用同一套流程付款，且付款紀錄不可竄改。

**對應：** FR 5.1（核心）｜AR-6｜AD-6、AD-2、AD-3、AD-14｜NFR-7
**分工：** 後端：Alembic 建 `payment`（`member_id`、`source_type`、`source_id`、`amount`、`type`、`method`、`staff_id`、`idempotency_key`（可空）、`created_at`；`CHECK (amount > 0)`；`CHECK ((type='payment') = (idempotency_key IS NOT NULL))`；`CHECK (type<>'payment' OR method<>'counter' OR staff_id IS NOT NULL)`；partial unique `(source_type, source_id) WHERE type='payment'`；partial unique `(member_id, idempotency_key) WHERE idempotency_key IS NOT NULL`；trigger 拒絕 UPDATE／DELETE；列舉 CHECK；索引 `(member_id, created_at)`、`(source_type, source_id)`）；`PayableSource` 協定（`prepare`／`apply_paid`／`apply_refunded`）與 registry；`payments.pay(uow, payer, source_type, target, method, idempotency_key)`；`payments.refund(...)` 先保留介面並拋 `NotImplementedError`，於 Story 6.1 實作。前端：無（畫面在 Story 3.2）。

**Acceptance Criteria:**

**Given** 註冊一個測試用 `FakeSource`，`prepare` 回傳金額 500
**When** 會員呼叫 `pay(... method="online_sim")` 且選擇成功
**Then** 同一交易內：`apply_paid` 被呼叫一次、`payment` 新增一列（`type=payment`、`amount=500`、`source_id` 為 `apply_paid` 回傳值）

**Given** `payment` 已有一列
**When** 直接對它執行 UPDATE 或 DELETE（SQL 層）
**Then** trigger 拒絕，列不變（NFR-7）

**Given** `amount` 為 0 或負數
**When** 嘗試 INSERT
**Then** CHECK 約束拒絕

**Given** 同一 `(source_type, source_id)` 已有 `type=payment` 的列
**When** 再寫入第二筆 `type=payment`
**Then** partial unique index 拒絕；但同來源寫入 `type=refund` 列不被此索引阻擋（退款用，Story 6.1）

**Given** `type=payment` 但 `idempotency_key` 為空，或 `type=refund` 但 `idempotency_key` 有值
**When** 嘗試 INSERT
**Then** CHECK 約束拒絕（退款的 `idempotency_key` 為 NULL，付款方式沿用原付款）

**Given** `apply_paid` 丟出 `DomainError`
**When** `pay` 執行
**Then** 整筆回滾：`payment` 無新增，來源狀態不變

**Given** 方法為 `counter`
**When** 工作人員代付
**Then** `staff_id` 為該員工；`online_sim` 時為空
**And** `method=counter` 的付款缺 `staff_id` 時，CHECK 約束拒絕

**Given** `payments` 模組原始碼
**When** 掃描 import
**Then** 不 import `booking`／`access`／`courses`（只依賴協定；守門測試）

**Given** `payments.refund(...)`
**When** 呼叫
**Then** 拋 `NotImplementedError`（Story 6.1 實作，介面簽章固定）

### Story 3.2: 模擬付款畫面、失敗與重複送出

As a 會員,
I want 在模擬付款畫面選擇「付款成功」或「付款失敗」,
So that 我能完成或放棄付款，而且不會因為連點被重複扣款。

**對應：** FR 5.1｜AR-6｜AD-6、AD-3、AD-12｜NFR-7
**分工：** 後端：`POST /api/v1/payments`（本文：`source_type`、`target`、`outcome: success|failure`；標頭 `Idempotency-Key` 必填）；`outcome=failure` 不寫任何列、不改來源；`GET /api/v1/payments/preview?source_type=&target=` 回來源類型、項目、金額（呼叫 `prepare` 不寫入）；錯誤碼 `ALREADY_PAID`（409）、`IDEMPOTENCY_KEY_REQUIRED`（400）。前端：共用 `features/payments/PaymentPage`（顯示來源類型、項目、實付金額；兩顆按鈕「付款成功」「付款失敗」；每次開啟畫面產生一個 UUID 作為 `Idempotency-Key`；送出中停用按鈕）。

**Acceptance Criteria:**

**Given** `FakeSource` 一個可付款的來源，金額 500
**When** `GET /payments/preview`
**Then** 回來源類型、項目名稱、金額 500，且資料庫沒有任何寫入

**Given** 使用者選擇「付款失敗」
**When** `POST /payments {outcome:"failure"}`
**Then** 回 200（結果為 failed）、`payment` 無新增、來源維持原狀態

**Given** 使用者選擇「付款成功」且帶 `Idempotency-Key=K1`
**When** 送出兩次相同請求
**Then** 第二次回傳第一次的結果（同一 `payment_id`），`payment` 只有 1 列

**Given** 來源已付款成功
**When** 以不同 `Idempotency-Key` 再付一次
**Then** 回 409 `ALREADY_PAID`，`payment` 仍只有 1 列

**Given** 未帶 `Idempotency-Key`
**When** 送出
**Then** 回 400 `IDEMPOTENCY_KEY_REQUIRED`

**Given** 同一來源兩個請求（不同 key）同時付款
**When** 多執行緒同時送出
**Then** 恰有 1 個成功，另一個 409 `ALREADY_PAID`（partial unique index 保證）

**Given** 會員 A 的來源
**When** 會員 B 對它付款或預覽
**Then** 回 404（本人檢查在 Service 層）

**Given** 前端付款畫面
**When** 使用者連點「付款成功」3 次
**Then** 實際只送出 1 個請求，或送出的皆帶同一 key（元件測試）

### Story 3.3: 付款紀錄查詢

As a 會員、工作人員或營運主管,
I want 查詢付款紀錄,
So that 會員能核對自己的付款，工作人員與營運主管能對帳。

**對應：** FR 5.2、1.7｜AD-10｜NFR-5、NFR-7
**分工：** 後端：`GET /api/v1/payments`（會員自動限定本人，指定其他會員時回 403；`view_all_payments` 權限者可加 `member`、`date_from`、`date_to`、`source_type` 篩選，日期依台北日期）；回應含時間、會員、來源類型、來源編號、類型、金額、經手員工；不提供任何 PUT／PATCH／DELETE。前端：會員「我的付款紀錄」頁；工作人員與營運主管的付款查詢頁（篩選器、表格）。

**Acceptance Criteria:**

**Given** 會員 A 有 2 筆、會員 B 有 1 筆付款紀錄
**When** 會員 A 呼叫 `GET /payments`
**Then** 只回 A 的 2 筆
**And** A 帶 `member=B` 參數時回 403，且不回任何資料（2026-11-05 決定）

**Given** 同樣資料
**When** 工作人員或營運主管不帶篩選查詢
**Then** 回全部 3 筆，每筆含時間、會員、來源類型、來源編號、類型、金額、經手員工（無則為空）

**Given** 工作人員依 `source_type=member_ticket`、`date_from=2026-11-05`、`date_to=2026-11-05` 篩選
**When** 資料中有 2026-11-04 23:59:59+08:00 與 2026-11-05 00:00:00+08:00 兩筆
**Then** 只回後者（NFR-8：日期邊界以台北時間）

**Given** 教練、訪客
**When** 呼叫 `GET /payments`
**Then** 教練 403、訪客 401，且不回資料

**Given** `/api/v1/payments` 路由表
**When** 檢查 HTTP 方法
**Then** 只有 `GET`（列表）與 `POST`（建立付款）；對任何付款紀錄沒有修改或刪除端點（NFR-7）

**Given** 前端會員付款頁
**When** 無資料
**Then** 顯示「尚無付款紀錄」空狀態


## Epic 4: 場地預約（booking）

系統管理員與營運主管能維護場地與價格；會員能查空檔、依身分別折扣預約場地並付款，逾時自動釋出；工作人員能完成場地點交；100 人搶同一時段只有 1 人成功。Story 4.1 完成後 Epic 5 即可開工（入場制場地也在 `venue` 表）。

### Story 4.1: 維護場地

As a 系統管理員,
I want 新增、查詢、修改與停用場地,
So that 預約制與入場制的場地資料可被其他功能使用。

**對應：** FR 2.1、1.7｜AD-1、AD-10、AD-12、AD-14｜AR-16（場地類型正規化）
**分工：** 後端：Alembic 建 `venue`（`name`、`venue_type`、`usage_mode`、`capacity`、`open_time`、`close_time`、`status`；CHECK 列舉值；`open_time < close_time`，閉館不跨午夜）；`POST/GET/PATCH /api/v1/venues`（既有場地類型由 `GET /venues` 回傳的 `venue_type` 去重取得，不另設端點）；權限鍵 `manage_venue`；`venue_type` 存入前 trim＋NFKC 全形半形正規化。已登入者用的 `GET /api/v1/venues?usage_mode=&venue_type=` 只回 `status=open` 的場地；另可帶 `include_inactive=true`，僅 `manage_venue`（系統管理員）可用、回全部狀態（開放／維修中／停用），非系統管理員帶此參數一律 403 且不回傳任何資料。前端：系統管理員的場地清單（改用 `include_inactive=true`）與新增／編輯表單（場地類型為「選既有或輸入新類型」的下拉），狀態切換。

**Acceptance Criteria:**

**Given** 系統管理員已登入
**When** 新增場地（名稱「羽球場A」、類型「羽球場」、使用方式 `reservation`、容量 4、開放 08:00–22:00、狀態 `open`）
**Then** 回 201，`GET /venues` 可查到

**Given** 任一必填欄位缺漏，或 `usage_mode` 不在 `reservation|entry|course`，或 `open_time >= close_time`，或容量 ≤ 0
**When** 新增
**Then** 回 400 `VALIDATION_ERROR`，不建立

**Given** 已有類型「羽球場」
**When** 新增場地時輸入「羽球場 」（尾端空白）或全形「羽球場」
**Then** 正規化後視為同一類型，`GET /venues` 去重後的場地類型清單不出現重複項（R10 計算單位不分裂）

**Given** 一個 `maintenance` 或 `disabled` 的場地
**When** 會員呼叫 `GET /venues`
**Then** 該場地不在清單中

**Given** 場地修改容量與開放時間
**When** `PATCH /venues/{id}`
**Then** 持久化；回應時間格式為 `HH:MM`

**Given** 教練、工作人員、營運主管、會員、訪客
**When** 呼叫 `POST/PATCH /venues`
**Then** 訪客 401，其餘 403，且不回資料
**And** 備註：改為維修中／停用時對未來預約的處理（確認、取消、退款、通知）在 Story 6.4 完成（reservation 表於 Story 4.4 建立）

### Story 4.2: 時段類型與計價（純函式）

As a 營運主管,
I want 系統用單一規則計算每個時段的價格與身分別折扣,
So that 會員在預約、購票時看到的金額一致且不差 1 元。

**對應：** FR 2.2（計價部分）｜R2、R11｜AD-7、AD-4
**分工：** 後端：`domain/pricing.py`（`time_type(slot_start)`、`pick_price_rule(rules, venue, time_type, use_date)`、`reservation_amount(slots, rules, discount)`、`simple_amount(price, discount)`），無 I/O、不取時間；金額為整數，折扣用 `Decimal`，四捨五入採 half-up。前端：無。

**Acceptance Criteria:**

**Given** 時段開始時間
**When** 判定時段類型
**Then** 週四 17:00 → `weekday`；週四 21:00 → `weekday`；週六 10:00 → `holiday`；週日 18:00 → `holiday`（單元測試：等價類別）
**And** 國定假日不特別處理：2026-10-09（週五，國慶日前一個工作日）與 2026-12-25（週五，行憲紀念日）的 10:00 時段仍判為 `weekday`

**Given** 價格規則 平日 200 於 2026-01-01 生效、平日 250 於 2026-11-10 生效
**When** 使用日為 2026-11-09 與 2026-11-10
**Then** 分別取 200 與 250（使用日已生效、生效日最晚）

**Given** 17:00、18:00 兩個連續的平日時段（每小時 200）、折扣 1.0
**When** 計算
**Then** 400；折扣 0.5 時為 200

**Given** 3 個價格 101 元的時段、折扣 0.5
**When** 計算
**Then** 152（先加總 303×0.5=151.5 再四捨五入一次；不得得 153）

**Given** 單一時段 125 元、折扣 0.5（62.5）
**When** 計算
**Then** 63（half-up，不是銀行家捨入的 62）

**Given** 折扣率 0.8、價格 300
**When** `simple_amount`
**Then** 240；程式中不出現 `float` 運算金額（守門測試掃描 `domain/pricing.py`）

**Given** 計價函式
**When** 掃描 import
**Then** 不 import DB 或 clock

**Given** 價格規則集合中沒有對應場地×時段類型的規則
**When** 計價
**Then** 丟 `DomainError("NO_PRICE_RULE")`

### Story 4.3: 價格規則與身分別折扣維護

As a 營運主管,
I want 設定各場地各時段類型的價格與各身分別的折扣,
So that 會員看到的金額反映最新的定價。

**對應：** FR 2.2、1.7｜R2、R11｜AD-7、AD-10
**分工：** 後端：Alembic 建 `price_rule`（unique `(venue_id, time_type, effective_date)`）；`POST/GET /api/v1/price-rules`（權限鍵 `manage_price`）；`PUT /api/v1/category-discounts`（呼叫 identity 公開函式寫 `category_discount`）、`GET /api/v1/category-discounts`；`seed-demo` 追加羽球場A／B、桌球室及其價格規則（平日 200、假日 400，生效日 2026-01-01）。前端：營運主管的價格規則表（場地×時段類型）、折扣設定表。

**Acceptance Criteria:**

**Given** 營運主管已登入
**When** 新增價格規則（羽球場A、`holiday`、400、生效日 2026-11-01）
**Then** 回 201

**Given** 已有同場地、同時段類型、同生效日的規則
**When** 再新增
**Then** 回 409 `PRICE_RULE_EXISTS`

**Given** 價格 ≤ 0 或時段類型不在 `weekday|holiday`
**When** 新增
**Then** 回 400 `VALIDATION_ERROR`

**Given** 營運主管把長者折扣改為 0.6、生效日為 NOW 當天
**When** `PUT /category-discounts`
**Then** 成功，`category_discount` 新增一筆，之後建立的交易依 0.6 計價，已建立的交易不變

**Given** 折扣率為 0、1.01、負數
**When** 設定
**Then** 回 400 `VALIDATION_ERROR`

**Given** 生效日早於今天（Clock）
**When** 設定折扣
**Then** 回 422 `PAST_EFFECTIVE_DATE`（修改只影響之後建立的交易）

**Given** 工作人員、系統管理員、教練、會員、訪客
**When** 呼叫價格規則或折扣的寫入端點
**Then** 訪客 401，其餘 403

### Story 4.4: 查詢場地空檔

As a 會員,
I want 依場地類型與使用日查看各場地每小時的狀態與我要付的金額,
So that 我知道哪裡有空位、要付多少。

**對應：** FR 2.3｜R2、R9、R11｜AD-4、AD-7、AD-12
**分工：** 後端：Alembic 建 `reservation`（`member_id`、`venue_id`、`use_date`、`start_at`、`end_at`、`status`、`amount_payable`、`payment_deadline`、`cancel_reason`、`created_at`；`EXCLUDE USING gist (venue_id WITH =, tstzrange(start_at,end_at,'[)') WITH &&) WHERE status IN ('pending_payment','confirmed','in_use','completed')`；CHECK `end_at > start_at`、`use_date` 與 `start_at` 台北日期一致、狀態與 `cancel_reason`（含 `venue_closed`）列舉；索引 `(member_id,use_date)`、`(venue_id,use_date)`、`(payment_deadline) WHERE status='pending_payment'`）；`GET /api/v1/venues/{id}/slots?use_date=`（除各小時格狀態與金額外，回應另帶該會員在該使用日、同場地類型的 `booked_hours` 與 `cap_hours`（每日上限；`GET /rule-parameters` 為營運主管權限，會員讀不到）；`booked_hours` 依 R10，合計該會員、該使用日、同場地類型下狀態為 `pending_payment`、`confirmed`、`in_use`、`completed` 的預約時數）（場地清單依場地類型由 `GET /api/v1/venues?venue_type=` 取得）；窗口參數取自 `RuleParams`。前端：空檔頁（日期選擇器只允許窗口內日期，窗口文案為「今天至第 14 天（共 15 個使用日）」；場地×小時格子、狀態與金額、點選格子進入預約流程）；依 `booked_hours`／`cap_hours` 即時警示並停用送出（後端仍為最終裁決）；點選另一場地格＝清除原選取並改選（Toast「已改選 {場地名稱}」）；同場地不相連時顯示「一次只能預約連續時段，請先送出這段，再預約下一段」。

**Acceptance Criteria:**

**Given** NOW=2026-11-05 10:00，窗口 14 天
**When** 查詢使用日 2026-11-05（第 0 天）、2026-11-19（第 14 天）、2026-11-20（第 15 天）
**Then** 前兩者回 200，第三者回 422 `OUT_OF_WINDOW`（R9 邊界值）
**And** 前端日期選擇器不允許選第 15 天以後與昨天

**Given** 羽球場A 開放 08:00–22:00，2026-11-05 已有 confirmed 預約 19:00–20:00
**When** 查詢 2026-11-05
**Then** 19:00 格為 `booked`
**And** NOW=10:00，故 08:00、09:00、10:00 三格因「已開始或已過去」為 `closed`（開始時間須晚於現在），11:00–18:00 與 20:00–21:00 為 `available`
**And** 開放時間以外（08:00 前、22:00 後）的時段為 `closed`

**Given** 時段有 `pending_payment` 預約且 `payment_deadline` 已過（惰性逾期）
**When** 查詢
**Then** 該格顯示 `available`（與 AD-5 一致）

**Given** `in_use` 或 `completed` 狀態的預約
**When** 查詢
**Then** 該格為 `booked`（R1：使用中與已完成仍占時段）

**Given** 一般會員、長者會員查詢同一個平日 17:00 格（價格 200）
**When** 各自呼叫
**Then** 分別顯示金額 200 與 100；週六假日格（400）分別為 400 與 200；金額由 `reservation_amount` 計算（AD-7）

**Given** 場地狀態為 `maintenance`
**When** 以 `GET /venues?venue_type=` 查詢該場地類型
**Then** 該場地不出現在結果中

**Given** 場地沒有對應的價格規則
**When** 查詢
**Then** 該格 `closed`（不可預約），其他場地不受影響

**Given** 訪客
**When** 呼叫
**Then** 回 401

### Story 4.5: 預約場地（規則檢查鏈）

As a 會員,
I want 選擇場地、使用日與連續時段建立預約,
So that 我的時段被保留，並在繳費期限內付款。

**對應：** FR 2.4、2.1（停用檢查）｜R1、R2、R9、R11、R16｜AD-2、AD-3、AD-5（惰性逾期）、AD-7、AD-15、AD-10
**分工：** 後端：`POST /api/v1/reservations`（`venue_id`、`start_at`、`hours`）；`ReservationService.create`：規則檢查清單依序為 ①場地開放 ②營業時間內與整點同日 ③會員不在停權期間（R7；呼叫 `ComplianceService.assert_not_suspended`，Story 7.2 接上）④R9 窗口 ⑤時段尚未開始 ⑥R1 不重疊 ⑦R10（Story 4.6 補上）；建立前先惰性取消與目標時段重疊且已逾期的待繳費預約；回應包含 `id`、`status`、`amount_payable`、`payment_deadline`（供 Story 4.7 使用）與 `server_now`（Clock.now()，台北時間；前端算與瀏覽器的時差後本地更新，文案「請於 {deadline} 前完成繳費（剩約 {remaining}）」）；寫入 `amount_payable`、`payment_deadline`（`domain` 純函式 `payment_deadline(created_at, start_at)`）；EXCLUDE 違反轉 `RESERVATION_OVERLAP`；`PATCH /venues` 改為 `maintenance`／`disabled` 時的自動取消與退款見 Story 6.4。前端：預約確認步驟（顯示場地、時段、實付金額、繳費期限）、建立成功後只顯示「待繳費」狀態與繳費期限（不放「前往付款」按鈕，按鈕於 Story 4.7 加入），另提供「繼續預約同一天」（回到同使用日、同場地類型，空檔與已預約時數已刷新；一筆預約＝一段連續時段，不做多段一次送出），錯誤依 `code` 顯示原因；`VENUE_CLOSED` 依 `details.reason` 選建議行（維修中／停用→改選其他場地；不在開放時間→改選開放時間內時段）。

**Acceptance Criteria:**

**Given** NOW=2026-11-05 10:00，一般會員，羽球場A 開放 08:00–22:00，平日價 200
**When** 預約 2026-11-05 14:00 起 2 小時
**Then** 回 201，狀態 `pending_payment`，`amount_payable=400`，`use_date=2026-11-05`
**And** `payment_deadline` 為 2026-11-05 14:00（24 小時後 11-06 10:00 晚於使用開始時間，取較早者）

**Given** 同上，預約 2026-11-07（週六）10:00 起 1 小時
**When** 建立
**Then** `payment_deadline` 為 2026-11-06 10:00（24 小時，早於使用開始時間）
**And** 金額為假日價 400

**Given** `payment_deadline(created_at, start_at)` 單元測試
**When** 建立後 24 小時剛好等於開始時間、早 1 分鐘、晚 1 分鐘
**Then** 期限分別為開始時間、建立後 24 小時、開始時間（R16：不晚於使用開始時間）

**Given** 長者會員預約同一時段
**When** 建立
**Then** `amount_payable` 為 200（折扣依 NOW 當天已生效的最晚一筆，R11）

**Given** 規則檢查清單的每一項各自違反，依序為：場地 `maintenance`；起點 14:30 或 21:00 起 2 小時（跨出閉館）或 23:00 後；使用日 2026-11-20；開始時間 2026-11-05 10:00（等於現在）
**When** 建立
**Then** 分別回 `VENUE_CLOSED`（`details.reason=maintenance`）、`INVALID_SLOT`／`OUTSIDE_OPENING_HOURS`、`OUT_OF_WINDOW`、`SLOT_IN_PAST`（皆 422），且資料庫無新列
**And** 跨出開放時間的時段一律回 `OUTSIDE_OPENING_HOURS`（`details` 含 `open_time`／`close_time`），`INVALID_SLOT` 只用於不連續或非整點

**Given** 場地狀態為 `disabled`
**When** 建立預約
**Then** 回 422 `VENUE_CLOSED`，`details.reason=disabled`（`reason` 列舉為 `outside_hours`｜`maintenance`｜`disabled`，不新增錯誤碼）

**Given** 一次請求同時違反「窗口外」與「時段已過去」
**When** 建立
**Then** 回傳序位較前的 `OUT_OF_WINDOW`（第一個失敗者決定錯誤；單元測試驗證清單順序）

**Given** 同場地已有 pending_payment／confirmed／in_use／completed 預約 19:00–20:00
**When** 預約 19:00–20:00、18:00–20:00、19:30 起（非整點）
**Then** 前兩者回 409 `RESERVATION_OVERLAP`，第三者回 `INVALID_SLOT`

**Given** 同場地已有 19:00–20:00 預約
**When** 預約 18:00–19:00 與 20:00–21:00（頭尾相接）
**Then** 兩者皆成功（R1 邊界：不算衝突）

**Given** 同場地有 `cancelled` 的預約 19:00–20:00
**When** 預約 19:00–20:00
**Then** 成功

**Given** 有一筆 `pending_payment` 預約其 `payment_deadline` ≤ NOW
**When** 另一會員預約同時段
**Then** 成功（惰性逾期：舊預約改為 `cancelled`、原因 `payment_timeout`，與新預約同一交易）

**Given** 場地有未來待繳費或已確認預約
**When** 系統管理員 `PATCH` 狀態為 `maintenance` 或 `disabled`
**Then** 回 409 `VENUE_HAS_FUTURE_RESERVATIONS`，`details` 列出這些預約，狀態不變
**And** 只有已過去、已取消預約時可成功改狀態（Story 6.4 前的暫時行為；Story 6.4 起改為確認後自動取消並退款，見 FR 2.8）

**Given** 使用方式為 `entry` 的場地（健身房）
**When** 嘗試預約
**Then** 回 422 `VENUE_NOT_RESERVABLE`

**Given** 訪客、工作人員等非會員
**When** 呼叫 `POST /reservations`
**Then** 訪客 401，員工 403

### Story 4.6: 每日預約上限（R10）

As a 營運主管,
I want 同一會員在同一使用日、同一場地類型最多預約 2 小時,
So that 熱門場地不被少數人包場。

**對應：** FR 2.4（條件 7）｜R10｜AD-3、AD-9、AD-15
**分工：** 後端：`ReservationService.create` 的檢查 ⑦：INSERT 前先 `SELECT … FOR UPDATE` 鎖定該 `member` 列，再統計同 `use_date`、同 `venue_type`、狀態 `pending_payment`＋`confirmed`＋`in_use`＋`completed` 的時數；上限讀 `RuleParams`；錯誤 `DAILY_CAP_EXCEEDED`（422）。鎖順序固定 member → venue → reservation。`DAILY_CAP_EXCEEDED` 的 `details` 含 `use_date`、`venue_type`、`booked_hours`、`requested_hours`、`cap_hours`，後端 message 為靜態字串，前端依 `details` 組出含已預約、本次、上限小時數的文案；`booked_hours` 範圍同 Story 4.4。前端：預約確認步驟顯示「{MM/DD} {場地類型}已預約 N 小時／上限 {cap_hours} 小時」（使用日、同場地類型合計、上限讀規則參數；資料來自 Story 4.4 的 slots 回應），選取時即時警示（已預約、本次選取、合計、上限）並停用送出。

**Acceptance Criteria:**

**Given** 會員在 2026-11-06 羽球場類型已有 0 小時
**When** 一次預約 1、2、3 小時
**Then** 1、2 小時成功，3 小時回 422 `DAILY_CAP_EXCEEDED`（R10 單元＋整合測試）

**Given** 已有 1 小時
**When** 再預約 1 小時／再預約 2 小時
**Then** 前者成功（合計 2），後者失敗（合計 3）

**Given** 已有 2 小時（pending 與 confirmed 混合）
**When** 再預約 1 小時
**Then** 失敗 `DAILY_CAP_EXCEEDED`

**Given** 已點交（`in_use`）1 小時＋已確認 1 小時
**When** 再預約 1 小時
**Then** 失敗 `DAILY_CAP_EXCEEDED`（R10：使用中與已完成也計入每日上限）

**Given** 已有已完成（`completed`）1 小時＋已確認 1 小時
**When** 再預約 1 小時
**Then** 失敗 `DAILY_CAP_EXCEEDED`

**Given** 已有 2 小時羽球場
**When** 預約同日的桌球室 1 小時／預約隔日羽球場 1 小時
**Then** 皆成功（不同場地類型、不同使用日分別計算）

**Given** 其中一筆為 `cancelled` 或已逾期的 `pending_payment`
**When** 統計
**Then** 不計入

**Given** 同一會員同時送出兩個請求，各預約不同羽球場 2 小時、同一使用日
**When** 多執行緒同時送出
**Then** 恰有一個成功（鎖定 member 列後統計），另一個 `DAILY_CAP_EXCEEDED`；DB 中該會員該日該類型合計 ≤ 2 小時（`tests/concurrency`，標記 R10）

**Given** `RuleParams` 將上限改為 3
**When** 預約第 3 小時
**Then** 成功（無需改程式）

### Story 4.7: 預約付款並確認

As a 會員,
I want 對待繳費的預約進行模擬付款,
So that 預約變成已確認。

**對應：** FR 2.4（付款成功→已確認）、5.1｜R16｜AD-6、AD-2、AD-3（鎖順序）
**分工：** 後端：booking 實作 `PayableSource`（`source_type=reservation`）並於啟動時註冊：`prepare` 鎖定預約列、驗證本人與 `pending_payment` 且 `now < payment_deadline`，金額取 `amount_payable`；`apply_paid` 將狀態改 `confirmed`、回傳預約 id；錯誤 `PAYMENT_DEADLINE_PASSED`、`RESERVATION_NOT_PAYABLE`。前端：在預約成功頁加上「立即付款」（對齊 B 文件 UC-12 延伸點；待繳費列的「前往付款」不變），待繳費期限句與剩餘時間以 `server_now`（Story 4.5）計算；逾期主訊息「已超過繳費期限，無法付款」（不聲稱已取消）；帶 `source_type=reservation` 與預約 `id` 進入 Story 3.2 的 `PaymentPage`（「查詢場地預約紀錄」頁列的同名按鈕見 Story 4.10）；付款成功後回到預約列表並顯示「已確認」。

**Acceptance Criteria:**

**Given** 會員的 `pending_payment` 預約，期限 2026-11-06 10:00
**When** NOW=2026-11-06 09:59 付款成功
**Then** 預約狀態 `confirmed`，`payment` 新增一列（金額＝`amount_payable`、`source_type=reservation`）

**Given** 同一預約
**When** NOW=2026-11-06 10:00（等於期限）付款
**Then** 回 422 `PAYMENT_DEADLINE_PASSED`，無 `payment`，預約維持 `pending_payment`（剛好到期視為逾期，2026-11-05 決定，與 AD-5「deadline ≤ now 取消」一致）

**Given** 使用者選「付款失敗」
**When** 送出
**Then** 無 `payment`，預約維持 `pending_payment`，可再付款

**Given** 預約已 `confirmed`
**When** 再次付款
**Then** 回 409 `ALREADY_PAID`

**Given** 預約已 `cancelled`（逾時）
**When** 付款
**Then** 回 422 `RESERVATION_NOT_PAYABLE`，無 `payment`

**Given** 會員 A 的預約
**When** 會員 B 付款
**Then** 回 404

**Given** 預約金額於建立後折扣被調整（Story 4.3）
**When** 付款
**Then** 付款金額仍為建立時的 `amount_payable`

### Story 4.8: 待繳費逾時自動取消

As a 會員,
I want 沒付款的預約在期限到時自動釋出時段,
So that 別人能預約，我也不會因未付款而被記違規。

**對應：** FR 2.5｜R16｜AD-5、AD-4、AD-2｜NFR-10
**分工：** 後端：實作 job `expire_pending_reservations(now)`：選 `status='pending_payment' AND payment_deadline <= now`（`FOR UPDATE SKIP LOCKED`，鎖內重查狀態），逐筆交易改為 `cancelled`、`cancel_reason='payment_timeout'`。前端：「查詢場地預約紀錄」頁顯示「已取消（逾時未繳費）」中文字典。

**Acceptance Criteria:**

**Given** 預約期限 2026-11-06 10:00
**When** `run_due_jobs(2026-11-06 09:59)`
**Then** 預約仍為 `pending_payment`

**Given** 同一預約
**When** `run_due_jobs(2026-11-06 10:00)` 與 `run_due_jobs(2026-11-06 10:01)`
**Then** 預約為 `cancelled`、`cancel_reason=payment_timeout`（邊界：期限前後 1 分鐘）
**And** 再跑一次無副作用（冪等）

**Given** 取消後
**When** 其他會員立即預約同一時段
**Then** 成功

**Given** `confirmed`、`in_use` 預約
**When** `run_due_jobs`
**Then** 不受影響

**Given** 3 筆到期預約，其中第 2 筆處理時丟例外
**When** `run_due_jobs`
**Then** 第 1、3 筆已取消，第 2 筆維持原狀（逐筆交易）

**Given** 逾時取消
**When** 查詢違規相關資料
**Then** 不產生任何違規紀錄（R16：逾時取消不記點；以不呼叫 compliance 斷言）

**Given** 會員剛好在 job 取消的同時按下付款
**When** 兩者並行（`tests/concurrency`）
**Then** 結果只有兩種：已付款且 `confirmed`，或已取消且無 `payment`；不會出現已取消卻有 `payment`

**Given** dev 環境
**When** 先 `POST /api/dev/clock advance` 再 `POST /api/dev/scheduler/tick`
**Then** 展示時可快轉到期限並看到預約被取消

### Story 4.9: 場地點交

As a 工作人員,
I want 掃描會員 QR code 或輸入會員編號，確認並點交當日已確認的預約,
So that 預約被標為使用中，現場流程不用人工記帳。

**對應：** FR 2.6、1.7｜AD-10、AD-4｜NFR-5｜R1（`in_use` 仍占時段）
**分工：** 後端：`GET /api/v1/counter/checkin-candidates?member_no=`（回該會員當日 `confirmed` 預約及是否在可點交時間內；依 (c) 慣例「員工視角的集合以 `/counter/…` 為前綴」命名）、`POST /api/v1/reservations/{id}/check-in`；排程 job `complete_finished_reservations`（到結束時間將 `in_use` 改為 `completed`，註冊進 Story 1.5 的 tick）；權限鍵 `venue_checkin`（工作人員）；點交前後分鐘數取 `RuleParams`；錯誤 `NO_CHECKIN_CANDIDATE`（404，message「查無可點交的場地預約」）、`CHECKIN_WINDOW_CLOSED`（422；`details` 帶 `window_start`、`window_end`、`reason`＝`too_early`｜`too_late`）、`RESERVATION_NOT_CONFIRMED`（422；`details` 帶 `reservation_status`，主訊息「這筆預約不是『已確認』狀態，無法點交」）。前端依 code＋details 選建議行（太早→「請於 ‹window_start› 起辦理」，時間窗兩端含；`pending_payment`→「請會員先在線上完成付款（櫃台無法代收）」），不看 message。前端：工作人員點交頁（輸入會員編號或掃碼欄位，鏡頭掃描可選；候選預約清單；「點交」按鈕）。

**Acceptance Criteria:**

**Given** 會員有 2026-11-05 19:00–20:00 的 `confirmed` 預約
**When** NOW 分別為 18:44:59、18:45:00、19:15:00、19:15:01 時點交
**Then** 18:44:59 與 19:15:01 回 422 `CHECKIN_WINDOW_CLOSED`（`details.reason` 分別為 `too_early`、`too_late`，並含 `window_start`、`window_end`）；18:45:00、19:15:00 成功，預約變 `in_use`（開始前後 15 分鐘、兩端都算，2026-11-05 決定）

**Given** 預約為 2 小時 19:00–21:00
**When** NOW=19:16 點交
**Then** 回 422 `CHECKIN_WINDOW_CLOSED`（時間以整筆預約的開始時間計算，不是到結束時間）

**Given** 預約狀態為 `pending_payment`、`cancelled`、`in_use`、`completed`
**When** 點交
**Then** 皆回 422 `RESERVATION_NOT_CONFIRMED`，`details.reservation_status` 為該預約狀態，狀態不變

**Given** 會員當日沒有 `confirmed` 預約（或只有其他日的）
**When** 以會員編號查詢候選
**Then** 回 404 `NO_CHECKIN_CANDIDATE`，message「查無可點交的場地預約」

**Given** 輸入不存在的會員編號 `M999999`
**When** 查詢候選
**Then** 回 404 `NOT_FOUND`

**Given** 預約已過開始後 15 分鐘仍為 `confirmed`（由 `mark_no_show` 改為 `no_show`，見 Story 7.1）
**When** 點交
**Then** 回 422 `CHECKIN_WINDOW_CLOSED`，狀態維持 `confirmed`

**Given** 預約已 `in_use`
**When** 另一會員預約同一時段
**Then** 回 409 `RESERVATION_OVERLAP`（`in_use` 仍占用時段）

**Given** 預約 19:00–20:00 已點交為 `in_use`
**When** NOW 為 19:59:59 與 20:00:00 時各執行一次 `run_due_jobs(NOW)`
**Then** 前者狀態仍為 `in_use`；後者改為 `completed`
**And** `completed` 的時段仍占用（另一會員預約同時段回 409 `RESERVATION_OVERLAP`），重複執行 job 無副作用（冪等）

**Given** `confirmed`、`pending_payment` 的預約
**When** 執行 `complete_finished_reservations`
**Then** 狀態不變（只處理 `in_use`）

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫點交端點
**Then** 一律被拒絕（401／403），不回預約資料

### Story 4.10: 查詢場地預約紀錄

As a 會員,
I want 查看自己的場地預約與狀態,
So that 我知道哪些要付款、哪些已確認。

**對應：** FR 2.7、1.7｜AD-10、AD-12｜NFR-5
**分工：** 後端：`GET /api/v1/reservations/me`（依使用日排序，可 `status` 篩選）；回應含場地名稱、使用日、起訖時間、實付金額、狀態、`payment_deadline`（僅待繳費）、`cancel_reason`。`GET /reservations/me` 待繳費列附 `server_now`。前端：查詢場地預約紀錄頁（狀態中文字典、空狀態）；待繳費列「請於 {deadline} 前完成繳費（剩約 {remaining}）」＋「前往付款」；已確認列附點交白話說明（開始前 15 分鐘至開始後 15 分鐘，分鐘數取規則參數值）與未到場副行（開始後 15 分鐘仍未點交→未到場並記 1 點，與 Story 7.1 一致）。另含會員首頁「待繳費」區：本 Story 只取 `GET /reservations/me` 的場地預約（`status`＋`payment_deadline`，不新增欄位），課程報名於 Story 8.9 加入；依期限由近到遠排序、最多 3 列＋「查看全部（N）」連到我的紀錄，每列＝名稱＋期限＋剩餘時間＋前往付款，無待繳費時不顯示。

**Acceptance Criteria:**

**Given** 會員 A 有 pending、confirmed、in_use、completed、cancelled 各一筆，會員 B 有 1 筆
**When** A 呼叫 `GET /reservations/me`
**Then** 只回 A 的 5 筆，每筆含場地、使用日、時段、實付金額、狀態

**Given** `pending_payment` 預約
**When** 列出
**Then** 含 `payment_deadline`；其他狀態不含此欄位
**And** 前端該列顯示「前往付款」按鈕，點擊進入 Story 3.2 的付款畫面

**Given** `cancelled` 且原因 `payment_timeout`
**When** 前端顯示
**Then** 顯示「已取消（逾時未繳費）」

**Given** 會員沒有任何預約
**When** 查詢
**Then** 回空陣列；前端顯示空狀態

**Given** 訪客、員工
**When** 呼叫 `GET /reservations/me`
**Then** 訪客 401，員工 403

### Story 4.11: 預約並行正確性（R8）

As a 專案組員,
I want 100 個請求同時搶同一個時段時只有 1 人成功,
So that 我們能證明「不重複預約」是由資料庫保證的，而不是碰運氣。

**對應：** FR 2.4｜R8、R1、R10｜NFR-1｜AD-3、AD-14
**分工：** 後端：`tests/concurrency/test_reservation_race.py`（標記 `R8`），使用 Story 1.2 的獨立連線工廠，執行緒以 barrier 同步起跑；連線池大小須 ≥ 並發數（測試設定）。前端：無（錯誤碼 `RESERVATION_OVERLAP` 的提示已於 Story 4.5 完成）。

**Acceptance Criteria:**

**Given** 100 位不同會員、同一場地、同一個 19:00–20:00 時段
**When** 100 個執行緒同時 `POST /reservations`
**Then** 恰有 1 個回 201，99 個回 409 `RESERVATION_OVERLAP`
**And** 資料庫中該時段只有 1 筆有效預約；`payment` 表無任何新列（失敗者不被扣款）
**And** 沒有任何 5xx 回應或死結錯誤

**Given** 100 位會員，50 人搶 19:00–21:00、50 人搶 20:00–22:00（部分重疊）
**When** 同時送出
**Then** 恰有 1 人成功，其餘皆 409

**Given** 100 位會員搶不同但相鄰的時段（19:00、20:00、21:00 各 33 人左右）
**When** 同時送出
**Then** 恰有 3 人成功（每個時段 1 人，頭尾相接不衝突）

**Given** 上述第一個情境
**When** 重複執行 20 回
**Then** 每一回成功數皆為 1（排除偶發）

**Given** 一筆預約的期限已到，同時有「會員付款」與「`expire_pending_reservations`」與「他人預約同時段」三方競爭
**When** 同時執行
**Then** 最終 DB 狀態自洽：有 `payment` 若且唯若預約為 `confirmed`；同一時段不會有兩筆有效預約

**Given** 同一會員同時送出 100 個預約不同場地、同一使用日的請求（各 1 小時，同場地類型）
**When** 同時送出
**Then** 恰有 2 個成功（R10 上限 2 小時），其餘 `DAILY_CAP_EXCEEDED`

**Given** 測試報告
**When** 產出
**Then** 列出每個情境的成功數、失敗數、耗時，供測試報告引用


## Epic 5: 票券與入場（access）

營運主管能維護票種；會員或工作人員能購買票券；工作人員能刷卡入場／離場並控管人數；閉館自動離場；任何人能看即時在場人數；容量只差 1 人時並行不超額。依賴 Story 4.1（`venue` 表）。

### Story 5.1: 票種維護

As a 營運主管,
I want 新增、查詢、修改與下架票種,
So that 會員有票可買，且改價不會影響已售出的票。

**對應：** FR 3.1、1.7｜AD-1、AD-10、AD-14
**分工：** 後端：Alembic 建 `ticket_type`（`name`、`venue_id`、`kind`、`uses`、`valid_days`、`price`、`status`；CHECK：`kind` 列舉、只有計次卡有 `uses`（`uses ≥ 1`），單次票與月票 `uses IS NULL`、`valid_days ≥ 1`、`price ≥ 1`）；`POST/GET/PATCH /api/v1/ticket-types`（下架為 `PATCH` 把 `status` 改為 `inactive`；權限鍵 `manage_ticket_type`）；`GET /api/v1/ticket-types?status=active` 供會員與工作人員；適用場地須為 `usage_mode=entry`；`seed-demo` 追加健身房（容量 60）、泳池（容量 40）與三種票種（單次票、10 次計次卡、30 天月票）。前端：營運主管的票種清單與表單（選票種類型後動態顯示次數欄）。

**Acceptance Criteria:**

**Given** 營運主管已登入
**When** 新增「健身房10次卡」（健身房、`punch_card`、次數 10、有效 90 天、價格 1000、`active`）
**Then** 回 201

**Given** 計次卡但缺次數、單次票或月票卻帶次數、有效天數 0、價格 0
**When** 新增
**Then** 各自回 400 `VALIDATION_ERROR`

**Given** 適用場地為預約制場地（羽球場A）
**When** 新增票種
**Then** 回 422 `TICKET_VENUE_NOT_ENTRY`

**Given** 一張已售出的會員票券，其票種原價 1000、10 次、90 天
**When** 營運主管把票種改為價格 1200、12 次、60 天
**Then** 已售出的會員票券之總次數、剩餘次數、到期日、實付金額皆不變（資料列層級斷言）

**Given** 票種已下架
**When** 會員 `GET /ticket-types?status=active`
**Then** 該票種不在清單內
**And** 已售出的該票種票券仍可用於入場（於 Story 5.5 驗證）

**Given** 工作人員、教練、系統管理員、會員、訪客
**When** 呼叫票種寫入端點
**Then** 訪客 401，其餘 403

### Story 5.2: 會員票券與有效狀態判定

As a 會員,
I want 我的票在到期日當天仍可使用、過期或用完就不可用,
So that 我不會在有效期內被誤拒，也不會用到失效的票。

**對應：** FR 3.2（資料結構）、3.8（派生狀態）｜R3（扣次與到期）、R12｜AD-8、AD-14、AD-4
**分工：** 後端：Alembic 建 `member_ticket`（`member_id`、`ticket_type_id`、`total_uses`、`remaining_uses`、`start_date`、`end_date`、`status`(`active|refunded`)、`amount_payable`、`created_at`；`CHECK (remaining_uses IS NULL OR remaining_uses >= 0)`；索引 `(member_id,status)`）與資料庫 view `member_ticket_effective(on_date)`；`domain` 純函式 `effective_status(ticket, today)` 回傳 `active|expired|exhausted|refunded`。前端：無。

**Acceptance Criteria:**

**Given** 計次卡 `end_date=2026-12-04`、`remaining_uses=3`
**When** `today` 為 2026-12-04 與 2026-12-05
**Then** 分別為 `active` 與 `expired`（R3／R12 邊界：到期日當天仍有效，隔天失效）

**Given** 計次卡 `remaining_uses=0`、尚未過期
**When** 判定
**Then** `exhausted`（R3 邊界：剩 0 次）

**Given** 月票（`remaining_uses IS NULL`）`end_date=2026-12-04`
**When** `today` 為 2026-12-04 與 2026-12-05
**Then** 分別為 `active` 與 `expired`

**Given** `status='refunded'`
**When** 判定
**Then** 一律 `refunded`（不論次數與日期）

**Given** 一組涵蓋上述所有組合的測試資料
**When** 以 SQL view `member_ticket_effective` 篩選有效票券，並與 Python `effective_status` 逐列比對
**Then** 兩者結果完全一致（AD-8：不得各自重寫條件）

**Given** `today` 的取得
**When** 查詢
**Then** 由呼叫端傳入台北日期（Clock），UTC 2026-12-04T16:30 視為台北 12-05（NFR-8）

**Given** 資料庫
**When** 嘗試寫入 `remaining_uses = -1`
**Then** CHECK 約束拒絕

### Story 5.3: 線上購買會員票券

As a 會員,
I want 在線上選擇票種、依我的身分別折扣付款後取得會員票券,
So that 我不必去櫃台排隊就能買票。

**對應：** FR 3.2、5.1｜R2、R11｜AD-6、AD-7、AD-2
**分工：** 後端：access 實作 `PayableSource`（`source_type=member_ticket`）並註冊：`prepare` 驗證票種 `active`、算 `simple_amount(price, 折扣)`（折扣取 Clock 當天已生效最晚一筆）；`apply_paid` 建立 `member_ticket`（`start_date`＝購買日台北日期、`end_date`＝`start_date + valid_days − 1`、剩餘次數依票種類型）；使用 Story 3.2 的 `POST /payments`（`target={ticket_type_id}`）；錯誤 `TICKET_TYPE_UNAVAILABLE`（422）。前端：票券商店頁（上架票種、依自己身分別顯示折後價）→ 付款畫面 → 回「查詢會員票券與入場紀錄」頁。

**Acceptance Criteria:**

**Given** 一般會員，10 次計次卡價格 1000、有效 90 天，NOW=2026-11-05
**When** 付款成功
**Then** 建立 `member_ticket`：`total_uses=10`、`remaining_uses=10`、`start_date=2026-11-05`、`end_date=2027-02-02`（11-05 加 90 天減 1 天）、`amount_payable=1000`
**And** `payment` 新增一列金額 1000、`source_id` 為該 `member_ticket.id`

**Given** 長者會員、同一票種
**When** 付款
**Then** 實付金額 500；票種價格 999、在地居民（0.8）時為 799（799.2 四捨五入）

**Given** 單次票、月票（有效 30 天）
**When** 各自購買
**Then** 單次票 `remaining_uses=1`；月票 `remaining_uses IS NULL`；月票 `end_date` 為購買日＋29 天

**Given** 有效天數為 1 的票種
**When** 購買
**Then** `end_date = start_date`

**Given** 使用者選「付款失敗」
**When** 送出
**Then** 不建立 `member_ticket`、無 `payment`

**Given** 同一個 `Idempotency-Key` 連點兩次付款成功
**When** 送出
**Then** 只建立 1 張 `member_ticket`、1 筆 `payment`（無既有來源列，靠冪等鍵擋重複購買）

**Given** 已下架票種
**When** 預覽或付款
**Then** 回 422 `TICKET_TYPE_UNAVAILABLE`，無任何寫入

**Given** 購買後營運主管把長者折扣改為 0.6
**When** 查詢該票券
**Then** `amount_payable` 仍為購買當下金額

**Given** 付款流程在 `apply_paid` 建立票券後、寫入 `payment` 前發生例外
**When** 交易回滾
**Then** `member_ticket` 與 `payment` 都不存在

### Story 5.4: 櫃台售票

As a 工作人員,
I want 替現場的會員購買票券並以櫃台現場付款,
So that 不使用線上系統的民眾也能當場入場。

**對應：** FR 3.3、1.1、1.7｜R2、R11｜AD-6、AD-7、AD-10｜NFR-9（`payment.staff_id`）
**分工：** 後端：`POST /api/v1/counter/tickets`（`member_no`、`ticket_type_id`），權限鍵 `sell_ticket`；內部呼叫 `payments.pay(method="counter")`，`staff_id` 為該員工；找不到會員回 404 `NOT_FOUND`。前端：櫃台售票頁（輸入會員編號／掃描 → 顯示會員姓名與身分別 → 選票種 → 顯示折後金額 → 確認收款）；找不到會員時提示並連到「代註冊」。

**Acceptance Criteria:**

**Given** 工作人員已登入，會員 M000001 為長者
**When** 售出 1000 元的 10 次計次卡
**Then** 建立 `member_ticket`；`payment` 金額 500、`method=counter`、`staff_id` 為該工作人員

**Given** 同一會員、同一票種
**When** 比較線上購買（Story 5.3）與櫃台售票的實付金額
**Then** 兩者相同（共用 `simple_amount`；以參數化測試涵蓋 4 種身分別）

**Given** 售票成功
**When** 查詢該筆 `payment`
**Then** 含經手員工 `staff_id` 與時間 `created_at`（NFR-9）

**Given** 輸入不存在的會員編號
**When** 售票
**Then** 回 404 `NOT_FOUND`，無任何寫入；前端顯示「請先代為註冊」並連結

**Given** 下架票種
**When** 售票
**Then** 回 422 `TICKET_TYPE_UNAVAILABLE`

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/counter/tickets`
**Then** 一律被拒絕（401／403），不回資料

**Given** 工作人員連點「確認收款」
**When** 前端帶同一 `Idempotency-Key` 送出兩次
**Then** 只建立 1 張票券

### Story 5.5: 刷卡入場（票券驗證與扣次）

As a 工作人員,
I want 選擇入場場地後掃描會員 QR code 或輸入會員編號，系統驗證票券並允許或拒絕入場,
So that 會員憑有效票券入場，次數正確扣除。

**對應：** FR 3.4、1.7｜R3、R7（停權中仍可入場）、R12｜AD-3（扣次鎖）、AD-8、AD-4、AD-10｜NFR-5、NFR-8
**分工：** 後端：Alembic 建 `entry`（`member_id`、`member_ticket_id`、`venue_id`、`entry_at`、`exit_at`；partial unique `(member_id, venue_id) WHERE exit_at IS NULL`；索引 `(venue_id) WHERE exit_at IS NULL`）；`POST /api/v1/venues/{id}/entry-scan`（`member_no`；權限鍵 `entry_scan`）；檢查順序為 找得到會員 → 場地開放且在開放時間內 → 不在場內 → 容量（Story 5.6）→ 票券；選票規則 月票 → 到期日最早的計次卡 → 單次票；鎖定選中的 `member_ticket` 列後扣次；入場時間取自 Clock。錯誤碼 `NOT_FOUND`、`VENUE_CLOSED`（場地未開放或不在開放時間內，`details` 含開放時間）、`NO_VALID_TICKET`、`TICKET_EXPIRED`、`TICKET_EXHAUSTED`、`ALREADY_INSIDE`。前端：工作人員刷卡入場頁（選場地、輸入／掃描會員編號、綠色放行／紅色拒絕大字結果，顯示原因、剩餘次數）。

**Acceptance Criteria:**

**Given** 場地開放 08:00–22:00；會員有一張適用該場地的計次卡（剩 3 次、到期日 = 今天）
**When** NOW=10:00 刷卡入場
**Then** 建立 `entry`（`exit_at` 為空）、剩餘次數變 2
**And** 同一張卡在到期日隔天刷卡則被拒絕 `TICKET_EXPIRED`（R3／R12 邊界）

**Given** 計次卡剩 1 次
**When** 入場成功
**Then** 剩餘次數 0，該卡效力變為 `exhausted`
**And** 以資料庫將該入場紀錄補上 `exit_at` 模擬離場後，再次刷卡被拒絕 `TICKET_EXHAUSTED`（不依賴 Story 5.7）

**Given** 月票有效
**When** 入場、（以資料庫補上 `exit_at` 模擬離場，不依賴 Story 5.7）再入場，共 3 次
**Then** 皆成功且 `remaining_uses` 維持 NULL（R12：不扣次）

**Given** 會員同時有月票、到期日 12-10 的計次卡、到期日 12-01 的計次卡、單次票
**When** 刷卡入場一次
**Then** 使用月票；月票失效後依序用 12-01 計次卡 → 12-10 計次卡 → 單次票（參數化測試）

**Given** 會員只有適用「泳池」的票
**When** 在「健身房」刷卡入場
**Then** 回 422 `NO_VALID_TICKET`，不扣次

**Given** 會員有票但全部已過期（或全部剩 0 次、或只剩已退費票）
**When** 刷卡
**Then** 依序回 `TICKET_EXPIRED`、`TICKET_EXHAUSTED`、`NO_VALID_TICKET`（以最近失效的一張決定原因；已退費視同不存在）

**Given** 場地開放 08:00–22:00
**When** NOW 分別為 07:59、08:00、21:59、22:00 刷卡
**Then** 07:59 與 22:00 回 `VENUE_CLOSED` 且 `details` 含 `reason=outside_hours`、`open_time=08:00`、`close_time=22:00`；08:00 與 21:59 成功
**And** 場地狀態為 `maintenance` 時回 `VENUE_CLOSED`，`details.reason=maintenance`
**And** 場地狀態為 `disabled` 時回 `VENUE_CLOSED`，`details.reason=disabled`
**And** 前端：`outside_hours`→建議行顯示該場地開放時間（`details.open_time`／`close_time`）；`maintenance`／`disabled`→不放建議行

**Given** 會員已有未離場的入場紀錄在同一場地
**When** 再刷卡
**Then** 回 409 `ALREADY_INSIDE`，不扣次
**And** 如果會員是忘了刷卡離場，工作人員先補刷離場（Story 5.7，依實際時數扣次）後可重新入場（UC-20 3a-2）

**Given** 會員的票券所屬票種已下架，但票券本身仍有效
**When** 刷卡
**Then** 可入場（票種下架不影響已售票券）

**Given** 任何拒絕情形
**When** 檢查資料庫
**Then** 沒有 `entry` 新增、沒有任何扣次（整筆回滾）

**Given** 輸入不存在的會員編號
**When** 刷卡
**Then** 回 404 `NOT_FOUND`

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/venues/{id}/entry-scan`
**Then** 一律被拒絕（401／403）

### Story 5.6: 在場人數上限（R4／R14）

As a 營運主管,
I want 場地在場人數達到容量時拒絕入場,
So that 健身房與泳池不會超過安全人數。

**對應：** FR 3.4（容量）｜R4、R14｜AD-3（venue 列鎖）、AD-8、AD-2
**分工：** 後端：`access.occupancy(venue_id)`＝`entry` 中 `exit_at IS NULL` 的筆數（不存欄位）；入場流程先 `SELECT … FOR UPDATE` 鎖 `venue` 列，再算在場人數，滿則回 409 `VENUE_FULL`（`details` 含 `current`、`capacity`），最後才鎖 `member_ticket` 扣次（鎖順序 venue → 來源列）。前端：入場結果面板顯示「目前 60／60」。

**Acceptance Criteria:**

**Given** 健身房容量 60，在場 59 人
**When** 第 60 位會員刷卡
**Then** 成功，在場人數 60

**Given** 在場 60 人
**When** 第 61 位刷卡
**Then** 回 409 `VENUE_FULL`，`details` 為 `current=60`、`capacity=60`
**And** 該會員票券不扣次，沒有 `entry` 新增

**Given** 健身房已滿（60／60）、泳池容量 40 在場 10 人
**When** 會員在泳池刷卡
**Then** 成功（R14：各場地依各自容量；健身房滿不影響泳池）

**Given** 泳池容量 40，在場 40 人
**When** 會員在泳池刷卡
**Then** 回 409 `VENUE_FULL`（R14）

**Given** 把健身房容量改為 61
**When** 在場 60 人時再刷一人
**Then** 成功（容量取自 `venue` 欄位，不寫死 60）

**Given** `venue` 表與 `access` 程式碼
**When** 檢查欄位與快取
**Then** 沒有任何儲存「目前人數」的欄位；人數只由 `occupancy()` 計算（AD-8 守門測試）

**Given** 多個檢查同時失敗（已在場內且場地已滿；或場地已滿且沒有有效票券）
**When** 刷卡
**Then** 分別回 `ALREADY_INSIDE` 與 `VENUE_FULL`（依序：找得到會員 → 開放時間 → 已在場內 → 容量 → 票券；2026-11-05 決定，序位由單元測試固定）

### Story 5.7: 刷卡離場

As a 工作人員,
I want 掃描會員 QR code 或輸入會員編號補登離場時間,
So that 在場人數即時釋出名額給下一位會員。

**對應：** FR 3.5、1.7｜R3、R4｜AD-3（扣次鎖）、AD-8、AD-10
**分工：** 後端：`POST /api/v1/venues/{id}/exit-scan`（`member_no`；權限鍵 `entry_scan`）；找到該會員在該場地 `exit_at IS NULL` 的入場紀錄並填入 Clock 時間；`domain/entry_hours.billable_hours(entry_at, exit_at)` 計算時數（不滿 1 小時以 1 小時計），鎖定 `member_ticket` 列後加扣「時數 − 1」次（月票不扣），次數不足時扣到 0，回應含還差的小時數；錯誤 `NO_ENTRY_RECORD`（404，message「查無在場紀錄」）。前端：工作人員刷卡離場頁（與入場頁同一版型，切換入場／離場）；次數不足時顯示還差幾小時並連到櫃台售票（Story 5.4）。

**Acceptance Criteria:**

**Given** 會員在健身房有未離場入場紀錄
**When** 工作人員刷卡離場
**Then** `exit_at` 為 NOW，健身房在場人數減 1

**Given** 會員沒有未離場的入場紀錄
**When** 刷卡離場
**Then** 回 404 `NO_ENTRY_RECORD`，message「查無在場紀錄」

**Given** 會員的入場紀錄在泳池、卻在健身房刷卡離場
**When** 送出
**Then** 回 404 `NO_ENTRY_RECORD`，泳池紀錄不受影響

**Given** 計次卡入場後剩 5 次，10:00 入場
**When** 分別於 10:40、11:00、11:01、12:30 離場
**Then** 計費時數分別為 1、1、2、3，剩餘次數分別為 5、5、4、3（R3，單元＋整合測試）

**Given** 計次卡入場後剩 1 次，10:00 入場
**When** 12:30 離場（計費 3 小時，須再扣 2 次）
**Then** 離場成功，剩餘次數 0，回應顯示還差 1 小時，由工作人員現場補票（Story 5.4）

**Given** 單次票或月票，10:00 入場
**When** 12:30 離場
**Then** 單次票入場後已為 0 次，回應顯示還差 2 小時；月票 `remaining_uses` 維持 NULL（R12），不顯示差額

**Given** 離場成功
**When** 檢查會員票券
**Then** 不退還次數（即使提早離場）

**Given** 健身房已滿 60／60
**When** 一位會員離場後，另一位會員刷卡入場
**Then** 入場成功（離場釋出名額，R4）

**Given** 離場後同一會員
**When** 再次刷卡入場
**Then** 允許（partial unique 僅限制未離場紀錄）；已離場者再刷離場回 `NO_ENTRY_RECORD`

**Given** 會員、教練、營運主管、系統管理員、訪客
**When** 呼叫 `/venues/{id}/exit-scan`
**Then** 一律被拒絕（401／403）

### Story 5.8: 閉館自動離場

As a 營運主管,
I want 閉館時間到時系統自動為尚未離場的會員補登離場,
So that 隔天開館時在場人數是 0，不會有人被卡在「還在場內」。

**對應：** FR 3.6｜R15｜AD-5、AD-4、AD-2｜NFR-10
**分工：** 後端：實作 job `auto_exit_at_closing(now)`：對 `exit_at IS NULL` 且「入場日（台北）的閉館時間 ≤ now」的 `entry`（`FOR UPDATE SKIP LOCKED`，鎖內重查），逐筆交易將 `exit_at` 設為該入場日的閉館時間（不是 `now`），並依實際時數扣次，次數不足時只扣到 0、不追繳；若閉館時間早於 `entry_at`（開放時間被改過），`exit_at` 取 `entry_at`。前端：無。

**Acceptance Criteria:**

**Given** 健身房閉館 22:00，3 位會員 19:00、20:00、21:30 入場未離場
**When** `run_due_jobs(2026-11-05 21:59)`
**Then** 三筆維持未離場

**Given** 同上
**When** `run_due_jobs(2026-11-05 22:00)`
**Then** 三筆 `exit_at=2026-11-05 22:00`，該場地在場人數為 0（R15）

**Given** 計次卡入場後剩 5 次與剩 1 次的會員皆於 19:00 入場未離場
**When** 閉館 job 於 22:00 執行（計費 3 小時）
**Then** 剩餘次數分別為 3 與 0；後者不追繳、不產生錯誤

**Given** 排程於隔天 2026-11-06 09:00 才補跑
**When** `run_due_jobs`
**Then** `exit_at` 仍為 2026-11-05 22:00（依入場日閉館時間，不是補跑時間）

**Given** 有一位會員已於 21:00 手動離場
**When** 閉館 job 執行
**Then** 該筆 `exit_at` 與已扣次數不變

**Given** job 已執行
**When** 立刻再執行一次
**Then** 無任何變化，不重複扣次（冪等）

**Given** 兩個場地（健身房 22:00 閉館、泳池 21:00 閉館）各有未離場者
**When** `run_due_jobs(21:30)`
**Then** 只有泳池的被補登離場

**Given** 閉館自動離場後
**When** 會員次日再刷卡入場
**Then** 不會被 `ALREADY_INSIDE` 擋住

**Given** dev 環境
**When** 快轉時鐘到 22:00 並觸發 tick
**Then** 展示時可見在場人數歸零

### Story 5.9: 即時在場人數查詢

As a 訪客、會員或員工,
I want 看到各入場制場地目前的在場人數與容量,
So that 我知道現在要不要去運動。

**對應：** FR 3.7、1.7｜R4、R14｜AD-8、AD-12
**分工：** 後端：`GET /api/v1/venues/occupancy`（公開，免登入）：回各 `usage_mode=entry` 且 `status=open` 場地的 `{venue_id, name, current, capacity}`，`current` 由 `occupancy()` 即時計算，不設快取。前端：首頁與各角色頁首的「在場人數」元件，格式「42／60」，每 5 秒輪詢（TanStack Query `refetchInterval`）。

**Acceptance Criteria:**

**Given** 未登入的訪客
**When** `GET /venues/occupancy`
**Then** 回 200，列出健身房與泳池各自的 `current` 與 `capacity`

**Given** 健身房在場 42 人、容量 60
**When** 前端顯示
**Then** 為「42／60」

**Given** 一位會員剛入場成功
**When** 立即查詢（不等待）
**Then** `current` 已 +1；離場後立即 −1（沒有快取，滿足「10 秒內更新」）

**Given** 前端元件
**When** 使用假計時器推進 5 秒
**Then** 觸發重新抓取（元件測試）

**Given** 預約制場地（羽球場）與 `maintenance` 的入場制場地
**When** 查詢
**Then** 不出現在結果中

**Given** 閉館自動離場執行後
**When** 查詢
**Then** `current=0`

### Story 5.10: 查詢會員票券與入場紀錄

As a 會員,
I want 查看我的票券（剩餘次數、到期日、狀態）與最近入場紀錄,
So that 我知道票還能用幾次、什麼時候到期。

**對應：** FR 3.8、1.8（工作人員查詢顯示有效票券）、1.7｜R3、R12｜AD-8、AD-10｜NFR-5、NFR-8
**分工：** 後端：`GET /api/v1/member-tickets/me`、`GET /api/v1/entries/me?limit=`；狀態由 `effective_status`（以台北今日）於讀取時判定，不依賴排程；Story 2.5 的工作人員會員查詢回應追加「狀態為有效的會員票券」（使用 view `member_ticket_effective`）。前端：查詢會員票券與入場紀錄頁（票種、剩餘次數／月票「不限」、啟用日、到期日、狀態）與最近入場紀錄表；工作人員會員查詢結果卡顯示有效票券。「失效」徽章加副標（已過期／次數用完；已退費另有狀態），狀態詞維持「有效／失效」，副標由前端依 `expires_at` 與剩餘次數判斷，無後端改動。

**Acceptance Criteria:**

**Given** 會員有計次卡（剩 7）、月票、已用完的單次票、已過期的計次卡
**When** `GET /member-tickets/me`
**Then** 每張含票種、剩餘次數（月票為 `null`，前端顯示「不限」）、啟用日、到期日、狀態
**And** 狀態依序為 `active`、`active`、`exhausted`、`expired`（前端皆以「有效／失效」中文字典呈現）

**Given** 計次卡到期日 2026-12-04
**When** NOW=2026-12-05 00:00 查詢（排程尚未執行任何工作）
**Then** 狀態已是失效（讀取時判定）

**Given** 會員有 12 筆入場紀錄
**When** `GET /entries/me?limit=10`
**Then** 回最近 10 筆（入場時間遞減），含場地、入場時間、離場時間

**Given** 會員 A 與會員 B
**When** A 查詢
**Then** 只看到自己的票券與入場紀錄

**Given** 工作人員查詢會員 M000001
**When** 該會員有 1 張有效票與 1 張失效票
**Then** 結果只列出 1 張有效票（Story 2.5 的查詢）

**Given** 會員沒有任何票券
**When** 查詢
**Then** 回空陣列；前端顯示空狀態並提供「購買票券」連結

**Given** 訪客、員工
**When** 呼叫 `/member-tickets/me`
**Then** 訪客 401，員工 403

### Story 5.11: 入場人數並行正確性（R8）

As a 專案組員,
I want 在場人數只差 1 人就達容量時，100 個同時刷卡只會有 1 人成功,
So that 我們能證明容量上限由資料庫鎖保證，不會超額也不會多扣次。

**對應：** FR 3.4｜R8、R4、R14、R3｜NFR-1｜AD-3、AD-14
**分工：** 後端：`tests/concurrency/test_entry_race.py`（標記 `R8`、`R4`），100 位各自持有有效計次卡的會員、獨立連線、barrier 同步起跑。前端：無。

**Acceptance Criteria:**

**Given** 健身房容量 60、已在場 59 人，100 位會員各持有剩 5 次的計次卡
**When** 100 個執行緒同時刷卡入場
**Then** 恰有 1 個成功，99 個回 409 `VENUE_FULL`
**And** 在場人數恰為 60（絕不超過容量）
**And** 成功者的計次卡剩 4 次，其餘 99 人的卡仍為 5 次（失敗者不扣次）

**Given** 同一位會員、剩 1 次的計次卡
**When** 100 個執行緒同時以同一會員編號在同一場地刷卡
**Then** 恰有 1 次成功（其餘 `ALREADY_INSIDE`），剩餘次數為 0，不出現負數

**Given** 容量 60、在場 59，同時有 50 人刷卡入場與 1 人刷卡離場
**When** 同時執行
**Then** 任何時刻在場人數 ≤ 60；結束後在場人數 = 59 − 1 + 成功入場數，且成功入場數 ≤ 2

**Given** 健身房與泳池各差 1 人滿，各 100 人同時搶
**When** 同時送出
**Then** 各場地各恰有 1 人成功（R14，容量各自判斷）

**Given** 第一個情境
**When** 重複執行 20 回
**Then** 每回成功數皆為 1

**Given** 所有情境
**When** 檢查回應
**Then** 無 5xx、無死結錯誤（鎖順序 venue → member_ticket 一致）

**Given** 測試報告
**When** 產出
**Then** 列出各情境成功數、失敗數、耗時，供測試報告引用


## Epic 6: 取消與退費（refunds）

會員或工作人員能取消場地預約、申請會員票券退費，系統依規則算出退款並以不可改寫的退款紀錄保存；場地停用時自動取消受影響預約並全額退款。

### Story 6.1: 退款核心與退款紀錄

As a 後端組員,
I want `payments.refund` 以新增退款列的方式完成退款,
So that 所有退款都連結原來源、可追溯，且不會超過付款金額。

**對應：** FR 5.5｜AD-6、AD-2、AD-3｜NFR-7、NFR-9
**分工：** 後端：實作 `payments.refund(uow, actor, source_type, source_id, amount)`（Story 3.1 保留的介面）：鎖定來源列後（鎖順序 member → 來源列 → payment）確認「該來源退款合計＋本次 ≤ 付款合計」，INSERT `type='refund'` 列（來源欄位與 `method` 沿用原付款、`idempotency_key` 為 NULL、工作人員操作時記 `staff_id`），再呼叫該來源的 `apply_refunded`；退款立即完成（模擬）。前端：無（畫面在 Story 6.2、6.3）。

**Acceptance Criteria:**

**Given** 一筆金額 500、`online_sim` 的付款
**When** 退款 200
**Then** 新增一列 `type=refund`、`amount=200`，`source_type`／`source_id`／`method` 與原付款相同，`idempotency_key` 為 NULL
**And** 原付款列不變（NFR-7）

**Given** 已退款 200
**When** 再退 300／再退 301
**Then** 300 成功（合計 500）；301 回 422 `REFUND_EXCEEDS_PAYMENT`，不新增列

**Given** 來源沒有任何 `type=payment` 的列
**When** 呼叫 `refund`
**Then** 回 422 `NO_PAYMENT_TO_REFUND`

**Given** 兩個執行緒同時對同一來源各退剩餘全額
**When** 並行執行（`tests/concurrency`）
**Then** 恰有一個成功，退款合計不超過付款合計

**Given** 工作人員代辦退款
**When** 退款成功
**Then** 退款列的 `staff_id` 為該員工；會員本人操作時為空（NFR-9）

**Given** `apply_refunded` 丟出 `DomainError`
**When** 退款執行
**Then** 整筆回滾，`payment` 無新增

**Given** 金額 0 或負數
**When** 呼叫 `refund`
**Then** 回 422，不新增列（CHECK `amount > 0`）

### Story 6.2: 取消場地預約與退費

As a 會員或工作人員,
I want 取消場地預約並看到可退金額,
So that 取消時清楚知道能退多少，工作人員也不必人工計算。

**對應：** FR 5.3、1.7｜R6、R1｜AD-6、AD-7、AD-10、AD-4｜NFR-5、NFR-9
**分工：** 後端：`domain/refund.py` 的 `reservation_refund(amount, use_date, now)`（退費期限天數取自 `RuleParams`）；`POST /api/v1/reservations/{id}/cancel`（會員本人＝權限鍵 `reserve`；工作人員代為取消＝`cancel_reservation_for_member`）；新增 `GET /api/v1/counter/members/{member_no}/reservations`（權限鍵 `cancel_reservation_for_member`；回該會員未來與進行中預約，供櫃台於會員查詢卡片內代取消）；新增唯讀 `GET /api/v1/payments/refund-preview?source_type=reservation&target=`（本人預約用 `reserve`、工作人員用 `cancel_reservation_for_member`；直接呼叫 `reservation_refund`，回可退金額與計算說明，不寫入任何資料、不需 `Idempotency-Key`；Story 6.3 以 `source_type=member_ticket` 共用）；`pending_payment` 取消不產生退款，`cancel_reason` 為 `member_cancelled`（會員）或 `staff_cancelled`（工作人員）；`confirmed` 取消後呼叫 Story 6.1 的 `refund`；取消後時段立即釋出（EXCLUDE 約束只納入四種占用狀態）。前端：查詢場地預約紀錄頁的「取消」按鈕與確認對話（先呼叫 `refund-preview` 顯示可退金額）、工作人員代取消入口（會員查詢卡片內展開預約清單；代取消不需填原因、不另發通知）。

**Acceptance Criteria:**

**Given** 使用日 2026-11-07 的 `confirmed` 預約（實付 200）
**When** NOW=2026-11-06 23:59:59 取消
**Then** 退款 200（使用日前一天結束前，全額）
**And** 預約為 `cancelled`、`cancel_reason=member_cancelled`，時段可被他人預約

**Given** 同一預約
**When** NOW=2026-11-07 00:00:00（使用日當天、開始前）取消
**Then** 取消成功但無退款列（R6：當天不退）

**Given** 同一預約
**When** NOW 已達或超過開始時間後取消
**Then** 回 422 `CANCEL_AFTER_START`，狀態不變

**Given** `pending_payment` 預約
**When** 取消
**Then** 無退款、無 `payment` 變動，時段立即釋出

**Given** `in_use`、`completed`、`no_show`、`cancelled` 預約
**When** 取消
**Then** 回 422 `RESERVATION_NOT_CANCELLABLE`

**Given** 工作人員代為取消有退款的預約
**When** 取消成功
**Then** `cancel_reason=staff_cancelled`，退款列 `staff_id` 為該員工（NFR-9）

**Given** 會員 A 取消會員 B 的預約
**When** 呼叫
**Then** 回 404；教練、營運主管、系統管理員回 403，訪客 401，皆不回資料

**Given** 取消後被釋出的時段
**When** 另一會員立即預約
**Then** 成功

**Given** 使用日 2026-11-07 的 `confirmed` 預約（實付 200）
**When** NOW=2026-11-06 23:59:59 呼叫 `GET /payments/refund-preview?source_type=reservation`
**Then** 回可退金額 200，預約狀態與 `payment` 皆無變動；NOW=2026-11-07 00:00:00 回 0；`pending_payment` 預約回 0
**And** 會員取他人預約回 404，工作人員用 `cancel_reservation_for_member`，其他角色 403、訪客 401

**Given** 工作人員查詢會員 M000001 的未來預約
**When** 呼叫 `GET /counter/members/M000001/reservations`
**Then** 只回該會員未來與進行中的預約；無 `cancel_reservation_for_member` 者回 403

**Given** 邊界案例（單元測試）
**When** 呼叫 `reservation_refund` 於 use_date 前一天 23:59:59、use_date 00:00:00
**Then** 分別為全額與 0

### Story 6.3: 會員票券退費

As a 會員或工作人員,
I want 申請會員票券退費並看到計算方式,
So that 退費金額一致且有依據，避免爭議。

**對應：** FR 5.4、1.7｜R3（計次卡）、R13（單次票與月票）｜AD-6、AD-7、AD-8、AD-3｜NFR-5、NFR-9
**分工：** 後端：`domain/refund.py` 的 `punch_card_refund(paid, remaining, total, fee_rate)` 與 `single_or_monthly_refund(paid, ever_entered)`；`POST /api/v1/payments/refund`（`source_type=member_ticket`）；先 `GET /api/v1/payments/refund-preview?source_type=member_ticket&target=`（Story 6.2 新增的唯讀試算端點；會員本人用 `request_refund`、工作人員代辦用 `refund_ticket_for_member`；直接呼叫 `punch_card_refund`／`single_or_monthly_refund`，不寫資料）試算（顯示計算方式）；只有經 `member_ticket_effective` 判定為「有效」者可退；手續費比例取 `RuleParams`；鎖 `member_ticket` 列；`MemberTicketPayable.apply_refunded` 將票券改為 `refunded`；工作人員代辦記 `staff_id`。前端：查詢會員票券與入場紀錄頁的「退費」按鈕、試算與確認、工作人員代辦入口。

**Acceptance Criteria:**

**Given** 計次卡付款 1000、總 10 次、剩餘 5 次、手續費 10%
**When** 退費
**Then** 退款 = 1000 × 5 ÷ 10 × (1 − 0.10) = 450

**Given** 付款 999、總 7 次、剩餘 3 次
**When** 退費
**Then** 退款為 999 × 3 ÷ 7 × 0.9 四捨五入到整數元，且不超過付款金額（單元測試）

**Given** 未曾入場的單次票或月票
**When** 退費
**Then** 全額退款（R13）

**Given** 已入場過的月票
**When** 退費
**Then** 回 422 `TICKET_USED_NOT_REFUNDABLE`（「已使用的月票不可退費」）

**Given** 已過到期日、次數用完（含已入場的單次票）或已退費的票券
**When** 退費
**Then** 回 422 `TICKET_NOT_REFUNDABLE`（不是「有效」）

**Given** 退費成功
**When** 該會員用該票券刷卡入場
**Then** 被拒絕，票券狀態為 `refunded`

**Given** 兩次連續送出同一張票券的退費
**When** 並行或先後執行
**Then** 只有第一次成功，第二次回 422 `TICKET_NOT_REFUNDABLE`

**Given** 工作人員代辦
**When** 退費成功
**Then** 退款列 `staff_id` 為該員工（NFR-9）

**Given** 會員 A 對會員 B 的票券退費
**When** 呼叫
**Then** 回 404；教練、營運主管、系統管理員 403；訪客 401

**Given** 退款金額
**When** 檢查付款紀錄
**Then** 同一來源退款合計不超過付款合計（Story 6.1）

### Story 6.4: 場地停用時取消既有場地預約

As a 系統管理員,
I want 將場地改為維修中或停用時，自動取消受影響的預約、全額退款並通知會員,
So that 會員不會到場才發現場地不能用，也不必自行申請退費。

**對應：** FR 2.8、2.1、1.7｜R6｜AD-2、AD-6、AD-11｜NFR-5、NFR-9
**分工：** 後端：`PATCH /api/v1/venues/{id}`（`status`）改為 `maintenance`／`disabled` 時，若有未來（開始時間在現在之後）的 `pending_payment`、`confirmed` 預約：未帶 `confirm=true` 時回 409 `VENUE_HAS_FUTURE_RESERVATIONS` 並列出受影響預約；帶 `confirm=true` 時於同一交易內全部改為 `cancelled`（`cancel_reason=venue_closed`）、`confirmed` 者呼叫 Story 6.1 全額退款、對每位會員 `Notifier.notify`（`reservation_venue_closed`，payload／content 帶原因：維修中或停用）；不呼叫 compliance。前端：維護場地頁的狀態變更確認對話，列出受影響預約與退款總額。

**Acceptance Criteria:**

**Given** 場地有 2 筆未來 `pending_payment`、3 筆未來 `confirmed` 預約
**When** 系統管理員改為 `maintenance` 且未確認
**Then** 回 409 `VENUE_HAS_FUTURE_RESERVATIONS`，`details` 列出 5 筆，場地狀態與預約都不變

**Given** 同上情境
**When** 帶 `confirm=true` 再送出
**Then** 5 筆皆 `cancelled` 且 `cancel_reason=venue_closed`；3 筆 `confirmed` 各有一筆全額退款，2 筆 `pending_payment` 無退款
**And** 每位受影響會員各收到一則通知，內容載明原因（維修中或停用）；沒有違規紀錄產生

**Given** 使用日為今天、距開始不足 1 天的 `confirmed` 預約
**When** 場地停用
**Then** 仍全額退款（不受 R6「當天不退」限制）

**Given** 已 `completed`、`cancelled`、`in_use` 或開始時間已過的預約
**When** 場地停用
**Then** 不受影響

**Given** 退款或通知任一步失敗
**When** 場地停用執行中
**Then** 整筆回滾，場地狀態與預約維持原狀

**Given** 場地沒有未來預約
**When** 改為 `disabled`
**Then** 直接成功，不需確認

**Given** 工作人員、營運主管、會員、教練、訪客
**When** 呼叫 `PATCH /venues/{id}`
**Then** 一律被拒絕（401／403）

**Given** 已改為 `maintenance` 的場地
**When** 會員查詢空檔或建立預約
**Then** 時段為 `closed`、預約被拒（Story 4.4、4.5）


## Epic 7: 違規與停權（compliance）

場地預約未到場與課程缺席自動記點，累積達門檻自動停權；會員看得到自己的違規紀錄與停權結束日，員工能在申訴成立時撤銷。

### Story 7.1: 未到場判定與記點

As a 系統,
I want 在場地預約過了可點交時間仍未點交，或課程被標缺席時，建立違規紀錄並記 1 點,
So that 熱門資源被浪費時有明確的約束機制。

**對應：** FR 6.1｜R7、R16（逾時取消不記點）｜AD-5、AD-2、AD-8、AD-11｜NFR-8、NFR-10
**分工：** 後端：Alembic 建 `violation`（`member_id`、`source_type`、`source_id`、`reason`、`created_at`、`revoked`、`revoke_reason`、`revoked_by`、`revoked_at`；partial unique `(source_type, source_id) WHERE revoked = false`；CHECK 撤銷欄位一致）與 `suspension`（`member_id`、`start_date`、`end_date`、`cancelled`、`created_at`）；compliance 公開函式 `record_violation(uow, member_id, source_type, source_id, reason, now)`（同交易寫違規、通知 `violation_recorded`，並呼叫 Story 7.2 的停權判定）；排程 job `mark_no_show`：`confirmed` 且 `now > start_at + 點交後分鐘數` 的預約改為 `no_show` 並記點。前端：無（畫面在 Story 7.3、7.4）。

**Acceptance Criteria:**

**Given** 預約 19:00–20:00 為 `confirmed`
**When** `run_due_jobs` 於 19:15:00 與 19:15:01 各執行一次
**Then** 19:15:00 時仍為 `confirmed`（仍可點交）；19:15:01 改為 `no_show` 並新增一筆違規紀錄、一則通知

**Given** `no_show` 的預約
**When** 查詢場地空檔
**Then** 其時段可被他人預約（`no_show` 不占用，EXCLUDE 不含此狀態）

**Given** 連續兩次執行 `mark_no_show`
**When** 第二次執行
**Then** 無新增違規紀錄（冪等）

**Given** 已有一筆未撤銷的同來源違規紀錄
**When** 再次對同來源 `record_violation`
**Then** 被 partial unique 擋下，不重複記點

**Given** 因逾時未繳費被取消的預約
**When** `expire_pending_reservations` 執行
**Then** 不產生違規紀錄（Story 4.8）

**Given** `record_violation` 後通知寫入失敗
**When** 交易回滾
**Then** 違規紀錄與預約狀態都不變

**Given** 已點交（`in_use`）或已付款後被取消的預約
**When** `mark_no_show` 執行
**Then** 不處理

### Story 7.2: 自動停權與停權檢查

As a 系統,
I want 違規點數達 3 點時自動停權 30 天,
So that 停權規則一致執行，不需人工判斷。

**對應：** FR 6.2｜R7｜AD-8、AD-9、AD-2、AD-4、AD-15｜NFR-8
**分工：** 後端：點數與停權狀態皆為派生值（不存於 `member`）：`points(member_id)`＝最近一次未取消停權開始後、未撤銷的 `violation` 筆數（沒有停權過則全部）；`active_suspension(member_id, now)`＝`start_date ≤ 今天 ≤ end_date` 且未取消；`record_violation` 內：點數達 `suspension_threshold`（預設 3）且目前不在停權時 INSERT `suspension`（`start_date`＝今天，`end_date`＝今天＋`suspension_days`（預設 30）−1，結束日含當天，與票券到期日算法一致）並通知 `suspension_started`（含結束日）；`assert_not_suspended(uow, member_id, today)` 拋 `SUSPENDED`（422，details 含結束日）；接入 Story 4.5 的預約檢查 ③ 與 Story 8.3、8.4 的報名；門檻與天數取自 `RuleParams`。前端：被拒絕時顯示停權結束日。

**Acceptance Criteria:**

**Given** 會員已有 2 點，再被記 1 點
**When** `record_violation`
**Then** 建立停權：`start_date`＝今天，通知內含停權結束日；點數歸零（只計停權開始後）

**Given** 停權中的會員
**When** 預約場地或報名課程（含加入候補）
**Then** 回 422 `SUSPENDED`，details 含停權結束日

**Given** 停權中的會員
**When** 刷卡入場／取消既有預約或報名
**Then** 皆可正常執行（R7）

**Given** 停權中再被記 1 點
**When** `record_violation`
**Then** 違規紀錄照常建立，但不延長停權、不新增停權列

**Given** 停權結束日的隔天（Clock 快轉）
**When** 會員預約
**Then** 成功（期滿自動解除，不靠排程）；此時若再被記點使點數達 3，開始新的停權

**Given** 停權前已建立的 `confirmed` 預約與已報名
**When** 停權開始
**Then** 維持有效，不被取消

**Given** 門檻改為 2 點（`RuleParams`）
**When** 記第 2 點
**Then** 即停權，程式未改動

**Given** 兩個請求同時使該會員達 3 點
**When** 並行執行
**Then** 只產生一筆停權（鎖會員列，AD-3 鎖順序）

### Story 7.3: 違規紀錄查詢與撤銷

As a 會員、工作人員或營運主管,
I want 會員看自己的違規紀錄，員工在申訴成立時撤銷,
So that 誤判可以更正，會員權益受到保障。

**對應：** FR 6.3、1.7｜R7｜AD-8、AD-10、AD-2｜NFR-5、NFR-9
**分工：** 後端：`GET /api/v1/violations`（會員只看本人；工作人員、營運主管可依會員查詢）；`POST /api/v1/violations/{id}/revoke`（權限鍵 `revoke_violation`：工作人員、營運主管；`reason` 必填）；撤銷後重算點數，若被撤銷者計入目前停權的門檻點數（該次停權開始前、上一次未取消停權之後的未撤銷違規）則將 `suspension.cancelled` 設為真；`revoke_by_source(uow, source_type, source_id, actor, reason)` 供 Story 8.8 由教練呼叫（不經過員工撤銷權限）。前端：會員的「我的違規紀錄」頁；員工的違規查詢與撤銷對話（原因必填）。

**Acceptance Criteria:**

**Given** 會員有 2 筆違規（1 筆已撤銷）
**When** 會員呼叫 `GET /violations`
**Then** 回自己的 2 筆，標示是否已撤銷與撤銷原因

**Given** 會員 A 以其他會員編號查詢
**When** 呼叫
**Then** 回 403（指定其他會員）

**Given** 一筆未撤銷違規
**When** 工作人員撤銷但 `reason` 為空或全空白
**Then** 回 422 `REASON_REQUIRED`，狀態不變

**Given** 一筆未撤銷違規
**When** 工作人員撤銷並填原因
**Then** `revoked=true`，`revoked_by`、`revoked_at`、`revoke_reason` 皆有值（NFR-9）

**Given** 會員因 3 點停權中，撤銷其中任一筆計入該次停權門檻的違規
**When** 撤銷成功
**Then** 停權立即取消（`cancelled=true`），點數恢復為該次停權開始前的計算結果

**Given** 停權之後才發生的違規
**When** 撤銷它
**Then** 停權不取消

**Given** 已撤銷的違規
**When** 再撤銷
**Then** 回 409 `ALREADY_REVOKED`

**Given** 教練、系統管理員、會員、訪客
**When** 呼叫 `POST /violations/{id}/revoke`
**Then** 教練與系統管理員 403、會員 403、訪客 401，不回資料

**Given** 撤銷後同來源再次需要記點
**When** `record_violation`
**Then** 因舊紀錄已撤銷，partial unique 不阻擋，可新增一筆

### Story 7.4: 個人頁與會員查詢顯示違規點數與停權

As a 會員或工作人員,
I want 在個人頁與會員查詢結果看到違規點數與停權結束日,
So that 會員知道自己的處境，工作人員能即時回答詢問。

**對應：** FR 1.3、1.8、6.2｜AD-8、AD-10｜NFR-5
**分工：** 後端：`GET /members/me` 加入 `violation_points`、`suspension_end_date`（無停權為 null）；`GET /members?q=` 結果加入同兩欄；`GET /api/v1/members/{id}/suspension`（工作人員、營運主管）。前端：個人頁顯示點數與結束日；工作人員會員卡片顯示同資訊。

**Acceptance Criteria:**

**Given** 會員有 2 點、無停權
**When** `GET /members/me`
**Then** `violation_points=2`、`suspension_end_date=null`

**Given** 會員停權中
**When** `GET /members/me`
**Then** 含停權結束日，點數為停權開始後的計算結果

**Given** 工作人員以會員編號查詢
**When** `GET /members?q=`
**Then** 結果含基本資料、身分別、有效會員票券、違規點數與停權結束日

**Given** 會員 A 呼叫 `GET /members/{B}/suspension`
**When** 呼叫
**Then** 回 403；教練與系統管理員 403；訪客 401


## Epic 8: 團體課程與候補（courses）

營運主管能維護課程與場次；會員能報名、額滿時候補、取消與查詢；系統自動遞補並限時付款；教練能查名單與點名；100 人搶最後名額只有 1 人成功。

> 本 Epic 的課程場次測試固定使用：課程「瑜珈入門」（教室＝韻律教室，容量 20，開放 08:00–22:00；教練 C01；名額 2；價格 400），場次 S1＝2026-11-08（週日）10:00–11:00（NOW=2026-11-05 10:00，距開始遠超過 2 小時）。

### Story 8.1: 課程維護

As a 營運主管,
I want 新增、查詢、修改與下架課程,
So that 會員看到最新且正確的課程資訊。

**對應：** FR 4.1、1.7｜AD-1、AD-10、AD-14、AD-15｜NFR-5
**分工：** 後端：Alembic 建 `course`（`name`、`coach_id`、`classroom_id`、`seat_limit`、`price`、`description`、`status` active／inactive）與 `course_session`（`course_id`、`classroom_id`、`coach_id`、`session_date`、`start_at`、`end_at`、`status` open／cancelled；兩條 EXCLUDE：同教室、同教練在 `status='open'` 時間不重疊）；`GET／POST／PATCH /api/v1/courses`（權限鍵 `manage_course`＝營運主管）；`CourseService` 檢查教練（`staff.role=coach` 且 `status=active`）、教室（`usage_mode=course`，否則 `COURSE_VENUE_NOT_CLASSROOM`）、名額 ≤ 教室容量（否則 `SEAT_LIMIT_EXCEEDS_CAPACITY`）；改教練或教室時同交易更新未來場次，衝突則整筆拒絕。新增唯讀 `GET /api/v1/coaches`（權限鍵 `manage_course`，只回啟用中教練的 id 與姓名；員工清單權限不動）。前端：課程清單與新增／編輯表單（教練下拉用 `GET /coaches`，教室下拉）、下架按鈕。

**Acceptance Criteria:**

**Given** 營運主管已登入
**When** 新增課程（名稱、教練 C01、韻律教室、名額 2、價格 400、說明）
**Then** 回 201，`status=active`

**Given** 教練欄位選擇角色非 `coach` 或已停用的員工
**When** 新增或修改
**Then** 回 422 `INVALID_COACH`

**Given** 教室為預約制或入場制場地
**When** 新增課程
**Then** 回 422 `COURSE_VENUE_NOT_CLASSROOM`

**Given** 教室容量 20
**When** 名額設為 21／20
**Then** 21 回 422 `SEAT_LIMIT_EXCEEDS_CAPACITY`；20 成功

**Given** 課程有未來場次，將教練改為 C02 且 C02 同時段已有其他場次
**When** 修改
**Then** 回 409 `COURSE_SCHEDULE_CONFLICT`，`details` 列出衝突場次，課程與所有場次都不變

**Given** 修改教練或教室且無衝突
**When** 修改
**Then** 課程與未來 `open` 場次的 `coach_id`／`classroom_id` 同步更新；已過去或已停課的場次不動

**Given** 課程下架
**When** 會員報名其場次（Story 8.3）
**Then** 被拒絕；但已排定的場次與既有報名不受影響

**Given** 工作人員、教練、系統管理員、會員、訪客
**When** 呼叫 `/courses` 任一端點
**Then** 訪客 401，其餘 403，不回資料

### Story 8.2: 課程場次排定與停課

As a 營運主管,
I want 為課程排定場次，必要時將場次停課,
So that 能彈性安排開課時間，停課時已報名的會員自動退款並收到通知。

**對應：** FR 4.2、1.9、1.7｜R1、R6｜AD-3、AD-2、AD-6、AD-11｜NFR-5、NFR-9
**分工：** 後端：`POST /api/v1/courses/{id}/sessions`（`start_at`、`end_at`）、`POST /api/v1/sessions/{id}/cancel`；`domain/time_slots.within_venue_hours`（同一天、落在教室開閉館時間內，不要求整點）；EXCLUDE 違反轉 `COURSE_SCHEDULE_CONFLICT`；停課在同交易內：場次→`cancelled`，所有有效報名→`cancelled`，`enrolled` 者呼叫 Story 6.1 全額退款，`waitlisted`／`pending_payment` 不退款，每位會員通知 `session_cancelled`。前端：場次排定表單、場次清單（用 `GET /sessions` 的進階參數，見 Story 8.3）與停課確認（顯示受影響人數與退款總額）。

**Acceptance Criteria:**

**Given** 教室 08:00–22:00
**When** 排定 2026-11-08 07:00–08:00／21:30–22:30／跨日場次
**Then** 皆回 422 `OUTSIDE_OPENING_HOURS`；排 10:00–11:00 成功

**Given** 同教室已有 10:00–11:00 的 `open` 場次
**When** 排定 10:30–11:30／11:00–12:00
**Then** 前者回 409 `COURSE_SCHEDULE_CONFLICT`；後者成功（頭尾相接不算衝突）

**Given** 同教練在其他教室已有 10:00–11:00 的場次
**When** 排定同教練 10:30–11:30
**Then** 回 409 `COURSE_SCHEDULE_CONFLICT`

**Given** 已停課（`cancelled`）的場次時段
**When** 另一場次排在同教室同時段
**Then** 成功（EXCLUDE 只作用於 `open`）

**Given** 場次有 2 位 `enrolled`（各付 400）、1 位 `waitlisted`、1 位 `pending_payment`
**When** 營運主管停課
**Then** 4 筆報名皆 `cancelled`；2 位 `enrolled` 各有一筆 400 的退款；候補與待繳費者無退款
**And** 4 位會員各收到一則 `session_cancelled` 通知

**Given** 停課過程中任一步失敗
**When** 交易回滾
**Then** 場次與報名維持原狀，無退款列

**Given** 已停課的場次
**When** 再停課
**Then** 回 409 `SESSION_ALREADY_CANCELLED`

**Given** 工作人員、教練、系統管理員、會員、訪客
**When** 呼叫排定或停課端點
**Then** 訪客 401，其餘 403

### Story 8.3: 瀏覽與報名課程

As a 會員,
I want 瀏覽未來的課程場次與剩餘名額並付款報名,
So that 能找到適合的課程並確定取得名額。

**對應：** FR 4.3、5.1、1.7｜R7、R8、R11｜AD-3、AD-6、AD-7、AD-2、AD-12｜NFR-1、NFR-5
**分工：** 後端：`GET /api/v1/sessions`（會員；只列課程未下架、狀態 `open`、尚未開始的場次；具 `manage_course` 者可帶 `status`（開課／已停課／已結束）、`from`、`to`、`course_id` 看全部場次並附報名與候補人數，會員呼叫時這些參數無效且不回人數，不另設 `/manager/sessions`；含教練、教室、時間、剩餘名額、依身分別算的實付金額）；Alembic 建 `enrollment`（`member_id`、`session_id`、`status`、`enrolled_at`、`amount_payable`、`payment_deadline`；partial unique `(member_id, session_id) WHERE status IN ('enrolled','waitlisted','pending_payment','attended','absent')`；索引 `(session_id, status, enrolled_at)`）；`EnrollmentPayable`（註冊進 Story 3.1 的 registry，`source_type=enrollment`）：`prepare` 鎖 `course_session` 列→停權檢查（`assert_not_suspended`）→場次條件→無有效報名→占用名額（`enrolled`＋`attended`＋`absent`＋`pending_payment`）< 名額，否則 `SESSION_FULL`（409）；金額用 `pricing.simple_amount(price, 交易當天折扣)`；`apply_paid` 建立 `enrolled` 並寫入 `amount_payable`；沿用 `POST /payments`。前端：課程場次清單與報名流程（接 Story 3.2 付款畫面）；額滿時詢問是否加入候補。

**Acceptance Criteria:**

**Given** 一般會員、S1 剩餘 2 個名額
**When** 報名並選「付款成功」
**Then** 回成功；`enrollment.status=enrolled`、`amount_payable=400`；`payment` 一列 400、`source_type=enrollment`

**Given** 長者會員
**When** 報名同一場次
**Then** 實付 200（400 × 0.5）

**Given** 付款選「付款失敗」
**When** 送出
**Then** 無 `enrollment`、無 `payment`

**Given** 停權中的會員
**When** 報名
**Then** 回 422 `SUSPENDED`，不扣款

**Given** 會員對 S1 已有 `enrolled`、`waitlisted` 或 `pending_payment`
**When** 再報名
**Then** 回 409 `ALREADY_ENROLLED`（以及 partial unique 作為最終防線）

**Given** 課程已下架、場次 `cancelled` 或場次已開始
**When** 報名
**Then** 皆回 422，不扣款（`COURSE_INACTIVE`、`SESSION_NOT_OPEN`、`SESSION_STARTED`）

**Given** S1 名額已滿（2 位 `enrolled`）
**When** 第三位會員付款報名
**Then** 回 409 `SESSION_FULL`，整筆回滾、無 `payment`，前端詢問是否加入候補

**Given** 名額計算
**When** 場次有 1 位 `pending_payment`、1 位 `attended`、0 位 `cancelled`
**Then** 已占用 2，視為額滿（待繳費占名額；已取消不占）

**Given** 同一會員雙擊送出（相同 `Idempotency-Key`）
**When** 兩個請求
**Then** 只建立一筆報名與一筆付款，第二個回第一次的結果

**Given** 訪客、員工
**When** 呼叫報名
**Then** 訪客 401、員工 403

### Story 8.4: 額滿候補與候補截止

As a 會員,
I want 在場次額滿時加入候補並看到順位，不需先付款,
So that 不必一直刷新等待名額，也不會白付錢卻上不到課。

**對應：** FR 4.4、1.9｜R5、R7｜AD-8、AD-5、AD-4、AD-2、AD-11｜NFR-8、NFR-10
**分工：** 後端：`POST /api/v1/sessions/{id}/waitlist`（鎖場次列；建立 `waitlisted`、`amount_payable` 為 NULL、`enrolled_at`＝現在）；候補順位為派生值：同場次 `waitlisted` 依 `(enrolled_at, id)` 排序的名次（不存欄位）；排程 job `cancel_waitlist_at_cutoff`：距場次開始 ≤ 2 小時（`RuleParams` 候補截止）仍為 `waitlisted` 者改為 `cancelled` 並通知 `waitlist_cancelled`。距開始 ≤ 2 小時（含剛好 2 小時）＝已截止，加入候補與遞補一致。前端：額滿時的「加入候補」按鈕與說明文字、候補順位顯示。

**Acceptance Criteria:**

**Given** S1 額滿、距開始 3 天
**When** 會員加入候補
**Then** 回成功，狀態 `waitlisted`，順位 1；沒有任何 `payment`

**Given** 兩位會員先後加入候補
**When** 查詢順位
**Then** 先加入者順位 1、後者順位 2

**Given** S1 尚有名額
**When** 加入候補
**Then** 回 422 `SESSION_NOT_FULL`

**Given** 場次開始前 2 小時 01 分／2 小時 00 分
**When** 額滿狀態下加入候補
**Then** 前者成功；後者回 422 `WAITLIST_CLOSED`（前端主訊息「距開始 2 小時以內，已額滿且不開放候補」）

**Given** 停權中的會員
**When** 加入候補
**Then** 回 422 `SUSPENDED`

**Given** 會員已有有效報名
**When** 加入候補
**Then** 回 409 `ALREADY_ENROLLED`

**Given** 2 位候補，場次 10:00 開始
**When** `run_due_jobs` 於 07:59:59 與 08:00:00 執行
**Then** 07:59:59 時仍為 `waitlisted`；08:00:00 兩者皆 `cancelled`，各收到通知，沒有退款（未付款），不記違規點數

**Given** 候補被取消後
**When** 重複執行 job
**Then** 無副作用（冪等）

### Story 8.5: 取消報名

As a 會員,
I want 在場次開始前取消自己的報名,
So that 臨時有事時能釋出名額，並依規則取得退款。

**對應：** FR 4.5、5.5、1.7｜R5、R6｜AD-3、AD-6、AD-7、AD-4、AD-2｜NFR-5、NFR-8
**分工：** 後端：`POST /api/v1/enrollments/{id}/cancel`（本人；鎖 session 列→報名列）；`domain/refund.py` 的課程退款判斷（開始前 24 小時含剛好 24 小時＝全額，否則 0；24 小時取自 `RuleParams` 的取消退費期限）；`enrolled` 取消後呼叫 Story 6.1 退款；取消 `enrolled`／`pending_payment` 後呼叫 Story 8.6 的 `promote_waitlist`；取消 `waitlisted` 不退款、不觸發遞補（候補順位由派生值自然前移）。前端：查詢報名紀錄頁的「取消報名」與確認（顯示可退金額）。

**Acceptance Criteria:**

**Given** `enrolled`（已付 400），場次 2026-11-08 10:00 開始
**When** NOW=2026-11-07 10:00:00（剛好 24 小時）取消
**Then** 退款 400，報名 `cancelled`

**Given** 同一報名
**When** NOW=2026-11-07 10:00:01 取消
**Then** 取消成功但無退款

**Given** 場次已開始
**When** 取消
**Then** 回 422 `SESSION_STARTED`，狀態不變

**Given** `waitlisted` 報名
**When** 取消
**Then** 無退款；其餘候補者順位依序前移

**Given** `pending_payment` 報名
**When** 取消
**Then** 無退款；名額釋出後觸發遞補（Story 8.6）

**Given** 已 `cancelled`、`attended`、`absent` 的報名
**When** 取消
**Then** 回 422 `ENROLLMENT_NOT_CANCELLABLE`

**Given** 會員 A 取消會員 B 的報名
**When** 呼叫
**Then** 回 404；員工 403；訪客 401

**Given** 取消後場次有候補且距開始 > 2 小時
**When** 取消成功
**Then** 同交易內候補第 1 位改為 `pending_payment`（Story 8.6）

### Story 8.6: 候補自動遞補與逾期處理

As a 系統,
I want 名額釋出時依候補順位自動遞補、保留名額並限時付款,
So that 名額公平遞補，不需要人工處理。

**對應：** FR 4.6、4.4、1.9、5.1｜R5、R7、R11、R16｜AD-3、AD-5、AD-6、AD-7、AD-2、AD-11、AD-4｜NFR-1、NFR-8、NFR-10
**分工：** 後端：`EnrollmentService.promote_waitlist(uow, session_id, now)`（只在 `場次開始 − now > 2 小時` 時遞補；有空位且有候補就逐一處理：依 `(enrolled_at, id)` 取第 1 位；若該會員停權中則改 `cancelled`（不記點）並繼續下一位；否則改 `pending_payment`、`payment_deadline`＝`min(now + 繳費期限, 場次開始)`、`amount_payable` 依遞補當下身分別折扣、通知 `waitlist_promoted`（含繳費期限））；`EnrollmentPayable.prepare` 支援 `target={'enrollment_id'}`（須本人、`pending_payment`、`now < payment_deadline`）；`apply_paid` 將既有列改為 `enrolled`；排程 job `expire_pending_enrollments`：`pending_payment` 且 `payment_deadline ≤ now` → `cancelled`、通知 `promotion_expired`、不記點，再呼叫 `promote_waitlist`。前端：查詢報名紀錄頁的待繳費列顯示期限與「前往付款」，剩餘時間以 `server_now`（Story 8.9）計算；遞補通知只寫時間點、不放剩餘時間，通知可點擊→我的紀錄／課程報名；遞補後的待繳費同時出現在會員首頁「待繳費」區（Story 4.10）。

**Acceptance Criteria:**

**Given** S1 額滿，A 候補順位 1、B 順位 2，另一位 `enrolled` 的 X 取消（距開始 3 天）
**When** 取消成功
**Then** A 變 `pending_payment`、`payment_deadline`＝`min(取消時間＋24 小時, 場次開始)`；A 收到通知；B 仍為 `waitlisted`、順位前移為 1

**Given** 距場次開始 2 小時 01 分／2 小時 00 分時釋出名額
**When** `promote_waitlist`
**Then** 前者遞補；後者不遞補（名額保持釋出）

**Given** 場次距開始 20 小時，遞補時間＝現在
**When** 計算 `payment_deadline`
**Then** 為場次開始時間（不晚於開始，而不是現在＋24 小時）

**Given** A 為 `pending_payment`
**When** A 在期限內付款成功（`enrollment_id`）
**Then** 報名改為 `enrolled`，`payment` 一列，金額為遞補當下折扣後的 `amount_payable`

**Given** A 的 `payment_deadline` 為 T
**When** `run_due_jobs` 於 T−1 秒與 T 各執行
**Then** T−1 秒時仍 `pending_payment`；T 時改為 `cancelled`（剛好到期視為逾期），不記違規點數
**And** 若距開始 > 2 小時，B 同交易被遞補；否則名額保持釋出

**Given** 輪到的候補者在停權期間
**When** 遞補
**Then** 該報名改為 `cancelled`（不記點），由下一位候補遞補

**Given** 同時釋出 2 個名額、有 3 位候補
**When** `promote_waitlist`
**Then** 順位 1、2 被遞補，順位 3 仍候補；同一人不會被遞補兩次

**Given** 待繳費報名
**When** 計算場次名額
**Then** 它占用名額，其他會員無法報名該名額（Story 8.3）

**Given** A 逾期當下按下付款與 job 取消並行（`tests/concurrency`）
**When** 兩者競爭
**Then** 結果只有兩種：已付款且 `enrolled`，或已取消且無 `payment`

**Given** 非本人或已逾期的 `enrollment_id`
**When** 付款
**Then** 本人以外 404；逾期 422 `PAYMENT_DEADLINE_PASSED`

### Story 8.7: 教練課表與報名名單

As a 教練,
I want 查看自己負責的場次與每場的報名名單,
So that 能事先掌握上課人數，做好課程準備。

**對應：** FR 4.7、1.7｜AD-10｜NFR-5
**分工：** 後端：`GET /api/v1/coach/sessions`（權限鍵 `view_own_schedule`；只回 `coach_id＝本人` 的場次）、`GET /api/v1/sessions/{id}/roster`（權限鍵 `view_roster`；本人授課場次；名單含 `enrolled`、`attended`、`absent`，每列回傳 `member_no`、`name`、`enrollment_id`，另回已報名人數、名額、候補人數）。前端：教練的課表頁與名單頁（欄位順序「會員編號→姓名→出缺席」，不顯示電話等個資）。

**Acceptance Criteria:**

**Given** 教練 C01 有 2 個場次、C02 有 1 個場次
**When** C01 呼叫 `GET /coach/sessions`
**Then** 只回自己的 2 個場次

**Given** S1 有 2 位 `enrolled`、1 位 `waitlisted`、1 位 `cancelled`
**When** C01 查名單
**Then** 名單列出 2 位會員；摘要顯示已報名 2、名額 2、候補 1

**Given** C01 查 C02 的場次名單
**When** 呼叫
**Then** 回 404（不洩漏存在性）

**Given** 會員、工作人員、營運主管、系統管理員、訪客
**When** 呼叫這兩個端點
**Then** 訪客 401，其餘 403，不回資料

### Story 8.8: 課程點名

As a 教練,
I want 在場次當天將每位報名會員標為出席或缺席,
So that 點名快速完成，缺席紀錄成為違規記點的依據。

**對應：** FR 4.8、6.1、6.3、1.7｜R7｜AD-4、AD-2、AD-10｜NFR-5、NFR-8
**分工：** 後端：`POST /api/v1/sessions/{id}/roll-call`（`marks: [{enrollment_id, result}]`；權限鍵 `take_attendance`，僅本人授課場次）；可點名窗口：場次開始前 30 分鐘至當日結束（台北時間 23:59:59）；只處理 `enrolled`／`attended`／`absent`；標 `absent` 時同交易呼叫 Story 7.1 的 `record_violation`（來源 `enrollment`）；當日內由 `absent` 改 `attended` 時呼叫 Story 7.3 的 `revoke_by_source`（原因「點名更正」、操作者為該教練）。前端：點名頁（逐一標記出席／缺席）。

**Acceptance Criteria:**

**Given** 場次 2026-11-08 10:00 開始
**When** NOW=09:29:59／09:30:00 點名
**Then** 前者回 422 `ROLL_CALL_NOT_OPEN`；後者成功

**Given** NOW=2026-11-08 23:59:59／2026-11-09 00:00:00
**When** 點名
**Then** 前者成功；後者回 422 `ROLL_CALL_CLOSED`

**Given** 一位 `enrolled` 會員被標 `absent`
**When** 點名
**Then** 狀態 `absent`，建立一筆違規紀錄並通知（Story 7.1）

**Given** 該會員已被標 `absent`
**When** 教練當日改標 `attended`
**Then** 對應違規紀錄被撤銷，`revoke_reason` 為「點名更正」、`revoked_by` 為該教練的員工編號，點數依 FR 6.3 重算；不需要員工撤銷權限

**Given** 當日結束時仍有 `enrolled`（未點名）者
**When** 當日結束
**Then** 狀態維持 `enrolled`，不記點

**Given** 標示 `cancelled` 或 `waitlisted` 的報名
**When** 點名
**Then** 回 422 `ENROLLMENT_NOT_ROLLCALLABLE`，整筆點名回滾，所有標記都不生效

**Given** 教練 C02 對 C01 的場次點名
**When** 呼叫
**Then** 回 404；其他角色 403；訪客 401

### Story 8.9: 查詢報名紀錄

As a 會員,
I want 查看自己的報名、候補順位與出缺席紀錄,
So that 隨時掌握上課安排與候補進度。

**對應：** FR 4.9、1.7｜AD-8、AD-10、AD-12｜NFR-5
**分工：** 後端：`GET /api/v1/enrollments/me`（回課程、場次時間、狀態；`waitlisted` 另回即時計算的順位；`pending_payment` 另回 `payment_deadline` 與 `server_now`）。前端：查詢報名紀錄頁（狀態中文字典、待繳費列格式同 Story 4.10 並以 `server_now` 計算剩餘時間、「前往付款」按鈕；候補順位、出缺席標示）；並把 `GET /enrollments/me` 的待繳費報名（含候補遞補 `pending_payment`）併入 Story 4.10 建立的會員首頁「待繳費」區，與場地預約一起依期限由近到遠排序（最多 3 列＋「查看全部（N）」，列格式不變）。

**Acceptance Criteria:**

**Given** 會員有 `enrolled`、`waitlisted`（順位 2）、`pending_payment`、`attended`、`cancelled` 各一筆，會員 B 有 1 筆
**When** 呼叫 `GET /enrollments/me`
**Then** 只回自己的 5 筆；候補列含順位 2；待繳費列含 `payment_deadline`，其他列不含

**Given** 前端待繳費列
**When** 點「前往付款」
**Then** 進入 Story 3.2 付款畫面，目標為 `enrollment_id`

**Given** 候補者前面有人取消
**When** 重新查詢
**Then** 順位自動前移（派生值，無需排程更新）

**Given** 會員同時有一筆場地預約待繳費（期限 12:00）與一筆課程報名待繳費（期限 11:00，含候補遞補）
**When** 開啟會員首頁
**Then** 「待繳費」區混合列出兩筆，依期限由近到遠排列（課程報名在前）
**And** 超過 3 筆時只顯示 3 列並出現「查看全部（N）」

**Given** 員工、訪客
**When** 呼叫
**Then** 員工 403、訪客 401

### Story 8.10: 課程名額並行正確性（R8）

As a 專案組員,
I want 以多執行緒測試證明「100 人搶最後 1 個名額只有 1 人成功」,
So that NFR-1 對課程報名成立。

**對應：** FR 4.3、4.6｜R8、R5｜NFR-1｜AD-3、AD-14
**分工：** 後端：`tests/concurrency/test_enrollment_concurrency.py`（100 條獨立連線、屏障同時放行）；腳本輸出各情境的成功數、失敗數與耗時，供測試報告引用。前端：無。

**Acceptance Criteria:**

**Given** S1 名額 2、已有 1 位 `enrolled`
**When** 100 位不同會員同時付款報名
**Then** 恰 1 個成功，99 個 `SESSION_FULL`；`enrolled` 總數 2；`payment` 只有成功者一列；失敗者無任何付款紀錄

**Given** 名額 1、100 位會員同時報名
**When** 同時送出
**Then** 恰 1 個成功

**Given** 同一會員以不同 `Idempotency-Key` 同時送出 10 次
**When** 並行執行
**Then** 只有 1 筆有效報名與 1 筆付款（partial unique 擋下其餘）

**Given** 場次額滿且有 1 位候補，一位 `enrolled` 取消的同時另一位新會員付款報名
**When** 兩者並行
**Then** 名額不超額：要嘛新會員成功且候補不被遞補，要嘛候補被遞補且新會員 `SESSION_FULL`

**Given** 測試結束
**When** 檢查資料庫
**Then** 沒有任何場次的占用名額超過名額，也沒有重複的有效報名


## Epic 9: 營運儀表板與規則參數（reporting／platform）

營運主管能看即時在場人數、場地使用率、滿班率與營收，並在範圍檢查與修改紀錄保護下調整規則參數。

### Story 9.1: 檢視營運儀表板

As a 營運主管,
I want 查看即時在場人數、場地使用率、課程滿班率與營收,
So that 能依據數據調整票價、時段與開課規劃。

**對應：** FR 6.4、1.7｜AD-1、AD-8、AD-10、AD-12｜NFR-5
**分工：** 後端：reporting 模組 `DashboardQueries`（唯一可直接 JOIN 多模組資料表、只做唯讀查詢）；`GET /api/v1/dashboard/occupancy`、`/dashboard/utilization`、`/dashboard/fill-rate`、`/dashboard/revenue`（`from`、`to`，預設本月；權限鍵 `view_dashboard`＝營運主管）。指標定義依 (b) 名詞解釋：預約制場地使用率＝期間內 `confirmed`、`in_use`、`completed` 預約時數 ÷ 開放時數；入場制場地回入場人次與尖峰在場人數（相對容量）；滿班率＝期間內各場次 `enrolled`／`attended`／`absent` 人數合計 ÷ 名額合計；營收＝付款 − 退款，依三種來源類型分列並給總額。前端：儀表板頁（期間選擇器、四個區塊）。

**Acceptance Criteria:**

**Given** 健身房在場 42 人、容量 60
**When** 呼叫 `/dashboard/occupancy`
**Then** 回 42／60

**Given** 羽球場 A 每日開放 14 小時、期間內 `confirmed`＋`in_use`＋`completed` 共 28 小時，`cancelled`、`no_show` 各 2 小時
**When** 呼叫 `/dashboard/utilization`
**Then** 只計 28 小時；使用率＝28 ÷（14 × 期間天數）

**Given** 期間內 2 個場次名額各 10，`enrolled`＋`attended`＋`absent` 分別 8 與 6，另有 `cancelled`、`waitlisted` 者
**When** 呼叫 `/dashboard/fill-rate`
**Then** 滿班率＝14 ÷ 20，不含 `cancelled`、`waitlisted`

**Given** 場地付款 1000、票券付款 2000、課程付款 800，場地退款 200、課程退款 400
**When** 呼叫 `/dashboard/revenue`
**Then** 場地 800、票券 2000、課程 400，總營收 3200

**Given** 未指定期間
**When** 呼叫任一統計端點
**Then** 預設為本月（台北時間）

**Given** 儀表板統計
**When** 抽樣與明細（付款紀錄、預約、入場紀錄、報名）逐筆加總比對
**Then** 數字一致（整合測試）

**Given** 工作人員、教練、系統管理員、會員、訪客
**When** 呼叫儀表板端點
**Then** 訪客 401，其餘 403，不回資料

**Given** reporting 模組之外的模組
**When** 掃描跨模組 JOIN
**Then** 只有 reporting 出現（AD-1 守門測試）

### Story 9.2: 規則參數設定

As a 營運主管,
I want 調整商業規則的數值並留下修改紀錄,
So that 規則能隨營運需要調整，而不必修改程式。

**對應：** FR 6.5、1.7｜R3、R5、R6、R7、R9、R10、R16｜AD-9、AD-2、AD-10、AD-12｜NFR-5、NFR-9
**分工：** 後端：Alembic 建 `rule_parameter_log`（`param_key`、`old_value`、`new_value`、`changed_by`、`changed_at`；trigger 拒絕 UPDATE／DELETE）；`GET /api/v1/rule-parameters`、`PUT /api/v1/rule-parameters/{key}`（權限鍵 `manage_rule_params`）；Service 依參數型別檢查範圍（比例介於 0 到 1；天數、小時、點數為大於 0 的整數），超出回 422 `RULE_PARAMETER_OUT_OF_RANGE`；寫入與 log 同交易；可調參數至少：計次卡手續費比例、候補截止、取消退費期限、停權門檻點數、停權天數、預約窗口天數、每日預約上限、繳費期限；身分別折扣不在此（見 Story 4.3）。前端：規則參數頁（顯示說明與範圍、儲存後提示）。

**Acceptance Criteria:**

**Given** 手續費比例 0.10
**When** 改為 0.15／1.5／−0.1
**Then** 0.15 成功；1.5 與 −0.1 回 422 `RULE_PARAMETER_OUT_OF_RANGE`，值不變

**Given** 預約窗口天數
**When** 改為 0／−3／7.5／7
**Then** 0、−3、7.5 被拒；7 成功

**Given** 每日預約上限、停權門檻、停權天數、繳費期限、候補截止、取消退費期限
**When** 各以 0 或負數修改
**Then** 一律被拒

**Given** 修改成功
**When** 查詢 `rule_parameter_log`
**Then** 有一列含 `param_key`、`old_value`、`new_value`、`changed_by`（營運主管）、`changed_at`（NFR-9）

**Given** 直接對 `rule_parameter_log` 執行 UPDATE 或 DELETE
**When** SQL 層
**Then** trigger 拒絕

**Given** 修改了寫入與 log 其中一步失敗
**When** 交易回滾
**Then** 參數值與 log 都不變

**Given** 預約窗口由 14 改為 7，且一筆 `pending_payment` 預約已用舊的繳費期限建立
**When** 參數修改後
**Then** 既有預約的 `payment_deadline` 不變，只有之後建立的交易使用新值

**Given** 每日預約上限改為 3
**When** 會員已有 2 小時再預約 1 小時
**Then** 成功（Story 4.6 無需改程式）

**Given** 工作人員、教練、系統管理員、會員、訪客
**When** 呼叫 `/rule-parameters`
**Then** 訪客 401，其餘 403，不回資料


## Epic 10: 整體驗收與規則覆蓋

團隊能在畫面上走完主要 Demo 流程，並有 R1～R16 每條規則的自動化測試對照表與瀏覽器相容性、效能驗收。

### Story 10.1: 流程 A 驗收（註冊 → 身分別 → 預約 → 付款 → 點交）

As a 專案組員,
I want 一份自動化端到端測試與示範腳本涵蓋流程 A,
So that 示範時能在畫面上一次走完，且事先已被測試證明可行。

**對應：** UC-01、02、05、06、12、13、29｜FR 1.1、1.2、1.4、1.5、2.3、2.4、2.6、5.1｜R2、R9、R11、R16
**分工：** 後端：`tests/e2e/test_flow_a.py`，只經 HTTP 與 dev 時鐘操作（不直接寫 SQL）；`seed-demo` 補齊流程所需資料。前端／PM：`docs/demo/flow-a.md` 示範腳本（逐步畫面、預期金額、測試帳號、時間快轉時機），並在 Chrome 與 Edge 各實跑一次。

**Acceptance Criteria:**

**Given** 乾淨資料庫僅執行 `create-admin` 與 `seed-demo`，Clock 固定 NOW=2026-11-05 10:00
**When** 依序：訪客註冊 → 會員登入 → 申請長者身分別（上傳 PDF）→ 工作人員登入並核准 → 會員查詢 2026-11-06 羽球場空檔
**Then** 註冊成功；空檔頁平日 18:00 格顯示 100（原價 200 × 0.5）

**Given** 上述會員
**When** 預約 2026-11-06 18:00 起 1 小時 → 到付款畫面選「付款成功」
**Then** 預約 `confirmed`、`amount_payable=100`、`payment` 一列金額 100

**Given** 時鐘快轉到 2026-11-06 17:50
**When** 工作人員以會員編號點交
**Then** 預約變 `in_use`

**Given** 同一流程
**When** 選「付款失敗」再重試成功
**Then** 第一次沒有 `payment`、預約仍待繳費，第二次成功

**Given** 流程中另一位會員在付款前已逾期
**When** 快轉超過期限並觸發 tick
**Then** 預約被取消，示範腳本註記此為加分展示

**Given** 整個測試
**When** 掃描測試程式碼
**Then** 沒有直接 `INSERT/UPDATE` SQL（示範流程不手動改資料庫）

**Given** 示範腳本
**When** 組員在 Chrome 與 Edge 依腳本操作
**Then** 全程可完成，結果記錄於 `docs/demo/flow-a.md` 的檢核表

### Story 10.2: 流程 B 驗收（購買計次卡 → 刷卡入場 → 刷卡離場）

As a 專案組員,
I want 一份自動化端到端測試與示範腳本涵蓋流程 B,
So that 示範時能展示票券與入場控管。

**對應：** UC-19、20、21、23｜FR 3.2、3.4、3.5、3.7、5.1｜R3、R4、R11、R12
**分工：** 後端：`tests/e2e/test_flow_b.py`（同樣只經 HTTP）。前端／PM：`docs/demo/flow-b.md`，含「在場人數 1／60」畫面與滿額展示（以 seed 預先填入 59 人）。

**Acceptance Criteria:**

**Given** 已登入的一般會員、`seed-demo` 的 10 次計次卡（價格 1000）
**When** 線上購買並選「付款成功」
**Then** 查詢會員票券與入場紀錄頁顯示剩餘 10 次、到期日＝購買日＋有效天數−1

**Given** 該會員
**When** 工作人員於開放時間內在健身房刷卡入場
**Then** 成功；剩餘次數 9；公開在場人數頁顯示「1／60」

**Given** 同一會員
**When** 工作人員刷卡離場
**Then** `exit_at` 有值；在場人數回到「0／60」；停留未滿 1 小時，剩餘次數仍 9

**Given** 展示用資料健身房已有 59 人在場
**When** 示範兩次刷卡入場
**Then** 第一位成功（60／60），第二位顯示「人數已滿」及 60／60

**Given** 時鐘快轉到閉館 22:00 並觸發 tick
**When** 查詢在場人數
**Then** 為 0／60

**Given** 櫃台售票變體
**When** 工作人員為另一位長者會員現場售出同一票種
**Then** 金額 500、付款方式為櫃台現場付款

**Given** 整個測試
**When** 掃描測試程式碼
**Then** 沒有直接 SQL 寫入

### Story 10.3: 流程 C 驗收（報名 → 候補 → 取消遞補 → 缺席停權 → 退費）

As a 專案組員,
I want 一份自動化端到端測試與示範腳本涵蓋課程、違規與退費流程,
So that 示範時能展示課程候補、違規停權與退費，且事先已被測試證明可行。

**對應：** UC-25、26、27、28、32、33、34｜FR 4.3～4.8、5.4、6.1～6.3｜R5、R6、R7、R13
**分工：** 後端：`tests/e2e/test_flow_c.py`（只經 HTTP 與 dev 時鐘操作）；`seed-demo` 補課程、教練、場次資料。前端／PM：`docs/demo/flow-c.md` 示範腳本（含時間快轉時機）。

**Acceptance Criteria:**

**Given** `seed-demo`、NOW=2026-11-05 10:00、S1 名額 2 已有 2 位 `enrolled`
**When** 會員 C 報名 → 得 `SESSION_FULL` → 加入候補
**Then** C 為 `waitlisted`，順位 1，沒有付款

**Given** 其中一位 `enrolled` 的會員在 2026-11-06 取消（距開始 > 24 小時）
**When** 取消成功
**Then** 取消者全額退款；C 變 `pending_payment` 並收到通知；C 付款成功後為 `enrolled`

**Given** 教練於 S1 當天點名，將會員 D 標缺席
**When** 同一天 D 先前已有 2 點違規
**Then** D 達 3 點被停權 30 天並收到通知；D 預約場地被拒（`SUSPENDED`），刷卡入場仍可

**Given** 工作人員撤銷 D 的其中一筆違規
**When** 撤銷成功
**Then** 停權取消，D 可再預約

**Given** 會員持有 10 次計次卡（剩 5 次）
**When** 申請退費
**Then** 依 R3 公式退款，票券變 `refunded`

**Given** 整個測試
**When** 掃描測試程式碼
**Then** 沒有直接 `INSERT/UPDATE` SQL

### Story 10.4: R 規則覆蓋對照表、跨瀏覽器與效能驗收

As a PM／文件組員,
I want 一張「規則 × 測試」對照表，並完成瀏覽器相容性與效能驗收,
So that (b) 對每條規則與 NFR 的驗證要求都有現成的證據。

**對應：** NFR-1、2、4｜R1～R16
**分工：** 後端：pytest 標記 `@pytest.mark.rule("R10")`；`scripts/rule_coverage.py` 掃描標記並輸出 `docs/test/rule-coverage.md`，任一規則沒有測試時以非 0 退出碼失敗；以 `hey` 對主要 API（查空檔、預約、購票、入場、報名）模擬 300 個使用者同時操作並記錄 95% 回應時間。PM／文件：依 (b) 商業規則表的「測試方式」欄核對邊界案例，並填手動驗收表。前端：NFR-4 手動驗收（Chrome、Edge 桌面版跑流程 A、B、C；手機 Chrome 開會員 QR 頁）。

**Acceptance Criteria:**

**Given** 專案的所有測試
**When** 執行 `scripts/rule_coverage.py`
**Then** 輸出表格，R1～R16 每一列都至少有 1 個測試案例
**And** 任一列為空時指令失敗

**Given** 對照表
**When** 核對 (b) 商業規則表的測試方式欄
**Then** 邊界案例都有對應：R1 頭尾相接與重疊 1 分鐘；R2 四種身分別；R3 到期日當天、剩 0 次、離場依時數加扣與次數不足、計次卡退費；R4＋R8 差 1 人容量；R5 決策表（遞補條件與時間邊界）；R6 前 1 天與當天、課程剛好 24 小時；R7 決策表（2 點、3 點、停權中記點、期滿後）；R9 第 0、14、15 天；R10 1、2、3 小時；R11 四種身分別於場地、票券、報名；R12 到期日當天與隔天；R13 決策表（單次票／月票、曾入場與否）；R14 健身房與泳池各自容量；R15 模擬時鐘；R16 期限前後 1 分鐘
**And** 缺少者列入 `docs/test/rule-coverage.md` 的「缺口」並開 Story 補齊

**Given** 手動驗收表
**When** 在 Chrome 與 Edge 桌面版各跑一次流程 A、B、C
**Then** 兩個瀏覽器皆無阻斷問題，結果與日期填入驗收表

**Given** 手機版 Chrome
**When** 開啟會員個人頁
**Then** QR code 完整顯示且可被另一台裝置掃描解出 `member_no`

**Given** 密碼規則、權限矩陣、付款不可改、經手人員紀錄、時間
**When** 檢視對照表的 NFR 區
**Then** NFR-1、3、5、7、8、9、10 各有對應測試檔名（NFR-4 為手動）

**Given** 300 個使用者同時操作主要 API（`hey`）
**When** 量測
**Then** 記錄 95% 請求的回應時間與錯誤率，結果填入測試報告

**Given** 100 個同時請求搶同一場地時段、同一課程最後名額、同一健身房最後 1 人容量
**When** 執行 Story 4.11、5.11、8.10 的並行測試
**Then** 三處成功數皆為 1，資料庫無重疊預約、超額報名或超過容量的在場人數，失敗者無扣款
