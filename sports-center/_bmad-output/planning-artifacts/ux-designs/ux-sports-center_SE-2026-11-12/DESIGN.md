---
name: 運動中心整合管理系統（Sports Center）
description: 一個系統、兩種氛圍——會員端活潑運動感、員工端乾淨專業後台。shadcn/ui + Tailwind，本文件只定義品牌層差異（member / staff 兩組主題 token）。
status: final
created: 2026-11-12
updated: 2026-11-12
sources:
  - ../../source-docs/A-軟體專案管理規劃文件.md
  - ../../source-docs/B-軟體需求分析文件.md
  - ../../source-docs/C-軟體設計文件.md
  - ../../source-docs/D-物件設計文件.md
  - ../../epics.md
  - ./EXPERIENCE.md（行為規格）
  - ./decisions.md（決策歷程；使用者決策的唯一紀錄）
# 本檔 frontmatter 的 status、created、updated、sources，以及 components 內的 note、border、borderStyle、borderWidth、height、width、divider、shadow、reasonForeground、titleTypography、gap 等鍵為本專案的擴充欄位，非通用 schema 的一部分。
colors:
  # --- 兩端共用（同一系統的識別）---
  brand: '#0F766E'            # logo 色／員工端主色
  brand-foreground: '#FFFFFF'   # logo 方塊上的符號／文字色（見 components.logo-mark）
  ink: '#0F172A'
  ink-muted: '#475569'
  border: '#E2E8F0'
  border-input: '#64748B'     # 輸入框邊線，對白底 4.76:1（非文字 UI 需 3:1）
  focus-ring: '#1D4ED8'         # 白底／淺色底上的焦點框（含淺色 Toast）；寬 2px、outline-offset ≥2px，畫在元件外側（見 EXPERIENCE.md Accessibility Floor）
  focus-ring-on-dark: '#93C5FD' # 深色側欄（staff-sidebar）上的焦點框；刷卡結果面板改用白＋深色雙層焦點框
  surface-white: '#FFFFFF'
  # 語意狀態色（兩端完全相同；文字色/底色成對）
  success: '#15803D'
  success-tint: '#DCFCE7'
  success-on-tint: '#166534'
  warning: '#F59E0B'
  warning-tint: '#FEF3C7'
  warning-on-tint: '#92400E'
  danger: '#B91C1C'
  danger-tint: '#FEE2E2'
  danger-on-tint: '#991B1B'
  info-tint: '#DBEAFE'
  info-on-tint: '#1E40AF'
  neutral-tint: '#E2E8F0'
  neutral-on-tint: '#334155'
  # --- 會員端主題（活潑運動感）---
  member-primary: '#C2410C'
  member-primary-foreground: '#FFFFFF'
  member-primary-strong: '#7C2D12'  # 會員主要按鈕 hover／pressed 底色
  member-background: '#FFF7ED'
  member-accent: '#BEF264'    # 萊姆黃綠，僅作裝飾／強調底，上面放 ink
  member-accent-foreground: '#0F172A'  # 放在 member-accent 上的文字色
  member-muted: '#52525B'     # 會員端次要文字（說明、輔助行）
  # --- 員工端主題（乾淨專業）---
  staff-primary: '#0F766E'
  staff-primary-foreground: '#FFFFFF'
  staff-background: '#F6F8FA'
  staff-sidebar: '#0F172A'
  staff-sidebar-foreground: '#E2E8F0'
  staff-sidebar-active: '#115E59'
  staff-sidebar-active-foreground: '#FFFFFF'
typography:
  # 兩端共用同一字型家族；活潑感靠字重與字級，而非換字型
  display-member:
    fontFamily: 'Noto Sans TC, Inter, system-ui, sans-serif'
    fontSize: 32px
    fontWeight: '800'
    lineHeight: '1.2'
    letterSpacing: -0.01em
  heading:
    fontFamily: 'Noto Sans TC, Inter, system-ui, sans-serif'
    fontSize: 20px
    fontWeight: '700'
    lineHeight: '1.3'
  body:
    fontFamily: 'Noto Sans TC, Inter, system-ui, sans-serif'
    fontSize: 16px
    fontWeight: '400'
    lineHeight: '1.6'
  body-staff:
    fontFamily: 'Noto Sans TC, Inter, system-ui, sans-serif'
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
  label:
    fontFamily: 'Noto Sans TC, Inter, system-ui, sans-serif'
    fontSize: 14px
    fontWeight: '500'
    lineHeight: '1.4'
  number-xl:
    note: 'Inter（tabular-nums）。會員端：首頁在場人數卡、金額、會員編號用 32px/700。員工端見 number-xl-staff。頁首在場人數徽章用 number-lg'
    fontFamily: 'Inter, Noto Sans TC, sans-serif'
    fontSize: 32px
    fontWeight: '700'
    lineHeight: '1.1'
  number-xl-staff:
    note: 'Inter（tabular-nums）。員工端儀表板與刷卡結果面板內的數字：28px/700（會員端用 number-xl）'
    fontFamily: 'Inter, Noto Sans TC, sans-serif'
    fontSize: 28px
    fontWeight: '700'
    lineHeight: '1.1'
  number-lg:
    note: 'Inter（tabular-nums）。頁首在場人數徽章與彈出清單內的人數（20px，兩端相同）。格式固定「12／60」'
    fontFamily: 'Inter, Noto Sans TC, sans-serif'
    fontSize: 20px
    fontWeight: '700'
    lineHeight: '1.2'
  suggestion:
    note: '失敗訊息中的「建議」行：比主要原因小一號、字重 400，顏色用既有 ink-muted（不新增色票）；主要原因維持 label／body 字級且字重 700'
    fontFamily: 'Noto Sans TC, Inter, system-ui, sans-serif'
    fontSize: 13px
    fontWeight: '400'
    lineHeight: '1.5'
  result-xl:
    note: '刷卡結果面板大字（「允許入場」「人數已滿」）'
    fontFamily: 'Noto Sans TC, Inter, sans-serif'
    fontSize: 40px
    fontWeight: '800'
    lineHeight: '1.15'
