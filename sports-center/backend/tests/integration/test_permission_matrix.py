"""Story 2.8：角色權限矩陣（NFR-5）——每個端點 × 每種身分，實際發請求比對。

端點分四類：
1. 公開（PUBLIC）：不需登入。
2. 登入即可（LOGIN_ONLY）：任何已登入者皆可，不需權限鍵。
3. 需要權限鍵：路由掛 `Depends(require("<鍵>"))`。**鍵從路由依賴樹的 `permission` 屬性自動讀出**（本檔不寫
   「端點→權限鍵」表）；預期「哪些角色可以呼叫」則取自下方 EXPECTED_ROLES（各 Story 權限 AC 的驗收預期）。
4. 依身分分流（SPLIT）：同一端點對不同身分走不同分支（例如 POST /members），逐角色列出預期狀態碼。

新增端點時要在哪裡補資料列：
- 掛 `require("...")`：在 EXPECTED_ROLES 補一列（路由 → 預期允許的角色，依該 Story 的權限 AC）；漏補會被
  `test_每個權限路由都有預期角色` 擋下。訪客 401、無權角色 403 會自動檢查。
- 公開／登入即可／分流：在本檔頂端的 PUBLIC／LOGIN_ONLY／SPLIT 表補一列，並寫出每個角色的預期狀態碼。
- 沒補也沒掛 require：`test_每個路由都已宣告權限類別` 會失敗並指出該路由。

偏離 Story 2.8 AC 的公開白名單：`POST /auth/logout` 也歸為公開（只清除 cookie、可重複呼叫、不回傳資料，訪客也回 204）。

注意：本檔驗證的是伺服器端；前端隱藏按鈕不是安全邊界，伺服器端才是。
"""
import atexit
import re
import shutil
import tempfile
from collections.abc import Callable, Iterator
from itertools import count
from pathlib import Path

import pytest
from fastapi import Depends
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import create_app
from app.platform.auth import current_principal, hash_password, require_principal
from app.platform.permissions import PERMISSIONS, require
from app.platform.settings import Settings
from tests.conftest import truncate_business_tables

pytestmark = pytest.mark.integration

PW = "Abc12345"
ROLES = ["guest", "member", "front_desk", "coach", "ops_manager", "sys_admin"]
STAFF_ROLES = ["front_desk", "coach", "ops_manager", "sys_admin"]
ID = "999999999"  # 不存在的 id：有權角色通過權限後得到 404／400，不會改到任何資料
HOW_TO_FIX = (
    "新增端點時：掛 Depends(require('<權限鍵>')) 即自動納入；公開／登入即可／依身分分流的端點，"
    "請在 tests/integration/test_permission_matrix.py 頂端的 PUBLIC／LOGIN_ONLY／SPLIT 表補資料列（含每個角色的預期狀態碼）。"
)

# ---- 資料列（唯一手寫處） ----
# 公開：每個角色的預期狀態碼相同。登入端點以「不存在的帳號」呼叫，預期 401 INVALID_CREDENTIALS（不是權限拒絕）。
PUBLIC: dict[str, int] = {
    "GET /api/v1/health": 200,
    "POST /api/v1/auth/member/login": 401,
    "POST /api/v1/auth/staff/login": 401,
    "POST /api/v1/auth/logout": 204,  # 偏離 AC 白名單：只清除 cookie、可重複呼叫、不回傳資料
    "GET /api/v1/venues/occupancy": 200,  # 即時在場人數（Story 5.9，view_occupancy 為公開功能）
}

# 登入即可：訪客 401，其餘 {role: 狀態碼} 相同
LOGIN_ONLY: dict[str, tuple[int, int]] = {  # (訪客, 已登入者)
    "GET /api/v1/auth/me": (401, 200),
    "POST /api/v1/auth/change-password": (401, 400),  # 以空本文呼叫：通過登入檢查後被格式驗證擋下，不會改密碼
}

