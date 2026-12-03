"""Tests for the synthetic data generator (echocase/synth/).

Most tests run once per seed in SEEDS (that's what @pytest.mark.parametrize does), so each
rule is checked on 200 different random calls, not one hand-picked example.
"""

import json

import pytest

from echocase.models import FactType
from echocase.synth.build import build
from echocase.synth.scenario import DisputeType, random_scenario
from echocase.synth.script import generate

SEEDS = range(200)


# Reproducibility: the same seed must always rebuild the exact same call.
def test_same_seed_gives_same_call():
    a = generate(random_scenario("c", seed=42))
    b = generate(random_scenario("c", seed=42))
    assert a == b


# The core promise of the answer key: every quote really is in the line it points to.
@pytest.mark.parametrize("seed", SEEDS)
def test_every_quote_is_in_its_cited_line(seed):
    script, key = generate(random_scenario("c", seed=seed))
    lines = {line.id: line.text for line in script.lines}
    for fact in key.facts:
        for ev in fact.evidence:
            assert any(ev.quote in lines[i] for i in ev.segment_ids)


# Shape of every call:
#   - exactly one of each core fact
#   - an UNRESOLVED fact only when the scenario asked for one
#   - no leftover [brackets] in the spoken text
#   - line ids are 0, 1, 2, ... with no gaps
@pytest.mark.parametrize("seed", SEEDS)
def test_core_facts_present_and_no_brackets_leak(seed):
    scenario = random_scenario("c", seed=seed)
    script, key = generate(scenario)
    types = [f.type for f in key.facts]
    for required in (
        FactType.COMPLAINT,
        FactType.TRANSACTION,
        FactType.COMMITMENT,
        FactType.FOLLOW_UP,
    ):
        assert types.count(required) == 1
    assert (FactType.UNRESOLVED in types) == scenario.has_unresolved_question
    assert all("[" not in line.text and "]" not in line.text for line in script.lines)
    assert [line.id for line in script.lines] == list(range(len(script.lines)))


# The transaction fact carries the scenario's exact amount and date.
def test_transaction_fact_matches_scenario():
    scenario = random_scenario("c", seed=7)
    _, key = generate(scenario)
    (txn,) = [f for f in key.facts if f.type is FactType.TRANSACTION]
    assert txn.amount == scenario.amount
    assert txn.date == scenario.transaction_date


# Every dispute type actually shows up, so none of them goes untested.
def test_all_dispute_types_reachable():
    seen = {random_scenario("c", seed=s).dispute_type for s in SEEDS}
    assert seen == set(DisputeType)


# build() writes the files, and call files contain only the dialogue (no answers leak in).
# tmp_path is a throwaway folder pytest provides, so the real data/ folder isn't touched.
def test_build_keeps_answers_out_of_call_files(tmp_path):
    ids = build(count=3, seed=1, data_dir=tmp_path)
    assert ids == ["call_001", "call_002", "call_003"]
    script = json.loads((tmp_path / "calls" / "call_001.script.json").read_text())
    assert set(script) == {"call_id", "lines"}
    key = json.loads((tmp_path / "answer_keys" / "call_001.json").read_text())
    assert key["facts"]


# Rotation: any run of len(DisputeType) consecutive calls covers every type exactly once.
def test_build_rotates_dispute_types_evenly(tmp_path):
    n = len(DisputeType)
    build(count=n, seed=1, data_dir=tmp_path)
    types = [
        json.loads(p.read_text())["scenario"]["dispute_type"]
        for p in sorted((tmp_path / "answer_keys").glob("*.json"))
    ]
    assert sorted(types) == sorted(DisputeType)


# Freeze guard: building over existing files must fail, and must not change them.
def test_build_refuses_to_overwrite(tmp_path):
    build(count=2, seed=1, data_dir=tmp_path)
    before = (tmp_path / "calls" / "call_001.script.json").read_text()
    with pytest.raises(FileExistsError):
        build(count=2, seed=99, data_dir=tmp_path)
    assert (tmp_path / "calls" / "call_001.script.json").read_text() == before


# Growing the set with --start gives the same calls as building them all at once,
# so adding new calls never depends on how the old ones were made.
def test_start_adds_calls_identical_to_one_big_build(tmp_path):
    build(count=2, seed=1, data_dir=tmp_path / "a")
    assert build(count=2, seed=1, data_dir=tmp_path / "a", start=3) == ["call_003", "call_004"]
    build(count=4, seed=1, data_dir=tmp_path / "b")
    for name in ("call_003.script.json", "call_004.script.json"):
        a = (tmp_path / "a" / "calls" / name).read_text()
        assert a == (tmp_path / "b" / "calls" / name).read_text()
