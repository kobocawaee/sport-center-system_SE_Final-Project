"""R1～R16 的規則名稱、(b) 商業規則表「測試方式」欄要求的邊界案例，以及 NFR 對應的測試檔。

只放資料，由 backend/tools/rule_coverage.py（由 scripts/rule_coverage.py 轉呼叫）讀取並驗證：
- 邊界案例引用的測試名稱必須存在，且該測試必須標了對應的 @pytest.mark.rule("Rn")；
- 邊界案例的測試清單為空 → 列入 rule-coverage.md 的「缺口」；
- NFR 引用的測試檔必須存在。
（Story 10.4；規則編號與內容以 epics.md／(b) 第貳、二節為準。）
"""

RULES = {
    "R1": ("場地時段衝突", "單元測試：邊界值"),
    "R2": ("身分別計價", "單元測試：等價類別"),
    "R3": ("計次卡與月票", "單元測試：到期日當天、剩 0 次"),
    "R4": ("即時人數上限", "整合＋壓力測試"),
    "R5": ("課程候補遞補", "整合測試＋決策表測試"),
    "R6": ("取消退費", "單元測試：邊界值"),
    "R7": ("違規停權", "決策表測試"),
    "R8": ("名額限制（並行）", "壓力測試"),
    "R9": ("預約窗口", "單元測試：第 0、14、15 天"),
    "R10": ("每日預約上限", "單元測試：1、2、3 小時"),
    "R11": ("身分別折扣適用範圍", "單元測試：等價類別"),
    "R12": ("月票使用", "單元測試：到期日當天與隔天"),
    "R13": ("單次票與月票退費", "單元測試：決策表"),
    "R14": ("人數上限適用場地", "整合測試"),
    "R15": ("閉館自動離場", "整合測試：模擬時鐘"),
    "R16": ("繳費期限", "單元測試：期限前後 1 分鐘"),
}

