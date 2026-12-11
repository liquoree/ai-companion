import asyncio
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import Adaptation, AppState, Character, LifeEvent, Memory, Message
from app.modules.chat.service import get_or_create_current_conversation
from app.modules.ai.service import AIUnavailable, AIBudgetExceeded, generate_reply
from app.modules.life_events.service import advance_story

_proactive_lock = asyncio.Lock()

def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _state(db: Session, key: str, default: str) -> str:
    row = db.get(AppState, key)
    return row.value if row else default


def _write_state(db: Session, key: str, value: str) -> None:
    row = db.get(AppState, key)
    if row is None:
        db.add(AppState(key=key, value=value))
    else:
        row.value = value
        row.updated_at = datetime.now(timezone.utc)


async def _create_proactive_message(db: Session, force: bool = False) -> Message | None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    zone_name = _state(db, "timezone", settings.app_timezone)
    zone = ZoneInfo(zone_name)
    local_now = now.astimezone(zone)
    if not (time(8, 0) <= local_now.time() < time(23, 0)):
        return None

    interval = settings.demo_proactive_interval_seconds if settings.effective_demo_mode else settings.proactive_interval_seconds
    last_value = _state(db, "proactive_last_attempt", "")
    if last_value and not force:
        try:
            if now - _as_utc(datetime.fromisoformat(last_value)) < timedelta(seconds=interval):
                return None
        except ValueError:
            pass

    day_start = datetime.combine(local_now.date(), time.min, tzinfo=zone).astimezone(timezone.utc).replace(tzinfo=None)
    count_today = db.scalar(select(func.count(Message.id)).where(
        Message.kind == "proactive", Message.created_at >= day_start
    )) or 0
    if count_today >= settings.proactive_max_per_day:
        return None

    # Store an attempt before calling the provider, so failures cannot produce rapid paid retries.
    _write_state(db, "proactive_last_attempt", now.isoformat())
    db.commit()
    character = db.scalar(select(Character).limit(1))
    if not character:
        return None
    event = db.scalar(select(LifeEvent).order_by(LifeEvent.id.desc()).limit(1))
    memories = db.scalars(select(Memory).order_by(Memory.created_at.desc()).limit(5)).all()
    adaptation = {item.key: item.value for item in db.scalars(select(Adaptation)).all()}
    prompt = "Поделись коротким, доброжелательным сообщением о своём дне. Не проси собеседника отвечать и не вызывай чувство вины."
    if event:
        prompt += f" Вымышленное событие, о котором можно рассказать: {event.title}. {event.detail}"
    try:
        answer = await generate_reply(db, character, prompt,
                                      [{"role": "user", "content": prompt}], memories,
                                      adaptation, request_kind="proactive")
    except (AIUnavailable, AIBudgetExceeded):
        db.commit()
        return None
    number = count_today + 1
    conversation = get_or_create_current_conversation(db)
    message = Message(conversation_id=conversation.id, role="assistant", content=answer.text, kind="proactive",
                      source_key=f"proactive:{local_now.date().isoformat()}:{number}")
    conversation.updated_at = now
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


async def create_proactive_message(db: Session, force: bool = False) -> Message | None:
    async with _proactive_lock:
        return await _create_proactive_message(db, force)


def decay_mood_once_per_day(db: Session, now_utc: datetime, timezone_name: str) -> None:
    local_date = now_utc.astimezone(ZoneInfo(timezone_name)).date().isoformat()
    if _state(db, "last_mood_decay", "") == local_date:
        return
    character = db.scalar(select(Character).limit(1))
    if character:
        previous = character.mood
        character.mood += 1 if character.mood < 50 else -1 if character.mood > 50 else 0
        if character.mood != previous:
            character.mood_reason = "Постепенное возвращение к спокойному настроению"
            from app.models import MoodEvent
            db.add(MoodEvent(value=character.mood, reason=character.mood_reason))
    _write_state(db, "last_mood_decay", local_date)
    db.commit()


async def scheduler_loop() -> None:
    settings = get_settings()
    while True:
        try:
            with SessionLocal() as db:
                timezone_name = _state(db, "timezone", settings.app_timezone)
                now = datetime.now(timezone.utc)
                decay_mood_once_per_day(db, now, timezone_name)
                await advance_story(db, now, timezone_name)
                await create_proactive_message(db)
                last_news = _state(db, "news_last_attempt", "")
                due_news = True
                if last_news:
                    try:
                        due_news = now - _as_utc(datetime.fromisoformat(last_news)) >= timedelta(seconds=settings.news_refresh_seconds)
                    except ValueError:
                        pass
                else:
                    _write_state(db, "news_last_attempt", now.isoformat())
                    db.commit()
                    due_news = False
                if due_news:
                    _write_state(db, "news_last_attempt", now.isoformat())
                    db.commit()
                    from app.modules.news.service import refresh_news
                    try:
                        await refresh_news(db)
                    except Exception:
                        pass
        except Exception:
            # Keep the application alive if a background source or provider fails.
            pass
        await asyncio.sleep(20 if settings.effective_demo_mode else 60)
