from decimal import Decimal

import pytest
from pydantic import ValidationError

from echocase.models import Evidence, Fact, FactType, Segment

QUOTE = "I was charged forty-two fifty twice"


def make_fact(**overrides) -> Fact:
    fields = {
        "type": FactType.TRANSACTION,
        "summary": "Duplicate charge at grocery store",
        "amount": "42.50",
        "currency": "USD",
        "evidence": [Evidence(segment_ids=[3], quote=QUOTE)],
    }
    return Fact(**(fields | overrides))


def test_fact_requires_evidence():
    with pytest.raises(ValidationError):
        make_fact(evidence=[])


def test_evidence_requires_segment_ids():
    with pytest.raises(ValidationError):
        Evidence(segment_ids=[], quote=QUOTE)


def test_valid_fact_starts_unverified():
    fact = make_fact()
    assert fact.verified is False
    assert fact.evidence[0].segment_ids == [3]


def test_amount_is_exact_decimal():
    fact = make_fact(amount="0.10")
    assert isinstance(fact.amount, Decimal)
    assert fact.amount + Decimal("0.20") == Decimal("0.30")


def test_segment_end_before_start_rejected():
    with pytest.raises(ValidationError):
        Segment(id=0, start=5.0, end=2.0, text="hello")


def test_segment_valid():
    seg = Segment(id=0, start=2.0, end=5.0, text="hello")
    assert seg.end >= seg.start
