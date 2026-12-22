from fastapi import APIRouter, Request

from app.api.deps import DbSession
from app.schemas.common import Envelope
from app.services import payments as payment_service

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/payments/{provider}", response_model=Envelope[dict])
async def payment_webhook(provider: str, request: Request, db: DbSession):
    raw_body = await request.body()
    headers = {key.lower(): value for key, value in request.headers.items()}
    result = payment_service.process_webhook(db, provider, headers, raw_body)
    return Envelope(data={"status": result}, message="Webhook received")
