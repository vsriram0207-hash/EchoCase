# EchoCase code map

What each file does, what it reads and writes, and where to look when something breaks.
Keep this updated with every change.

## The big picture

```
Step 1 (synthetic data)                         Steps 2+ (the real product)
seed → scenario → script generator → script → audio → speech-to-text → transcript → facts → case report
                                    ↘ answer key (used only for grading)
```

## Core

| File | What it does | Change it when… |
|---|---|---|
| `echocase/models.py` | The shared data shapes: `Segment`, `Transcript`, `Fact`, `Evidence`, `CaseReport`. Pydantic checks the rules (e.g. a fact must have evidence). | You need a new field or fact type. **Careful:** everything depends on this file. Run all tests afterwards. |
| `echocase/config.py` | Reads settings (API key, model names) from `.env`. | You add a setting or switch models. |

## Step 1: synthetic data (`echocase/synth/`)

| File | What it does | Reads → writes |
|---|---|---|
| `scenario.py` | Picks the truth of one fake call: dispute type, names, merchant, amount, date, promised days. | seed → `Scenario` |
| `script.py` | Writes the dialogue from phrase templates and builds the answer key alongside it. | `Scenario` → `CallScript` + `AnswerKey` |
| `build.py` | Command line. Loops over N calls and saves them. Refuses to overwrite existing files (freeze guard); `--start 21` adds new ids. | → `data/calls/*.script.json`, `data/answer_keys/*.json` |

**`data/` is frozen once committed.** It's the fixed test set that scores are measured on. Never regenerate it. Add new calls with `--start` instead. Why: a seed re-picks everything from its fixed list of random numbers, so any change to the generator (e.g. a new dispute type) changes what old seeds produce.

### Inside `script.py`, top to bottom
1. **Output shapes:** `ScriptLine`, `CallScript`, `AnswerKey`
2. **Phrase templates**, one dictionary per fact, keyed by dispute type: `COMPLAINT`, `COMPLAINT_SUMMARY`, `TRANSACTION`, `COMMITMENT`, `FOLLOW_UP`, `UNRESOLVED_*`. `[brackets]` = the evidence quote, `{braces}` = values filled in.
3. **`_Builder`:** `say()` adds a line; `fact()` records a fact and checks its quote is in the line.
4. **`generate()`:** the call's running order: greeting → complaint → ID check → transaction → commitment → follow-up → (unresolved question) → goodbye.

## Tests (`tests/`)

| File | Protects |
|---|---|
| `test_models.py` | The data-shape rules in `models.py` |
| `test_synth.py` | Every quote is in its line; each call has the 4 core facts; same seed = same call; all dispute types appear; script files don't contain answers |

## When X breaks, look here

| Symptom | Look at |
|---|---|
| `KeyError: <DisputeType...>` | A template dictionary in `script.py` (or `MERCHANTS` in `scenario.py`) is missing that dispute type |
| `ValueError: line N has no valid quote` | A template is missing its `[brackets]`, or the brackets wrap the wrong words |
| Wrong amount/date in a script | `format_amount` / `format_date` in `script.py` |
| Dialogue order is wrong, or a line is missing | `generate()` in `script.py` |
| Same seed gives different calls | Something random isn't using `rng` (the seeded generator) |
| Output files land in the wrong place | `DATA` in `build.py` |
| `FileExistsError: Refusing to overwrite frozen data` | Working as intended. Use `--start <next number>` to add calls. |
| Pydantic `ValidationError` | A rule in `models.py` or `Scenario` is being broken. The error says which field. |

## Not built yet
`echocase/asr/` (speech-to-text, Step 2) · `echocase/extract/` (fact extraction, Steps 3–4) · `data/policies/` (made-up bank policies)
