import logging

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import DbSession
from app.core.errors import AppError
from app.schemas.common import Envelope

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Envelope[dict[str, str]])
def health(db: DbSession):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logging.getLogger("smart_cafe").exception("Database health check failed")
        raise AppError(503, "DATABASE_UNAVAILABLE", "Database is not reachable.") from None
    return Envelope(data={"status": "ok", "database": "ok"})
