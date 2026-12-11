from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Character, MoodEvent

router = APIRouter(prefix="/api/character", tags=["character"])


def mood_label(value: int) -> str:
    if value >= 75:
        return "радостное"
    if value >= 55:
        return "спокойное"
    if value >= 40:
        return "нейтральное"
    if value >= 25:
        return "задумчивое"
    return "уставшее"


@router.get("")
def get_character(db: Session = Depends(get_db)):
    character = db.scalar(select(Character).limit(1))
    return {"id": character.id, "name": character.name, "species": character.species,
            "city": character.city, "region": character.region, "bio": character.bio,
            "traits": character.traits, "interests": character.interests, "friends": character.friends,
            "activity": character.activity, "mood": character.mood,
            "mood_label": mood_label(character.mood), "mood_reason": character.mood_reason}


@router.get("/mood-history")
def mood_history(db: Session = Depends(get_db)):
    events = db.scalars(select(MoodEvent).order_by(MoodEvent.id.desc()).limit(30)).all()
    return [{"value": item.value, "reason": item.reason,
             "created_at": item.created_at.isoformat() if item.created_at else None} for item in events]
