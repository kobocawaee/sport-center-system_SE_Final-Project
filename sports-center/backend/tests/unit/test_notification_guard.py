"""Story 2.9 守門：notification 的 INSERT 只在 identity 模組（AD-1）、event_type 登錄表只有 FR 1.9 的 7 種、無 Email／簡訊／推播實作。"""
import re
from pathlib import Path

import pytest

from app.modules.identity.notification_service import EVENT_TYPES

pytestmark = pytest.mark.unit

APP = Path(__file__).resolve().parents[2] / "app"
# 允許空白、換行與雙引號
INSERT = re.compile(r"INSERT\s+INTO\s+\\?\"?notification\\?\"?\b", re.IGNORECASE)
CHANNEL = re.compile(r"\b(smtplib|sendmail|twilio|firebase|fcm|webpush|sendgrid)\b|send_(email|sms|push)", re.IGNORECASE)


def find_insert_violations(root: Path) -> list[str]:
    """回傳 identity 模組以外、含 notification INSERT 的檔案。"""
    hits = []
    for p in root.rglob("*.py"):
        rel = p.relative_to(root).as_posix()
        if rel.startswith("modules/identity/"):
            continue
        if INSERT.search(p.read_text(encoding="utf-8")):
            hits.append(rel)
    return hits


def test_notification_的_insert_只出現在_identity():
    assert not find_insert_violations(APP)


def test_identity_內確實有_notification_insert():
    """掃描本身有效：identity 內找得到（否則上一個測試恆通過）。"""
    hits = [p.name for p in (APP / "modules" / "identity").rglob("*.py") if INSERT.search(p.read_text(encoding="utf-8"))]
    assert hits == ["notification_repository.py"]


def test_掃描函式能抓到其他模組的_insert(tmp_path):
    (tmp_path / "modules" / "identity").mkdir(parents=True)
    (tmp_path / "modules" / "booking").mkdir(parents=True)
    (tmp_path / "modules" / "identity" / "ok.py").write_text('"INSERT INTO notification (a)"\n', encoding="utf-8")
    (tmp_path / "modules" / "booking" / "bad.py").write_text('"INSERT   INTO\n notification (a)"\n', encoding="utf-8")
    (tmp_path / "modules" / "booking" / "bad2.py").write_text('text("insert into \\"notification\\" (a)")\n', encoding="utf-8")
    assert sorted(find_insert_violations(tmp_path)) == ["modules/booking/bad.py", "modules/booking/bad2.py"]


def test_event_type_登錄表只有_fr_1_9_的七種():
    assert set(EVENT_TYPES) == {
        "waitlist_promoted",
        "promotion_expired",
        "waitlist_cancelled",
        "session_cancelled",
        "reservation_venue_closed",
        "violation_recorded",
        "suspension_started",
    }


def test_沒有_email_簡訊_推播的實作():
    hits = [p.relative_to(APP).as_posix() for p in APP.rglob("*.py") if CHANNEL.search(p.read_text(encoding="utf-8"))]
    assert not hits, hits
