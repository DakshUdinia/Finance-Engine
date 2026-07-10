from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.config import settings
from app.vault import indexer


@dataclass
class Chunk:
    chunk_id: str
    path: str
    folder: str
    ticker: Optional[str]
    text: str
    mtime: float


def _to_chunk(row) -> Chunk:
    meta = row.get("metadatas", {}) or {}
    return Chunk(
        chunk_id=row.get("ids"),
        path=meta.get("path", ""),
        folder=meta.get("folder", ""),
        ticker=meta.get("ticker") or None,
        text=row.get("documents", ""),
        mtime=meta.get("mtime", 0.0),
    )


def retrieve(
    query: str,
    top_k: int | None = None,
    folders: list[str] | None = None,
    ticker: str | None = None,
) -> list[Chunk]:
    if top_k is None:
        top_k = settings.retrieval.quick_top_k
    collection = indexer.get_collection()
    # Chroma requires multiple metadata conditions to be combined explicitly
    # with $and; a flat multi-key dict raises "expected exactly one operator".
    conditions: list[dict] = []
    if folders:
        conditions.append({"folder": {"$in": folders}})
    if ticker:
        conditions.append({"ticker": ticker.upper()})
    if not conditions:
        where = None
    elif len(conditions) == 1:
        where = conditions[0]
    else:
        where = {"$and": conditions}
    res = collection.query(
        query_texts=[query],
        n_results=top_k,
        where=where,
    )
    out: list[Chunk] = []
    if not res["ids"]:
        return out
    ids = res["ids"][0]
    docs = res["documents"][0]
    metas = res["metadatas"][0]
    for cid, doc, meta in zip(ids, docs, metas):
        out.append(
            Chunk(
                chunk_id=cid,
                path=meta.get("path", ""),
                folder=meta.get("folder", ""),
                ticker=meta.get("ticker") or None,
                text=doc,
                mtime=meta.get("mtime", 0.0),
            )
        )
    return out


def ticker_context(ticker: str) -> dict:
    ticker = ticker.upper()
    vault = Path(settings.vault_path)
    fa_path = vault / "fa" / f"{ticker}.md"
    fa_text = fa_path.read_text(encoding="utf-8", errors="ignore") if fa_path.exists() else ""

    ta_chunks = retrieve(f"{ticker} technical analysis", top_k=5, folders=["ta"], ticker=ticker)
    news_chunks = retrieve(f"{ticker} news", top_k=3, folders=["news"], ticker=ticker)

    return {
        "ticker": ticker,
        "fa": fa_text,
        "ta": [c.text for c in ta_chunks],
        "news": [c.text for c in news_chunks],
    }
