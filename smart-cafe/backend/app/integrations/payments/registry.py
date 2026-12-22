from app.core.config import get_settings
from app.core.errors import AppError
from app.integrations.payments.base import PaymentGateway
from app.integrations.payments.mock import MockGateway


def get_gateway(provider: str | None = None) -> PaymentGateway:
    settings = get_settings()
    name = provider or settings.payment_provider
    if name == "mock":
        if settings.environment == "production":
            raise AppError(
                503,
                "PAYMENT_NOT_CONFIGURED",
                "A real payment provider must be configured before production.",
            )
        return MockGateway(
            secret=settings.payment_mock_secret.get_secret_value(),
            frontend_base_url=settings.frontend_base_url,
            expiry_minutes=settings.payment_expiry_minutes,
        )
    raise AppError(503, "PAYMENT_NOT_CONFIGURED", f"Payment provider '{name}' is not configured.")
