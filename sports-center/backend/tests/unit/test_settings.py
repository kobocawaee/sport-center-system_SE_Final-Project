import pytest
from pydantic import ValidationError

from app.platform.settings import Settings

pytestmark = pytest.mark.unit


def test_app_env_defaults_to_production(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    assert Settings().app_env == "production"


@pytest.mark.parametrize("env", ["dev", "test", "demo", "production"])
def test_app_env_accepts_valid(monkeypatch, env):
    monkeypatch.setenv("APP_ENV", env)
    assert Settings().app_env == env


def test_app_env_rejects_invalid(monkeypatch):
    monkeypatch.setenv("APP_ENV", "staging")
    with pytest.raises(ValidationError):
        Settings()
