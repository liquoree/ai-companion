import asyncio
from types import SimpleNamespace

from sqlalchemy import select

from app.models import NewsItem
from app.modules.ai.service import AIUnavailable
from app.modules.news import service as news_service


def test_demo_news_filter_keeps_only_safe_local_topics():
    candidates = [
        {"title": "В Карелии открылась выставка о природе", "summary": ""},
        {"title": "В Петрозаводске произошло ДТП", "summary": ""},
        {"title": "В Карелии пройдёт концерт (16+)", "summary": "Культура"},
        {"title": "В городе изменили график приёма", "summary": ""},
    ]

    assert news_service._demo_safe_news_ids(candidates) == {0}


def test_news_refresh_uses_model_review_and_rejects_explicit_age_mark(db_session, monkeypatch):
    settings = SimpleNamespace(news_rss_urls="https://ptzgovorit.ru/rss.xml", effective_demo_mode=False,
                               news_refresh_seconds=21600)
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
    repeated = asyncio.run(news_service.refresh_news(db_session))
    saved = db_session.scalars(select(NewsItem)).all()

    assert changed == 1
    assert repeated == 0
    assert reviewed["calls"] == 1
    assert len(saved) == 1
    assert saved[0].title == "В Карелии откроют выставку о природе"
    assert all("16+" not in item["title"] for item in reviewed["items"])


def test_news_cache_is_unchanged_when_model_moderation_fails(db_session, monkeypatch):
    settings = SimpleNamespace(news_rss_urls="https://ptzgovorit.ru/rss.xml", effective_demo_mode=False,
                               news_refresh_seconds=21600)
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

    assert asyncio.run(news_service.refresh_news(db_session)) == 0
    assert not db_session.scalars(select(NewsItem)).all()