rounded:
  # 同一形狀語言（圓角矩形＋膠囊狀態標籤），會員端比員工端大一級
  sm: 4px
  md: 8px          # 員工端卡片／按鈕／輸入框
  lg: 16px         # 會員端卡片／按鈕
  xl: 24px         # 會員端大型卡片（QR 卡、首頁入口卡）
  full: 9999px     # 狀態徽章（兩端皆用）、會員端主要按鈕
spacing:
  '1': 4px
  '2': 8px
  '3': 12px
  '4': 16px
  '5': 24px
  '6': 32px
  '8': 48px
  gutter-mobile: 16px
  gutter-desktop: 24px
  content-max-member: 1120px
  content-max-staff: 1280px
components:
  badge-success:
    background: '{colors.success-tint}'
    foreground: '{colors.success-on-tint}'
    radius: '{rounded.full}'
  badge-warning:
    background: '{colors.warning-tint}'
    foreground: '{colors.warning-on-tint}'
    radius: '{rounded.full}'
  badge-danger:
    background: '{colors.danger-tint}'
    foreground: '{colors.danger-on-tint}'
    radius: '{rounded.full}'
  badge-info:
    background: '{colors.info-tint}'
    foreground: '{colors.info-on-tint}'
    radius: '{rounded.full}'
  badge-neutral:
    background: '{colors.neutral-tint}'
    foreground: '{colors.neutral-on-tint}'
    radius: '{rounded.full}'
  button-member-primary:
    note: 'hover／pressed 底色用 member-primary-strong（白字 9.37:1）；disabled 與「送出中」用 neutral-tint 底＋neutral-on-tint 字（文字改「處理中…」），不降低透明度'
    background: '{colors.member-primary}'
    backgroundHover: '{colors.member-primary-strong}'
    backgroundPressed: '{colors.member-primary-strong}'
    backgroundDisabled: '{colors.neutral-tint}'
    foreground: '{colors.member-primary-foreground}'
    foregroundDisabled: '{colors.neutral-on-tint}'
    radius: '{rounded.full}'
    typography: '{typography.label}'
    height: 44px
  button-staff-primary:
    note: 'hover／pressed 底色用 staff-sidebar-active（白字 7.58:1）；disabled 與「送出中」同會員端規則'
    background: '{colors.staff-primary}'
    backgroundHover: '{colors.staff-sidebar-active}'
    backgroundPressed: '{colors.staff-sidebar-active}'
    backgroundDisabled: '{colors.neutral-tint}'
    foreground: '{colors.staff-primary-foreground}'
    foregroundDisabled: '{colors.neutral-on-tint}'
    radius: '{rounded.md}'
    typography: '{typography.label}'
    height: 36px
  button-destructive:
    note: 'hover 沿用 shadcn 預設加深；disabled 與「送出中」同會員端規則（neutral-tint 底＋neutral-on-tint 字，不降低透明度）。用於確認對話的執行鈕（確認取消預約、確認退費、確認撤銷違規、確認停課、確認停用）'
    background: '{colors.danger}'
    backgroundDisabled: '{colors.neutral-tint}'
    foreground: '{colors.surface-white}'
    foregroundDisabled: '{colors.neutral-on-tint}'
    radius: '{rounded.md}'
  logo-mark:
    note: '品牌識別佔位：青綠圓角方塊（可替換為正式 logo 圖形）＋文字標「運動中心」'
    background: '{colors.brand}'
    foreground: '{colors.brand-foreground}'
    radius: '{rounded.md}'
  highlight-number:
    note: '會員端少量強調底（例：首頁入口卡的「NT$ 100」）；上面一律放 member-accent-foreground'
    background: '{colors.member-accent}'
    foreground: '{colors.member-accent-foreground}'
    typography: '{typography.number-xl}'
    radius: '{rounded.md}'
  member-secondary-text:
    note: '會員端次要文字（說明、輔助行、小字註記）；字級不小於 13px'
    foreground: '{colors.member-muted}'
    typography: '{typography.body}'
  member-top-bar:
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    activeIndicator: '{colors.member-primary}'
    height: 64px
  member-bottom-tabs:
    background: '{colors.surface-white}'
    foreground: '{colors.ink-muted}'
    activeForeground: '{colors.member-primary}'
    height: 64px
  staff-sidebar:
    background: '{colors.staff-sidebar}'
    foreground: '{colors.staff-sidebar-foreground}'
    activeBackground: '{colors.staff-sidebar-active}'
    activeForeground: '{colors.staff-sidebar-active-foreground}'
    focusRing: '{colors.focus-ring-on-dark}'
    width: 240px
  card-member:
    background: '{colors.surface-white}'
    border: '{colors.border}'
    radius: '{rounded.xl}'
    padding: '{spacing.5}'
    shadow: '0 1px 2px rgba(15, 23, 42, 0.06)'
  card-staff:
    background: '{colors.surface-white}'
    border: '{colors.border}'
    radius: '{rounded.md}'
    padding: '{spacing.4}'
  toast:
    note: '資訊型 Toast（淺色）：白底＋ink 字＋border-input 邊線；內無可聚焦元素；焦點規則沿用 focus-ring（白底 6.70:1）。位置與播報見 EXPERIENCE.md Component Patterns'
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    border: '{colors.border-input}'
    borderWidth: 1px
    typography: '{typography.label}'
    radius: '{rounded.lg}'
    padding: '{spacing.3}'
  toast-error:
    note: '錯誤型 Toast（淺色）：結構同 toast，邊線改 danger 2px；主要原因用 danger 字色＋粗體、建議行用 suggestion-line；附「關閉」按鈕（焦點框用 focus-ring）；不只靠顏色（有完整中文句子）'
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    reasonForeground: '{colors.danger}'
    border: '{colors.danger}'
    borderWidth: 2px
    typography: '{typography.label}'
    radius: '{rounded.lg}'
    padding: '{spacing.3}'
  member-lookup-card:
    note: '櫃台會員查詢結果卡片：沿用 card-staff（白底、border、md 圓角）；標題 heading；卡片內分區（基本資料、有效票券列、預約清單）以 1px border 分隔；員工端不用陰影'
    background: '{colors.surface-white}'
    border: '{colors.border}'
    radius: '{rounded.md}'
    padding: '{spacing.4}'
    titleTypography: '{typography.heading}'
    divider: '{colors.border}'
    gap: '{spacing.3}'
  reservation-list-row:
    note: '會員卡片展開的預約清單列（也用於有效票券列）：左側資訊（日期時段、場地、實付金額、狀態徽章），右側列尾操作按鈕；列與列以 1px border 分隔；內容 body-staff'
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    border: '{colors.border}'
    typography: '{typography.body-staff}'
    radius: '{rounded.md}'
    padding: '{spacing.3}'
    gap: '{spacing.3}'
  reservation-list-row-disabled:
    note: '操作停用的列（例：進行中 in_use 預約）：底色改 staff-background、文字 ink-muted（7.12:1）；狀態以徽章文字「使用中」與同列小字說明原因，列尾按鈕用 button-destructive 的 disabled 欄位並帶 aria-disabled；不降低透明度'
    background: '{colors.staff-background}'
    foreground: '{colors.ink-muted}'
    border: '{colors.border}'
    typography: '{typography.body-staff}'
    radius: '{rounded.md}'
    padding: '{spacing.3}'
    gap: '{spacing.3}'
  qr-card:
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    radius: '{rounded.xl}'
    padding: '{spacing.5}'
  occupancy-chip:
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    border: '{colors.border}'
    typography: '{typography.number-lg}'
    radius: '{rounded.full}'
  occupancy-more:
    note: '桌面頁首「+N」按鈕：入場制場地超過 2 個時，顯示其餘個數，點開彈出清單'
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    border: '{colors.border-input}'
    typography: '{typography.label}'
    radius: '{rounded.full}'
  occupancy-button-mobile:
    note: '手機（<640px）頁首唯一的「在場人數」按鈕，點開彈出清單看所有場地；按鈕本身不顯示數字'
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    border: '{colors.border-input}'
    typography: '{typography.label}'
    radius: '{rounded.full}'
    height: 44px
  occupancy-popover:
    note: '彈出清單：每列「場地名稱＋人數／容量（number-lg）」，已滿者加「已滿」文字與 danger 數字'
    background: '{colors.surface-white}'
    foreground: '{colors.ink}'
    border: '{colors.border}'
    radius: '{rounded.lg}'
    padding: '{spacing.4}'
  suggestion-line:
    note: '建議行：緊接在主要原因下一行，不得單獨出現'
    foreground: '{colors.ink-muted}'
    typography: '{typography.suggestion}'
  inline-hint-warning:
    note: '就地提示（非連續時段、每日上限即時警示）：琥珀底成對色，文字必含完整中文句子'
    background: '{colors.warning-tint}'
    foreground: '{colors.warning-on-tint}'
    border: '{colors.warning}'
    radius: '{rounded.lg}'
    padding: '{spacing.3}'
  slot-cell-available:
    note: '所有時段格最小高度 44px；hover 底色用 member-background'
    background: '{colors.surface-white}'
    border: '{colors.member-primary}'
    borderWidth: 2px
    foreground: '{colors.ink}'
    radius: '{rounded.md}'
    height: 44px
  slot-cell-selected:
    note: '已選取：橘底白字（5.18:1）、字重 700，格內文字為「已選 NT$ ‹金額›」；不只靠顏色'
    background: '{colors.member-primary}'
    border: '{colors.member-primary}'
    borderWidth: 2px
    foreground: '{colors.member-primary-foreground}'
    radius: '{rounded.md}'
    height: 44px
  slot-cell-booked:
    background: '{colors.neutral-tint}'
    foreground: '{colors.neutral-on-tint}'
    radius: '{rounded.md}'
    height: 44px
  slot-cell-closed:
    note: '底色與頁面底色相同，故必須以虛線外框＋格內文字「未開放」或「—」辨識，不只靠外觀'
    background: '{colors.member-background}'
    foreground: '{colors.ink-muted}'
    border: '{colors.border-input}'
    borderStyle: dashed
    borderWidth: 2px
    radius: '{rounded.md}'
    height: 44px
  scan-result-allow:
    background: '{colors.success}'
    foreground: '{colors.surface-white}'
    typography: '{typography.result-xl}'
    radius: '{rounded.md}'
    focusRing: '雙層：2px 白內圈＋2px ink 外圈（刷卡結果面板上的焦點框）'
  scan-result-deny:
    background: '{colors.danger}'
    foreground: '{colors.surface-white}'
    typography: '{typography.result-xl}'
    radius: '{rounded.md}'
    focusRing: '雙層：2px 白內圈＋2px ink 外圈（刷卡結果面板上的焦點框）'
  clock-panel:
    note: '以琥珀底＋虛線邊＋標題「開發用工具」辨識為非正式功能；預設收合'
    background: '{colors.warning-tint}'
    foreground: '{colors.warning-on-tint}'
    border: '{colors.warning}'
    borderStyle: dashed
    radius: '{rounded.md}'
  pending-payment-panel:
    note: '會員首頁「待繳費」提醒區容器（區塊級琥珀成對色，與 inline-hint-warning 同色）。標題列：badge-warning「待繳費」膠囊（底色改 surface-white 以和容器區隔）＋「共 N 項」。手機（<640px）內距縮為 paddingMobile'
    background: '{colors.warning-tint}'
    foreground: '{colors.warning-on-tint}'
    border: '{colors.warning}'
    radius: '{rounded.lg}'
    padding: '{spacing.4}'
    paddingMobile: '{spacing.3}'
    gap: '{spacing.1}'
    titleBackground: '{colors.surface-white}'
    titleForeground: '{colors.warning-on-tint}'
    titleTypography: '{typography.label}'
  pending-payment-row:
    note: '每列：項目名稱（ink 粗體）＋類型徽章（badge-neutral）＋期限句，右側為前往付款按鈕；列與列以 1px warning 分隔線區隔；最多 3 列；手機按鈕移到該列下方、全寬'
    foreground: '{colors.ink}'
    divider: '{colors.warning}'
    typography: '{typography.label}'
    padding: '{spacing.2}'
    gap: '{spacing.3}'
  pending-payment-deadline-text:
    note: '「請於 ‹deadline› 前完成繳費（剩約 ‹remaining›）」：字重 400，僅期限時間點（MM/DD HH:mm）加粗 700（全站繳費期限句同一規則）；不只靠顏色（有完整句子）'
    foreground: '{colors.warning-on-tint}'
    typography: '{typography.body-staff}'
  pending-payment-remaining-urgent:
    note: '剩餘時間 <1 小時：把「剩約 N 分鐘」「即將逾期」「已逾期」包成 danger 成對色膠囊，文字仍完整呈現（警示色＝danger；不使用 badge-warning，避免疊在琥珀容器上無法辨識）'
    background: '{colors.danger-tint}'
    foreground: '{colors.danger-on-tint}'
    typography: '{typography.label}'
    radius: '{rounded.full}'
  pending-payment-action:
    note: '「前往付款」：桌面 36px 高；手機整列下方全寬、44px 高（觸控目標）；沿用會員主要按鈕配色與 button-member-primary 的狀態規則'
    background: '{colors.member-primary}'
    foreground: '{colors.member-primary-foreground}'
    typography: '{typography.label}'
    radius: '{rounded.full}'
    height: 36px
    heightMobile: 44px
  pending-payment-view-all:
    note: '「查看全部（N）」連結，靠右；手機最小高 44px'
    foreground: '{colors.warning-on-tint}'
    divider: '{colors.warning}'
    typography: '{typography.label}'
