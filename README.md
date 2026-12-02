# EchoCase

An AI system that turns recorded **banking-dispute** support calls into evidence-backed case reports.

**Objective:** given a call, produce a case report a supervisor can trust in under 2 minutes — every fact linked to its moment in the call, with ≥90% of facts correct on the test set.

## Pipeline
Audio → transcript (timestamped) → fact extraction / agent → evidence check → policy lookup → case report → human review

## Roadmap
- [x] 0. Project setup
- [ ] 1. Synthetic data (generated call scripts + audio, made-up policies, answer keys)
- [ ] 2. Speech-to-text
- [ ] 3. Simple extractor + evaluation
- [ ] 4. Agent + harness
- [ ] 5. Review UI + API
- [ ] 6. Production

## Setup
Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync
cp .env.example .env   # then add your OpenAI key
uv run python -m pytest
```
