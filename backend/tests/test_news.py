import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import AppState, NewsItem
from app.modules.ai.service import AIUnavailable
from app.modules.news import service as news_service


def test_explicit_age_mark_and_violent_topics_are_rejected_before_model_review():
    assert news_service._explicitly_unsuitable({"title": "В Карелии пройдёт концерт (16+)", "summary": ""})
    assert news_service._explicitly_unsuitable({"title": "В Петрозаводске произошло ДТП", "summary": ""})
    assert not news_service._explicitly_unsuitable({"title": "Откроется выставка о природе Карелии", "summary": ""})


def test_failed_legacy_attempt_does_not_block_a_new_refresh(db_session):
    now = datetime.now(timezone.utc)
    db_session.add(AppState(key="news_review_last_attempt", value=now.isoformat(), updated_at=now))
    db_session.commit()

    news_service._check_refresh_interval(db_session, SimpleNamespace(news_refresh_seconds=21600))


def test_news_refresh_uses_model_review_and_rejects_explicit_age_mark(db_session, monkeypatch):
    settings = SimpleNamespace(news_rss_urls="https://ptzgovorit.ru/rss.xml", news_refresh_seconds=21600)
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel><title>Петрозаводск говорит</title>
      <item><guid>safe-1</guid><title>В Карелии откроют выставку о природе</title>
        <description>Мирное культурное событие региона.</description><link>https://ptzgovorit.ru/news/safe-1</link></item>
      <item><guid>adult-1</guid><title>Концерт для взрослых (16+)</title>
        <description>Музыка и выступления.</description><link>https://ptzgovorit.ru/news/adult-1</link></item>
    </channel></rss>"""

    class FakeResponse:
        text = xml

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url):
            return FakeResponse()

    reviewed = {"items": [], "calls": 0}

    async def review(_db, candidates):
        reviewed["calls"] += 1
        reviewed["items"] = candidates
        return {0}

    monkeypatch.setattr(news_service, "get_settings", lambda: settings)
    monkeypatch.setattr(news_service.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(news_service, "classify_child_safe_news", review)

    changed = asyncio.run(news_service.refresh_news(db_session))
    with pytest.raises(news_service.NewsRefreshRateLimited):
        asyncio.run(news_service.refresh_news(db_session))
    saved = db_session.scalars(select(NewsItem)).all()

    assert changed == 1
    assert reviewed["calls"] == 1
    assert len(saved) == 1
    assert saved[0].title == "В Карелии откроют выставку о природе"
    assert all("16+" not in item["title"] for item in reviewed["items"])


def test_news_cache_is_unchanged_when_model_moderation_fails(db_session, monkeypatch):
    settings = SimpleNamespace(news_rss_urls="https://ptzgovorit.ru/rss.xml", news_refresh_seconds=21600)
    xml = """<rss version="2.0"><channel><title>Карелия</title><item>
      <guid>candidate</guid><title>В Петрозаводске откроется музейная выставка</title>
      <description>Новое культурное событие.</description><link>https://ptzgovorit.ru/news/candidate</link>
    </item></channel></rss>"""

    class FakeResponse:
        text = xml

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def get(self, _url):
            return FakeResponse()

    async def unavailable(*_args, **_kwargs):
        raise AIUnavailable("offline")

    monkeypatch.setattr(news_service, "get_settings", lambda: settings)
    monkeypatch.setattr(news_service.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(news_service, "classify_child_safe_news", unavailable)

    with pytest.raises(AIUnavailable):
        asyncio.run(news_service.refresh_news(db_session))
    assert not db_session.scalars(select(NewsItem)).all()
    assert db_session.get(AppState, "news_last_success") is None