---

## Brand & Style

logo 圖形為佔位，之後可替換；以下理由供日後調整時參考。決策歷程見 `decisions.md`；行為規格見 `EXPERIENCE.md`。

**視覺參考**：`mockups/` 內六張 HTML 草圖——會員首頁、會員場地預約、櫃台工作台、會員 QR 頁 390px，以及新增的會員查詢卡片（[`mock-staff-member-lookup.html`](mockups/mock-staff-member-lookup.html)）與我的紀錄（[`mock-member-records.html`](mockups/mock-member-records.html)）——對應本文件的元件，各處以連結標示；草圖只是版面示意，**與本文件或 EXPERIENCE.md 衝突時，以這兩份 spine 為準**。未列於草圖的畫面僅依 spine 建置。

本系統服務一家國民運動中心的兩種人：來運動的會員，和在櫃台、課堂、後台工作的員工。使用者決策是「兩端風格不同，但要看得出是同一個系統」，所以設計策略是**一組不變的骨架＋兩組主題**：

- **不變的（識別）**：同一個 logo 標記（`{colors.brand}` 青綠色）、同一個字型家族、同一套形狀語言（圓角矩形卡片＋膠囊狀態徽章）、同一組語意狀態色（成功／警示／危險／資訊／中性）。會員從手機 QR 頁換到桌面，或員工叫會員看自己的畫面，都認得這是同一個產品。
- **會員端 = 活潑運動感**：暖米底（`{colors.member-background}`）、運動橘（`{colors.member-primary}`）作主色、萊姆黃綠（`{colors.member-accent}`）作少量強調、大圓角（`{rounded.lg}`/`{rounded.xl}`）、粗體大標（`{typography.display-member}`）、膠囊按鈕。語氣是「來動一動」，不是「請填寫表單」。
- **員工端 = 乾淨專業後台**：冷灰白底（`{colors.staff-background}`）、深色側欄、青綠主色（`{colors.staff-primary}`，即 logo 色）、小圓角（`{rounded.md}`）、14px 緊湊資料密度。語氣是工具：資訊多、噪音少、操作集中（來源要求「減少切換畫面」）。

