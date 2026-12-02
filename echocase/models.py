"""Core data shapes shared across the pipeline: transcript -> facts -> case report."""

from datetime import date as Date
from enum import StrEnum

from pydantic import BaseModel, Field


class Speaker(StrEnum):
    AGENT = "agent"
    CUSTOMER = "customer"
    UNKNOWN = "unknown"


class Segment(BaseModel):
    """One timestamped piece of the transcript. `id` is what evidence points to."""

    id: int
    start: float = Field(ge=0, description="Seconds from start of call")
    end: float = Field(ge=0)
    text: str
    speaker: Speaker = Speaker.UNKNOWN


class Transcript(BaseModel):
    call_id: str
    segments: list[Segment]


class Evidence(BaseModel):
    """Proof for a fact: which segments, and the exact words quoted."""

    segment_ids: list[int] = Field(min_length=1)
    quote: str


class FactType(StrEnum):
    COMPLAINT = "complaint"
    TRANSACTION = "transaction"
    COMMITMENT = "commitment"  # a promise made on the call, e.g. "refund in 5 days"
    FOLLOW_UP = "follow_up"
    UNRESOLVED = "unresolved"


class Fact(BaseModel):
    type: FactType
    summary: str
    amount: float | None = None
    currency: str | None = None
    date: Date | None = None
    evidence: list[Evidence] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    needs_review: bool = False


class CaseReport(BaseModel):
    call_id: str
    summary: str
    facts: list[Fact]
