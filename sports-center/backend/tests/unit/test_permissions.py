"""逐格比對 FR 1.7（矩陣在此獨立重寫，不從 PERMISSIONS 推導）。欄：會員、工作人員、教練、營運主管、系統管理員。"""
from pathlib import Path

import pytest

from app.platform.auth import Principal
from app.platform.permissions import PERMISSIONS, allows

pytestmark = pytest.mark.unit
ROLES = ["member", "front_desk", "coach", "ops_manager", "sys_admin"]
EXPECTED = {
    "view_occupancy": "xxxxx",
    "edit_profile": "x....", "reserve": "x....", "buy_ticket": "x....", "enroll": "x....", "request_refund": "x....",
    "register_member": ".x...", "maintain_member": ".x...", "review_category": ".x...",
    "sell_ticket": ".x...", "entry_scan": ".x...", "venue_checkin": ".x...",
    "cancel_reservation_for_member": ".x...", "refund_ticket_for_member": ".x...",
    "revoke_violation": ".x.x.",
    "view_own_schedule": "..x..", "view_roster": "..x..", "take_attendance": "..x..",
    "manage_price": "...x.", "manage_ticket_type": "...x.",
    "manage_course": "...x.", "manage_rule_params": "...x.", "view_dashboard": "...x.",
    "manage_venue": "....x", "manage_staff": "....x",
    "view_own_payments": "x....", "view_all_payments": ".x.x.",
}


def _principal(role: str) -> Principal:
    return Principal("member", 1) if role == "member" else Principal("staff", 1, role)


def test_permission_keys_match():
    assert set(PERMISSIONS) == set(EXPECTED)


@pytest.mark.parametrize("perm", sorted(EXPECTED))
def test_matrix_row(perm):
    for role, mark in zip(ROLES, EXPECTED[perm]):
        assert allows(_principal(role), perm) is (mark == "x"), (perm, role)


def test_permission_table_only_in_permissions_py():
    app = Path(__file__).resolve().parents[2] / "app"
    hits = []
    for p in app.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        if "front_desk" in text and "manage_venue" in text:
            hits.append(p.name)
    assert hits == ["permissions.py"]