「公平與透明」是來源給會員端的核心主軸，視覺上落實為：價格、剩餘名額、可退金額一律用清楚的數字字型（`{typography.number-xl}`）顯示；繳費期限以完整一句「請於 ‹deadline› 前完成繳費（剩約 ‹remaining›）」呈現（時間點與剩餘時間並列；字重 400，只有期限時間點 MM/DD HH:mm 加粗 700），不藏在次要文字裡。

Foundation：shadcn/ui + Tailwind。shadcn 預設元件（Button、Card、Dialog、Sheet、Tabs、Table、Select、Toast、Badge、Calendar…）原樣使用，本文件只定義品牌層差異；兩組主題以 CSS 變數切換（會員端根容器 `data-theme="member"`，員工端 `data-theme="staff"`，登入頁用會員主題）。

## Colors

正文與表格中的色名簡寫（如 `ink`、`member-primary`）等同 `{colors.…}` token 參照。

- **Brand 青綠 `{colors.brand}`**：logo、員工端主色（`{colors.staff-primary}` 與之同值）、會員端頁尾與登入頁的小標記。意義＝「這個系統」。不用於狀態。
- **會員主色運動橘 `{colors.member-primary}`**：會員端主要按鈕、導覽作用中指示、可預約時段格的邊線。白字 5.18:1、在米底 4.88:1。
- **會員強調萊姆 `{colors.member-accent}`**：只作「少量強調底」（例如首頁大數字的底、徽章底紋），上面一律放 `{colors.ink}`（13.67:1）。禁止拿它當文字色或邊線（對白底對比不足）。
- **員工側欄 `{colors.staff-sidebar}`**：深色導覽，文字 `{colors.staff-sidebar-foreground}` 14.48:1；作用中項目用 `{colors.staff-sidebar-active}` 底＋白字 7.58:1。
- **語意狀態色（兩端相同，不得改色）**：`success` 綠＝允許入場／已確認／已出席／付款成功；`warning` 琥珀＝待繳費／審核中／候補／快到期；`danger` 紅＝拒絕／未到場／缺席／停權／錯誤；`info` 藍＝使用中／一般資訊；`neutral` 灰＝已取消／已完成／失效／已預約。
  - 色票永遠成對使用（`*-tint` 底 + `*-on-tint` 字）；刷卡結果面板（實色）用 `{colors.success}`／`{colors.danger}` 底＋白字。
  - **狀態不得只靠顏色表達**：每個徽章必含中文狀態字（見 EXPERIENCE.md 狀態詞彙表）。