# 規則 -> [(邊界案例, [測試函式名稱, ...]), ...]；測試清單為空代表缺口
BOUNDARIES = {
    "R1": [
        ("頭尾相接不算衝突", ["test_頭尾相接與已取消可預約", "test_EXCLUDE擋下同場地重疊的占時段預約", "test_相鄰時段_每時段恰一人成功"]),
        ("重疊 1 分鐘（資料庫層；業務層只收整點）", ["test_資料庫層_重疊1分鐘被擋_頭尾相接不擋"]),
        ("重疊整段／部分重疊", ["test_重疊回409", "test_部分重疊_恰一人成功"]),
    ],
    "R2": [
        ("四種身分別（一般、長者、身障、在地居民）", ["test_四種身分別折扣_場地計價", "test_四種身分別_場地預約實付", "test_預設折扣_各身分別"]),
    ],
    "R3": [
        ("到期日當天仍可入場、隔天被拒", ["test_到期日當天仍有效_隔天失效", "test_到期日隔天被拒_TICKET_EXPIRED"]),
        ("剩 0 次", ["test_剩0次且未過期為次數用完", "test_最後一次入場後用完_再刷TICKET_EXHAUSTED"]),
        ("離場依時數加扣", ["test_不滿一小時以一小時計", "test_計費邊界_時數與剩餘次數"]),
        ("離場加扣時次數不足（扣到 0、不追繳）", ["test_次數不足_扣到0_回報還差小時", "test_計次卡依時數加扣_不足扣到0不追繳"]),
        ("計次卡未用次數按比例退費、扣手續費", ["test_AC1_計次卡付款1000_總10_剩5_手續費10百分比_退450", "test_AC1_計次卡付款1000_總10_剩5_退450_票券refunded"]),
    ],
    "R4": [
        ("差 1 人容量（R4＋R8）", ["test_差一人時最後一位成功_回報入場後人數與容量", "test_容量差1人_100人同時入場_恰1人成功"]),
        ("離場釋出名額", ["test_有人離場就釋出名額_occupancy只算未離場", "test_離場釋出名額_另一位可入場"]),
    ],
    "R5": [
        ("遞補條件（取消已報名／待繳費才遞補、候補取消與有空位不遞補）", ["test_取消enrolled後遞補第1位_期限與通知_第2位順位前移", "test_取消pending_payment也遞補_取消waitlisted不遞補", "test_有空位時取消waitlisted_不觸發遞補", "test_兩空位三候補_順位1_2遞補_3仍候補_不重複遞補"]),
        ("時間邊界：開課前 2 小時停止遞補", ["test_遞補邊界_2h01m遞補_剛好2h不遞補", "test_job_逾期時距開始不足2小時_名額保持釋出_不遞補"]),
        ("時間邊界：保留 24 小時且不晚於開課、逾期由下一位遞補", ["test_期限不晚於場次開始_距開始20小時_deadline為開始時間", "test_期限邊界_剛好等於期限即逾期", "test_job_逾期前1秒不動_期限當秒取消_通知_無記點_同交易遞補下一位"]),
    ],
    "R6": [
        ("場地預約：前 1 天全退、當天不退", ["test_前一天235959全額", "test_使用日當天000000不退", "test_使用日前一天結束前取消_全額退款_時段釋出", "test_使用日當天零點取消_成功但不退款"]),
        ("課程：剛好 24 小時全退、差 1 秒不退", ["test_課程退款界線", "test_剛好24小時_全額退款", "test_差1秒_取消成功但無退款"]),
    ],
    "R7": [
        ("累計 2 點不停權（第 3 點才停權）", ["test_AC1_第三點建立停權_起訖日與通知_點數歸零", "test_累計點數_第二點與撤銷後不計"]),
        ("累計 3 點停權 30 天", ["test_AC1_第三點建立停權_起訖日與通知_點數歸零"]),
        ("停權中再記點（違規照記、不延長不新增停權）", ["test_AC4_停權中再記點_違規與通知照常_不延長不新增", "test_記點達門檻會停權_且停權中再記點不新增停權列"]),
        ("停權期滿後（結束日當天仍停權、隔天解除、再達門檻開新停權）", ["test_AC5_結束日當天仍停權_隔天自動解除_再達門檻開新停權"]),
        ("停權期間不能預約與報名、可刷票入場", ["test_AC2_停權中預約_422_SUSPENDED_含結束日_無新列", "test_停權中報名_422_不扣款", "test_停權中仍可刷卡入場_R7_Story7_2"]),
    ],
    "R8": [
        ("100 人搶最後 1 個場地時段", ["test_100人搶同一時段_恰一人成功"]),
        ("100 人搶最後 1 個課程名額", ["test_AC1_名額2已1人_100人同時報名_恰1人成功", "test_AC2_名額1_100人同時報名_恰1人成功"]),
        ("100 人搶健身房最後 1 人容量", ["test_容量差1人_100人同時入場_恰1人成功"]),
    ],
    "R9": [
        ("第 0、14、15 天", ["test_預約窗口_第0_14_15天", "test_預約窗口_第0_14_15天_建立預約", "test_窗口邊界"]),
        ("以 1 小時為單位、可連續多個時段", ["test_時段檢查通過_回傳結束時間與使用日", "test_時段檢查_各錯誤碼"]),
    ],
    "R10": [
        ("合計 1、2、3 小時", ["test_R10_一次預約1_2_3小時", "test_R10每日上限_合計不得超過上限", "test_R10_已有1小時_再1小時成功_再2小時失敗"]),
    ],
    "R11": [
        ("場地預約四種身分別", ["test_四種身分別_場地預約實付"]),
        ("會員票券四種身分別", ["test_身分別折扣"]),
        ("課程報名四種身分別", ["test_四種身分別_報名實付"]),
    ],
    "R12": [
        ("到期日當天仍可用、隔天失效", ["test_月票以到期日判定", "test_到期日當天仍有效_隔天失效"]),
        ("月票入場不扣次", ["test_月票入場三次_remaining_uses維持NULL", "test_月票_不扣次_不顯示差額"]),
    ],
    "R13": [
        ("單次票／月票 × 未曾入場 → 全額退", ["test_AC3_單次票與月票未入場_全額退", "test_AC3_未入場的單次票或月票_全額退"]),
        ("月票曾入場 → 不退", ["test_AC4_月票曾入場_TICKET_USED_NOT_REFUNDABLE", "test_AC4_已入場過的月票_TICKET_USED_NOT_REFUNDABLE"]),
        ("單次票曾入場 → 不退（入場後已用完）", ["test_AC5_已過期_次數用完含已入場單次票_已退費_TICKET_NOT_REFUNDABLE"]),
    ],
    "R14": [
        ("健身房與泳池各自依容量判斷", ["test_R14_各場地依自己的容量_健身房滿不影響泳池", "test_健身房與泳池各差1人_各100人同時搶_各恰1人成功"]),
    ],
    "R15": [
        ("模擬時鐘：閉館前不動、閉館當下補登離場、人數歸零", ["test_閉館前不動_閉館當下全部補登_人數歸零", "test_閉館自動離場後歸零"]),
        ("依實際時數扣次（不足扣到 0）", ["test_計次卡依時數加扣_不足扣到0不追繳"]),
    ],
    "R16": [
        ("期限前後 1 分鐘", ["test_開始時間晚1分鐘_期限為建立後24小時", "test_開始時間早1分鐘_期限為開始時間"]),
        ("剛好到期視為逾期並自動取消", ["test_剛好到期視為逾期", "test_期限前不取消_期限當下與之後取消_且冪等"]),
    ],
}

