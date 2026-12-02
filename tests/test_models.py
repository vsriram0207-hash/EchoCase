import pytest
from pydantic import ValidationError

from echocase.models import Evidence, Fact, FactType


def test_fact_requires_evidence():
    with pytest.raises(ValidationError):
        Fact(type=FactType.COMPLAINT, summary="Card charged twice", evidence=[], confidence=0.9)


def test_fact_with_evidence_is_valid():
    fact = Fact(
        type=FactType.TRANSACTION,
        summary="Duplicate charge at grocery store",
        amount=42.50,
        currency="USD",
        evidence=[Evidence(segment_ids=[3], quote="I was charged forty-two fifty twice")],
        confidence=0.95,
    )
    assert fact.amount == 42.50
