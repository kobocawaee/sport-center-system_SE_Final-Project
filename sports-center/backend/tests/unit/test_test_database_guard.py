"""測試資料庫防呆：名稱不是以 _test 結尾就中止 pytest。"""
import pytest

from tests.conftest import assert_safe_test_database_url

pytestmark = pytest.mark.unit

BASE = "postgresql+psycopg://sports:pw@db:5432/"


def test_test_database_accepted():
    assert_safe_test_database_url(BASE + "sports_test")


@pytest.mark.parametrize("name", ["sports_dev", "sports", "test_sports", "sports_test_backup"])
def test_non_test_database_aborts(name):
    with pytest.raises(pytest.exit.Exception):
        assert_safe_test_database_url(BASE + name)


def test_missing_database_name_aborts():
    with pytest.raises(pytest.exit.Exception):
        assert_safe_test_database_url("postgresql+psycopg://sports:pw@db:5432")
