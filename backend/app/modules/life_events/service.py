from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppState, Character, LifeEvent, MoodEvent

EVENTS = [
    ("Тихая тропа у ручья", "Сегодня Ийри показала мне тихую тропу у ручья. Мы послушали журчание воды и увидели пару синиц.", "гуляет по тихой тропе у ручья"),
    ("Шишка для коллекции", "Тапио нашёл шишку с необычными узорами, и мы решили вместе нарисовать её.", "рассматривает необычную шишку"),
    ("Утренний туман", "Я видел, как туман медленно расходился над озером. Потом зарисовал это в блокноте.", "наблюдает за утренним туманом над озером"),
    ("Следы на снегу", "После прогулки я заметил цепочку маленьких следов и попробовал угадать, кто их оставил.", "разглядывает следы на снегу"),
]


def advance_story(db: Session, now_utc: datetime, timezone_name: str) -> LifeEvent | None:
    local_now = now_utc.astimezone(ZoneInfo(timezone_name))
    date_key = local_now.date().isoformat()
    if db.scalar(select(LifeEvent).where(LifeEvent.event_date == date_key)):
        return None
    all_events = db.scalars(select(LifeEvent).order_by(LifeEvent.id)).all()
    title, detail, activity = EVENTS[len(all_events) % len(EVENTS)]
    item = LifeEvent(title=title, detail=detail, event_date=date_key,
                     continuity_key=f"daily-story:{date_key}")
    db.add(item)
    character = db.scalar(select(Character).limit(1))
    if character:
        character.activity = activity
        character.mood = max(0, min(100, character.mood + 1))
        character.mood_reason = "Небольшое событие дня"
        db.add(MoodEvent(value=character.mood, reason=character.mood_reason))
    db.commit()
    db.refresh(item)
    return item
