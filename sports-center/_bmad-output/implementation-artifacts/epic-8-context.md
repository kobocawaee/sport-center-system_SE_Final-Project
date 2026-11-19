# Epic 8 Context: 團體課程與候補（courses）

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

營運主管維護課程與場次；會員報名、額滿時候補、取消與查詢；系統自動遞補並限時付款；教練查名單與點名；100 人搶最後名額只有 1 人成功。讓團體課程的名額、付款與出缺席有一致、可自動處理的規則。

## Stories

- Story 8.1: 課程維護
- Story 8.2: 課程場次排定與停課
- Story 8.3: 瀏覽與報名課程
- Story 8.4: 額滿候補與候補截止
- Story 8.5: 取消報名
- Story 8.6: 候補自動遞補與逾期處理
- Story 8.7: 教練課表與報名名單
- Story 8.8: 課程點名
- Story 8.9: 查詢報名紀錄
- Story 8.10: 課程名額並行正確性（R8）

## Requirements & Constraints

- 同教室、同教練在開課（open）場次的時間不可重疊，由資料庫 EXCLUDE 保證；衝突回 `COURSE_SCHEDULE_CONFLICT`。
- 課程只能掛在課程制（`usage_mode=course`）場地；名額不得超過教室容量；教練須為啟用中的 coach 員工。
- 課程下架不影響已排場次與既有報名，只擋新報名。
- 候補截止、取消退費期限、繳費期限皆讀規則參數，不寫死；距開始剛好 2 小時視為已截止，24 小時視為全額退款。
- 停權會員不可報名或加入候補，但可取消既有報名。
- 課程管理權限鍵 `manage_course`（營運主管）；教練相關另有 `view_own_schedule`、`view_roster`、`take_attendance`。

## Technical Decisions

- 新模組 `backend/app/modules/courses/`；跨模組只經 `public.py`，依賴 identity、venues、payments、compliance，反向不可。
- 課程報名是第三個 `PayableSource`（協定 6 個方法，須全實作）。
- 鎖順序：member → 場次／課程 → 報名列；一次影響多位會員（停課）照 6.4 的先讀、依 member_id 鎖、重讀、有新會員回 409。
- 排程 job 須有並發測試與冪等測試，用 `registry.register` 註冊，不改 `platform/scheduler.py`。
- 通知原因為封閉列舉，payload 依 spec-2-9。

## UX & Interaction Patterns

- 員工端課程為清單＋表單；空狀態「尚無資料」＋「新增」；狀態徽章 上架（success）／下架（neutral）。
- 錯誤碼 `INVALID_COACH`、`COURSE_VENUE_NOT_CLASSROOM`、`SEAT_LIMIT_EXCEEDS_CAPACITY` 的訊息本身就是規則。
- 停課以受影響清單對話確認（顯示人數與退款總額）。

## Cross-Story Dependencies

- 8.1 的 `course`、`course_session` 資料表供 8.2 起使用；8.3 建 `enrollment`。
- 8.9 的待繳費列沿用 Story 4.10 格式，剩餘時間用 `server_now` 計算；課程報名可由「我的紀錄」取消（可退金額由後端清單提供）。
- 8.5 取消後呼叫 8.6 的 `promote_waitlist`；8.8 呼叫 compliance 記點與撤銷；8.9 併入首頁待繳費區與通知連結。
