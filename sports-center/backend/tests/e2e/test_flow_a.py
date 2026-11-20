"""Story 10.1 流程 A 驗收：註冊 → 身分別 → 預約 → 付款 → 點交（只經 HTTP 與 dev 時鐘）。"""
import pytest

from tests.e2e.conftest import DEMO_PASSWORD
from tests.e2e.pdf import SAMPLE_PDF, is_structurally_valid_pdf

pytestmark = pytest.mark.e2e

USE_DATE = "2026-11-06"  # 星期五
START = f"{USE_DATE}T18:00:00+08:00"
PW = "Abc12345"
EMAIL = "shufen@example.com"


def _venue_id(client, name: str) -> int:
    res = client.get("/api/v1/venues")
    assert res.status_code == 200, res.text
    return next(v["id"] for v in res.json() if v["name"] == name)


def _slot(client, venue_id: int, hour: int) -> dict:
    res = client.get(f"/api/v1/venues/{venue_id}/slots", params={"use_date": USE_DATE})
    assert res.status_code == 200, res.text
    return next(s for s in res.json()["slots"] if s["start_at"].startswith(f"{USE_DATE}T{hour:02d}:00"))


def _pay(client, reservation_id: int, outcome: str, key: str):
    return client.post(
        "/api/v1/payments",
        json={"source_type": "reservation", "target": reservation_id, "outcome": outcome},
        headers={"Idempotency-Key": key},
    )


def test_流程A主線_註冊到點交(e2e):
    # AC1：訪客註冊 → 會員登入 → 申請長者（上傳提交的示範 PDF）→ 工作人員核准 → 查空檔
    pdf = SAMPLE_PDF.read_bytes()  # 與 flow-a.md 步驟 4 上傳的是同一份提交檔
    assert is_structurally_valid_pdf(pdf)
    res = e2e.client().post(
        "/api/v1/members",
        json={"name": "王淑芬", "birth_date": "1957-03-15", "phone": "0912345678", "email": EMAIL, "password": PW},
    )
    assert res.status_code == 201, res.text
    member = e2e.member(EMAIL, PW)
    member_no = member.get("/api/v1/members/me").json()["member_no"]
    venue_id = _venue_id(member, "羽球場A")
    assert _slot(member, venue_id, 18)["amount"] == 200  # 審核前仍是一般價

    res = member.post(
        "/api/v1/category-applications",
        data={"category": "senior"},
        files={"file": ("certificate.pdf", pdf, "application/pdf")},
    )
    assert res.status_code == 201, res.text
    application_id = res.json()["id"]
    assert res.json()["status"] == "pending"

    desk = e2e.staff("demo_front_desk")
    pending = desk.get("/api/v1/category-applications", params={"status": "pending"}).json()
    assert [p["member_no"] for p in pending] == [member_no]
    res = desk.post(f"/api/v1/category-applications/{application_id}/review", json={"decision": "approve"})
    assert res.status_code == 200, res.text
    assert member.get("/api/v1/members/me").json()["category"] == "senior"
    assert _slot(member, venue_id, 18)["amount"] == 100  # 原價 200 × 0.5

    # AC2、AC4：預約 18:00 起 1 小時；先付款失敗（無 payment、仍待繳費），重試成功
    res = member.post("/api/v1/reservations", json={"venue_id": venue_id, "start_at": START, "hours": 1})
    assert res.status_code == 201, res.text
    reservation = res.json()
    assert reservation["status"] == "pending_payment"
    assert reservation["amount_payable"] == 100
    rid = reservation["id"]

    failed = _pay(member, rid, "failure", "flow-a-pay")
    assert failed.status_code == 200 and failed.json()["result"] == "failed"
    assert failed.json()["payment_id"] is None
    assert member.get("/api/v1/payments").json()["total"] == 0
    mine = member.get("/api/v1/reservations/me").json()
    assert [(r["id"], r["status"]) for r in mine] == [(rid, "pending_payment")]

    paid = _pay(member, rid, "success", "flow-a-pay")
    assert paid.status_code == 200, paid.text
    assert paid.json()["result"] == "paid" and paid.json()["amount"] == 100
    payments = member.get("/api/v1/payments").json()
    assert payments["total"] == 1 and payments["items"][0]["amount"] == 100
    mine = member.get("/api/v1/reservations/me").json()
    assert [(r["id"], r["status"], r["amount_payable"]) for r in mine] == [(rid, "confirmed", 100)]

    # AC3：快轉到 17:50，工作人員以會員編號點交（需重新登入：快轉後原登入已過期）
    e2e.set_clock(f"{USE_DATE}T17:50:00+08:00")
    desk = e2e.staff("demo_front_desk")
    cand = desk.get("/api/v1/counter/checkin-candidates", params={"member_no": member_no})
    assert cand.status_code == 200, cand.text
    assert [(c["id"], c["in_window"]) for c in cand.json()["candidates"]] == [(rid, True)]
    res = desk.post(f"/api/v1/reservations/{rid}/check-in")
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "in_use"
    assert e2e.member(EMAIL, PW).get("/api/v1/reservations/me").json()[0]["status"] == "in_use"


def test_流程A加分_另一位會員逾期未繳被取消(e2e):
    # AC5：示範會員預約後不付款，快轉超過繳費期限（11-06 10:00）並觸發 tick
    other = e2e.member("demo.member@example.com", DEMO_PASSWORD)
    venue_id = _venue_id(other, "羽球場A")
    res = other.post(
        "/api/v1/reservations", json={"venue_id": venue_id, "start_at": f"{USE_DATE}T19:00:00+08:00", "hours": 1}
    )
    assert res.status_code == 201, res.text
    rid = res.json()["id"]
    assert res.json()["payment_deadline"] == f"{USE_DATE}T10:00:00+08:00"

    e2e.set_clock(f"{USE_DATE}T17:50:00+08:00")
    assert e2e.tick()["skipped"] is False
    mine = e2e.member("demo.member@example.com", DEMO_PASSWORD).get("/api/v1/reservations/me").json()
    row = next(r for r in mine if r["id"] == rid)
    assert (row["status"], row["cancel_reason"]) == ("cancelled", "payment_timeout")


def test_重設時鐘後回到基準時間(e2e):
    e2e.set_clock(f"{USE_DATE}T17:50:00+08:00")
    e2e.reset_clock()
    now = e2e.client().get("/api/dev/clock").json()["now"]
    assert now.startswith("2026-11-05T10:00")  # 偏移已清除，回到本測試固定的基準時間
