from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.vault import indexer


def backfill(vault_path: Path | None = None) -> int:
    vault = vault_path or Path(settings.vault_path)
    if not vault.exists():
        raise SystemExit(f"Vault not found at {vault}. Run bootstrap_vault.py first.")
    collection = indexer.get_collection()
    try:
        collection.delete(where={})
    except Exception:
        pass
    count = indexer.index_path(vault, vault)
    print(f"Indexed {count} chunks from {vault}")
    return count


def main() -> None:
    ap = argparse.ArgumentParser(description="Full reindex of the vault.")
    ap.add_argument("--vault-path", default=None)
    args = ap.parse_args()
    backfill(Path(args.vault_path) if args.vault_path else None)


if __name__ == "__main__":
    main()
