from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=15, gt=0)
    refresh_token_days: int = Field(default=7, gt=0)
    cors_origins: str = ""
    environment: str = "development"

    # Frontend base URL used when building payment redirect URLs.
    frontend_base_url: str = "http://localhost:5173"

    # Payments. The mock gateway is refused when ENVIRONMENT=production.
    payment_provider: str = "mock"
    payment_mock_secret: SecretStr = SecretStr("dev-mock-webhook-secret")
    payment_expiry_minutes: int = Field(default=30, gt=0)

    # Customer AI (Groq). Without GROQ_API_KEY the AI endpoint is unavailable.
    ai_provider: str = "groq"
    groq_api_key: SecretStr | None = None
    groq_model: str = "openai/gpt-oss-120b"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    ai_timeout_seconds: float = Field(default=20, gt=0)
    ai_rate_limit_per_minute: int = Field(default=10, gt=0)
    ai_max_input_chars: int = Field(default=500, gt=0)

    # Local directory for admin-uploaded product images.
    uploads_dir: str = "uploads"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