- **琥珀 `{colors.warning-tint}`** 同時用於 `badge-warning`、`inline-hint-warning`、待繳費提醒區與 ClockPanel；ClockPanel 以「虛線邊＋標題『開發用工具』」與正式功能區隔，不靠獨有色票。
- **未單獨出現在元件的色票用途**：`brand-foreground`＝logo 方塊上的符號色；`member-primary-strong`＝會員按鈕 hover／pressed；`member-accent-foreground`＝萊姆強調底上的文字；`member-muted`＝會員端次要文字。
- 暗色模式：不做（non-goal）。

### 對比驗算

WCAG 2.x，已計算；AA 一般文字 ≥4.5:1、大字／UI 元件 ≥3:1。重複配對已併入原列，以「也用於」註記。

#### 文字

| 前景 / 背景 | 比值 | 結果 |
|---|---|---|
| `ink` / 白（也用於 Toast 白底內文、QR 本體黑白） | 17.85 | AA／AAA |
| `ink` / `member-background` | 16.81 | AA／AAA |
| `ink` / `member-accent`（也用於 `highlight-number`） | 13.67 | AA／AAA |
| `ink`（待繳費列項目名稱）/ `warning-tint` | 16.03 | AA／AAA |
| `ink-muted` / 白；/ `member-background`；/ `staff-background`（也用於建議行；停用列文字用 / `staff-background`） | 7.58；7.14；7.12 | AA／AAA |
| `member-muted` / `member-background` | 7.28 | AA／AAA |
| `member-muted` / 白；/ `warning-tint` | 7.73；6.94 | AA／AAA |
| `danger`（行內錯誤主文；也用於 Toast 錯誤型主要原因）/ 白；/ `member-background`；/ `staff-background` | 6.47；6.09；6.08 | AA |
| 白 / `member-primary`（也用於前往付款按鈕、已選取時段格；`member-primary` / 白 同值，見「UI 元件與焦點框」） | 5.18 | AA |
| 白 / `member-primary-strong`（會員按鈕 hover／pressed） | 9.37 | AA／AAA |
| `member-primary-strong` / `member-background` | 8.83 | AA／AAA |
| 白 / `staff-primary`（=brand；也用於 logo-mark） | 5.47 | AA |
| `staff-primary` / `staff-background` | 5.14 | AA |
| 白 / `staff-sidebar-active`（也用於員工按鈕 hover／pressed） | 7.58 | AA／AAA |
| `staff-sidebar-foreground` / `staff-sidebar` | 14.48 | AA／AAA |

