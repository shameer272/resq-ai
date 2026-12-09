import re
from functools import lru_cache
from typing import List, Literal
from pydantic import field_validator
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
    resq_db_schema: str = "resq_ai"
    resq_allowed_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,https://frontend-nu-one-acqc2c386u.vercel.app"
    )
    resq_cookie_secure: bool = False
    resq_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    resq_session_ttl_hours: int = 12
    resq_login_rate_limit_per_min: int = 15
    resq_api_rate_limit_per_min: int = 180
    resq_gemini_api_key: str = ""
    resq_gemini_model: str = "gemini-2.5-flash"

    @field_validator("resq_db_schema", mode="before")
    @classmethod
    def validate_db_schema(cls, value: object) -> str:
        if value is None:
            return ""
        s = str(value).strip()
        if s and not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", s):
            raise ValueError("RESQ_DB_SCHEMA must be a valid SQL identifier.")
        return s

    @field_validator("resq_cookie_samesite", mode="before")
    @classmethod
    def normalize_samesite(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.resq_allowed_origins.split(",") if o.strip()]

    def validate_runtime_security(self) -> None:
        if "*" in self.allowed_origins_list:
            raise RuntimeError(
                "Wildcard '*' origin is forbidden when credentialed CORS is enabled."
            )
        if self.resq_cookie_samesite == "none" and not self.resq_cookie_secure:
            raise RuntimeError(
                "RESQ_COOKIE_SECURE must be true when RESQ_COOKIE_SAMESITE is 'none'."
            )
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
