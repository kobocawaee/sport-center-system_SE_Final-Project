import pytest

from app.platform.password_policy import validate_password

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("pw", ["Admin1234", "abcd1234", "12345678a", "A1b2c3d4e5"])
def test_合規密碼通過(pw):
    validate_password(pw)


@pytest.mark.parametrize("pw", ["admin", "Ab1", "abcdefgh", "12345678", "１２３４５６７ａ", ""])
def test_不合規密碼拋_ValueError(pw):
    with pytest.raises(ValueError):
        validate_password(pw)


def test_錯誤訊息不含密碼():
    with pytest.raises(ValueError) as e:
        validate_password("secretonly")
    assert "secretonly" not in str(e.value)
