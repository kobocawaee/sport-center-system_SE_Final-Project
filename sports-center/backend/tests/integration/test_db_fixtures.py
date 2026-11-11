import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration

PROBE = "zz_isolation_probe"
COUNT = "SELECT count(*) FROM rule_parameter WHERE param_key=:k"


def test_isolation_a_writes(db_session):
    db_session.execute(
        text(
            "INSERT INTO rule_parameter (param_key, param_value, value_type, description) "
            "VALUES (:k, '1', 'int', 'probe')"
        ),
        {"k": PROBE},
    )
    assert db_session.execute(text(COUNT), {"k": PROBE}).scalar_one() == 1


def test_isolation_b_cannot_see_a(db_session):
    assert db_session.execute(text(COUNT), {"k": PROBE}).scalar_one() == 0


def test_independent_connections(independent_connections):
    conns = independent_connections(5)
    pids = {c.execute(text("SELECT pg_backend_pid()")).scalar_one() for c in conns}
    assert len(conns) == 5
    assert len(pids) == 5
