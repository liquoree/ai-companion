import asyncio
from types import SimpleNamespace

from sqlalchemy import select

from app.models import Character, UsageRecord
from app.modules.ai import service as ai_service


def test_english_words_are_replaced_with_a_simple_russian_fallback():
    reply, mood_delta, memories = ai_service._enforce_russian_reply(
        "Ходить с другом — это so much fun!", 2, [{"fact": "Likes walking with a friend", "category": "interest"}],
    )

    assert reply == "Извини, я ответил непонятно. Спроси меня ещё раз, пожалуйста."
    assert ai_service._is_russian_text(reply)
    assert mood_delta == 0
    assert memories == []


def test_structured_json_parser_accepts_fenced_json():
    result = ai_service._parse_json_object('Ответ:\n```json\n{"safe_ids":[0]}\n```')

    assert result == {"safe_ids": [0]}


def test_configured_ai_path_uses_provider_and_records_usage_without_network(db_session, monkeypatch):
    settings = SimpleNamespace(
        effective_demo_mode=False,
        ai_api_key="test-key",
        ai_base_url="https://example.invalid/v1",
        ai_timeout_seconds=5,
        ai_model="test-model",
        ai_max_tokens=320,
        ai_budget_rub=10,
        ai_input_price_rub_per_million=2,
        ai_output_price_rub_per_million=4,
    )
    called = {"count": 0, "max_tokens": 0}

    async def create_completion(**kwargs):
        called["count"] += 1
        called["max_tokens"] = kwargs["max_tokens"]
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"reply":"Ответ модели","mood_delta":1,"memory_candidates":[]}'))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
        )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create_completion))

        async def close(self):
            return None

    monkeypatch.setattr(ai_service, "get_settings", lambda: settings)
    monkeypatch.setattr(ai_service, "AsyncOpenAI", FakeClient)

    answer = asyncio.run(ai_service.generate_reply(db_session, Character(), "Привет", [], [], {}))

    assert answer.text == "Ответ модели"
    assert called["count"] == 1
    assert called["max_tokens"] == 180
    usage = db_session.scalars(select(UsageRecord)).one()
    assert (usage.model, usage.input_tokens, usage.output_tokens) == ("test-model", 10, 5)


def test_daily_story_is_generated_with_character_context_and_bounded_mood_delta(db_session, monkeypatch):
    settings = SimpleNamespace(
        effective_demo_mode=False, ai_api_key="test-key", ai_base_url="https://example.invalid/v1",
        ai_timeout_seconds=5, ai_model="test-model", ai_max_tokens=320, ai_budget_rub=10,
        ai_input_price_rub_per_million=2, ai_output_price_rub_per_million=4,
    )
    captured = {}

    async def create_completion(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=(
                '{"title":"Лесной рисунок","detail":"Ийри нашла красивый лист. Луми зарисовал его.",'
                '"activity":"рисует лист","mood_delta":12,"mood_reason":"Красивый лист поднял настроение"}'
            )))],
            usage=SimpleNamespace(prompt_tokens=20, completion_tokens=12),
        )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create_completion))

        async def close(self):
            return None

    monkeypatch.setattr(ai_service, "get_settings", lambda: settings)
    monkeypatch.setattr(ai_service, "AsyncOpenAI", FakeClient)
    character = Character(name="Луми", city="Петрозаводск", region="Карелия",
                          friends="Сойка Ийри и зайчонок Тапио", mood=55)

    story = asyncio.run(ai_service.generate_daily_story(
        db_session, character, "2026-12-11", ["Вчера Луми гулял с Тапио"]
    ))

    assert story.title == "Лесной рисунок"
    assert story.mood_delta == 3
    prompt = " ".join(message["content"] for message in captured["messages"])
    assert "Петрозаводск" in prompt
    assert "Сойка Ийри" in prompt
    assert "Вчера Луми гулял с Тапио" in prompt
    usage = db_session.scalars(select(UsageRecord)).one()
    assert usage.request_kind == "daily_story"


def test_news_classification_returns_only_valid_safe_ids(db_session, monkeypatch):
    settings = SimpleNamespace(
        effective_demo_mode=False, ai_api_key="test-key", ai_base_url="https://example.invalid/v1",
        ai_timeout_seconds=5, ai_model="test-model", ai_max_tokens=320, ai_budget_rub=10,
        ai_input_price_rub_per_million=2, ai_output_price_rub_per_million=4,
    )

    async def create_completion(**_kwargs):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"safe_ids":[0,2,99,"1"]}'))],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=3),
        )

    class FakeClient:
        def __init__(self, **_kwargs):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=create_completion))

        async def close(self):
            return None

    monkeypatch.setattr(ai_service, "get_settings", lambda: settings)
    monkeypatch.setattr(ai_service, "AsyncOpenAI", FakeClient)

    safe_ids = asyncio.run(ai_service.classify_child_safe_news(
        db_session, [{"title": "Выставка в Петрозаводске"}, {"title": "ДТП"}, {"title": "Праздник в Карелии"}]
    ))

    assert safe_ids == {0, 2}
