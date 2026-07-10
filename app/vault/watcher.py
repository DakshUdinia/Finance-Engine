from __future__ import annotations

import logging
import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from app.config import settings
from app.vault import indexer

logger = logging.getLogger("vault.watcher")

_DEBOUNCE = 5.0


class VaultHandler(FileSystemEventHandler):
    def __init__(self, vault: Path):
        self.vault = vault
        self._pending: dict[str, float] = {}

    def _schedule(self, path: Path) -> None:
        if path.suffix.lower() != ".md":
            return
        self._pending[str(path)] = time.time()

    def on_created(self, event):
        if not event.is_directory:
            self._schedule(Path(event.src_path))

    def on_modified(self, event):
        if not event.is_directory:
            self._schedule(Path(event.src_path))

    def on_deleted(self, event):
        if event.is_directory:
            return
        p = Path(event.src_path)
        if p.suffix.lower() != ".md":
            return
        try:
            indexer.delete_file(p)
        except Exception as exc:  # pragma: no cover
            logger.warning("delete index failed %s: %s", p, exc)

    def flush_pending(self) -> None:
        now = time.time()
        due = [p for p, t in self._pending.items() if now - t >= _DEBOUNCE]
        for p in due:
            try:
                indexer.index_file(Path(p), self.vault)
            except Exception as exc:
                logger.warning("reindex failed %s: %s", p, exc)
            self._pending.pop(p, None)


_observer: Observer | None = None
_handler: VaultHandler | None = None


def start_watcher() -> Observer:
    global _observer, _handler
    vault = Path(settings.vault_path)
    vault.mkdir(parents=True, exist_ok=True)
    _handler = VaultHandler(vault)
    _observer = Observer()
    _observer.schedule(_handler, str(vault), recursive=True)
    _observer.start()
    logger.info("vault watcher started on %s", vault)
    return _observer


def flush() -> None:
    if _handler:
        _handler.flush_pending()


def stop_watcher() -> None:
    if _observer:
        _observer.stop()
        _observer.join(timeout=5)
