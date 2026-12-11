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
