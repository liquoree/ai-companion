from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ai_provider: str = "routerapi"
    ai_base_url: str = "https://routerapi.ru/api/v1"
    ai_model: str = "qwen/qwen4-35b-a3b"
    ai_api_key: str = ""
    ai_max_tokens: int = Field(default=180, ge=80, le=600)
    ai_timeout_seconds: int = Field(default=45, ge=5, le=120)
    ai_budget_rub: float = Field(default=400, ge=0, le=400)
    ai_input_price_rub_per_million: float = Field(default=7.75, ge=0)
    ai_output_price_rub_per_million: float = Field(default=46.48, ge=0)
    database_url: str = "sqlite:///./ai_companion.db"
    app_timezone: str = "Europe/Moscow"
    demo_mode: bool = True
    demo_proactive_interval_seconds: int = Field(default=60, ge=10, le=86400)
    proactive_interval_seconds: int = Field(default=21600, ge=21600, le=604800)
    proactive_max_per_day: int = Field(default=2, ge=1, le=2)
    news_rss_url: str = "https://www.ras.ru/news/newslist/RssFeeder.aspx?Name=scientificactivity"
    news_refresh_seconds: int = Field(default=21600, ge=300, le=604800)
    frontend_origin: str = "http://localhost:5173"

    @property
    def effective_demo_mode(self) -> bool:
        return self.demo_mode or not self.ai_api_key.strip()


@lru_cache
def get_settings() -> Settings:
    return Settings()
