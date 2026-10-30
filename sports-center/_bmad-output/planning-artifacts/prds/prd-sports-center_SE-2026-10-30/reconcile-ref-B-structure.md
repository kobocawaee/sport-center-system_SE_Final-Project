# Reference B — Structural Extract（僅格式與結構，不取內容）

Source: `docs/reference/B-軟體需求分析文件-軟工期末-G2.pdf`（114 學年度資訊系統專案設計，G2「醫院掛號系統」，27 PDF pages = 封面 + 26 numbered pages）
Extraction note: text extracted with pypdf; diagrams are raster images (not readable as text) — their presence/placement was confirmed from the PDF image objects.

---

## 0. 封面（Cover, unnumbered）

Lines, centered, in order:
- 國立中央大學 / National Central University
- 資訊管理所
- 114 學年度資訊系統專案設計
- 軟體需求分析文件 / Software Requirements Specification
- 題目：…
- 指導教授：… 教授
- 組長：姓名 學號
- 組員：姓名 學號（one per line）
- 中華民國 114 年 12 月 27 日

Header on every page after cover: `第N頁，共 26 頁`. TOC (目錄) occupies pp.1–2.

---

## 1. Full TOC (verbatim numbering & titles)

Numbering levels: 壹/貳/參 (chapter) → 一、二、三 (section) → （一）（二）(subsection). No deeper levels in TOC.

```
目錄
壹、系統整體概述 .......... 3
  一、系統定位 .......... 3
  二、使用者類型 .......... 3
  三、系統邊界 .......... 3
    （一）系統內部邊界 .......... 3
    （二）系統外部邊界 .......... 4
貳、需求規格 .......... 5
  一、功能需求分析 .......... 5
    （一）Epic 1：使用者與身分管理模組 .......... 5
    （二）Epic 2：門診與班表管理模組 .......... 5
    （三）Epic 3：線上掛號模組 .......... 6
    （四）Epic 4：報到模組 .......... 7
    （五）Epic 5：病歷模組 .......... 7
    （六）Epic 6：事件通知與備查模組 .......... 8
  二、功能清單 .......... 9
  三、功能清單說明 .......... 9
    （一）1.0 模組：使用者與身分管理模組 .......... 9
    （二）2.0 模組：門診與班表管理模組 .......... 10
    （三）3.0 模組：線上掛號模組 .......... 10
    （四）4.0 模組：報到模組 .......... 10
    （五）5.0 模組：病歷模組 .......... 11
    （六）6.0 模組：事件通知與備查模組 .......... 11
參、系統分析 .......... 12
  一、使用案例圖 .......... 12
    （一）1.0 模組：使用者與身分管理模組 .......... 12
    （二）2.0 模組：門診與班表管理模組 .......... 12
    （三）3.0 模組：線上掛號模組 .......... 13
    （四）4.0 模組：報到模組 .......... 13
    （五）5.0 模組：病歷模組 .......... 13
    （六）6.0 模組：事件通知與備查模組 .......... 13
  二、核心 Use Case 規格說明 .......... 14
    （一）病患新增掛號 .......... 14
    （二）醫生停診申請 .......... 15
  三、泳道圖 .......... 16
    （一）病患端操作流程 .......... 17
    （二）系統端處理流程 .......... 17
    （三）醫護與管理端操作流程 .......... 17
    （四）整體流程摘要 .......... 17
  四、實體關聯圖 .......... 18
    （一）PATIENT 病患資料表 .......... 19
    （二）DOCTOR 醫師資料表 .......... 19
    （三）ADMIN 管理員資料表 .......... 20
    （四）SCHEDULE 門診班表 .......... 20
    （五）APPOINTMENT 預約掛號 .......... 20
    （六）CHECKIN 報到紀錄 .......... 21
    （七）VISIT_CALL 叫號紀錄 .......... 21
    （八）ROOM_DAY 每日診間序號 .......... 22
    （九）INFRACTION 違規紀錄 .......... 22
    （十）MEDICAL_RECORD 病歷 .......... 22
    （十一）LEAVE_REQUEST 醫師請假 .......... 23
    （十二）ALEMBIC_VERSION 版本控制 .......... 23
  五、類別圖 .......... 24
  六、循序圖 .......... 25
    （一）病患新增掛號 .......... 25
    （二）醫生停診申請 .......... 26
```

