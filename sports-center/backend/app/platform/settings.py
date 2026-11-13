"""單一設定入口（pydantic-settings）。APP_ENV 缺省為 production（安全預設）。"""
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["dev", "test", "demo", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", env_ignore_empty=True)

    app_env: AppEnv = "production"
    database_url: str = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_dev"
    test_database_url: str = "postgresql+psycopg://sports:sports_dev_pw@db:5432/sports_test"
    # 有明確設定就依它；未設定則由 APP_ENV 決定（見 dev_tools_enabled）
    enable_dev_tools: bool | None = None
    # uvicorn 認得的 worker 數環境變數（--workers 旗標在行程內不可見，故讀環境變數）
    web_concurrency: int = 1
    uvicorn_workers: int = 1
    # token 簽章金鑰：非 production 未設定時用固定開發金鑰；production 未設定則簽發 token 時拋錯
    secret_key: str | None = None
    auth_token_hours: int = 8
    # 上傳檔案（證明文件）的儲存根目錄：預設為專案的 storage/（容器內 /srv/storage）；測試改用暫存目錄
    storage_root: Path = Path(__file__).resolve().parents[3] / "storage"

    @property
    def dev_tools_enabled(self) -> bool:
        if self.enable_dev_tools is not None:
            return self.enable_dev_tools
        return self.app_env != "production"

    @property
    def worker_count(self) -> int:
        return max(self.web_concurrency, self.uvicorn_workers)

    @model_validator(mode="after")
    def _check_dev_tools(self) -> "Settings":
        # 三層機制之二：啟動即擋
        if self.app_env == "production" and self.enable_dev_tools:
            raise ValueError("production 環境不得啟用 ENABLE_DEV_TOOLS")
        # OffsetClock 狀態存在行程記憶體，多 worker 會各改各的（AD-4）
        if self.dev_tools_enabled and self.worker_count > 1:
            raise ValueError("啟用 dev tools 時只能以單一 worker 啟動")
        return self


def get_settings() -> Settings:
    return Settings()
