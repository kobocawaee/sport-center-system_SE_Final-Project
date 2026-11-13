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


def test_dev_tools_default_by_env():
    assert Settings(app_env="production").dev_tools_enabled is False
    for env in ("dev", "test", "demo"):
        assert Settings(app_env=env).dev_tools_enabled is True


def test_production_with_dev_tools_flag_fails():
    with pytest.raises(ValidationError):
        Settings(app_env="production", enable_dev_tools=True)


def test_production_with_dev_tools_flag_fails_from_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ENABLE_DEV_TOOLS", "true")
    with pytest.raises(ValidationError):
        Settings()


def test_demo_allows_explicit_dev_tools():
    assert Settings(app_env="demo", enable_dev_tools=True).dev_tools_enabled is True


def test_explicit_false_disables_dev_tools_in_dev():
    assert Settings(app_env="dev", enable_dev_tools=False).dev_tools_enabled is False


@pytest.mark.parametrize("var", ["WEB_CONCURRENCY", "UVICORN_WORKERS"])
def test_dev_tools_with_multiple_workers_fails(monkeypatch, var):
    monkeypatch.setenv("APP_ENV", "dev")
    monkeypatch.setenv(var, "2")
    with pytest.raises(ValidationError):
        Settings()


def test_production_allows_multiple_workers(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("WEB_CONCURRENCY", "4")
    assert Settings().dev_tools_enabled is False


def test_empty_enable_dev_tools_means_unset(monkeypatch):
    # docker compose 未設定時會傳入空字串，應視為未設定
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("ENABLE_DEV_TOOLS", "")
    assert Settings().dev_tools_enabled is False
