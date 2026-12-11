import hashlib
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import feedparser
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AppState, NewsItem
from app.modules.ai.service import classify_child_safe_news


def _plain_excerpt(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()[:420]


class NewsRefreshRateLimited(Exception):
    def __init__(self, retry_after_seconds: int):
        self.retry_after_seconds = retry_after_seconds
        super().__init__("Повторное обновление новостей пока не требуется")


def _check_refresh_interval(db: Session, settings) -> None:
    now = datetime.now(timezone.utc)
    # This key only records successful refreshes. Failed fetches or moderation
    # must stay retryable and must not hide an error for the whole interval.
    row = db.get(AppState, "news_last_success")
    if row:
        previous = row.updated_at
        if previous:
            previous = previous.replace(tzinfo=timezone.utc) if previous.tzinfo is None else previous
            elapsed = now - previous
            if elapsed < timedelta(seconds=settings.news_refresh_seconds):
                remaining = settings.news_refresh_seconds - int(elapsed.total_seconds())
                raise NewsRefreshRateLimited(max(1, remaining))


def _record_successful_refresh(db: Session) -> None:
    now = datetime.now(timezone.utc)
    row = db.get(AppState, "news_last_success")
    if row:
        row.value = now.isoformat()
        row.updated_at = now
    else:
        db.add(AppState(key="news_last_success", value=now.isoformat(), updated_at=now))


def is_configured_news_url(url: str) -> bool:
    settings = get_settings()
    hosts = {urlparse(value.strip()).hostname for value in settings.news_rss_urls.split(",") if value.strip()}
    article_host = urlparse(url).hostname
    return bool(article_host and any(
        host and (article_host == host or article_host.endswith(f".{host}")) for host in hosts
    ))


_UNSAFE_NEWS = re.compile(
    r"(?:\b(?:16|18)\s*\+|насил|убий|кров|авари|дтп|погиб|смерт|умер|"
    r"преступ|напад|оруж|взрыв|пожар|террор|войн|боев|суд|арест|мошенн|"
    r"политическ|выбор|санкц|катастроф|трагеди|изнасил|жесток)", re.IGNORECASE,
)
def _explicitly_unsuitable(item: dict[str, str]) -> bool:
    return bool(_UNSAFE_NEWS.search(f"{item.get('title', '')} {item.get('summary', '')}"))


async def refresh_news(db: Session) -> int:
    settings = get_settings()
    _check_refresh_interval(db, settings)
    candidates: list[dict[str, str | datetime | None]] = []
    feed_urls = [value.strip() for value in settings.news_rss_urls.split(",") if value.strip()]
    try:
        if not feed_urls:
            raise RuntimeError("Не настроены источники новостей")
        async with httpx.AsyncClient(timeout=12, follow_redirects=True,
                                     headers={"User-Agent": "AICompanion/1.0 RSS reader"}) as client:
            for feed_url in feed_urls:
                response = await client.get(feed_url)
                response.raise_for_status()
                feed = feedparser.parse(response.text)
                if not feed.entries:
                    raise RuntimeError("Источник новостей вернул пустую RSS-ленту")
                source = _plain_excerpt(feed.feed.get("title", "Карелия"))[:120]
                for entry in feed.entries[:30]:
                    title = _plain_excerpt(entry.get("title", ""))[:300]
                    link = str(entry.get("link", ""))
                    parsed_link = urlparse(link)
                    if not title or parsed_link.scheme != "https" or not parsed_link.netloc:
                        continue
                    summary = _plain_excerpt(entry.get("summary", ""))
                    tags = ", ".join(str(tag.get("term", "")) for tag in entry.get("tags", []))
                    content_entries = entry.get("content", [])
                    content_text = content_entries[0].get("value", "") if content_entries else ""
                    moderation_context = f"{tags} {_plain_excerpt(content_text)}"
                    item_data: dict[str, str | datetime | None] = {
                        "title": title, "summary": summary, "url": link,
                        "source": source or parsed_link.netloc,
                        "source_id": str(entry.get("id") or entry.get("guid") or link),
                        "moderation_context": moderation_context,
                        "published_at": None,
                    }
                    parsed_date = entry.get("published_parsed")
                    if parsed_date:
                        item_data["published_at"] = datetime(*parsed_date[:6], tzinfo=timezone.utc)
                    if not _explicitly_unsuitable({"title": title, "summary": f"{summary} {moderation_context}"}):
                        candidates.append(item_data)

        moderation_input = [{"title": str(item["title"]),
                             "summary": f"{item['summary']} {item.get('moderation_context', '')}"}
                            for item in candidates]
        safe_ids = await classify_child_safe_news(db, moderation_input)

        # Remove legacy cache entries from the old national feed and prior rejected candidates.
        allowed_candidates = {str(candidates[index]["source_id"]) for index in safe_ids}
        for cached in db.scalars(select(NewsItem)).all():
            if not is_configured_news_url(cached.url):
                db.delete(cached)
            elif any(str(candidate["url"]) == cached.url and str(candidate["source_id"]) not in allowed_candidates
                     for candidate in candidates):
                db.delete(cached)

        changed = 0
        for index, entry in enumerate(candidates):
            if index not in safe_ids:
                continue
            digest = hashlib.sha256(str(entry["source_id"]).encode("utf-8")).hexdigest()
            item = db.scalar(select(NewsItem).where(NewsItem.source_id == digest))
            if item is None:
                item = NewsItem(source_id=digest, title=str(entry["title"]), summary=str(entry["summary"]),
                                url=str(entry["url"]), source=str(entry["source"]),
                                published_at=entry["published_at"])
                db.add(item)
            else:
                item.title, item.summary = str(entry["title"]), str(entry["summary"])
                item.url, item.source = str(entry["url"]), str(entry["source"])
                item.published_at = entry["published_at"]
                item.fetched_at = datetime.now(timezone.utc)
            changed += 1
        _record_successful_refresh(db)
        db.commit()
        return changed
    except Exception:
        db.rollback()
        raise
