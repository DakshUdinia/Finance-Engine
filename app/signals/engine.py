from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.db import session as dbsession
from app.db.models import Signal as SignalRow
from app.llm import client as llm_client
from app.llm import prompts
from app.security.sanitize import wrap_untrusted
from app.signals import writer
from app.signals.schema import Signal
from app.vault import retriever

logger = logging.getLogger("signals.engine")


def _tool_entry_price(ticker: str, tool_calls_made: list[dict]) -> float | None:
    """Authoritative entry price = last close from the get_price tool.

    Spec principle #2: entry_price is never model-supplied. Reuse the
    get_price result from the tool loop if the model already called it;
    otherwise fetch it ourselves. Returns None if no price is obtainable.
    """
    for tc in tool_calls_made:
        if tc["name"] == "get_price" and isinstance(tc.get("result"), dict):
            res = tc["result"]
            if res.get("ticker", "").upper() == ticker.upper() and "last_close" in res:
                return float(res["last_close"])
    try:
        from app.llm import tools as llm_tools

        return float(llm_tools.get_price(ticker)["last_close"])
    except Exception as exc:  # noqa: BLE001
        logger.warning("get_price failed for %s: %s", ticker, exc)
        return None


def _news_already_processed(news_path: str) -> bool:
    session = dbsession.get_session_factory()()
    try:
        return (
            session.query(SignalRow)
            .filter(SignalRow.news_file == news_path)
            .first()
            is not None
        )
    finally:
        session.close()


def _pending_news() -> list[Path]:
    vault = Path(settings.vault_path)
    news_dir = vault / "news"
    if not news_dir.exists():
        return []
    out = []
    for md in sorted(news_dir.glob("*.md")):
        if not _news_already_processed(str(md)):
            out.append(md)
    return out


def run_signal_for_news(news_path: Path) -> SignalRow:
    parsed = writer.parse_news_file(news_path)
    tickers = parsed["frontmatter"].get("tickers", [])
    if not tickers:
        return writer.write_ledger_and_note(None, str(news_path), [])

    sources: list[str] = [str(news_path)]
    last_error: str | None = None
    invalid_raw: str | None = None
    invalid_ticker: str | None = None
    for ticker in tickers:
        ctx = retriever.ticker_context(ticker)
        news_block = wrap_untrusted(parsed["body"], source=parsed["frontmatter"].get("source", "news"))
        user_msg = prompts.SIGNAL_USER_TMPL.format(
            ticker=ticker,
            news=news_block,
            fa=ctx["fa"] or "(no FA note)",
            ta="\n---\n".join(ctx["ta"]) or "(no TA notes)",
        )
        messages = [
            {"role": "system", "content": prompts.SIGNAL_SYSTEM},
            {"role": "user", "content": user_msg},
        ]
        try:
            # Signal analysis needs many tool calls (price, indicators, stop,
            # risk/reward, sizing), so give it more rounds than the default.
            result = llm_client.chat(messages, max_tool_rounds=8)
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM signal failed for %s: %s", ticker, exc)
            last_error = str(exc)
            continue

        for tc in result["tool_calls_made"]:
            if tc["name"] in ("search_vault", "get_price", "rsi", "atr", "macd"):
                sources.append(f"{tc['name']}:{ticker}")

        # Parse + validate, with one repair retry covering both malformed JSON
        # and schema-validation failures (spec 6.6).
        try:
            sig = Signal.model_validate(writer.parse_signal_json(result["text"]))
        except Exception as exc:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"Your previous reply could not be used: {exc}. "
                        "Output ONLY the JSON signal object — no prose, no code fences."
                    ),
                }
            )
            try:
                result = llm_client.chat(messages, max_tool_rounds=8)
                sig = Signal.model_validate(writer.parse_signal_json(result["text"]))
            except Exception as exc2:
                logger.warning("signal parse/validate failed for %s: %s", ticker, exc2)
                # Remember it, but don't write yet — a later ticker may still
                # yield a valid signal, and we want exactly one row per news.
                invalid_raw = result.get("text", "") or str(exc2)
                invalid_ticker = ticker
                continue

        sig.ticker = ticker
        if sig.action != "NO_SIGNAL":
            # Overwrite the model's entry with the tool-fetched last close.
            # validate_gates re-runs the side-ordering checks against it, so a
            # stale/invented entry that breaks stop < entry < target gates the
            # signal to NO_SIGNAL instead of entering the ledger.
            entry = _tool_entry_price(ticker, result["tool_calls_made"])
            if entry is None:
                logger.warning("no tool-derived entry for %s; gating to NO_SIGNAL", ticker)
                gated = None
            else:
                sig.entry_price = entry
                gated = writer.validate_gates(sig)
        else:
            gated = writer.validate_gates(sig)
        if gated is None:
            gated = Signal(
                ticker=ticker,
                action="NO_SIGNAL",
                conviction=sig.conviction if sig else 0,
                p_win=sig.p_win if sig else 0.0,
                entry_price=0.0,
                stop_price=0.0,
                target_price=0.0,
                horizon_days=sig.horizon_days if sig else settings.signal.horizon_days_default,
                position_size_inr=0.0,
                reasoning=sig.reasoning if sig else "",
                sources=sources,
            )
        return writer.write_ledger_and_note(gated, str(news_path), sources)

    # No ticker produced a usable signal — write exactly one terminal row.
    if invalid_raw is not None:
        return writer.write_invalid(invalid_raw, str(news_path), invalid_ticker or tickers[0])
    if last_error:
        return writer.write_invalid(last_error, str(news_path), tickers[0])
    return writer.write_ledger_and_note(None, str(news_path), sources)


def scan_signals() -> int:
    processed = 0
    for news_path in _pending_news():
        try:
            run_signal_for_news(news_path)
            processed += 1
        except Exception as exc:  # noqa: BLE001
            logger.exception("signal scan failed for %s: %s", news_path, exc)
    return processed
