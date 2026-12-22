from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.ai.base import AIProvider
from app.integrations.ai.groq import GroqProvider


def get_ai_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider == "groq":
        if settings.groq_api_key is None or not settings.groq_api_key.get_secret_value().strip():
            raise AppError(503, "AI_NOT_CONFIGURED", "Customer AI is not configured yet.")
        return GroqProvider(
            api_key=settings.groq_api_key.get_secret_value(),
            model=settings.groq_model,
            base_url=settings.groq_base_url,
            timeout_seconds=settings.ai_timeout_seconds,
        )
    raise AppError(503, "AI_NOT_CONFIGURED", f"AI provider '{settings.ai_provider}' is not configured.")
