# 運動中心整合管理系統 PRD：附錄

本附錄收錄不屬於 PRD 本文、但後續文件會引用的內容。

## A. 使用案例圖 PlantUML 原始碼

本節對應 PRD §5.2。原始碼可貼至 PlantUML 線上編輯器，或以 VS Code 的 PlantUML 外掛產生圖檔，作為 (b) 文件「使用案例圖」的圖片來源。

繪圖規則與 §5.2 相同：圖上只連接直接操作系統或觸發 Use Case 的參與者。

全系統圖共有 37 個 Use Case，印成一頁時字可能過小，因此建議 (b) 文件放入兩種圖：
- 一張全系統總圖，只畫參與者與六個模組 package。
- 六張模組分圖，將下方原始碼依 package 拆開即可。

```plantuml
@startuml 運動中心整合管理系統_UseCase
left to right direction
skinparam packageStyle rectangle

actor 訪客
actor 會員
actor 員工
actor 櫃台人員
actor 教練
actor 營運主管
actor 系統管理員
actor 系統排程
員工 <|-- 櫃台人員
員工 <|-- 教練
員工 <|-- 營運主管
員工 <|-- 系統管理員

rectangle 運動中心整合管理系統 {
  package "1.0 會員與身分管理" {
    usecase "UC-01 註冊會員" as UC01
    usecase "UC-02 登入系統" as UC02
    usecase "UC-03 管理個人資料" as UC03
    usecase "UC-04 查詢我的紀錄" as UC04
    usecase "UC-05 申請身分別" as UC05
    usecase "UC-06 審核身分別" as UC06
    usecase "UC-07 維護會員資料" as UC07
    usecase "UC-08 管理員工帳號" as UC08
    usecase "UC-09 查看站內通知" as UC09
  }
  package "2.0 場地預約與抽籤" {
    usecase "UC-10 維護場地" as UC10
    usecase "UC-11 維護價格規則與身分別折扣" as UC11
    usecase "UC-12 預約場地\n--\n延伸點：立即付款" as UC12
    usecase "UC-13 場地點交" as UC13
    usecase "UC-14 逾時未繳費取消" as UC14
    usecase "UC-15 設定抽籤時段" as UC15
    usecase "UC-16 登記抽籤" as UC16
    usecase "UC-17 抽籤開獎與備取遞補" as UC17
  }
  package "3.0 票券與入場管理" {
    usecase "UC-18 維護票種" as UC18
    usecase "UC-19 購買會員票券" as UC19
    usecase "UC-20 刷卡入場" as UC20
    usecase "UC-21 刷卡離場" as UC21
    usecase "UC-22 閉館自動離場" as UC22
    usecase "UC-23 查詢即時在場人數" as UC23
  }
  package "4.0 團體課程與候補" {
    usecase "UC-24 維護課程與課程場次" as UC24
    usecase "UC-25 報名課程" as UC25
    usecase "UC-26 取消報名\n--\n延伸點：名額釋出" as UC26
    usecase "UC-27 候補自動遞補" as UC27
    usecase "UC-28 課程點名\n--\n延伸點：標記缺席" as UC28
    usecase "UC-37 候補截止退款" as UC37
  }
  package "5.0 付款與退費" {
    usecase "UC-29 模擬付款" as UC29
    usecase "UC-30 查詢付款紀錄" as UC30
    usecase "UC-31 取消場地預約" as UC31
    usecase "UC-32 會員票券退費" as UC32
  }
  package "6.0 違規管理與營運儀表板" {
    usecase "UC-33 未到場記點與停權" as UC33
    usecase "UC-34 撤銷違規紀錄" as UC34
    usecase "UC-35 檢視營運儀表板" as UC35
    usecase "UC-36 設定規則參數" as UC36
  }
}

訪客 --> UC01
訪客 --> UC23
會員 --> UC02
會員 --> UC03
會員 --> UC04
會員 --> UC05
會員 --> UC09
會員 --> UC12
會員 --> UC16
會員 --> UC19
會員 --> UC23
會員 --> UC25
會員 --> UC26
會員 --> UC29
會員 --> UC30
會員 --> UC31
會員 --> UC32
員工 --> UC02
員工 --> UC23
櫃台人員 --> UC01
櫃台人員 --> UC06
櫃台人員 --> UC07
櫃台人員 --> UC13
櫃台人員 --> UC19
櫃台人員 --> UC20
櫃台人員 --> UC21
櫃台人員 --> UC29
櫃台人員 --> UC30
櫃台人員 --> UC31
櫃台人員 --> UC32
櫃台人員 --> UC34
教練 --> UC28
營運主管 --> UC11
營運主管 --> UC15
營運主管 --> UC18
營運主管 --> UC24
營運主管 --> UC30
營運主管 --> UC34
營運主管 --> UC35
營運主管 --> UC36
系統管理員 --> UC08
系統管理員 --> UC10
系統排程 --> UC14
系統排程 --> UC17
系統排程 --> UC22
系統排程 --> UC33
系統排程 --> UC37

UC19 ..> UC29 : <<include>>
UC25 ..> UC29 : <<include>>
UC29 ..> UC12 : <<extend>>\n(立即付款)
UC27 ..> UC26 : <<extend>>\n(名額釋出：有候補且距開始>2小時)
UC33 ..> UC28 : <<extend>>\n(標記缺席)
@enduml
```