# 依身分分流：逐角色預期狀態碼。`member_other` ＝ 另一位會員（非申請人）。
SPLIT: dict[str, dict[str, int]] = {
    "POST /api/v1/members": {  # 訪客自註冊、register_member 代註冊、其他已登入者 403
        "guest": 201, "member": 403, "front_desk": 201, "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "GET /api/v1/category-applications/{application_id}/certificate": {  # 本人或 review_category
        "guest": 401, "member": 200, "member_other": 404, "front_desk": 200,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "GET /api/v1/notifications/me": {  # Story 2.9：只有會員（本人的通知）；不使用權限鍵
        "guest": 401, "member": 200, "member_other": 200, "front_desk": 403,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "GET /api/v1/payments": {  # Story 3.3：只要求登入，Service 層以 allows() 分流（view_all_payments 看全部、view_own_payments 限本人）
        "guest": 401, "member": 200, "member_other": 200, "front_desk": 200,
        "coach": 403, "ops_manager": 200, "sys_admin": 403,
    },
    "GET /api/v1/venues": {  # Story 4.1：只要求登入、不掛權限鍵（與 GET /payments 同類）；include_inactive=true 才需 manage_venue，
        # 由 dependency 以 allows() 檢查（無權 403 先於參數驗證），逐角色驗證見 test_venues.py。此處不帶參數
        "guest": 401, "member": 200, "member_other": 200, "front_desk": 200,
        "coach": 200, "ops_manager": 200, "sys_admin": 200,
    },
    "GET /api/v1/ticket-types": {  # Story 5.1：status=active 任何已登入者可用；不帶參數（全部）須 manage_ticket_type，由 dependency 以 allows() 檢查
        "guest": 401, "member": 403, "member_other": 403, "front_desk": 403,
        "coach": 403, "ops_manager": 200, "sys_admin": 403,
    },
    "GET /api/v1/sessions": {  # Story 8.3：manage_course 看全部（附人數）、會員（enroll）看可報名的場次；由 dependency 以 allows() 檢查，其餘 403
        "guest": 401, "member": 200, "member_other": 200, "front_desk": 403,
        "coach": 403, "ops_manager": 200, "sys_admin": 403,
    },
    "POST /api/v1/payments": {  # Story 3.2：只有會員；以未註冊的來源呼叫，會員通過權限檢查後得 404
        "guest": 401, "member": 404, "member_other": 404, "front_desk": 403,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "GET /api/v1/payments/preview": {  # Story 3.2：只有會員（本人來源）；同上得 404
        "guest": 401, "member": 404, "member_other": 404, "front_desk": 403,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "POST /api/v1/reservations/{reservation_id}/cancel": {  # Story 6.2：會員本人（reserve）或櫃台代取消（cancel_reservation_for_member）；
        # dependency 先擋無權者 403，其餘以不存在的預約呼叫得 404（他人的預約同為 404，逐案驗證見 test_reservation_cancel.py）
        "guest": 401, "member": 404, "member_other": 404, "front_desk": 404,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "GET /api/v1/payments/refund-preview": {  # Story 6.2：同上兩個權限鍵；帶 source_type=reservation，不存在的預約得 404
        "guest": 401, "member": 404, "member_other": 404, "front_desk": 404,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "GET /api/v1/violations": {  # Story 7.3：會員看本人、具 revoke_violation 者依 member 查；dependency 先擋教練／系統管理員（403 先於參數驗證）。
        # 此處不帶 member：會員得 200，員工因缺 member 得 400（逐案驗證見 test_violations.py）
        "guest": 401, "member": 200, "member_other": 200, "front_desk": 400,
        "coach": 403, "ops_manager": 400, "sys_admin": 403,
    },
    "GET /api/v1/violations/summary": {  # Story 7.4：只有會員本人（dependency 擋員工 403）；不使用權限鍵
        "guest": 401, "member": 200, "member_other": 200, "front_desk": 403,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
    "POST /api/v1/payments/refund": {  # Story 6.3：會員本人（request_refund）或櫃台代辦（refund_ticket_for_member）；
        # dependency 先擋四鍵皆無者 403，其餘以不存在的票券呼叫得 404（他人的票券同為 404，逐案驗證見 test_ticket_refund.py）
        "guest": 401, "member": 404, "member_other": 404, "front_desk": 404,
        "coach": 403, "ops_manager": 403, "sys_admin": 403,
    },
}

# 需權限鍵的路由 → 預期允許呼叫的角色（寫角色，不寫權限鍵）。
# 這不是第二份權限表，而是各 Story 權限 AC 的「驗收預期」（epics Story 2.8：各 Story 的權限 AC 即為此矩陣的資料列）。
# 用途：路由的權限鍵被改錯或放寬（例如 manage_staff 誤改成 view_occupancy）時，實際行為與這裡的預期不符，測試會失敗；
# 若預期角色由路由自己的鍵推得，換鍵後預期會跟著變而照樣通過。
# 新增掛 require() 的路由時，依該 Story 的權限 AC 在此補一列（訪客一律 401，不必寫）。
EXPECTED_ROLES: dict[str, frozenset[str]] = {
    "GET /api/v1/members/me": frozenset({"member"}),  # 會員本人資料
    "PATCH /api/v1/members/me": frozenset({"member"}),
    "POST /api/v1/category-applications": frozenset({"member"}),  # Story 2.6：會員申請身分別
    "GET /api/v1/category-applications": frozenset({"front_desk"}),  # Story 2.7：工作人員審核清單
    "POST /api/v1/category-applications/{application_id}/review": frozenset({"front_desk"}),
    "GET /api/v1/members": frozenset({"front_desk"}),  # 工作人員查詢、維護會員
    "PATCH /api/v1/members/{member_id}": frozenset({"front_desk"}),
    "POST /api/v1/members/{member_id}/reset-password": frozenset({"front_desk"}),
    "GET /api/v1/staff": frozenset({"sys_admin"}),  # 員工帳號管理
    "POST /api/v1/staff": frozenset({"sys_admin"}),
    "PATCH /api/v1/staff/{staff_id}": frozenset({"sys_admin"}),
    "POST /api/v1/venues": frozenset({"sys_admin"}),  # Story 4.1：場地維護（manage_venue）
    "PATCH /api/v1/venues/{venue_id}": frozenset({"sys_admin"}),
    "GET /api/v1/price-rules": frozenset({"ops_manager"}),  # Story 4.3：價格規則與身分別折扣（manage_price）
    "POST /api/v1/price-rules": frozenset({"ops_manager"}),
    "GET /api/v1/category-discounts": frozenset({"ops_manager"}),
    "PUT /api/v1/category-discounts": frozenset({"ops_manager"}),
    "POST /api/v1/ticket-types": frozenset({"ops_manager"}),  # Story 5.1：票種維護（manage_ticket_type）
    "PATCH /api/v1/ticket-types/{ticket_type_id}": frozenset({"ops_manager"}),
    "GET /api/v1/courses": frozenset({"ops_manager"}),  # Story 8.1：課程維護（manage_course）
    "POST /api/v1/courses": frozenset({"ops_manager"}),
    "PATCH /api/v1/courses/{course_id}": frozenset({"ops_manager"}),
    "GET /api/v1/coaches": frozenset({"ops_manager"}),  # Story 8.1：教練下拉（manage_course）
    "POST /api/v1/courses/{course_id}/sessions": frozenset({"ops_manager"}),  # Story 8.2：排定場次（manage_course）
    "POST /api/v1/sessions/{session_id}/cancel": frozenset({"ops_manager"}),  # Story 8.2：停課
    "POST /api/v1/sessions/{session_id}/waitlist": frozenset({"member"}),  # Story 8.4：加入候補（enroll）
    "POST /api/v1/enrollments/{enrollment_id}/cancel": frozenset({"member"}),  # Story 8.5：取消報名（enroll）
    "GET /api/v1/enrollments/me": frozenset({"member"}),  # Story 8.9：本人報名紀錄（enroll）
    "GET /api/v1/coach/sessions": frozenset({"coach"}),  # Story 8.7：教練課表（view_own_schedule）
    "GET /api/v1/sessions/{session_id}/roster": frozenset({"coach"}),  # Story 8.7：報名名單（view_roster）
    "POST /api/v1/sessions/{session_id}/roll-call": frozenset({"coach"}),  # Story 8.8：課程點名（take_attendance）
    "GET /api/v1/venues/{venue_id}/slots": frozenset({"member"}),  # Story 4.4：會員查場地空檔（reserve）
    "POST /api/v1/reservations": frozenset({"member"}),  # Story 4.5：會員預約場地（reserve）
    "GET /api/v1/reservations/me": frozenset({"member"}),  # Story 4.10：本人場地預約紀錄（reserve）
    "GET /api/v1/counter/checkin-candidates": frozenset({"front_desk"}),  # Story 4.9：場地點交（venue_checkin）
    "POST /api/v1/reservations/{reservation_id}/check-in": frozenset({"front_desk"}),
    "GET /api/v1/counter/tickets/quote": frozenset({"front_desk"}),  # Story 5.4：櫃台售票（sell_ticket）
    "POST /api/v1/counter/tickets": frozenset({"front_desk"}),
    "POST /api/v1/venues/{venue_id}/entry-scan": frozenset({"front_desk"}),  # Story 5.5：刷卡入場（entry_scan）
    "POST /api/v1/venues/{venue_id}/exit-scan": frozenset({"front_desk"}),  # Story 5.7：刷卡離場（entry_scan）
    "GET /api/v1/member-tickets/me": frozenset({"member"}),  # Story 5.10：本人票券（buy_ticket）
    "GET /api/v1/entries/me": frozenset({"member"}),  # Story 5.10：本人入場紀錄（buy_ticket）
    "GET /api/v1/counter/members/{member_no}/tickets": frozenset({"front_desk"}),  # Story 5.10：卡片有效票券（maintain_member）
    "GET /api/v1/counter/members/{member_no}/reservations": frozenset({"front_desk"}),  # Story 6.2：卡片預約清單（cancel_reservation_for_member）
    "POST /api/v1/violations/{violation_id}/revoke": frozenset({"front_desk", "ops_manager"}),  # Story 7.3：撤銷違規（revoke_violation）
    "GET /api/v1/members/{member_id}/suspension": frozenset({"front_desk", "ops_manager"}),  # Story 7.4：會員點數與停權（revoke_violation；會員一律 403）
    "GET /api/v1/dashboard/occupancy": frozenset({"ops_manager"}),  # Story 9.1：營運儀表板（view_dashboard）
    "GET /api/v1/dashboard/utilization": frozenset({"ops_manager"}),
    "GET /api/v1/dashboard/fill-rate": frozenset({"ops_manager"}),
    "GET /api/v1/dashboard/revenue": frozenset({"ops_manager"}),
    "GET /api/v1/rule-parameters": frozenset({"ops_manager"}),  # Story 9.2：規則參數（manage_rule_params）
    "PUT /api/v1/rule-parameters/{key}": frozenset({"ops_manager"}),
}

# 只在 dev tools 啟用時存在的路由（例外）：新增 /api/dev/* 路由須同步更新此集合
DEV_ROUTES = {"GET /api/dev/clock", "POST /api/dev/clock", "POST /api/dev/scheduler/tick"}
# FastAPI 內建的文件路由（非 APIRoute）：不屬於業務端點
FRAMEWORK_PATHS = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}

_STORAGE = Path(tempfile.mkdtemp(prefix="matrix-storage-"))
atexit.register(shutil.rmtree, _STORAGE, ignore_errors=True)


def build_app():
    return create_app(
        Settings(app_env="test", database_url=Settings().test_database_url, storage_root=_STORAGE, enable_dev_tools=False)
    )


# ---- 路由列舉與分類（不依賴資料庫） ----

def _walk(dependant) -> Iterator:
    yield dependant
    for sub in dependant.dependencies:
        yield from _walk(sub)


def iter_routes(app) -> Iterator:
    """展開 include_router 後的所有路由（新版 FastAPI 的 app.routes 含延遲展開的 _IncludedRouter，不能直接讀 .path）。"""
    try:
        from fastapi.routing import iter_route_contexts  # FastAPI 新版（openapi 也用它列舉）
    except ImportError:  # 舊版：app.routes 已是展開後的 APIRoute
        yield from app.routes
        return
    yield from iter_route_contexts(app.routes)


def _is_api_route(r) -> bool:
    return isinstance(r, APIRoute) or getattr(r, "dependant", None) is not None


def route_facts(app) -> dict[str, dict]:
    """每個 `METHOD path` → {permissions, uses_principal, requires_login}；從 app.routes 的依賴樹讀出。"""
    facts = {}
    for r in iter_routes(app):
        if not _is_api_route(r):
            continue
        calls = [d.call for d in _walk(r.dependant)]
        perms = {c.permission for c in calls if hasattr(c, "permission")}
        for method in sorted(r.methods):
            facts[f"{method} {r.path}"] = {
                "permissions": perms,
                "uses_principal": current_principal in calls or require_principal in calls,
                "requires_login": require_principal in calls,
            }
    return facts


def openapi_keys(app) -> set[str]:
    app.openapi_schema = None  # 測試會在建好 app 後再加假路由，須重新產生
    spec = app.openapi()
    return {f"{m.upper()} {p}" for p, ops in spec["paths"].items() for m in ops}


def declared_keys() -> set[str]:
    return set(PUBLIC) | set(LOGIN_ONLY) | set(SPLIT)


def classification_problems(app) -> list[str]:
    """回傳所有「權限宣告有問題」的路由描述；空串列才算通過。"""
    problems = []
    facts = route_facts(app)
    # openapi 與 app.routes 必須一致（避免 include_in_schema=False 的路由躲過檢查）
    if openapi_keys(app) != set(facts):
        diff = sorted(openapi_keys(app) ^ set(facts))
        problems.append(f"openapi.json 與 app.routes 的路由不一致：{diff}")
    for r in iter_routes(app):
        if not _is_api_route(r) and r.path not in FRAMEWORK_PATHS:
            problems.append(f"非 APIRoute 的路由 {r.path} 未列入 FRAMEWORK_PATHS")
    declared = declared_keys()
    for key, f in sorted(facts.items()):
        perms = f["permissions"]
        if len(perms) > 1:
            problems.append(f"{key}：同時掛了多個權限鍵 {sorted(perms)}，請改列入 SPLIT 並逐角色寫預期")
        elif perms and key in declared:
            problems.append(f"{key}：已掛 require({sorted(perms)[0]!r})，不可再列入 PUBLIC／LOGIN_ONLY／SPLIT（權限鍵會自動讀出）")
        elif not perms and key not in declared:
            problems.append(f"{key}：未宣告權限（沒有 require()，也不在 PUBLIC／LOGIN_ONLY／SPLIT）。{HOW_TO_FIX}")
        elif key in PUBLIC:
            if f["uses_principal"]:
                problems.append(f"{key}：列為公開，但依賴了登入身分；請改列 LOGIN_ONLY 或 SPLIT")
        elif key in LOGIN_ONLY:
            if not f["requires_login"]:
                problems.append(f"{key}：列為登入即可，但沒有 require_principal 依賴")
        elif key in SPLIT:
            if not f["uses_principal"]:
                problems.append(f"{key}：列為依身分分流，但沒有依賴登入身分")
    for key in sorted(declared - set(facts)):
        problems.append(f"{key}：資料列存在但路由不存在（已改名或移除？請更新資料列）")
    return problems


REAL_APP = build_app()
REAL_FACTS = route_facts(REAL_APP)
PERMISSION_ROUTES = sorted(k for k, f in REAL_FACTS.items() if f["permissions"])
_SPEC = REAL_APP.openapi()


def _takes_json(key: str) -> bool:
    method, path = key.split(" ", 1)
    body = _SPEC["paths"][path][method.lower()].get("requestBody", {})
    return "application/json" in body.get("content", {})


# ---- 環境：種子資料與各身分的 session ----

class Env:
    def __init__(self, app, cookies: dict[str, dict], secrets: list[str], application_id: int):
        self.app, self._cookies, self.secrets, self.application_id = app, cookies, secrets, application_id
        self._emails = count(1)

    def client(self, role: str) -> TestClient:
        """每次呼叫都用全新 client 帶入已登入的 cookie，避免 logout 等端點清掉共用的 session。"""
        return TestClient(self.app, cookies=self._cookies.get(role, {}))

    def new_email(self) -> str:
        return f"matrix-new-{next(self._emails)}@x.com"


@pytest.fixture(scope="module")
def env(migrated_engine):
    truncate_business_tables(migrated_engine)
    app = build_app()
    h = hash_password(PW)
    members = [("owner", "權限測試甲", "owner-secret@x.com", "0987000001"), ("other", "權限測試乙", "other-secret@x.com", "0987000002")]
    staff = {r: (f"權限測試員工{r}", f"pm-{r}-secret") for r in STAFF_ROLES}
    with migrated_engine.begin() as c:
        for _, name, email, phone in members:
            c.execute(
                text("INSERT INTO member(name,birth_date,phone,email,password_hash) VALUES (:n,'2000-01-02',:p,:e,:h)"),
                {"n": name, "p": phone, "e": email, "h": h},
            )
        for role, (name, username) in staff.items():
            c.execute(
                text("INSERT INTO staff(name,role,phone,username,password_hash) VALUES (:n,:r,'0987000009',:u,:h)"),
                {"n": name, "r": role, "u": username, "h": h},
            )
    cookies: dict[str, dict] = {"guest": {}}

    def login(role: str, path: str, body: dict) -> None:
        c = TestClient(app)
        assert c.post(path, json=body).status_code == 200, f"種子帳號 {role} 登入失敗"
        cookies[role] = dict(c.cookies)

    login("member", "/api/v1/auth/member/login", {"email": "owner-secret@x.com", "password": PW})
    login("member_other", "/api/v1/auth/member/login", {"email": "other-secret@x.com", "password": PW})
    for role, (_, username) in staff.items():
        login(role, "/api/v1/auth/staff/login", {"username": username, "password": PW})
    owner = TestClient(app, cookies=cookies["member"])
    res = owner.post(
        "/api/v1/category-applications", data={"category": "senior"},
        files={"file": ("a.pdf", b"%PDF-1.4\n" + b"x" * 100, "application/pdf")},
    )
    assert res.status_code == 201
    secrets = [v for _, n, e, p in members for v in (n, e, p)] + [v for n, u in staff.values() for v in (n, u)] + ["0987000009"]
    yield Env(app, cookies, secrets, res.json()["id"])
    truncate_business_tables(migrated_engine)


def _path(key: str, **override: str) -> tuple[str, str]:
    method, tmpl = key.split(" ", 1)
    return method, re.sub(r"\{([^}]+)\}", lambda m: override.get(m.group(1), ID), tmpl)


def _send(env: Env, role: str, key: str, **override: str):
    method, path = _path(key, **override)
    kwargs = {"json": {}} if _takes_json(key) else {}
    return env.client(role).request(method, path, **kwargs)


def _assert_status(res, key: str, role: str, expected, what: str = "") -> None:
    ok = res.status_code in expected if isinstance(expected, (set, frozenset)) else res.status_code == expected
    exp = "非 401／403、非 5xx" if isinstance(expected, (set, frozenset)) else expected
    assert ok, (
        f"權限矩陣不符｜端點：{key}｜角色：{role}｜預期：{exp} {what}｜實際：{res.status_code} {res.text[:200]}\n{HOW_TO_FIX}"
    )


def _assert_error_body_only(res, code: str, env: Env, key: str, role: str) -> None:
    """401／403 本文只能是錯誤格式，逐欄位斷言，且不含種子資料的任何值。"""
    body = res.json()
    where = f"（{key}｜{role}）"
    hint = f"\n{HOW_TO_FIX}"
    assert set(body) == {"error"}, f"{where}本文頂層欄位應只有 error，實際 {sorted(body)}{hint}"
    assert set(body["error"]) == {"code", "message", "details"}, f"{where}error 欄位應為 code/message/details，實際 {sorted(body['error'])}{hint}"
    assert body["error"]["code"] == code, f"{where}code 預期 {code}，實際 {body['error']['code']}{hint}"
    assert isinstance(body["error"]["message"], str) and body["error"]["details"] == {}, f"{where}message 須為字串、details 須為 {{}}{hint}"
    _assert_no_secrets(res, env, where)


def _assert_no_secrets(res, env: Env, where: str) -> None:
    for secret in env.secrets:
        assert secret not in res.text, f"{where}回應本文洩漏資料值 {secret!r}\n{HOW_TO_FIX}"


# ---- 守門：每個路由都已宣告 ----

def test_每個路由都已宣告權限類別():
    problems = classification_problems(REAL_APP)
    assert not problems, "權限宣告不完整：\n- " + "\n- ".join(problems)


def test_列舉到的路由數量不得少於下限():
    """防止列舉失敗時「什麼都沒測卻通過」：只設下限（新增路由不必改數字）。"""
    assert len(REAL_FACTS) >= 19, f"列舉到的路由只有 {len(REAL_FACTS)} 條（應 >= 19），路由列舉可能壞了"
    assert len(PERMISSION_ROUTES) >= 11, f"需權限鍵的路由只有 {len(PERMISSION_ROUTES)} 條（應 >= 11），權限標記或列舉可能壞了"
    for key, f in REAL_FACTS.items():
        assert key.split(" ", 1)[0] in {"GET", "POST", "PATCH", "PUT", "DELETE"}, f"列舉結果的 key 格式異常：{key}"
        assert isinstance(f["permissions"], set)


def test_每個權限路由都有預期角色():
    """EXPECTED_ROLES 與實際掛 require() 的路由一一對應：漏補或多餘（路由已改名／移除）都會失敗。"""
    missing = sorted(set(PERMISSION_ROUTES) - set(EXPECTED_ROLES))
    extra = sorted(set(EXPECTED_ROLES) - set(PERMISSION_ROUTES))
    assert not missing, f"這些路由掛了 require() 但 EXPECTED_ROLES 沒有預期角色，請依該 Story 權限 AC 補一列：{missing}"
    assert not extra, f"EXPECTED_ROLES 有資料列但該路由已不存在或不再掛 require()：{extra}"


def test_未宣告權限的新路由會讓守門失敗並指出該路由():
    """只加在測試用的 app 實例，不改正式程式。"""
    app = build_app()
    assert classification_problems(app) == []

    def fake():
        return {"secret": "x"}

    app.add_api_route("/api/v1/__fake_undeclared", fake, methods=["GET"])
    problems = classification_problems(app)
    assert len(problems) == 1 and "GET /api/v1/__fake_undeclared" in problems[0] and "未宣告權限" in problems[0]
    # 掛了 require() 的新路由不會被誤報；且權限鍵可自動讀出
    app2 = build_app()
    app2.add_api_route("/api/v1/__fake_guarded", fake, methods=["GET"], dependencies=[Depends(require("reserve"))])
    assert classification_problems(app2) == []
    assert route_facts(app2)["GET /api/v1/__fake_guarded"]["permissions"] == {"reserve"}


def _fake_route(app, path: str, **kwargs) -> None:
    def fake():
        return {}

    app.add_api_route(path, fake, methods=["GET"], **kwargs)


def test_已掛require的路由不得再列入公開名單():
    app = build_app()
    _fake_route(app, "/api/v1/__fake_dup", dependencies=[Depends(require("reserve"))])
    _fake_route(app, "/api/v1/health", dependencies=[Depends(require("reserve"))])
    problems = classification_problems(app)
    assert any("GET /api/v1/health" in p and "不可再列入" in p for p in problems)


def test_同時掛多個權限鍵會被擋下():
    app = build_app()
    _fake_route(app, "/api/v1/__fake_multi", dependencies=[Depends(require("reserve")), Depends(require("buy_ticket"))])
    problems = classification_problems(app)
    assert len(problems) == 1 and "GET /api/v1/__fake_multi" in problems[0] and "多個權限鍵" in problems[0]


def test_列為公開卻依賴登入身分會被擋下(monkeypatch):
    app = build_app()
    monkeypatch.setitem(PUBLIC, "GET /api/v1/__fake_pub", 200)
    _fake_route(app, "/api/v1/__fake_pub", dependencies=[Depends(current_principal)])
    problems = classification_problems(app)
    assert len(problems) == 1 and "GET /api/v1/__fake_pub" in problems[0] and "列為公開" in problems[0]


def test_列為登入即可卻沒有require_principal會被擋下(monkeypatch):
    app = build_app()
    monkeypatch.setitem(LOGIN_ONLY, "GET /api/v1/__fake_login", (401, 200))
    _fake_route(app, "/api/v1/__fake_login")
    problems = classification_problems(app)
    assert len(problems) == 1 and "GET /api/v1/__fake_login" in problems[0] and "require_principal" in problems[0]


def test_列為分流卻沒有身分依賴會被擋下(monkeypatch):
    app = build_app()
    monkeypatch.setitem(SPLIT, "GET /api/v1/__fake_split", dict.fromkeys(ROLES, 200))
    _fake_route(app, "/api/v1/__fake_split")
    problems = classification_problems(app)
    assert len(problems) == 1 and "GET /api/v1/__fake_split" in problems[0] and "依身分分流" in problems[0]


def test_資料列存在但路由不存在會被擋下(monkeypatch):
    monkeypatch.setitem(LOGIN_ONLY, "GET /api/v1/__no_such_route", (401, 200))
    problems = classification_problems(build_app())
    assert len(problems) == 1 and "GET /api/v1/__no_such_route" in problems[0] and "路由不存在" in problems[0]


def test_權限鍵都是permissions表內的鍵():
    for key in PERMISSION_ROUTES:
        assert REAL_FACTS[key]["permissions"] <= set(PERMISSIONS), key


# ---- 類別 3：需要權限鍵 ----

@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("key", PERMISSION_ROUTES)
def test_需權限鍵的端點_逐角色(env, key, role):
    (perm,) = REAL_FACTS[key]["permissions"]
    res = _send(env, role, key)
    if role == "guest":
        _assert_status(res, key, role, 401, f"（權限鍵 {perm}，訪客未登入）")
        _assert_error_body_only(res, "UNAUTHENTICATED", env, key, role)
    elif role in EXPECTED_ROLES[key]:
        _assert_status(res, key, role, set(range(100, 500)) - {401, 403}, f"（權限鍵 {perm}，預期該角色有權：不是 401／403，也不是 5xx）")
    else:
        _assert_status(res, key, role, 403, f"（權限鍵 {perm}，依 EXPECTED_ROLES 該角色無權）")
        _assert_error_body_only(res, "FORBIDDEN", env, key, role)


# ---- 類別 1：公開 ----

def _public_cases():
    for key, status in PUBLIC.items():
        for role in ROLES:
            yield pytest.param(key, role, status, id=f"{key}[{role}]")


@pytest.mark.parametrize(("key", "role", "status"), list(_public_cases()))
def test_公開端點_所有身分狀態相同(env, key, role, status):
    method, path = _path(key)
    if key == "POST /api/v1/auth/member/login":
        kwargs = {"json": {"email": f"nobody-{role}@x.com", "password": PW}}
    elif key == "POST /api/v1/auth/staff/login":
        kwargs = {"json": {"username": f"nobody-{role}", "password": PW}}
    else:
        kwargs = {}
    res = env.client(role).request(method, path, **kwargs)
    _assert_status(res, key, role, status, "（公開端點）")


# ---- 類別 2：登入即可 ----

@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("key", sorted(LOGIN_ONLY))
def test_登入即可的端點_訪客401_已登入者放行(env, key, role):
    guest, logged_in = LOGIN_ONLY[key]
    res = _send(env, role, key)
    if role == "guest":
        _assert_status(res, key, role, guest, "（登入即可，訪客）")
        _assert_error_body_only(res, "UNAUTHENTICATED", env, key, role)
    else:
        _assert_status(res, key, role, logged_in, "（登入即可，不需權限鍵）")


# ---- 類別 4：依身分分流 ----

def _split_cases():
    for key, per_role in SPLIT.items():
        for role, status in per_role.items():
            yield pytest.param(key, role, status, id=f"{key}[{role}]")


@pytest.mark.parametrize(("key", "role", "status"), list(_split_cases()))
def test_依身分分流的端點_逐角色(env, key, role, status):
    method, path = _path(key, application_id=str(env.application_id))
    kwargs = {}
    if key == "POST /api/v1/members":
        body = {"name": "新會員", "birth_date": "2000-01-02", "phone": "0911222333", "email": env.new_email()}
        if role == "guest":
            body["password"] = PW  # 訪客自註冊須帶密碼；代註冊不可帶
        kwargs = {"json": body}
    elif key == "POST /api/v1/payments":
        kwargs = {
            "json": {"source_type": "enrollment", "target": 1, "outcome": "success"},
            "headers": {"Idempotency-Key": "matrix-key"},
        }
    elif key == "GET /api/v1/payments/preview":
        kwargs = {"params": {"source_type": "enrollment", "target": 1}}
    elif key == "GET /api/v1/payments/refund-preview":
        kwargs = {"params": {"source_type": "reservation", "target": 999999999}}
    elif key == "POST /api/v1/payments/refund":
        kwargs = {"json": {"source_type": "member_ticket", "target": 999999999}}
    res = env.client(role).request(method, path, **kwargs)
    _assert_status(res, key, role, status, "（依身分分流）")
    if status in (401, 403):
        _assert_error_body_only(res, "UNAUTHENTICATED" if status == 401 else "FORBIDDEN", env, key, role)
    if status == 404:
        where = f"（{key}｜{role}）"
        code = res.json()["error"]["code"]
        assert code == "NOT_FOUND", f"{where}404 的 error.code 應為 NOT_FOUND，實際 {code}\n{HOW_TO_FIX}"
        _assert_no_secrets(res, env, where)


@pytest.mark.parametrize("role", ROLES)
def test_refund_preview帶member_ticket_與帶reservation的各角色預期一致(env, role):
    """SPLIT 的 refund-preview 列只帶 source_type=reservation；Story 6.3 起同一端點也收 member_ticket，這裡補同一組預期。"""
    status = SPLIT["GET /api/v1/payments/refund-preview"][role]
    res = env.client(role).get("/api/v1/payments/refund-preview", params={"source_type": "member_ticket", "target": 999999999})
    _assert_status(res, "GET /api/v1/payments/refund-preview", role, status, "（source_type=member_ticket，依身分分流）")
    if status in (401, 403):
        _assert_error_body_only(res, "UNAUTHENTICATED" if status == 401 else "FORBIDDEN", env, "GET /api/v1/payments/refund-preview", role)
    if status == 404:
        assert res.json()["error"]["code"] == "NOT_FOUND"


def test_分流端點的角色欄位涵蓋所有身分():
    for key, per_role in SPLIT.items():
        assert set(ROLES) <= set(per_role), f"{key} 的 SPLIT 資料列缺少角色：{sorted(set(ROLES) - set(per_role))}"


# ---- 例外：/api/dev/* ----

def test_dev路由只在dev_tools啟用時存在():
    base = dict(app_env="test", database_url=Settings().test_database_url, storage_root=_STORAGE)
    on = create_app(Settings(**base, enable_dev_tools=True))
    assert {k for k in route_facts(on) if " /api/dev/" in k} == DEV_ROUTES, "新增 /api/dev/* 路由須同步更新 DEV_ROUTES（例外清單）"
    off = create_app(Settings(**base, enable_dev_tools=False))
    assert not [k for k in route_facts(off) if " /api/dev/" in k]
    res = TestClient(off).get("/api/dev/clock")
    assert res.status_code == 404
    prod = create_app(Settings(app_env="production", secret_key="x" * 32, database_url=Settings().test_database_url))
    assert not [k for k in route_facts(prod) if " /api/dev/" in k]
    assert classification_problems(prod) == []
