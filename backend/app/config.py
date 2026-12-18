from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="INSIGHT_",
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Insight Studio"
    max_upload_mb: int = 50
    data_dir: str = str(PROJECT_ROOT / "data_storage")
    sqlite_path: str = str(PROJECT_ROOT / "data_storage" / "insight_studio.db")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"

    # Optional external LLM settings (app works 100% locally without an API key)
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        return p

    @property
    def db_path(self) -> Path:
        p = Path(self.sqlite_path)
        if not p.is_absolute():
            p = PROJECT_ROOT / p
        return p


settings = Settings()
