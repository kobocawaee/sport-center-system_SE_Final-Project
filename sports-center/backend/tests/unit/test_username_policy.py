import pytest

from app.platform.username_policy import normalize_username

pytestmark = pytest.mark.unit


def test_合規帳號通過並去除頭尾空白():
    assert normalize_username("fd01") == "fd01"
    assert normalize_username("  demo_admin \t") == "demo_admin"
    assert normalize_username("a" * 50) == "a" * 50


def test_帳號轉小寫_Admin與admin視為同一帳號():
    assert normalize_username("Admin") == normalize_username("admin") == "admin"
    assert normalize_username(" FD01 ") == "fd01"


def test_頭尾全形空白也被去除():
    assert normalize_username("　a　") == "a"


@pytest.mark.parametrize("raw", ["", "   ", "a b", "a\tb", "a" * 51, "a\x00b", "a　b"])
def test_不合規帳號拋_ValueError且訊息不含輸入(raw):
    with pytest.raises(ValueError) as exc:
        normalize_username(raw)
    message = str(exc.value)
    assert message  # 有訊息
    # 輸入值（去掉空白後仍有內容者）不可出現在訊息裡
    if raw.strip():
        assert raw not in message and raw.strip() not in message
