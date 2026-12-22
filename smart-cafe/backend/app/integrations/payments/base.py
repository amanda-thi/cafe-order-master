"""Provider-independent payment gateway interface.

Order logic only talks to this interface. Concrete providers live next to this
file and are selected via PAYMENT_PROVIDER.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Mapping


class PaymentGatewayError(Exception):
    """Raised when the provider cannot be reached or returns an invalid response."""


class InvalidWebhookSignature(PaymentGatewayError):
    pass


class InvalidWebhookPayload(PaymentGatewayError):
    pass


@dataclass
class PaymentIntent:
    external_payment_id: str
    payment_url: str | None
    expires_at: datetime | None
    status: str = "PENDING"
    payment_method: str | None = None


@dataclass
class WebhookEvent:
    external_event_id: str
    external_payment_id: str
    event_type: str
    status: str | None = None
    amount: Decimal | None = None


class PaymentGateway(ABC):
    name: str

    @abstractmethod
    def create_payment(
        self,
        *,
        payment_id: str,
        order_id: str,
        cafe_id: str,
        amount: Decimal,
        description: str,
        payment_method: str | None = None,
    ) -> PaymentIntent: ...

    @abstractmethod
    def verify_webhook(self, headers: Mapping[str, str], raw_body: bytes) -> WebhookEvent: ...

    @abstractmethod
    def get_payment_status(self, external_payment_id: str) -> str: ...

    @abstractmethod
    def expire_payment(self, external_payment_id: str) -> None: ...

    @abstractmethod
    def refund_payment(self, external_payment_id: str, amount: Decimal | None = None) -> str: ...