#### 狀態色對

| 前景 / 背景 | 比值 | 結果 |
|---|---|---|
| `success-on-tint` / `success-tint` | 6.49 | AA |
| `warning-on-tint` / `warning-tint`（也用於待繳費期限句、查看全部） | 6.37 | AA |
| `danger-on-tint` / `danger-tint`（也用於剩餘時間警示膠囊） | 6.80 | AA |
| `info-on-tint` / `info-tint` | 7.15 | AA／AAA |
| `neutral-on-tint` / `neutral-tint` | 8.40 | AA／AAA |
| `ink-muted`（建議行）/ `warning-tint`；/ `danger-tint`；/ `info-tint`；/ `neutral-tint` | 6.81；6.20；6.21；6.15 | AA |
| `warning`（待繳費區邊線、列分隔線，裝飾）/ `warning-tint` | 1.93 | 僅裝飾，資訊不依賴（每列皆有完整文字） |

#### UI 元件與焦點框

| 前景 / 背景 | 比值 | 結果 |
|---|---|---|
| `member-primary`（會員次要按鈕邊線、可預約時段格邊線）/ `member-background`；/ 白 | 4.88；5.18 | 通過（≥3:1）；作文字色時亦 AA |
| `border-input`（輸入框邊線、員工端次要按鈕邊線、Toast 邊線；非文字）/ 白 | 4.76 | 通過（≥3:1） |
| `border-input`（關閉時段格虛線）/ `member-background`；/ `staff-background` | 4.48；4.47 | 通過（≥3:1） |
| `focus-ring` / 白；/ `member-background`；/ `staff-background`（也用於 Toast 關閉鈕焦點框，白底） | 6.70；6.31；6.30 | 通過（≥3:1） |
| `focus-ring-on-dark`（#93C5FD）/ `staff-sidebar`；/ `staff-sidebar-active` | 9.90；4.21 | 通過（≥3:1） |
| `focus-ring`（#1D4ED8）/ `staff-sidebar`（**不得用於深色側欄**） | 2.66 | 不通過，故另設 `focus-ring-on-dark` |

#### 實色面板（刷卡結果）

| 前景 / 背景 | 比值 | 結果 |
|---|---|---|
| 白 / `success`；白 / `danger`（面板文字；也用於雙層焦點框內圈；`danger` / 白 同值） | 5.02；6.47 | AA |
| `ink` / `staff-background`（雙層焦點框外圈） | 16.77 | 通過（≥3:1） |

## Typography

兩端共用同一字型家族：**Noto Sans TC**（中文，網站 `lang="zh-Hant"`）＋ **Inter**（拉丁字母與數字，`font-variant-numeric: tabular-nums`）。現有前端已宣告 system-ui／Noto Sans TC／Microsoft JhengHei 為後備，故改動小。

| 角色 | Token | 用途 |
|---|---|---|
| 會員大標 | `{typography.display-member}` | 會員首頁問候與入口卡標題，僅會員端 |
| 標題 | `{typography.heading}` | 頁面標題、卡片標題（兩端） |
| 內文 | `{typography.body}` | 會員端預設 16px |
| 內文（員工） | `{typography.body-staff}` | 員工端預設 14px，表格與表單密度較高 |
| 標籤 | `{typography.label}` | 按鈕、表單欄位標籤、徽章 |
| 大數字 | `{typography.number-xl}`（會員 32px）／`{typography.number-xl-staff}`（員工 28px） | 在場人數、實付金額、剩餘名額、會員編號 |
| 結果大字 | `{typography.result-xl}` | 刷卡入場／離場結果面板，僅員工端 |
| 頁首人數 | `{typography.number-lg}` | 頁首在場人數徽章與彈出清單（20px，兩端相同） |
| 建議行 | `{typography.suggestion}` | 失敗訊息的「建議」行，13px／字重 400 |

**字重規則**：內文與說明一律 400；標籤、按鈕、徽章 500；標題、數字、失敗主要原因 700；`display-member`、`result-xl` 800。繳費期限句整句 400，僅期限時間點加粗 700。最小字級 13px（`suggestion`、`member-secondary-text` 註記），不使用 12px。

規則：金額一律 `NT$` 前綴＋千分位＋整數（來源：整數新台幣元）；時間顯示台北時間；在場人數格式固定為「12／60」（全形斜線，來源格式）。

