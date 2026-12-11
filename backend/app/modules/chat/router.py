from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.config import get_settings
from app.models import Adaptation, Character, Memory, Message, MoodEvent, NewsItem
from app.modules.ai.service import AIBudgetExceeded, AIUnavailable, estimated_spend, generate_reply

router = APIRouter(prefix="/api/chat", tags=["chat"])


class SendMessage(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    news_id: int | None = Field(default=None, ge=1)


def _serialize(message: Message) -> dict:
    return {"id": message.id, "role": message.role, "content": message.content,
            "kind": message.kind, "status": message.status,
            "created_at": message.created_at.isoformat() if message.created_at else None}


@router.get("/messages")
def list_messages(after_id: int = Query(default=0, ge=0), db: Session = Depends(get_db)):
    messages = db.scalars(select(Message).where(Message.id > after_id).order_by(Message.id.desc()).limit(100)).all()
    return [_serialize(item) for item in reversed(messages)]


@router.post("/messages")
async def send_message(payload: SendMessage, db: Session = Depends(get_db)):
    content = payload.content.strip()
    if not content:
        raise HTTPException(422, "Сообщение не может быть пустым")
    user_message = Message(role="user", content=content, kind="chat", status="pending")
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    character = db.scalar(select(Character).limit(1))
    if character is None:
        raise HTTPException(503, "Профиль персонажа ещё не создан")
    history_rows = db.scalars(select(Message).where(Message.id < user_message.id, Message.status == "complete")
                              .order_by(Message.id.desc()).limit(10)).all()
    history = [{"role": item.role, "content": item.content} for item in reversed(history_rows)]
    history.append({"role": "user", "content": content})
    news_context = ""
    if payload.news_id is not None:
        item = db.get(NewsItem, payload.news_id)
        if item is None:
            raise HTTPException(404, "Эта новость больше не найдена в кэше")
        news_context = f"Заголовок: {item.title}. Краткое описание: {item.summary}. Источник: {item.source}. Ссылка: {item.url}"
    memories = db.scalars(select(Memory).order_by(Memory.created_at.desc()).limit(8)).all()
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
    assistant_message = Message(role="assistant", content=answer.text, kind="chat")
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
    db.commit()
    db.refresh(user_message)
    db.refresh(assistant_message)
    return {"user_message": _serialize(user_message), "reply": _serialize(assistant_message),
            "mood": character.mood, "mood_reason": character.mood_reason,
            "demo_mode": get_settings().effective_demo_mode,
            "estimated_spend_rub": round(estimated_spend(db), 5)}
