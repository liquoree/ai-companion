from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AppState, Conversation, Message


def local_day(db: Session) -> str:
    timezone_row = db.get(AppState, "timezone")
    timezone_name = timezone_row.value if timezone_row else get_settings().app_timezone
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        zone = ZoneInfo("Europe/Moscow")
    return datetime.now(timezone.utc).astimezone(zone).date().isoformat()


def serialize_conversation(db: Session, conversation: Conversation) -> dict:
    message_count = db.scalar(
        select(func.count(Message.id)).where(Message.conversation_id == conversation.id)
    ) or 0
    return {
        "id": conversation.id,
        "day": conversation.day,
        "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
        "updated_at": conversation.updated_at.isoformat() if conversation.updated_at else None,
        "message_count": message_count,
    }


def get_or_create_current_conversation(db: Session) -> Conversation:
    day = local_day(db)
    conversation = db.scalar(
        select(Conversation).where(Conversation.day == day)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc()).limit(1)
    )
    if conversation is not None:
        return conversation
    return create_conversation(db, day)


def create_conversation(db: Session, day: str | None = None) -> Conversation:
    now = datetime.now(timezone.utc)
    conversation = Conversation(day=day or local_day(db), created_at=now, updated_at=now)
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation
