---
id: 1
title: Build Finance-Engine from vault-analyst spec
stage: general
date: 2026-07-10
surface: agent
model: hy3-free
feature: none
branch: main
user: dikky
command: implement vault-analyst spec as Finance-Engine (all 6 phases)
labels: ["finance-engine", "vault-analyst", "fastapi", "paper-trading", "build"]
links:
  spec: /home/dikky/Downloads/vault-analyst-spec.md
  ticket: null
  adr: null
  pr: null
files:
  - app/config.py
  - app/db/models.py
  - app/db/session.py
  - app/db/migrations/env.py
  - app/db/migrations/versions/0001_initial.py
  - app/mathkit/indicators.py
  - app/mathkit/valuation.py
  - app/mathkit/risk.py
  - app/mathkit/__init__.py
  - app/llm/prompts.py
  - app/llm/tools.py
  - app/llm/client.py
  - app/vault/indexer.py
  - app/vault/watcher.py
  - app/vault/retriever.py
  - app/news/fetcher.py
  - app/signals/schema.py
  - app/signals/engine.py
  - app/signals/writer.py
  - app/scoring/scorer.py
  - app/api/routes_query.py
  - app/api/routes_signals.py
  - app/api/static/index.html
  - app/main.py
  - app/security/sanitize.py
  - scripts/bootstrap_vault.py
  - scripts/backfill_index.py
  - tests/test_mathkit.py
  - tests/test_signal_schema.py
  - tests/test_scorer.py
  - tests/test_no_live_trading.py
  - config.yaml
  - .env.example
  - alembic.ini
  - requirements.txt
  - vault-analyst.service
  - README.md
tests:
  - tests/test_mathkit.py
  - tests/test_signal_schema.py
  - tests/test_scorer.py
  - tests/test_no_live_trading.py
---

## Prompt

/home/dikky/Downloads/vault-analyst-spec.md — This is the plan for a project should be named Finance-Engine and make the plan laid out by phases (follow the phases). Implement all 6 phases of the VaultAnalyst spec, renamed to Finance-Engine.

## Response snapshot

Built the full Finance-Engine project per the spec across all 6 phases: config + vault bootstrap + Alembic (Phase 1); Chroma indexer/watcher/retriever + backfill (Phase 2); mathkit + LLM client + tools (Phase 3); news fetcher + signal engine + schema + writer (Phase 4); scorer + reports + API + UI (Phase 5); hardening + systemd unit + README (Phase 6). Verified: 25 pytest tests pass, app boots, /health returns 200 with live_trading=false, vault bootstrap/backfill work, /signals and /report respond, alembic upgrade head applies and stamps.

## Outcome

- ✅ Impact: Complete paper-only financial research/signal system scaffolded and verified to boot.
- 🧪 Tests: 25 passed (mathkit, signal schema, scorer fixtures, no-live-trading grep + assertion).
- 📁 Files: 36 files created across app/, scripts/, tests/, plus config.yaml, alembic.ini, requirements.txt, systemd unit, README.
- 🔁 Next prompts: populate fa/ta notes; set ZEN_API_KEY; run live news/signal scan; tune scoring thresholds.
- 🧠 Reflection: Relationship back_populates name fixed (outcomes); RSI test changed to monotonic bounds; scripts gained sys.path insert; static path corrected to app/api/static.

## Evaluation notes (flywheel)

- Failure modes observed: SQLAlchemy back_populates mismatch (outcome vs outcomes); chroma embedding model download on first backfill (~34s, network).
- Graders run and results (PASS/FAIL): pytest 25/25 PASS; boot smoke test PASS; alembic upgrade PASS.
- Prompt variant (if applicable): n/a
- Next experiment (smallest change to try): pin sentence-transformers embedding explicitly instead of relying on chromadb default.
