import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppState, Character, LifeEvent, MoodEvent
from app.modules.ai.service import AIBudgetExceeded, AIUnavailable, generate_daily_story


def _write_state(db: Session, key: str, value: str) -> None:
    row = db.get(AppState, key)
    if row is None:
        db.add(AppState(key=key, value=value))
    else:
        row.value = value
        row.updated_at = datetime.now(timezone.utc)


def _state(db: Session, key: str) -> str:
    row = db.get(AppState, key)
    return row.value if row else ""


async def advance_story(db: Session, now_utc: datetime, timezone_name: str) -> LifeEvent | None:
    local_now = now_utc.astimezone(ZoneInfo(timezone_name))
    date_key = local_now.date().isoformat()
    if db.scalar(select(LifeEvent).where(LifeEvent.event_date == date_key)):
        return None
    if _state(db, "daily_story_last_attempt") == date_key:
        return None
    character = db.scalar(select(Character).limit(1))
    if not character:
        return None

    # Reserve the day's single generation attempt before contacting the provider.
    _write_state(db, "daily_story_last_attempt", date_key)
    db.commit()
    previous_events = db.scalars(select(LifeEvent).order_by(LifeEvent.id.desc()).limit(4)).all()
    try:
        story = await generate_daily_story(
            db, character, date_key,
            [f"{event.title}: {event.detail}" for event in reversed(previous_events)],
        )
    except (AIUnavailable, AIBudgetExceeded):
        return None

    blocked_content = f"{story.title} {story.detail} {story.activity}".casefold()
    if re.search(r"убий|кров|авари|дтп|погиб|опасн|страш|напад|преступ|болезн|умер|смерт|войн|террор|оруж|взрыв|пожар", blocked_content):
        return None
    item = LifeEvent(title=story.title, detail=story.detail, event_date=date_key,
                     continuity_key=f"daily-story:{date_key}")
    db.add(item)
    character.activity = story.activity
    previous_mood = character.mood
    character.mood = max(0, min(100, character.mood + story.mood_delta))
    if character.mood != previous_mood:
        character.mood_reason = story.mood_reason
        db.add(MoodEvent(value=character.mood, reason=character.mood_reason))
    db.commit()
    db.refresh(item)
    return item
