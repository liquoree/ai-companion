from app.modules.ai.service import AIUnavailable
from app.modules.news import router as news_router
from app.modules.news.service import NewsRefreshRateLimited


def test_refresh_endpoint_reports_model_moderation_failure(api_client, monkeypatch):
    async def unavailable(_db):
        raise AIUnavailable("provider is offline")

    monkeypatch.setattr(news_router, "refresh_news", unavailable)

    response = api_client.post("/api/news/refresh")

    assert response.status_code == 503
    assert "проверить новости на безопасность" in response.json()["detail"]


def test_refresh_endpoint_reports_cooldown(api_client, monkeypatch):
    async def rate_limited(_db):
        raise NewsRefreshRateLimited(120)

    monkeypatch.setattr(news_router, "refresh_news", rate_limited)

    response = api_client.post("/api/news/refresh")

    assert response.status_code == 429
    assert "через 2 мин" in response.json()["detail"]
