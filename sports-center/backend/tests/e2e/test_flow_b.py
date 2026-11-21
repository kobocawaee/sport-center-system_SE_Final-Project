"""Story 10.2 流程 B 驗收：購買計次卡 → 刷卡入場 → 刷卡離場（只經 HTTP 與 dev 時鐘；59 人在場以 seed-full-gym 前置）。"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from tests.e2e.conftest import DEMO_PASSWORD

pytestmark = pytest.mark.e2e

TODAY = date(2026, 11, 5)
CLOSING = datetime(2026, 11, 5, 22, 0, tzinfo=ZoneInfo("Asia/Taipei"))  # 閉館補離場的 exit_at
EMAIL = "daming@example.com"
PW = "Abc12345"
SENIOR = "demo.senior@example.com"


def _find(client, path: str, name: str) -> dict:
    res = client.get(path)
    assert res.status_code == 200, res.text
    return next(x for x in res.json() if x["name"] == name)


def _occupancy(client) -> tuple[int, int]:
    """公開在場人數（免登入）：健身房的 (current, capacity)。"""
    gym = next(v for v in client.get("/api/v1/venues/occupancy").json() if v["name"] == "健身房")
    return gym["current"], gym["capacity"]


def _scan(desk, action: str, venue_id: int, member_no: str):
    return desk.post(f"/api/v1/venues/{venue_id}/{action}", json={"member_no": member_no})


def test_流程B_買票入場離場_滿場_閉館自動離場_櫃台售票(e2e):
    public = e2e.client()  # 免登入，只用於公開的在場人數
    desk = e2e.staff("demo_front_desk")
    gym = _find(desk, "/api/v1/venues", "健身房")
    card = _find(desk, "/api/v1/ticket-types?status=active", "健身房10次卡")
    assert (card["price"], card["uses"], card["valid_days"], card["venue_id"]) == (1000, 10, 90, gym["id"])
    assert (gym["capacity"], gym["open_time"][:5], gym["close_time"][:5]) == (60, "06:00", "22:00")

    # AC1：一般會員登入後線上購買 10 次卡並選「付款成功」→ 剩餘 10 次、到期日＝購買日＋90−1
    res = e2e.client().post(
        "/api/v1/members",
        json={"name": "陳大明", "birth_date": "1990-06-15", "phone": "0912000111", "email": EMAIL, "password": PW},
    )
    assert res.status_code == 201, res.text
    member = e2e.member(EMAIL, PW)
    member_no = member.get("/api/v1/members/me").json()["member_no"]
    paid = member.post(
        "/api/v1/payments",
        json={"source_type": "member_ticket", "target": card["id"], "outcome": "success"},
        headers={"Idempotency-Key": "flow-b-buy"},
    )
    assert paid.status_code == 200, paid.text
    assert paid.json()["result"] == "paid" and paid.json()["amount"] == 1000
    tickets = member.get("/api/v1/member-tickets/me").json()
    assert len(tickets) == 1
    t = tickets[0]
    assert (t["remaining_uses"], t["total_uses"], t["effective_status"]) == (10, 10, "active")
    assert t["start_date"] == TODAY.isoformat()
    assert t["end_date"] == (TODAY + timedelta(days=90 - 1)).isoformat()
    assert member.get("/api/v1/entries/me").json() == []

    # AC2：開放時間內刷卡入場 → 成功、剩餘 9、公開在場人數 1／60
    res = _scan(desk, "entry-scan", gym["id"], member_no)
    assert res.status_code == 201, res.text
    assert (res.json()["occupancy"], res.json()["capacity"], res.json()["ticket"]["remaining_uses"]) == (1, 60, 9)
    assert _occupancy(public) == (1, 60)
    assert member.get("/api/v1/member-tickets/me").json()[0]["remaining_uses"] == 9

    # AC3：20 分鐘後刷卡離場 → exit_at 有值、在場 0／60、停留未滿 1 小時，剩餘仍 9
    e2e.set_clock("2026-11-05T10:20:00+08:00")
    res = _scan(desk, "exit-scan", gym["id"], member_no)
    assert res.status_code == 200, res.text
    assert (res.json()["stay_minutes"], res.json()["billable_hours"], res.json()["deducted"]) == (20, 1, 0)
    assert res.json()["ticket"]["remaining_uses"] == 9
    assert _occupancy(public) == (0, 60)
    entries = member.get("/api/v1/entries/me").json()
    assert len(entries) == 1 and entries[0]["exit_at"] is not None
    assert member.get("/api/v1/member-tickets/me").json()[0]["remaining_uses"] == 9

    # AC6：櫃台售票變體（長者會員現場購買同一票種；放在滿場展示前，讓長者持有有效票）→ 金額 500、現場付款
    senior_no = e2e.member(SENIOR, DEMO_PASSWORD).get("/api/v1/members/me").json()["member_no"]
    quote = desk.get("/api/v1/counter/tickets/quote", params={"member_no": senior_no, "ticket_type_id": card["id"]})
    assert quote.status_code == 200 and quote.json()["amount"] == 500
    sold = desk.post(
        "/api/v1/counter/tickets",
        json={"member_no": senior_no, "ticket_type_id": card["id"]},
        headers={"Idempotency-Key": "flow-b-counter"},
    )
    assert sold.status_code == 200, sold.text
    assert sold.json()["amount"] == 500
    rows = desk.get("/api/v1/payments", params={"member": senior_no}).json()["items"]
    assert [(r["method"], r["amount"], r["type"]) for r in rows] == [("counter", 500, "payment")]
    assert rows[0]["staff_name"] == "示範工作人員"

    # AC4：主線之後才建 59 人（前置 seed-full-gym）；兩次入場 → 第一位 60／60 成功，第二位「人數已滿」
    e2e.set_clock("2026-11-05T10:30:00+08:00")
    e2e.seed_full_gym()
    assert _occupancy(public) == (59, 60)
    desk = e2e.staff("demo_front_desk")
    res = _scan(desk, "entry-scan", gym["id"], member_no)
    assert res.status_code == 201, res.text
    assert (res.json()["occupancy"], res.json()["capacity"], res.json()["ticket"]["remaining_uses"]) == (60, 60, 8)
    res = _scan(desk, "entry-scan", gym["id"], senior_no)
    assert res.status_code == 409, res.text
    err = res.json()["error"]
    assert (err["code"], err["message"]) == ("VENUE_FULL", "人數已滿")
    assert (err["details"]["current"], err["details"]["capacity"]) == (60, 60)
    assert _occupancy(public) == (60, 60)
    # 被拒絕不扣次、不留入場紀錄
    senior = e2e.member(SENIOR, DEMO_PASSWORD)
    assert senior.get("/api/v1/entries/me").json() == []
    assert senior.get("/api/v1/member-tickets/me").json()[0]["remaining_uses"] == 10

    # AC5：快轉到閉館 22:00 並觸發 tick → 在場 0／60
    e2e.set_clock("2026-11-05T22:00:00+08:00")
    assert e2e.tick()["skipped"] is False
    assert _occupancy(public) == (0, 60)
    # 閉館補離場的扣次（Story 5.8 規則）：未離場者依實際停留時數扣次，次數不足扣到 0、不追繳
    # 大明 10:30 入場 → 22:00 補離場，計費 12 小時，要扣 11 次但只剩 8 次 → 剩餘 0
    ming = e2e.member(EMAIL, PW)
    t = ming.get("/api/v1/member-tickets/me").json()[0]
    assert (t["remaining_uses"], t["effective_status"]) == (0, "exhausted")
    exits = [datetime.fromisoformat(e["exit_at"]) for e in ming.get("/api/v1/entries/me").json()]
    assert len(exits) == 2 and CLOSING in exits  # 10:20 手動離場、22:00 補離場
    # seed 會員（demo.gym01）剩 9 次，要扣 11 次 → 剩餘 0，離場時間為閉館時間而不是 tick 的當下
    gym01 = e2e.member("demo.gym01@example.com", DEMO_PASSWORD)
    t = gym01.get("/api/v1/member-tickets/me").json()[0]
    assert (t["remaining_uses"], t["effective_status"]) == (0, "exhausted")
    assert [datetime.fromisoformat(e["exit_at"]) for e in gym01.get("/api/v1/entries/me").json()] == [CLOSING]
    # 示範長者沒入過場，票券不受影響
    senior = e2e.member(SENIOR, DEMO_PASSWORD)  # 時鐘跳到 22:00，先前的登入已過期，重新登入
    assert senior.get("/api/v1/member-tickets/me").json()[0]["remaining_uses"] == 10
    assert senior.get("/api/v1/entries/me").json() == []