**失敗訊息的層次**：主要原因在上（員工端 `{typography.label}`／會員端 `{typography.body}`，字重 700，顏色為該情境的狀態字色，如 `{colors.danger}` 或成對的 `*-on-tint`）；「建議」行在下一行，`{typography.suggestion}` 小一號、字重 400。建議行顏色：置於白底／頁面底／淡色底（tint）時用 `{colors.ink-muted}`（對比 6.15–7.58，通過 AA）；置於實色面板（刷卡結果的 `{colors.danger}` 底）時沿用面板的白字，只靠字級與字重區分，不使用半透明白（避免對比不足）。

## Layout & Spacing

Tailwind 4 為底的間距階（4／8／12／16／24／32／48 px）。

- **會員端**：桌面（≥1024px）頂部導覽列＋單欄內容，置中於 `{spacing.content-max-member}`；只有「主內容＋摘要」型的頁面（例如查空檔＋預約摘要）用雙欄，其他會員頁維持單欄。
- **員工端**：左側欄（`{components.staff-sidebar.width}`）＋頂部細列（在場人數、帳號選單）＋內容區最大寬 `{spacing.content-max-staff}`；以資料表格為主。
- **斷點**：`<640px` 手機（只保證會員 QR 頁與登入頁，其餘「不破版」）、`640–1023px` 平板（不特別優化）、`≥1024px` 桌面（主要設計目標）。
- 手機邊距 `{spacing.gutter-mobile}`，桌面 `{spacing.gutter-desktop}`。

## Elevation & Depth

以色調與邊線分層，不靠陰影堆疊：卡片 = 白底＋1px `{colors.border}`。會員端卡片帶極淺陰影（`{components.card-member.shadow}`）增加「彈性感」；員工端不用陰影。Dialog／Sheet 沿用 shadcn 遮罩。刷卡結果面板與 QR 卡是畫面中「最高」的元素，不另加陰影，靠大面積實色與留白凸顯。

## Shapes

同一語言：圓角矩形＋膠囊徽章。會員端大一級以傳達活潑：卡片 `{rounded.xl}`、按鈕／輸入 `{rounded.lg}`／`{rounded.full}`；員工端 `{rounded.md}`（8px）。所有狀態徽章一律 `{rounded.full}`，兩端相同。logo 標記（`{components.logo-mark}`）為圓角方塊（`{rounded.md}`）；圖形尚未設計，先用文字標「運動中心」＋青綠方塊佔位，可替換。

## Components

僅列品牌層差異；其餘 shadcn 原樣。行為見 EXPERIENCE.md。

