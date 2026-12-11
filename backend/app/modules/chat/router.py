from calendar import monthrange
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models import Adaptation, Character, Conversation, Memory, Message, MoodEvent, NewsItem
from app.modules.ai.service import AIBudgetExceeded, AIUnavailable, estimated_spend, generate_reply
from app.modules.chat.service import create_conversation, get_or_create_current_conversation, serialize_conversation
from app.modules.memory.service import retrieve_relevant_memories
from app.modules.news.service import is_configured_news_url

router = APIRouter(prefix="/api/chat", tags=["chat"])
archive_router = APIRouter(prefix="/api/chats", tags=["chat archive"])


class SendMessage(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    news_id: int | None = Field(default=None, ge=1)


def _serialize(message: Message) -> dict:
    return {"id": message.id, "role": message.role, "content": message.content,
            "kind": message.kind, "status": message.status,
            "created_at": message.created_at.isoformat() if message.created_at else None}


def _message_page(db: Session, conversation_id: int, after_id: int, before_id: int | None, limit: int) -> dict:
    query = select(Message).where(Message.conversation_id == conversation_id)
    if after_id:
        rows = db.scalars(query.where(Message.id > after_id).order_by(Message.id).limit(limit)).all()
        return {"items": [_serialize(item) for item in rows], "has_more": False}

    if before_id:
        rows = db.scalars(query.where(Message.id < before_id).order_by(Message.id.desc()).limit(limit)).all()
        rows = list(reversed(rows))
    else:
        rows = db.scalars(query.order_by(Message.id.desc()).limit(limit)).all()
        rows = list(reversed(rows))
    has_more = False
    if rows:
        has_more = (db.scalar(select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id, Message.id < rows[0].id
        )) or 0) > 0
    return {"items": [_serialize(item) for item in rows], "has_more": has_more}


def _ensure_conversation(db: Session, conversation_id: int) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "Эта переписка не найдена")
    return conversation


async def _send_message(conversation_id: int, payload: SendMessage, db: Session) -> dict:
    content = payload.content.strip()
    if not content:
        raise HTTPException(422, "Сообщение не может быть пустым")
    conversation = _ensure_conversation(db, conversation_id)
    user_message = Message(conversation_id=conversation.id, role="user", content=content,
                           kind="chat", status="pending")
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    character = db.scalar(select(Character).limit(1))
    if character is None:
        raise HTTPException(503, "Профиль персонажа ещё не создан")
    history_rows = db.scalars(select(Message).where(
        Message.conversation_id == conversation.id,
        Message.id < user_message.id,
        Message.status == "complete",
    ).order_by(Message.id.desc()).limit(10)).all()
    history = [{"role": item.role, "content": item.content} for item in reversed(history_rows)]
    history.append({"role": "user", "content": content})
    news_context = ""
    if payload.news_id is not None:
        item = db.get(NewsItem, payload.news_id)
        if item is None or not is_configured_news_url(item.url):
            raise HTTPException(404, "Эта новость больше не найдена в кэше")
        news_context = f"Заголовок: {item.title}. Краткое описание: {item.summary}. Источник: {item.source}. Ссылка: {item.url}"
    memories = retrieve_relevant_memories(db, content)
    adaptation = {item.key: item.value for item in db.scalars(select(Adaptation)).all()}

    try:
        answer = await generate_reply(db, character, content, history, memories, adaptation,
                                      related_context=news_context)
    except AIBudgetExceeded as exc:
        user_message.status = "failed"
        db.commit()
        raise HTTPException(402, str(exc)) from exc
    except AIUnavailable as exc:
        user_message.status = "failed"
        db.commit()
        raise HTTPException(502, str(exc)) from exc

    user_message.status = "complete"
    assistant_message = Message(conversation_id=conversation.id, role="assistant", content=answer.text, kind="chat")
    db.add(assistant_message)
    db.refresh(character, attribute_names=["mood", "mood_reason"])
    previous_mood = character.mood
    character.mood = max(0, min(100, character.mood + answer.mood_delta))
    if character.mood != previous_mood:
        character.mood_reason = "Изменение после разговора"
        db.add(MoodEvent(value=character.mood, reason=character.mood_reason))
    for candidate in answer.memories:
        exists = db.scalar(select(Memory).where(Memory.fact == candidate["fact"]))
        if not exists:
            db.add(Memory(fact=candidate["fact"], category=candidate["category"], source_message_id=user_message.id))
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)
    return {"user_message": _serialize(user_message), "reply": _serialize(assistant_message),
            "mood": character.mood, "mood_reason": character.mood_reason,
            "demo_mode": get_settings().effective_demo_mode,
            "estimated_spend_rub": round(estimated_spend(db), 5)}


@router.get("/messages")
def list_current_messages(
    after_id: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    conversation = get_or_create_current_conversation(db)
    return _message_page(db, conversation.id, after_id, None, 100)["items"]


@router.post("/messages")
async def send_to_current_chat(payload: SendMessage, db: Session = Depends(get_db)):
    return await send_message(payload, db)


async def send_message(payload: SendMessage, db: Session):
    conversation = get_or_create_current_conversation(db)
    return await _send_message(conversation.id, payload, db)


@archive_router.get("/current")
def current_conversation(db: Session = Depends(get_db)):
    return serialize_conversation(db, get_or_create_current_conversation(db))


@archive_router.post("")
def new_conversation(db: Session = Depends(get_db)):
    return serialize_conversation(db, create_conversation(db))


@archive_router.get("/calendar")
def conversation_calendar(
    year: int = Query(ge=2000, le=9999),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    first_day = date(year, month, 1).isoformat()
    last_day = date(year, month, monthrange(year, month)[1]).isoformat()
    rows = db.execute(select(Conversation.day, func.count(Conversation.id))
                      .where(Conversation.day >= first_day, Conversation.day <= last_day)
                      .group_by(Conversation.day).order_by(Conversation.day)).all()
    return {"year": year, "month": month,
            "days": [{"day": day, "chat_count": count} for day, count in rows]}


@archive_router.get("/day/{day}")
def conversations_for_day(day: str, db: Session = Depends(get_db)):
    try:
        normalized_day = date.fromisoformat(day).isoformat()
    except ValueError as exc:
        raise HTTPException(422, "Дата должна быть в формате ГГГГ-ММ-ДД") from exc
    rows = db.scalars(select(Conversation).where(Conversation.day == normalized_day)
                      .order_by(Conversation.created_at.desc(), Conversation.id.desc()).limit(100)).all()
    return [serialize_conversation(db, item) for item in rows]


@archive_router.get("/{conversation_id}/messages")
def conversation_messages(
    conversation_id: int,
    after_id: int = Query(default=0, ge=0),
    before_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    _ensure_conversation(db, conversation_id)
    return _message_page(db, conversation_id, after_id, before_id, limit)


@archive_router.post("/{conversation_id}/messages")
async def send_to_conversation(conversation_id: int, payload: SendMessage, db: Session = Depends(get_db)):
    return await _send_message(conversation_id, payload, db)
