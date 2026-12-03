# EchoCase

Turns recorded **banking-dispute** support calls (English) into case reports where every fact links to the transcript moment that proves it. Goal: a production-ready app.

## Commands
- Install / sync: `uv sync`
- Tests: `uv run python -m pytest` (the `pytest.exe` launcher is blocked by Smart App Control)
- Lint + format: `uv run ruff check . --fix` then `uv run ruff format .`

## Layout
- `echocase/models.py` — core data shapes (Segment, Transcript, Fact, Evidence, CaseReport). Change with care: everything depends on them.
- `echocase/asr/` — speech-to-text. `echocase/extract/` — fact extraction (simple extractor, later the agent).
- `data/` — synthetic calls, made-up policies, answer keys. No real customer data, ever. Frozen once committed (it's the test set): never regenerate or edit; add new calls with `build --start`.

## Rules
- Every extracted fact must carry evidence (segment ids + exact quote). No evidence → not a fact.
- Secrets only in `.env` (git-ignored). Never print, log or commit keys.
- Hide PII (card numbers, account numbers, names) before sending text to an LLM.
- Machine runs Windows with Smart App Control: use the signed python.org Python 3.12, not uv-downloaded Python (already pinned in `pyproject.toml`). No GPU — CPU only.
- Keep `docs/CODEMAP.md` up to date whenever files are added, moved or change purpose.
- Run tests and ruff before every commit. Work on a branch; merge via PR.

## Roadmap
0 Setup ✅ → 1 Synthetic data → 2 Speech-to-text → 3 Simple extractor + evaluation → 4 Agent + harness → 5 Review UI + API → 6 Production (Docker, hosting, login, monitoring)