- **狀態徽章 `badge-*`**：膠囊、`{typography.label}`、成對色；兩端相同。
- **按鈕**：會員主要按鈕 `{components.button-member-primary}`（44px 高、膠囊）；員工主要按鈕 `{components.button-staff-primary}`（36px 高、8px 圓角）；破壞性操作與確認對話的執行鈕（取消預約含代取消、退費、撤銷違規、停課、停用；按鈕文字為「確認」＋動作，如「確認取消預約」）用 `{components.button-destructive}`，兩端相同；確認對話的放棄鈕叫「返回」，用次要按鈕（命名規則見 EXPERIENCE.md「確認步驟」）。hover／pressed／disabled／送出中狀態值已寫在各按鈕 token 內；次要按鈕沿用 shadcn outline：會員端邊線用 `{colors.member-primary}`、員工端邊線用 `{colors.border-input}`（對比見 Colors「對比驗算」）。行為見 EXPERIENCE.md「按鈕」。
- **導覽**：會員 `member-top-bar`（桌面）／`member-bottom-tabs`（手機：首頁／預約／QR／我的紀錄／更多；「課程」「購買票券」「通知」「個人頁」放進「更多」清單，首頁入口卡另保留）；員工 `staff-sidebar`（焦點框用 `{colors.focus-ring-on-dark}`）。作用中項目除顏色外另有底線／字重＋`aria-current="page"`。草圖：[會員首頁](mockups/mock-member-home.html)、[櫃台工作台](mockups/mock-staff-frontdesk.html)。
- **卡片**：`card-member`／`card-staff`。
- **會員卡片與預約清單列（櫃台會員查詢）**：卡片 `{components.member-lookup-card}`（沿用 `card-staff` 的底色、邊線與圓角）；展開的預約清單與有效票券各列 `{components.reservation-list-row}`；操作停用的列（進行中預約）用 `{components.reservation-list-row-disabled}`，列尾按鈕用 `{components.button-destructive}` 的 disabled 欄位，狀態與原因以文字呈現，不只靠顏色。金額為 0 的確認對話首行沿用 `{components.inline-hint-warning}`＋警示圖示。草圖：[會員查詢卡片](mockups/mock-staff-member-lookup.html)。
- **Toast**：淺色，資訊型 `{components.toast}`、錯誤型 `{components.toast-error}`；焦點框沿用 `{colors.focus-ring}`（白底 6.70:1）。草圖：[會員場地預約](mockups/mock-member-venue-booking.html)。
- **QR 卡 `qr-card`**：白底、`{rounded.xl}`，QR 本體為黑（`{colors.ink}`）白對比 17.85:1，四周保留 ≥16px 靜區（quiet zone）；下方 `{typography.number-xl}` 顯示會員編號（供口述／手動輸入）。手機 390px 寬時 QR 邊長 ≥240px、不被截斷。草圖：[會員 QR 頁 390px](mockups/mock-member-qr-mobile.html)。
- **在場人數 `occupancy-chip`**：膠囊，「場地名稱＋12／60」，數字用 `{typography.number-lg}`（20px）；達容量時數字變 `{colors.danger}`（並附文字「已滿」，不只靠色）。**頁首顯示規則（兩端相同）**：桌面頁首並列前 2 個入場制場地的 `occupancy-chip`，其餘收成 `{components.occupancy-more}`「+N」，點開 `{components.occupancy-popover}` 看全部；手機（<640px）頁首只放一個 `{components.occupancy-button-mobile}`「在場人數」按鈕，點開同一個彈出清單。首頁在場人數卡與儀表板仍用 `{typography.number-xl}`（員工端 `{typography.number-xl-staff}`）列出全部場地。草圖：[會員首頁](mockups/mock-member-home.html)、[會員場地預約](mockups/mock-member-venue-booking.html)、[櫃台工作台](mockups/mock-staff-frontdesk.html)。
- **時段格 `slot-cell-*`**（會員查空檔）：可預約＝白底＋橘邊、內顯示實付金額；已預約＝灰底、格內文字「已預約」；**不開放＝米底＋虛線外框（`{colors.border-input}` 2px dashed）＋格內文字「未開放」（寬度不足時用「—」並讓螢幕閱讀器讀出「未開放」）**，不只靠外觀區分；已選取 `{components.slot-cell-selected}`＝橘底白字。草圖：[會員場地預約](mockups/mock-member-venue-booking.html)。
- **建議行 `suggestion-line` 與就地提示 `inline-hint-warning`**：失敗訊息兩層結構見 Typography；就地提示（每日上限即時警示、非連續時段提示）用琥珀成對色、完整中文句子。
- **刷卡結果 `scan-result-allow` / `scan-result-deny`**：整塊實色面板，`{typography.result-xl}` 大字（「允許入場」／拒絕原因），下方列票券、剩餘次數、目前 N／M（數字 `{typography.number-xl-staff}`）。草圖：[櫃台工作台](mockups/mock-staff-frontdesk.html)。
- **首頁待繳費提醒區 `pending-payment-panel`**：僅會員首頁，置於問候語之上；琥珀成對色容器（`{components.pending-payment-panel}`，手機內距用其 `paddingMobile`），標題列（「待繳費」膠囊＋「共 N 項」，同一 token 的 title* 欄位）。每列 `{components.pending-payment-row}`：名稱（`{colors.ink}`、`{typography.label}`）＋ `badge-neutral` 類型（場地預約／課程報名；候補遞補者標「候補遞補」）＋期限句 `{components.pending-payment-deadline-text}`；剩餘時間 <1 小時時以 `{components.pending-payment-remaining-urgent}` 呈現（仍為完整文字）。右側按鈕「前往付款」`{components.pending-payment-action}`（手機以其 `heightMobile` 全寬、置於該列下方）；超過 3 項時列尾「查看全部（N）」`{components.pending-payment-view-all}`。無待繳費時整區不渲染。用詞依來源文件 B（軟體需求分析文件）：此處為「前往付款」（預約剛建立後的成功頁才用「立即付款」）。草圖：[會員首頁](mockups/mock-member-home.html)。
- **ClockPanel `clock-panel`**：琥珀底、虛線邊，固定在視窗右下角（預設收合；<640px 手機寬度隱藏），標題「開發用工具」；僅 dev tools 啟用時渲染。

## Do's and Don'ts

| Do | Don't |
|---|---|
| 兩端共用 logo、字型家族、徽章形狀、語意狀態色 | 為會員端另造一套「成功＝橘色」之類的狀態色 |
| 狀態徽章永遠帶中文字，顏色只是輔助 | 只用紅綠點表示狀態 |
| 金額、名額、在場人數用 `{typography.number-xl}` | 把金額放在 `ink-muted` 小字 |
| 會員端用大圓角與橘色主要按鈕 | 在員工端使用橘色主要按鈕或 `{rounded.xl}` |
| 員工端保持 14px 緊湊表格、深色側欄 | 在員工端加裝飾性插圖或萊姆強調色 |
| `{colors.member-accent}` 上只放 `{colors.ink}` | 用萊姆色當文字或邊線 |
| ClockPanel 一律琥珀虛線、標示「開發用」 | 讓 ClockPanel 看起來像正式功能 |
| QR 周圍留靜區、黑白高對比 | 在 QR 上疊圖示、漸層或品牌色 |
| 關閉時段格用虛線外框＋「未開放」文字 | 只用米底（與頁面同色）表示不開放 |
| 失敗訊息：主要原因 `label`／`body` 粗體＋下一行 `{typography.suggestion}` 小字淡色（`ink-muted`） | 把原因與建議擠成同一行同字級；或為了「淡」而用低於 4.5:1 的灰 |
| 頁首在場人數：桌面前 2 個＋「+N」；手機單一按鈕 | 把所有入場制場地塞進 64px／48px 頁首、或在手機頁首堆多個徽章 |
