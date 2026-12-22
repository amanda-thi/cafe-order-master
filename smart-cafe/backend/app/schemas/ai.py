import uuid

from pydantic import BaseModel, Field


class AiChatRequest(BaseModel):
    session_token: str | None = Field(default=None, max_length=200)
    session_id: uuid.UUID | None = None
    message: str = Field(min_length=1, max_length=2000)