Note: there is NO 肆 chapter, NO glossary, NO NFR section, NO 參考資料/附錄.

---

## 2. Functional requirements — how they are written

Three-layer presentation, all sharing the same module numbering:

### 2a. 貳、一、功能需求分析 — Epic / User Story prose
- Opening paragraph: states requirements are grouped into high-level modules by role and written as Epic + User Story.
- Each Epic = subsection `（一）Epic 1：<模組名稱>` + one short paragraph beginning 「本 Epic 主要支援…」.
- User stories are bullet (➢) items numbered `User Story <epic>.<n>：<title>。`, each followed by three lines `As a …。 / I want to …。 / So that …。` (Chinese content after English keywords).
- Verbatim example:
  ```
  ➢ User Story 3.1：病患掛號作業。
  As a 病患。
  I want to 線上選擇門診與醫師進行掛號。
  So that 我可以在到院前完成掛號流程。
  ```
- 6 Epics, 3–5 stories each (24 stories total). No acceptance criteria, no priority.

### 2b. 貳、二、功能清單 — table
- Columns: `模組編號 | 模組名稱 | 功能編號 | 功能名稱`
- Numbering: module = `1.0, 2.0 … 6.0`; function = `1.1, 1.2 …` (two levels only, no 1.1.1). Module cell spans its function rows (merged cells). Function numbers map 1:1 to User Story numbers (User Story 3.1 ⇔ 功能 3.1).
- Verbatim rows:
  ```
  模組編號 | 模組名稱           | 功能編號 | 功能名稱
  1.0     | 使用者與身分管理模組 | 1.1     | 帳號建立與登入驗證
          |                    | 1.2     | 角色權限管理
  4.0     | 報到模組            | 4.2     | 現場報到（Kiosk／櫃檯）
  ```
- Detail level: name only (3–10 chars).

### 2c. 貳、三、功能清單說明 — per-module explanation
- Subsection `（一）1.0 模組：<模組名稱>`, then one long paragraph (~150–250 字) describing module responsibility, roles involved, key logic.
- Then a list of one-liners: `<功能編號> <功能名稱>：<一句話說明>。`
- Verbatim examples:
  ```
  3.1 病患掛號作業：選擇醫師、時段，提交掛號申請。
  3.2 掛號候補流程：名額滿時，自動進入候補名單。
  5.5 權限控管（RBAC）：醫師可看，管理員不可看。
  ```

---

## 3. 核心 Use Case 規格說明 — template

- Intro paragraph: 「本節挑選系統中影響核心流程之關鍵 Use Case… 主要將以下列兩個 Use Case 為主要詳細規格說明：」
- Only 2 use cases are fully specified, each as its own subsection `（一）<Use Case 名稱>` (~1 page each).
- Structure = a small 2-column header table + bulleted (➢) sections below it.

**Header table** (columns `項目 | 說明`), rows in order:
1. Use Case 名稱
2. 主要角色
3. 次要角色
4. 關聯模組
5. 優先順序

(No Use Case ID field.)

**Bulleted sections after the table, in order:**
6. ➢ 前置條件 — numbered list 1. 2. 3.
7. ➢ 觸發事件（Trigger）：one inline sentence
8. ➢ 主要流程 — numbered steps 1..N, each 「病患…/系統…」 actor-subject sentence
9. ➢ 例外流程 — referenced to main-flow step: `◆ <step>a. <condition>：` then sub-bullets `⚫ <step>a-1. …`, `⚫ <step>a-2. …` (no separate 替代流程 section; alternate and exception paths are merged here)
10. ➢ 後置條件 — numbered list 1. 2. 3.

