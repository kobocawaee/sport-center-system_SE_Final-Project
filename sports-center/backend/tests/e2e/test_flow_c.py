"""Story 10.3 流程 C 驗收：報名 → 候補 → 取消遞補 → 缺席停權 → 退費（只經 HTTP 與 dev 時鐘；展示資料以 seed-flow-c 前置）。

時間軸（台北）：11-05 10:00 候補 → 11-06 10:00 A 取消、C 遞補並付款 → 11-07 14:10 點名 → 14:20 刷卡入場 → 14:30 撤銷 → 14:40 退費。
E 的計次卡剩 5 次是 seed 預先設定、沒有入場紀錄（展示資料）；退費只依付款、剩餘與總次數、手續費計算。
"""
import pytest

from tests.e2e.conftest import DEMO_PASSWORD

pytestmark = pytest.mark.e2e

A, C, D, E = (f"demo.flowc.{k}@example.com" for k in "acde")
S1_START = "2026-11-07T14:00:00+08:00"


def _find(client, path: str, name: str) -> dict:
    res = client.get(path)
    assert res.status_code == 200, res.text
    return next(x for x in res.json() if x["name"] == name)


def _s1(client) -> dict:
    res = client.get("/api/v1/sessions")
    assert res.status_code == 200, res.text
    (s1,) = [s for s in res.json() if s["start_at"].startswith("2026-11-07T14:00")]
    return s1


def _my_enrollment(client, session_id: int) -> dict:
    res = client.get("/api/v1/enrollments/me")
    assert res.status_code == 200, res.text
    (e,) = [x for x in res.json() if x["session"]["id"] == session_id]
    return e


def _events(client) -> list[str]:
    return [n["event_type"] for n in client.get("/api/v1/notifications/me").json()]


def _reserve(client, venue_id: int):
    return client.post(
        "/api/v1/reservations", json={"venue_id": venue_id, "start_at": "2026-11-09T10:00:00+08:00", "hours": 1}
    )


