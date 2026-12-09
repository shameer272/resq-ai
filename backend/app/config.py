from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    resq_env: str = "development"
    resq_secret_key: str = "resq-ai-dev-only-change-in-prod-min-32-chars"
    resq_database_url: str = "sqlite:///./resq_ai.db"
    resq_allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    resq_cookie_secure: bool = False
    resq_session_ttl_hours: int = 12
    resq_login_rate_limit_per_min: int = 15
    resq_api_rate_limit_per_min: int = 180
    resq_gemini_api_key: str = ""
    resq_gemini_model: str = "gemini-2.5-flash"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.resq_allowed_origins.split(",") if o.strip()]

    def validate_runtime_security(self) -> None:
        if self.resq_env.lower() == "production":
            if (
                not self.resq_secret_key
                or "dev-only" in self.resq_secret_key
                or len(self.resq_secret_key) < 32
            ):
                raise RuntimeError(
                    "RESQ_SECRET_KEY must be set to a unique >=32-char secret in production."
                )


@lru_cache
def get_settings() -> Settings:
    return Settings()
