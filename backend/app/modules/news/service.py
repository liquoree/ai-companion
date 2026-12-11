import hashlib
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import feedparser
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import NewsItem


def _plain_excerpt(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()[:420]


async def refresh_news(db: Session) -> int:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=12, follow_redirects=True,
                                 headers={"User-Agent": "AICompanion/1.0 RSS reader"}) as client:
        response = await client.get(settings.news_rss_url)
        response.raise_for_status()
    feed = feedparser.parse(response.text)
    changed = 0
    for entry in feed.entries[:30]:
        title = _plain_excerpt(entry.get("title", ""))[:300]
        link = str(entry.get("link", ""))
        if not title or urlparse(link).scheme != "https" or not urlparse(link).netloc:
            continue
        source_id = str(entry.get("id") or entry.get("guid") or link)
        digest = hashlib.sha256(source_id.encode("utf-8")).hexdigest()
        item = db.scalar(select(NewsItem).where(NewsItem.source_id == digest))
        published = None
        parsed_date = entry.get("published_parsed")
        if parsed_date:
            published = datetime(*parsed_date[:6], tzinfo=timezone.utc)
        summary = _plain_excerpt(entry.get("summary", ""))
        if item is None:
            item = NewsItem(source_id=digest, title=title, summary=summary,
                            url=link, source=feed.feed.get("title", "Российская академия наук"),
                            published_at=published)
            db.add(item)
        else:
            item.title, item.summary, item.url, item.published_at = title, summary, link, published
            item.fetched_at = datetime.now(timezone.utc)
        changed += 1
    db.commit()
    return changed
