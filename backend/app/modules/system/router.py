from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models import (Adaptation, AdaptationLog, AppState, Character, Conversation, LifeEvent,
                        Memory, Message, MoodEvent, NewsItem, UsageRecord)
from app.modules.ai.service import estimated_spend

router = APIRouter(prefix="/api", tags=["app"])


@router.get("/health")
def health():
    settings = get_settings()
    return {"status": "ok", "demo_mode": settings.effective_demo_mode,
            "ai_configured": bool(settings.ai_api_key.strip())}


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    settings = get_settings()
    character = db.scalar(select(Character).limit(1))
    messages = db.scalar(select(func.count(Message.id))) or 0
    memories = db.scalar(select(func.count(Memory.id))) or 0
    rows = db.scalars(select(Adaptation)).all()
    timezone_row = db.get(AppState, "timezone")
    return {"demo_mode": settings.effective_demo_mode, "ai_configured": bool(settings.ai_api_key.strip()),
            "model": settings.ai_model, "estimated_spend_rub": round(estimated_spend(db), 5),
            "budget_rub": settings.ai_budget_rub, "message_count": messages,
            "memory_count": memories, "mood": character.mood if character else 60,
            "adaptation": {row.key: {"value": row.value, "reason": row.reason} for row in rows},
            "timezone": timezone_row.value if timezone_row else settings.app_timezone}


@router.delete("/data")
def clear_data(db: Session = Depends(get_db)):
    for model in (Message, Conversation, Memory, MoodEvent, LifeEvent, NewsItem, AdaptationLog):
        db.execute(model.__table__.delete())
    for key, value in (("brevity", 0.55), ("initiative", 0.35), ("curiosity", 0.55)):
        row = db.get(Adaptation, key)
        if row:
            row.value, row.reason = value, "Сброс к исходным настройкам"
    character = db.scalar(select(Character).limit(1))
    if character:
        character.mood, character.mood_reason = 60, "Сброс локальных данных"
        db.add(MoodEvent(value=60, reason="Сброс локальных данных"))
    db.commit()
    return {"cleared": True, "preserved": "Профиль персонажа, часовой пояс и учёт расходов AI"}
