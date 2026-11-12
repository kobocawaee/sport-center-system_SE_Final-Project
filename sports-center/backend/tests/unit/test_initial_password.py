import pytest

from app.modules.identity.initial_password import LENGTH, generate_initial_password
from app.platform.password_policy import validate_password

pytestmark = pytest.mark.unit


def test_產生的初始密碼合格且每次不同():
    seen = {generate_initial_password() for _ in range(200)}
    assert len(seen) == 200
    for pw in seen:
        validate_password(pw)  # 不拋例外
        assert len(pw) == LENGTH
        assert any(c.isalpha() for c in pw) and any(c.isdigit() for c in pw)
        assert not set(pw) & set("0O1lI")  # 避開易混淆字元