def test_流程C_候補_取消遞補_缺席停權_撤銷_計次卡退費(e2e):
    e2e.seed_flow_c()  # 前置：11-05 10:00（fixture 已把 dev 時鐘設在這一刻）
    desk = e2e.staff("demo_front_desk")
    badminton = _find(desk, "/api/v1/venues", "羽球場A")
    gym = _find(desk, "/api/v1/venues", "健身房")

    # AC1：S1 名額 2、A 與 D 已 enrolled；C 報名得 SESSION_FULL → 加入候補，順位 1，沒有付款
    a, c, d = e2e.member(A, DEMO_PASSWORD), e2e.member(C, DEMO_PASSWORD), e2e.member(D, DEMO_PASSWORD)
    s1 = _s1(c)
    assert (s1["remaining_seats"], s1["amount_payable"], s1["waitlist_open"]) == (0, 500, True)  # 名額 2 已滿
    assert _my_enrollment(a, s1["id"])["status"] == "enrolled" and _my_enrollment(d, s1["id"])["status"] == "enrolled"
    res = c.post("/api/v1/payments", json={"source_type": "enrollment", "target": s1["id"], "outcome": "success"},
                 headers={"Idempotency-Key": "flow-c-full"})
    assert res.status_code == 409 and res.json()["error"]["code"] == "SESSION_FULL", res.text
    res = c.post(f"/api/v1/sessions/{s1['id']}/waitlist")
    assert res.status_code == 200, res.text
    assert (res.json()["status"], res.json()["position"]) == ("waitlisted", 1)
    mine = _my_enrollment(c, s1["id"])
    assert (mine["status"], mine["waitlist_position"]) == ("waitlisted", 1)
    c_no = c.get("/api/v1/members/me").json()["member_no"]
    assert desk.get("/api/v1/payments", params={"member": c_no}).json()["items"] == []  # C 沒有付款

    # AC2：11-06 10:00 A 取消（距開始 28 小時 > 24）→ 全額退款 500；C 變 pending_payment 並收到通知；付款後 enrolled
    e2e.set_clock("2026-11-06T10:00:00+08:00")
    a = e2e.member(A, DEMO_PASSWORD)  # 快轉後先前的登入已過期，重新登入
    a_enrollment = _my_enrollment(a, s1["id"])
    assert (a_enrollment["cancellable"], a_enrollment["refundable_amount"]) == (True, 500)
    res = a.post(f"/api/v1/enrollments/{a_enrollment['id']}/cancel")
    assert res.status_code == 200, res.text
    assert (res.json()["status"], res.json()["refund_amount"]) == ("cancelled", 500)
    a_no = a.get("/api/v1/members/me").json()["member_no"]
    desk = e2e.staff("demo_front_desk")
    rows = desk.get("/api/v1/payments", params={"member": a_no}).json()["items"]
    assert sorted((r["type"], r["amount"]) for r in rows) == [("payment", 500), ("refund", 500)]
    c = e2e.member(C, DEMO_PASSWORD)
    pending = _my_enrollment(c, s1["id"])
    assert (pending["status"], pending["amount_payable"]) == ("pending_payment", 500)
    assert pending["payment_deadline"].startswith("2026-11-07T10:00")  # min(現在＋24 小時, 開始時間)
    assert "waitlist_promoted" in _events(c)
    e2e.set_clock("2026-11-06T10:05:00+08:00")
    c = e2e.member(C, DEMO_PASSWORD)
    res = c.post("/api/v1/payments", json={"source_type": "enrollment", "enrollment_id": pending["id"], "outcome": "success"},
                 headers={"Idempotency-Key": "flow-c-pay"})
    assert res.status_code == 200, res.text
    assert (res.json()["result"], res.json()["amount"]) == ("paid", 500)
    assert _my_enrollment(c, s1["id"])["status"] == "enrolled"

    # AC3：11-07 14:10 教練點名（窗口 13:30～當天 23:59:59）：D 缺席（第 3 點）、C 出席
    e2e.set_clock("2026-11-07T14:10:00+08:00")
    e2e.tick()  # 快轉後排程照常執行，不應影響流程
    d = e2e.member(D, DEMO_PASSWORD)
    assert d.get("/api/v1/violations/summary").json() == {"violation_points": 2, "suspension_end_date": None}
    coach = e2e.staff("demo_coach")
    roster = coach.get(f"/api/v1/sessions/{s1['id']}/roster").json()
    assert roster["roll_call_open"] is True
    by_name = {m["name"]: m["enrollment_id"] for m in roster["members"]}
    assert sorted(by_name) == ["張志豪", "李大同"]  # A 已取消，不在名單
    res = coach.post(
        f"/api/v1/sessions/{s1['id']}/roll-call",
        json={"marks": [{"enrollment_id": by_name["李大同"], "result": "absent"},
                        {"enrollment_id": by_name["張志豪"], "result": "attended"}]},
    )
    assert res.status_code == 200, res.text
    d = e2e.member(D, DEMO_PASSWORD)
    # 7.2：停權開始後點數重新計算，所以摘要的「目前點數」為 0（停權中）；3 筆違規仍都在紀錄裡、未撤銷
    assert d.get("/api/v1/violations/summary").json() == {"violation_points": 0, "suspension_end_date": "2026-12-06"}
    events = _events(d)
    assert "suspension_started" in events and events.count("violation_recorded") == 3
    res = _reserve(d, badminton["id"])
    assert res.status_code == 422 and res.json()["error"]["code"] == "SUSPENDED", res.text
    assert res.json()["error"]["details"]["end_date"] == "2026-12-06"
    e2e.set_clock("2026-11-07T14:20:00+08:00")
    desk = e2e.staff("demo_front_desk")
    d_no = e2e.member(D, DEMO_PASSWORD).get("/api/v1/members/me").json()["member_no"]
    res = desk.post(f"/api/v1/venues/{gym['id']}/entry-scan", json={"member_no": d_no})  # 停權中刷卡入場仍可
    assert res.status_code == 201, res.text
    assert res.json()["ticket"]["remaining_uses"] == 9

    # AC4：14:30 撤銷「造成停權」的第 3 筆（S1 點名缺席產生者）。7.3 規則：撤銷觸發集合內任一筆都會取消停權（較早一筆見下一個測試）
    e2e.set_clock("2026-11-07T14:30:00+08:00")
    desk = e2e.staff("demo_front_desk")
    items = sorted(desk.get("/api/v1/violations", params={"member": d_no}).json()["items"], key=lambda v: v["id"])
    assert [v["revoked"] for v in items] == [False, False, False]  # 3 筆未撤銷：達 3 點
    third = items[2]
    assert third["source_type"] == "enrollment" and third["source_id"] == by_name["李大同"]
    res = desk.post(f"/api/v1/violations/{third['id']}/revoke", json={"reason": "教練點名誤標，經確認當天有到課"})
    assert res.status_code == 200, res.text
    d = e2e.member(D, DEMO_PASSWORD)
    assert d.get("/api/v1/violations/summary").json() == {"violation_points": 2, "suspension_end_date": None}
    res = _reserve(d, badminton["id"])
    assert res.status_code == 201, res.text

    # AC5：14:40 E 的計次卡（10 次、剩 5 次、付款 1000；展示資料，無入場紀錄）→ 試算與退費皆 450，票券 refunded
    e2e.set_clock("2026-11-07T14:40:00+08:00")
    e = e2e.member(E, DEMO_PASSWORD)
    assert e.get("/api/v1/entries/me").json() == []  # 剩 5 次但沒有入場紀錄：預先設定的展示資料
    (card,) = e.get("/api/v1/member-tickets/me").json()
    assert (card["remaining_uses"], card["total_uses"], card["refundable"]) == (5, 10, True)
    res = e.get("/api/v1/payments/refund-preview", params={"source_type": "member_ticket", "target": card["id"]})
    assert res.status_code == 200, res.text
    assert (res.json()["paid_amount"], res.json()["refundable_amount"], res.json()["basis"]) == (1000, 450, "punch_card")
    res = e.post("/api/v1/payments/refund", json={"source_type": "member_ticket", "target": card["id"]})
    assert res.status_code == 200, res.text
    assert res.json()["refund_amount"] == 450
    assert e.get("/api/v1/member-tickets/me").json()[0]["effective_status"] == "refunded"
    e_no = e.get("/api/v1/members/me").json()["member_no"]
    desk = e2e.staff("demo_front_desk")
    rows = desk.get("/api/v1/payments", params={"member": e_no}).json()["items"]
    assert sorted((r["type"], r["amount"]) for r in rows) == [("payment", 1000), ("refund", 450)]