## B. 與參考作品 B 的格式對照

PRD 沿用參考作品 B（`docs/reference/B-軟體需求分析文件-軟工期末-G2.pdf`）的章節架構。整理成 (b) 文件時，可依下表將 PRD 各章節放到對應位置：

| 參考作品 B | 本 PRD | 整理成 (b) 文件時的處理 |
| --- | --- | --- |
| 壹、系統整體概述（系統定位、使用者類型、系統邊界） | §1 | 直接沿用。§1.4 已依參考作品分為內部、外部邊界 |
| 貳、一、功能需求分析（Epic／User Story） | §4.2 各模組開頭的說明段落 | 由 FR 改寫為 User Story（As a / I want to / So that），編號沿用 FR 編號；已決定於整理成 (b) 文件時才改寫 |
| 貳、二、功能清單 | §4.1 | 直接沿用；另增「階段」欄 |
| 貳、三、功能清單說明 | §4.2 | 參考作品每個模組約 150～250 字，PRD 的模組說明較短，整理時可擴寫；各 FR 的驗收條件可保留於附表 |
| 參、一、使用案例圖 | §5.1、§5.2、本附錄 §A | 直接沿用 |
| 參、二、核心 Use Case 規格說明 | §5.3 | 前 5 欄與參考作品同序，新增的 4 欄置於其後；例外流程沿用 ◆／⚫ 編號；參考作品寫 2 個 Use Case，本 PRD 寫 8 個 |
| 參、三、泳道圖 | §5.5 | 依 §5.5 的角色分工表繪製三張泳道圖（場地預約、票券入場、團體課程） |
| （參考作品沒有） | §2 名詞解釋、§3 商業規則、§5.4 一致性對照、§6 非功能需求、§7 資料需求概述 | 教授要求名詞解釋（glossary）與一致性檢查，因此保留 |
| 參、四～六、ERD、類別圖、循序圖 | 不納入 PRD | 留待 (c)(d) 設計文件；§7 的資料表與屬性可作為 ERD 的起點 |

## C. 建議技術（由 Architect 定案）

依 brief 的建議：前端 React、後端 FastAPI 或 Express、資料庫 PostgreSQL。

NFR-1 的併發正確性建議由資料庫層級機制保證（例如唯一約束、排他約束或交易鎖定），不應僅在應用程式層檢查。課程報名的「付款成功與建立報名在同一個動作完成」（FR 4.3）也須在同一筆交易中處理。實際做法由 (c) 軟體設計文件決定。

## D. AI 一致性檢查做法（供 (g) 文件使用）

每次修改 PRD §4 或 §5 後，請 AI 依 PRD §5.4 的五條檢查規則重新檢查，並額外檢查以下兩項：
- 名詞是否符合 §2 名詞解釋。
- 數值是否與 §3 商業規則一致。

結果存為 `review-uc-consistency-vN.md`。目前已有兩個版本：
- `review-uc-consistency-v1.md`：初稿的檢查結果，共 55 項問題。
- `review-uc-consistency-v2.md`：修正後的檢查結果，最後附有 v1 與 v2 的比較摘要。v2 找到的 10 項 medium、9 項 low 問題已由本組修正，修正清單見 v2 報告末尾的「v2 之後的處理紀錄」。

這兩份報告可作為 (g) 文件「AI 進行 Use Case 一致性檢查」的實際紀錄。
