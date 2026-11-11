"""單一設定入口（pydantic-settings）。APP_ENV 缺省為 production（安全預設）。"""
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["dev", "test", "demo", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    app_env: AppEnv = "production"
    database_url: str = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_dev"
    test_database_url: str = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_test"


def get_settings() -> Settings:
    return Settings()
