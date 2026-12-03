"""Command line: generate synthetic calls.

    uv run python -m echocase.synth.build --count 20 --seed 1             # call_001..call_020
    uv run python -m echocase.synth.build --count 10 --seed 1 --start 21  # add call_021..030

Writes data/calls/<id>.script.json (dialogue only) and data/answer_keys/<id>.json (truth).
They are kept apart so nothing that reads calls can accidentally see the answers.

The data in data/ is FROZEN once committed: it is the fixed test set that scores are measured
on. So build refuses to overwrite existing files. To grow the set, use --start to add new ids.
"""

import argparse
from pathlib import Path

from echocase.synth.scenario import DisputeType, random_scenario
from echocase.synth.script import generate

# The project's data/ folder, found relative to this file (works from any working directory).
DATA = Path(__file__).resolve().parents[2] / "data"


# ---------------------------------------------------------------------------
# build(): make `count` calls, numbered from `start`, and save each as two JSON files.
# Tests call this directly with a temporary folder as data_dir.
# ---------------------------------------------------------------------------


def build(
    count: int, seed: int, data_dir: Path = DATA, start: int = 1, overwrite: bool = False
) -> list[str]:
    # Make sure the output folders exist.
    calls_dir, keys_dir = data_dir / "calls", data_dir / "answer_keys"
    calls_dir.mkdir(parents=True, exist_ok=True)
    keys_dir.mkdir(parents=True, exist_ok=True)

    # Plan every file first: (call number, call id, script path, answer key path).
    planned = []
    for n in range(start, start + count):
        call_id = f"call_{n:03d}"  # call_001, call_002, ...
        planned.append(
            (n, call_id, calls_dir / f"{call_id}.script.json", keys_dir / f"{call_id}.json")
        )

    # Freeze guard: stop before writing anything if a file already exists.
    if not overwrite:
        existing = [p.name for _, _, *paths in planned for p in paths if p.exists()]
        if existing:
            raise FileExistsError(
                f"Refusing to overwrite frozen data: {', '.join(existing[:4])}"
                f"{' ...' if len(existing) > 4 else ''}. Use --start to add new call ids."
            )

    types = list(DisputeType)
    for n, call_id, script_path, key_path in planned:
        # Scenario -> script + answer key.
        # Dispute type rotates with the call number (call 1 -> type 1, call 2 -> type 2, ...)
        # so every type is covered evenly. Everything else is random from a per-call seed.
        scenario = random_scenario(
            call_id,
            seed=seed * 10_000 + (n - 1),
            dispute_type=types[(n - 1) % len(types)],
        )
        script, key = generate(scenario)

        # Save: dialogue to calls/, truth to answer_keys/ (kept apart on purpose).
        script_path.write_text(script.model_dump_json(indent=2), encoding="utf-8")
        key_path.write_text(key.model_dump_json(indent=2), encoding="utf-8")
    return [call_id for _, call_id, _, _ in planned]


# ---------------------------------------------------------------------------
# main(): runs when called from the command line. Reads the options, then hands
# them to build().
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--start", type=int, default=1, help="number of the first call id")
    args = parser.parse_args()
    ids = build(args.count, args.seed, start=args.start)
    print(f"Wrote {len(ids)} calls ({ids[0]}..{ids[-1]}) to {DATA}")


# True only when run as `python -m echocase.synth.build`, not when imported (e.g. by tests).
if __name__ == "__main__":
    main()
