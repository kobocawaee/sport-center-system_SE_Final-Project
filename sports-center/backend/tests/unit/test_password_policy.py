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


@pytest.mark.parametrize("pw", ["Ab12345", "12345678", "abcdefgh"])
def test_Story_2_1_密碼候選值被拒(pw):
    with pytest.raises(ValueError):
        validate_password(pw)


def test_Story_2_1_合格密碼通過():
    validate_password("Abc12345")


def test_長度上限_128_碼通過_129_碼拒絕():
    validate_password("a1" + "x" * 126)  # 128 碼
    with pytest.raises(ValueError) as e:
        validate_password("a1" + "x" * 127)  # 129 碼
    assert "x" * 10 not in str(e.value)


def test_錯誤訊息不含密碼():
    with pytest.raises(ValueError) as e:
        validate_password("secretonly")
    assert "secretonly" not in str(e.value)