def test_流程C_撤銷觸發集合內較早的一筆_同樣取消停權(e2e):
    """7.3 的實際規則：撤銷「計入該次停權門檻的任一筆」（這裡是 3 筆：兩筆舊的＋點名缺席那筆）都會取消停權，
    不只第 3 筆。示範腳本仍撤銷第 3 筆（點名缺席產生者，申訴情境最自然），避免展示時撤銷到不相干的舊紀錄。"""
    e2e.seed_flow_c()
    e2e.set_clock("2026-11-07T14:10:00+08:00")
    coach = e2e.staff("demo_coach")
    (s1,) = coach.get("/api/v1/coach/sessions").json()  # 已開始的場次不在會員清單，改由教練課表取得
    roster = coach.get(f"/api/v1/sessions/{s1['id']}/roster").json()
    d_enrollment = next(m["enrollment_id"] for m in roster["members"] if m["name"] == "李大同")
    assert coach.post(f"/api/v1/sessions/{s1['id']}/roll-call",
                      json={"marks": [{"enrollment_id": d_enrollment, "result": "absent"}]}).status_code == 200
    desk = e2e.staff("demo_front_desk")
    d = e2e.member(D, DEMO_PASSWORD)
    assert d.get("/api/v1/violations/summary").json() == {"violation_points": 0, "suspension_end_date": "2026-12-06"}
    d_no = d.get("/api/v1/members/me").json()["member_no"]
    items = sorted(desk.get("/api/v1/violations", params={"member": d_no}).json()["items"], key=lambda v: v["id"])
    assert desk.post(f"/api/v1/violations/{items[0]['id']}/revoke", json={"reason": "撤銷較早的一筆"}).status_code == 200
    d = e2e.member(D, DEMO_PASSWORD)
    assert d.get("/api/v1/violations/summary").json() == {"violation_points": 2, "suspension_end_date": None}
