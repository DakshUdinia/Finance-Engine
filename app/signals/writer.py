from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.db import session as dbsession
from app.db.models import Signal as SignalRow
from app.signals.schema import Signal

_FRONT_RE = re.compile(r"^---\s*\n(.*?)\n---", re.DOTALL)


def _parse_news_frontmatter(text: str) -> dict:
    m = _FRONT_RE.match(text)
    if not m:
        return {}
    meta: dict = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        key = key.strip()
        val = val.strip()
        if key == "tickers":
            items = re.findall(r"[\w.]+", val)
            meta["tickers"] = [t.upper() for t in items]
        elif key in ("url", "source", "fetched_at"):
            meta[key] = val.strip('"')
    return meta


def parse_news_file(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="ignore")
    return {"path": str(path), "frontmatter": _parse_news_frontmatter(text), "body": text}


_DSML_RE = re.compile(r"<｜*｜DSML｜*｜.*?>", re.DOTALL)


def _strip_fences(text: str) -> str:
    text = text.strip()
    m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if m:
        return m.group(1)
    return text


def _extract_json_object(text: str) -> str:
    """Return the first balanced {...} JSON object found in text.

    Models sometimes wrap the object in prose or emit non-standard tool-call
    markup (e.g. DeepSeek DSML); locate the actual JSON by brace matching.
    """
    depth = 0
    start = -1
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            if depth > 0:
                depth -= 1
                if depth == 0 and start != -1:
                    return text[start : i + 1]
    return text


def parse_signal_json(text: str) -> dict:
    cleaned = _DSML_RE.sub("", _strip_fences(text)).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return json.loads(_extract_json_object(cleaned))


def validate_gates(sig: Signal) -> Signal | None:
    """Apply post-parse validation gates. Returns None to force NO_SIGNAL."""
    try:
        sig = Signal.model_validate(sig.model_dump())
    except Exception:
        return None
    if sig.action == "NO_SIGNAL":
        return sig
    if sig.conviction < settings.signal.min_conviction_to_log:
        return None
    try:
        from app.mathkit import risk

        rr = risk.risk_reward(sig.entry_price, sig.stop_price, sig.target_price)
    except Exception:
        return None
    if rr < 1.5:
        return None
    return sig


def write_ledger_and_note(
    sig: Signal | None,
    news_file: str | None,
    sources: list[str],
) -> SignalRow:
    session = dbsession.get_session_factory()()
    try:
        if sig is None or sig.action == "NO_SIGNAL":
            row = SignalRow(
                ticker=(sig.ticker if sig else "UNKNOWN"),
                action="NO_SIGNAL",
                conviction=(sig.conviction if sig else 0),
                p_win=(sig.p_win if sig else 0.0),
                entry_price=0.0,
                stop_price=0.0,
                target_price=0.0,
                horizon_days=(sig.horizon_days if sig else settings.signal.horizon_days_default),
                position_size_inr=0.0,
                reasoning=(sig.reasoning if sig else ""),
                data_sources=sources,
                news_file=news_file,
                md_path=None,
                status="OPEN",
            )
            session.add(row)
            session.commit()
            return row

        row = SignalRow(
            ticker=sig.ticker,
            action=sig.action,
            conviction=sig.conviction,
            p_win=sig.p_win,
            entry_price=sig.entry_price,
            stop_price=sig.stop_price,
            target_price=sig.target_price,
            horizon_days=sig.horizon_days,
            position_size_inr=sig.position_size_inr,
            reasoning=sig.reasoning,
            data_sources=sources,
            news_file=news_file,
            md_path=None,
            status="OPEN",
        )
        session.add(row)
        session.flush()  # assigns row.id so the note can reference it

        vault = Path(settings.vault_path)
        note_path = (
            vault
            / "signals"
            / f"{datetime.now():%Y-%m-%d}-{sig.ticker}-{sig.action}.md"
        )
        note = _render_note(sig, row.id, news_file, sources)
        note_path.write_text(note, encoding="utf-8")
        row.md_path = str(note_path)
        session.commit()
        return row
    finally:
        session.close()


def write_invalid(raw: str, news_file: str | None, ticker: str) -> SignalRow:
    session = dbsession.get_session_factory()()
    try:
        row = SignalRow(
            ticker=ticker,
            action="NO_SIGNAL",
            conviction=0,
            p_win=0.0,
            entry_price=0.0,
            stop_price=0.0,
            target_price=0.0,
            horizon_days=settings.signal.horizon_days_default,
            position_size_inr=0.0,
            reasoning=raw,
            data_sources=[],
            news_file=news_file,
            md_path=None,
            status="INVALID",
        )
        session.add(row)
        session.commit()
        return row
    finally:
        session.close()


def _render_note(sig: Signal, signal_id: int, news_file: str | None, sources: list[str]) -> str:
    return (
        "---\n"
        f"type: signal\n"
        f"signal_id: {signal_id}\n"
        f"ticker: {sig.ticker}\n"
        f"action: {sig.action}\n"
        f"conviction: {sig.conviction}\n"
        f"p_win: {sig.p_win}\n"
        f"entry_price: {sig.entry_price}\n"
        f"stop_price: {sig.stop_price}\n"
        f"target_price: {sig.target_price}\n"
        f"horizon_days: {sig.horizon_days}\n"
        f"position_size_inr: {sig.position_size_inr}\n"
        f"created_at: {datetime.now().isoformat()}\n"
        f"news_file: {news_file or 'null'}\n"
        "---\n\n"
        f"# {sig.ticker} — {sig.action}\n\n"
        f"**Conviction:** {sig.conviction}/10  | **p_win:** {sig.p_win}\n\n"
        f"**Entry:** {sig.entry_price}  **Stop:** {sig.stop_price}  "
        f"**Target:** {sig.target_price}  **Horizon:** {sig.horizon_days}d\n\n"
        f"**Position (paper):** ₹{sig.position_size_inr:,.0f}\n\n"
        "## Reasoning\n\n"
        f"{sig.reasoning}\n\n"
        "## Sources\n\n"
        + "\n".join(f"- {s}" for s in sources)
        + "\n"
    )
