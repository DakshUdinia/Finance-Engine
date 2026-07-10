---
id: 2
title: Review and fix Finance-Engine build
stage: general
date: 2026-07-10
surface: agent
model: claude-opus-4-8
feature: none
branch: main
user: dikky
command: check the code against vault-analyst-spec.md and fix problems
labels: ["finance-engine", "code-review", "bugfix", "watcher", "signals", "news"]
links:
  spec: /home/dikky/Downloads/vault-analyst-spec.md
  ticket: null
  adr: null
  pr: null
files:
  - app/main.py
  - app/news/fetcher.py
  - app/signals/engine.py
  - app/signals/writer.py
  - app/db/session.py
tests:
  - tests/ (full suite, 25 passed)
  - scratchpad verify.py (watcher indexing + news ticker tagging)
  - scratchpad verify_e2e.py (lifespan-driven auto-index via TestClient)
  - scratchpad verify_entry.py (tool-sourced entry enforcement, mocked LLM)
---

## Prompt

The code has been made as per plan: /home/dikky/Downloads/vault-analyst-spec.md and the dir name is /home/dikky/Finance-Engine . check the code and if you find problems in it, fix them.

(follow-up) have a look at the system, do you want to make any chnages here?

## Response

Reviewed every module against the spec, verified suspected problems empirically, and fixed:

1. **Watcher never indexed anything (critical).** `VaultHandler.flush_pending()` was never called by the running app, so no md file was ever embedded into Chroma. Fixed by adding a 2s `vault_flush` interval job to the APScheduler in `app/main.py`. Verified end-to-end via TestClient lifespan: dropped FA note auto-indexes (2 chunks) within 10s.
2. **News tagged with the whole watchlist.** `write_news_file` wrote `settings.tickers` verbatim; every article was analyzed as the first watchlist ticker. Added `_matched_tickers()` (symbol + alias match) in `app/news/fetcher.py` and threaded it through. Verified: HDFC-only article now tags `['HDFCBANK']`.
3. **Market window used host-local clock.** `_within_market_window()` now evaluates against `Asia/Kolkata` (consistent with the scheduler timezone).
4. **Model-supplied entry_price (spec principle #2 violation).** Engine now overwrites `entry_price` with the `get_price` tool result (reusing the tool-loop result when present, fetching otherwise); side-ordering and RR gates re-run against the true price and gate to NO_SIGNAL if broken or unobtainable (`_tool_entry_price` in `app/signals/engine.py`).
5. **Signal note frontmatter.** `signal_id: pending` → real row id (insert + flush before render); `news_file:` now carries the actual news path instead of the sources list (`app/signals/writer.py`).
6. **DetachedInstanceError on returned rows.** Writer returns ORM rows after session close with expired attributes; set `expire_on_commit=False` in the session factory.

All 25 tests pass after changes; imports clean. Verification cases: model entry 100.0 + tool close 100.5 → ledger BUY at 100.5 with `signal_id: 1` in the note; tool close 120 vs target 110 → gated NO_SIGNAL, no vault note.
