"""Development-only helpers. Every handler is also guarded by ENVIRONMENT checks."""

from fastapi import APIRouter

from app.api.deps import DbSession
from app.schemas.common import Envelope
from app.services import payments as payment_service

router = APIRouter(prefix="/dev", tags=["dev"])


@router.post("/mock-payments/{external_payment_id}/settle", response_model=Envelope[dict])
def settle_mock_payment(external_payment_id: str, db: DbSession, body: dict | None = None):
    """Simulates the mock gateway sending a signed webhook (dev/test only, 404 in production)."""
    status = (body or {}).get("status", "PAID")
    result = payment_service.settle_mock_payment(db, external_payment_id, status)
    return Envelope(data={"status": result}, message="Mock payment settled")