# NFR -> (說明, [測試檔相對於 backend/ 的路徑], 是否手動)
NFR = [
    ("NFR-1", "並行正確性（場地時段、課程名額、入場人數差 1 人，100 並行只 1 成功）",
     ["tests/concurrency/test_reservation_race.py", "tests/concurrency/test_enrollment_concurrency.py", "tests/concurrency/test_entry_race.py"], False),
    ("NFR-2", "效能：300 人同時使用（以 backend/tools/load_test.py 量測，不屬 pytest）",
     [], "負載測試（見 docs/test/test-report.md）"),
    ("NFR-3", "密碼 ≥8 碼、含英文與數字、不得明文儲存",
     ["tests/unit/test_password_policy.py", "tests/unit/test_auth.py", "tests/integration/test_login_password.py"], False),
    ("NFR-4", "相容性：Chrome、Edge 桌面版；手機 Chrome 會員 QR 頁",
     [], "手動驗收（見 docs/test/manual-acceptance.md）"),
    ("NFR-5", "權限：伺服器端檢查、會員只能存取自己的資料",
     ["tests/integration/test_permission_matrix.py", "tests/unit/test_permissions.py"], False),
    ("NFR-7", "付款紀錄只能新增、退款合計不超過付款合計",
     ["tests/unit/test_payment_guard.py", "tests/integration/test_payment_ledger.py", "tests/integration/test_ticket_refund.py", "tests/concurrency/test_payment_refund_race.py"], False),
    ("NFR-8", "時間以台北時間為準",
     ["tests/unit/test_clock.py", "tests/integration/test_datetime_format.py", "tests/unit/test_no_direct_time_calls.py"], False),
    ("NFR-9", "可稽核性：審核、櫃台售票、代辦退費、違規撤銷、規則參數修改都記錄經手人員與時間",
     ["tests/integration/test_category_review.py", "tests/integration/test_counter_ticket_sale.py", "tests/integration/test_ticket_refund.py", "tests/integration/test_violations.py", "tests/integration/test_rule_parameters.py"], False),
    ("NFR-10", "可測試性：可模擬系統時間、規則參數集中管理",
     ["tests/unit/test_clock.py", "tests/integration/test_dev_clock.py", "tests/integration/test_rule_params.py", "tests/integration/test_rule_parameter_defaults.py"], False),
]
