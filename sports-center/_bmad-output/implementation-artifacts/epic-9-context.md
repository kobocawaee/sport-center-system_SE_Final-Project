# Epic 9 Context: 營運儀表板與規則參數（reporting／platform）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

營運主管能看即時在場人數、場地使用率、課程滿班率與營收，並能在範圍檢查與修改紀錄保護下調整商業規則參數，讓票價、時段與開課規劃有數據依據、規則調整不必改程式。

## Stories

- Story 9.1: 檢視營運儀表板
- Story 9.2: 規則參數設定

## Requirements & Constraints

- 儀表板只給營運主管（權限鍵 `view_dashboard`）；訪客 401，其餘角色 403，不回資料。
- 統計期間由 `from`、`to` 指定，未指定預設本月（台北時間）；參數格式錯誤回 400 `VALIDATION_ERROR`。
- 指標定義：預約制場地使用率＝期間內 `confirmed`／`in_use`／`completed` 預約時數 ÷ 開放時數；入場制場地回入場人次與尖峰在場人數（相對容量）；滿班率＝期間內各場次 `enrolled`／`attended`／`absent` 人數合計 ÷ 名額合計；營收＝付款 − 退款（退款為另一列），依場地、票券、課程三種來源分列並給總額。
- 儀表板數字須能與明細（付款紀錄、預約、入場紀錄、報名）逐筆加總比對一致。
- 規則參數（9.2）：比例介於 0 到 1、天數／小時／點數為大於 0 的整數，超出回 422 `RULE_PARAMETER_OUT_OF_RANGE`；每次修改寫不可改的 `rule_parameter_log`（寫入與 log 同交易）；只影響之後建立的交易。

## Technical Decisions

- 模組化單體；reporting 模組只做唯讀查詢（`DashboardQueries`），規劃上是唯一可直接 JOIN 多模組資料表者（AD-1）。
- 其他模組跨模組只經對方 `public.py`，被呼叫函式第一參數收 `uow`，不自行 commit；入口 Service 才用 `open_uow`。
- 時間只經 `Clock.now()`；錯誤一律 `DomainError(code, details)`；權限鍵只用 `platform/permissions.py` 既有的鍵（`view_dashboard`、`manage_rule_params` 已存在）。
- 規則數字從規則參數讀取層取得，不寫死。
- 後端 API 變動後重新產生前端 `schema.d.ts`；新端點補權限矩陣整合測試。

## UX & Interaction Patterns

- 營運主管登入後的預設落地頁是儀表板；員工端不支援手機的原設定，但本專案要求桌面與手機寬度都可用。
- 四區塊（在場人數、使用率、滿班率、營收）以卡片＋大數字（員工端 28px/700）＋表格＋CSS 長條呈現，不裝圖表函式庫；長條高 12px、主色填色、灰底軌，右側以文字標示數值與百分比。
- 期間無資料：數字顯示 0 並附「此期間沒有資料」；單一區塊載入失敗：只在該區塊顯示「此區塊載入失敗」與「重試」，其他區塊照常。
- 在場人數沿用 Story 5.9 的元件與 `GET /venues/occupancy`。

## Cross-Story Dependencies

- 9.1 依賴 Epic 1～8 的付款、預約、入場、報名資料與 Story 5.9 的在場人數；9.2 會改變 Epic 4、7、8 讀取的規則數值。
- 兩張 Story 皆要在員工側欄（`StaffShell.tsx`）加入口。
