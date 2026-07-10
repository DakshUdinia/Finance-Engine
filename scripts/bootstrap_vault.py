from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings

VAULT_FOLDERS = [
    "books",
    "fa",
    "ta",
    "news",
    "signals",
    "decisions",
    "reports",
    "queries",
]


def bootstrap(vault_path: Path | None = None) -> Path:
    vault = vault_path or Path(settings.vault_path)
    vault.mkdir(parents=True, exist_ok=True)
    for folder in VAULT_FOLDERS:
        (vault / folder).mkdir(exist_ok=True)
    readme = vault / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Financial Vault\n\n"
            "Knowledge layer for Finance-Engine.\n\n"
            "- `fa/` — one markdown note per ticker (filename = TICKER.md)\n"
            "- `ta/` — technical analysis notes\n"
            "- `news/` — auto-written news captures\n"
            "- `signals/` — generated signal notes\n"
            "- `reports/` — nightly scorecards\n"
            "- `decisions/` — your decision journal\n",
            encoding="utf-8",
        )
    return vault


def main() -> None:
    ap = argparse.ArgumentParser(description="Create the vault folder skeleton.")
    ap.add_argument("--vault-path", default=None, help="Override vault path")
    args = ap.parse_args()
    vault = bootstrap(Path(args.vault_path) if args.vault_path else None)
    print(f"Vault ready at {vault}")
    for f in VAULT_FOLDERS:
        print(f"  {vault / f}")


if __name__ == "__main__":
    main()
