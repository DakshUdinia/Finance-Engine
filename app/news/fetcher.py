from __future__ import annotations

import hashlib
import html
import logging
import re
from datetime import datetime
from pathlib import Path

import feedparser

from app.config import settings
from app.db import session as dbsession
from app.db.models import FetchedURL

logger = logging.getLogger("news.fetcher")

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _strip_html(raw: str) -> str:
    text = _TAG_RE.sub(" ", raw or "")
    text = html.unescape(text)
    return _WS_RE.sub(" ", text).strip()


def _alias_terms() -> list[str]:
    terms: list[str] = [t.upper() for t in settings.resolved_tickers()]
    for aliases in settings.ticker_aliases.values():
        terms.extend(a.upper() for a in aliases)
    return terms


def _matches_watchlist(title: str, summary: str) -> bool:
    blob = f"{title} {summary}".upper()
    return any(term in blob for term in _alias_terms())


def _matched_tickers(title: str, summary: str) -> list[str]:
    """Return the watchlist tickers this entry actually mentions.

    Matches on the ticker symbol or any of its configured aliases, so an
    article is tagged only with the tickers it is about (not the whole
    watchlist). Falls back to nothing if there is no match.
    """
    blob = f"{title} {summary}".upper()
    matched: list[str] = []
    for ticker in settings.resolved_tickers():
        terms = [ticker] + [a.upper() for a in settings.ticker_aliases.get(ticker, [])]
        if any(term in blob for term in terms):
            matched.append(ticker)
    return matched


def _seen(url: str, session) -> bool:
    h = hashlib.sha1(url.encode()).hexdigest()
    return session.get(FetchedURL, h) is not None


def _mark(url: str, session) -> None:
    h = hashlib.sha1(url.encode()).hexdigest()
    session.add(FetchedURL(url_hash=h, url=url))
    session.commit()


def write_news_file(entry, source: str, tickers: list[str] | None = None) -> Path:
    vault = Path(settings.vault_path)
    news_dir = vault / "news"
    news_dir.mkdir(parents=True, exist_ok=True)
    body = _strip_html(getattr(entry, "summary", "") or getattr(entry, "description", ""))
    body = body[:6000]
    title = getattr(entry, "title", "untitled")
    if tickers is None:
        tickers = _matched_tickers(title, getattr(entry, "summary", "")) or settings.resolved_tickers()
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:50] or "news"
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M")
    path = news_dir / f"{stamp}-{slug}.md"
    frontmatter = (
        "---\n"
        "type: news\n"
        f"tickers: {tickers}\n"
        f"source: {source}\n"
        f"url: {getattr(entry, 'link', '')}\n"
        f"fetched_at: {datetime.now().isoformat()}\n"
        "---\n\n"
        f"# {title}\n\n{body}\n"
    )
    path.write_text(frontmatter, encoding="utf-8")
    return path


def fetch_news() -> int:
    written = 0
    session = dbsession.get_session_factory()()
    try:
        for feed_url in settings.rss_feeds:
            try:
                parsed = feedparser.parse(feed_url)
            except Exception as exc:  # noqa: BLE001
                logger.warning("feed parse failed %s: %s", feed_url, exc)
                continue
            for entry in getattr(parsed, "entries", []):
                url = getattr(entry, "link", "") or ""
                if not url or _seen(url, session):
                    continue
                title = getattr(entry, "title", "")
                summary = getattr(entry, "summary", "")
                matched = _matched_tickers(title, summary)
                if not matched:
                    _mark(url, session)
                    continue
                try:
                    write_news_file(entry, source=feed_url, tickers=matched)
                    written += 1
                except Exception as exc:  # noqa: BLE001
                    logger.warning("news write failed: %s", exc)
                _mark(url, session)
    finally:
        session.close()
    return written
