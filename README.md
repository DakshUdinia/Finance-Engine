# Finance-Engine (VaultAnalyst)

A self-hosted, **paper-only** financial research and signal system. An Obsidian markdown
vault is the knowledge layer, ChromaDB provides retrieval, the OpenCode Zen endpoint
(DeepSeek v4 flash) provides inference, deterministic Python does all math, and SQLite
holds the paper ledger and scoring. Runs 24/7 as a single FastAPI service.

> **Paper-only.** There is no order execution code anywhere in this repo. The
> `live_trading` flag is hardcoded `false` and `app/main.py` asserts it at startup.

## Principles

1. **Paper-only** — no broker SDKs, no execution. Signals are tracked, never acted on.
2. **The LLM never does math** — all numeric work runs in deterministic Python exposed as
   tool calls. Anything the model states numerically without a tool is labeled opinion.
3. **Every signal is scored** — a nightly job marks outcomes and computes EV and Brier.
4. **External text is untrusted** — news bodies are wrapped in `<untrusted>` delimiters.
5. **One model, one API** — all calls go to the configured Zen endpoint.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill ZEN_API_KEY / ZEN_BASE_URL / ZEN_MODEL
```

## First run

```bash
python scripts/bootstrap_vault.py     # create ~/financial-vault skeleton
alembic upgrade head                  # create ledger tables
python scripts/backfill_index.py      # full Chroma reindex
uvicorn app.main:app --port 8600      # start the service
```

Open http://localhost:8600 (or via Tailscale/SSH tunnel). Read
`vault/reports/YYYY-MM-DD-scorecard.md` in Obsidian each evening. Review
`vault/signals/` notes and write your own take in `decisions/`.

## The rule

> No capital follows any signal until `daily_scores` shows a positive `ev_per_signal_inr`
> and a stable Brier over ≥ 30 resolved signals.

## Runbook

- **Restart:** `sudo systemctl restart vault-analyst` (unit file: `vault-analyst.service`).
- **Kill -9:** systemd restarts automatically; no data loss (everything is on disk).
- **Reindex:** `python scripts/backfill_index.py`.
- **Health:** `GET /health` returns scheduler state, chunk count, live-trading flag.

## Layout

See the spec-driven plan. Key modules:

- `app/config.py` — pydantic-settings + `config.yaml` overlay.
- `app/mathkit/` — indicators, valuation, risk (fully unit-tested). Tool registry.
- `app/llm/` — Zen client with tool loop, tool schemas, prompt templates.
- `app/vault/` — Chroma indexer, watchdog watcher, retriever.
- `app/news/fetcher.py` — RSS → vault markdown.
- `app/signals/` — engine, schema, writer (ledger + notes).
- `app/scoring/scorer.py` — nightly outcome resolution + scorecard.
- `app/api/` — `/query`, `/signals`, `/report`, `/health`, static UI.

## Tests

```bash
pytest -q
```
