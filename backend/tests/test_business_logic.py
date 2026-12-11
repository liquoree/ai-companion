import asyncio
from datetime import datetime, timezone

from sqlalchemy import select

from app.models import Character, LifeEvent, Memory, Message
from app.modules.ai.service import AIReply, DailyStory, _demo_reply
from app.modules.chat import router as chat_module
from app.modules.character.router import mood_label
from app.modules.character.mood import mood_profile
from app.modules.life_events import service as life_event_service
from app.modules.proactive import service as proactive_service


def test_mood_labels_are_explainable():
    assert [mood_label(value) for value in (0, 24, 25, 39, 40, 59, 60, 79, 80, 100)] == [
        "грустное", "грустное", "задумчивое", "задумчивое", "нейтральное",
        "нейтральное", "спокойное", "спокойное", "радостное", "радостное",
    ]
    assert mood_profile(-10).label == "грустное"
    assert mood_profile(110).label == "радостное"


def test_demo_response_is_explicitly_a_rule_based_response():
    answer = _demo_reply("Привет, Луми")
    assert "Привет" in answer.text
    assert answer.mood_delta == 2
    assert answer.memories == []


def test_demo_tone_follows_lumis_mood_and_user_distress_takes_priority():
    low = _demo_reply("Я ходил гулять", mood=15)
    high = _demo_reply("Я ходил гулять", mood=90)
    empathetic = _demo_reply("Мне грустно", mood=90)

    assert "немного грущу" in low.text
    assert "Как здорово" in high.text
    assert "Понимаю" in empathetic.text


def test_ai_prompt_explains_mood_range_without_burdening_child(db_session):
    from app.modules.ai.service import _system_prompt

    character = Character(mood=15)
    prompt = _system_prompt(character, [], {})

    assert "настроение 15/100 — грустное" in prompt
    assert "Ребёнок не отвечает за твоё настроение" in prompt


def test_daily_story_is_generated_once_and_updates_character(db_session, monkeypatch):
    db_session.add(Character())
    db_session.commit()
    called = {"count": 0}

    async def fake_generate(_db, _character, _date, _previous):
        called["count"] += 1
        return DailyStory(
            "Камень с узором", "Ийри нашла у озера камень с красивым узором. Луми зарисовал его.",
            "рисует узор с берега озера", 2, "Интересная находка подняла настроение",
        )

    monkeypatch.setattr(life_event_service, "generate_daily_story", fake_generate)
    now = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
    first = asyncio.run(life_event_service.advance_story(db_session, now, "Europe/Moscow"))
    second = asyncio.run(life_event_service.advance_story(db_session, now, "Europe/Moscow"))
    assert first is not None
    assert second is None
    assert first.title == "Камень с узором"
    assert called["count"] == 1
    assert db_session.scalar(select(Character)).mood == 62
    assert len(db_session.scalars(select(LifeEvent)).all()) == 1


def test_daily_story_generation_failure_is_not_retried_same_day(db_session, monkeypatch):
    db_session.add(Character())
    db_session.commit()
    called = {"count": 0}

    async def unavailable(*_args, **_kwargs):
        called["count"] += 1
        raise life_event_service.AIUnavailable("offline")

    monkeypatch.setattr(life_event_service, "generate_daily_story", unavailable)
    now = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
    assert asyncio.run(life_event_service.advance_story(db_session, now, "Europe/Moscow")) is None
    assert asyncio.run(life_event_service.advance_story(db_session, now, "Europe/Moscow")) is None
    assert called["count"] == 1
    assert not db_session.scalars(select(LifeEvent)).all()


def test_unsafe_generated_story_is_not_saved_or_applied(db_session, monkeypatch):
    db_session.add(Character())
    db_session.commit()

    async def unsafe_story(*_args, **_kwargs):
        return DailyStory("Страшная авария", "Луми увидел аварию на дороге.", "вспоминает аварию", -2,
                          "Плохое событие")

    monkeypatch.setattr(life_event_service, "generate_daily_story", unsafe_story)
    now = datetime(2026, 12, 11, 10, 0, tzinfo=timezone.utc)
    result = asyncio.run(life_event_service.advance_story(db_session, now, "Europe/Moscow"))

    assert result is None
    assert db_session.scalar(select(Character)).mood == 60
    assert not db_session.scalars(select(LifeEvent)).all()


def test_chat_saves_user_message_reply_mood_and_validated_memory(db_session, monkeypatch):
    db_session.add(Character())
    db_session.commit()

    async def fake_generate(*args, **kwargs):
        return AIReply("Здорово!", 2, [{"fact": "Любит рисовать лесные карты", "category": "interest"}])

    monkeypatch.setattr(chat_module, "generate_reply", fake_generate)
    result = asyncio.run(chat_module.send_message(chat_module.SendMessage(content="Я люблю рисовать лесные карты"), db_session))

    saved = db_session.scalars(select(Message).order_by(Message.id)).all()
    assert [item.role for item in saved] == ["user", "assistant"]
    assert saved[0].status == "complete"
    assert result["mood"] == 62
    assert len(db_session.scalars(select(Memory)).all()) == 1


def test_proactive_quota_and_deduplication(db_session, monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(proactive_service, "get_settings", lambda: settings)
    db_session.add(Character())
    db_session.commit()

    async def fake_generate(*args, **kwargs):
        return AIReply("Сегодня я нашёл красивый лист.", 0, [])

    monkeypatch.setattr(proactive_service, "generate_reply", fake_generate)
    first = asyncio.run(proactive_service.create_proactive_message(db_session, force=True))
    second = asyncio.run(proactive_service.create_proactive_message(db_session, force=True))
    third = asyncio.run(proactive_service.create_proactive_message(db_session, force=True))
    assert first is not None and second is not None
    assert third is None
    assert len(db_session.scalars(select(Message).where(Message.kind == "proactive")).all()) == 2