**Complete verbatim example (UC 1):**
```
（一）病患新增掛號
項目            說明
Use Case 名稱   病患新增掛號
主要角色        病患
次要角色        系統
關聯模組        線上掛號模組、門診與班表管理模組
優先順序        高
➢ 前置條件
  1. 病患已完成帳號註冊並成功登入系統。
  2. 系統中已存在有效之門診班表資料。
  3. 病患帳號未被限制線上掛號權限。
➢ 觸發事件（Trigger）：病患於系統中選擇「新增掛號」功能。
➢ 主要流程
  1. 病患進入線上掛號頁面。
  2. 系統顯示可掛號之門診、醫師與時段。
  3. 病患選擇欲掛號之醫師與門診時段。
  4. 系統檢查該門診是否仍有可掛號名額。
  5. 系統建立掛號紀錄並更新名額狀態。
  6. 系統回傳掛號成功訊息給病患。
➢ 例外流程
  ◆ 4a. 門診名額已滿：
    ⚫ 4a-1. 系統提示門診名額已滿。
    ⚫ 4a-2. 系統提供候補掛號選項。
  ◆ 2a. 病患帳號受限：
    ⚫ 2a-1. 系統提示病患目前無法進行線上掛號。
    ⚫ 2a-2. 流程結束。
➢ 後置條件
  1. 系統中新增一筆掛號紀錄。
  2. 掛號狀態更新為「已預約」或「候補中」。
  3. 掛號結果可供病患後續查詢。
```
UC 2 (醫生停診申請) uses identical shape: 8 main steps, exceptions 6a/7a, 次要角色 lists two actors (「管理人員、系統」).
Each specified UC has a matching 循序圖 in 參、六 (same title, same order).

---

## 4. Use case diagram presentation

- 參、一、使用案例圖: **ONE whole-system use case diagram image** placed directly under the heading (p.12; single raster image).
- Then six text-only subsections `（一）1.0 模組：<模組名稱>` … `（六）6.0 模組：…` — each is one paragraph (~80–120 字) describing that module's use cases/actors in prose. No per-module diagram images.
- No separate actor-list table; actors (病患、醫師、管理員) are introduced in 壹、二、使用者類型 as a numbered list `1. 病患：…`.
- include/extend: not described in text (only possibly in the image, unreadable).

---

## 5. Glossary

**None.** The document has no 名詞解釋/詞彙表 section. (Our doc must design its own; suggested columns if needed: 術語 | 英文 | 定義.)

---

## 6. Non-functional requirements

**None** as a dedicated section. Quality concerns (一致性、權限、transaction lock) appear only inside prose of 系統定位 / 模組說明 / 泳道圖說明.

---

## 7. Other sections & formats

- **壹、系統整體概述**: intro paragraph stating scope of the chapter (系統定位、使用者構成、系統邊界; explicitly excludes 專案目標/利害關係人).
  - 一、系統定位 — one paragraph.
  - 二、使用者類型 — lead sentence + numbered list `1. <角色>：<說明>` (3 roles).
  - 三、系統邊界 — intro sentence, then （一）系統內部邊界 (numbered list `1. <項目>：<說明>`, 6 items) and （二）系統外部邊界 (numbered list, 4 items, "不處理且不負責").
- **參、三、泳道圖**: one full-page swimlane image (p.16), then 4 subsections of numbered step lists: （一）病患端操作流程 （二）系統端處理流程 （三）醫護與管理端操作流程 （四）整體流程摘要 (summary uses arrow chain 「查詢 → 掛號 → 報到 → 候診 → 入診」).
- **參、四、實體關聯圖**: one ERD image + intro paragraph, then one subsection per table `（n）<TABLE_NAME> <中文名>`, each a table with columns `欄位 | 資料型別 | PK / FK | 說明`; FK written as `FK → TABLE.column`; UNIQUE noted in PK/FK column. 12 tables.
- **參、五、類別圖**: one image + paragraph + numbered list mapping flows to classes (`1. 掛號流程：Patient → Appointment → Schedule。`).
- **參、六、循序圖**: one image per core UC + one short paragraph describing the flow stages.
- Figures have no captions/figure numbers; tables have no captions.
- No 限制/假設/使用者特徵/參考資料 sections.

---

## 8. Page count per chapter (numbered pages, 26 total)

| Part | Pages | Count |
|---|---|---|
| 目錄 | 1–2 | 2 |
| 壹、系統整體概述 | 3–4 | 2 |
| 貳、需求規格 | 5–11 | 7 (Epic/US 5–8 ≈4; 功能清單 9 ≈0.5; 功能清單說明 9–11 ≈2.5) |
| 參、系統分析 | 12–26 | 15 (UC 圖 12–13 ≈2; UC 規格 14–15 = 2; 泳道圖 16–17 = 2; ERD 18–23 = 6; 類別圖 24 = 1; 循序圖 25–26 = 2) |
