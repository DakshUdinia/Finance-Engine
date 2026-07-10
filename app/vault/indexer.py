from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import chromadb

from app.config import settings

COLLECTION = "vault"

_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s", re.MULTILINE)


@dataclass
class Chunk:
    chunk_id: str
    path: str
    folder: str
    ticker: Optional[str]
    text: str
    mtime: float


def get_chroma_client() -> chromadb.PersistentClient:
    path = Path(settings.chroma_path)
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


def get_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(COLLECTION)


def _folder_of(path: Path, vault: Path) -> str:
    try:
        rel = path.relative_to(vault)
        return rel.parts[0] if rel.parts else ""
    except ValueError:
        return ""


def _ticker_of(path: Path) -> Optional[str]:
    stem = path.stem.upper()
    if stem in {t.upper() for t in settings.resolved_tickers()}:
        return stem
    return None


def _frontmatter_ticker(text: str) -> Optional[str]:
    m = re.search(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return None
    fm = m.group(1)
    tm = re.search(r"tickers:\s*\[([^\]]*)\]", fm)
    if tm:
        first = tm.group(1).split(",")[0].strip().strip("'\"")
        return first.upper() if first else None
    return None


def split_chunks(path: Path, vault: Path, text: str) -> list[Chunk]:
    cfg = settings.retrieval
    chunk_chars = cfg.chunk_chars
    overlap = cfg.chunk_overlap
    mtime = path.stat().st_mtime

    # Split by headings first, then hard-wrap.
    parts = _HEADING_RE.split(text)
    segments: list[str] = []
    for seg in parts:
        seg = seg.strip()
        if seg:
            segments.append(seg)

    chunks: list[Chunk] = []
    idx = 0
    for seg in segments:
        for i in range(0, max(1, len(seg)), max(1, chunk_chars - overlap)):
            piece = seg[i : i + chunk_chars]
            if not piece.strip():
                continue
            cid = hashlib.sha1(f"{path}:{idx}:{mtime}".encode()).hexdigest()
            chunks.append(
                Chunk(
                    chunk_id=cid,
                    path=str(path),
                    folder=_folder_of(path, vault),
                    ticker=_ticker_of(path) or _frontmatter_ticker(text),
                    text=piece,
                    mtime=mtime,
                )
            )
            idx += 1
    return chunks


def _collection_upsert(collection, chunks: list[Chunk]) -> None:
    if not chunks:
        return
    collection.upsert(
        ids=[c.chunk_id for c in chunks],
        documents=[c.text for c in chunks],
        metadatas=[
            {
                "path": c.path,
                "folder": c.folder,
                "ticker": c.ticker or "",
                "mtime": c.mtime,
            }
            for c in chunks
        ],
    )


def index_file(path: Path, vault: Path) -> int:
    collection = get_collection()
    if path.suffix.lower() != ".md":
        return 0
    text = path.read_text(encoding="utf-8", errors="ignore")
    # Remove old chunks for this path.
    collection.delete(where={"path": str(path)})
    chunks = split_chunks(path, vault, text)
    _collection_upsert(collection, chunks)
    return len(chunks)


def delete_file(path: Path) -> None:
    collection = get_collection()
    collection.delete(where={"path": str(path)})


def index_path(path: Path, vault: Path) -> int:
    if path.is_file():
        return index_file(path, vault)
    total = 0
    for md in path.rglob("*.md"):
        total += index_file(md, vault)
    return total
