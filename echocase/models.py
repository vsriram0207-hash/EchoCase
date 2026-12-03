"""Core data shapes shared across the pipeline: transcript -> facts -> case report."""

from datetime import date as Date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

# ---------------------------------------------------------------------------
# Transcript: what speech-to-text produces from the audio.
# Pydantic `BaseModel` classes check their data when created: wrong types or
# broken rules raise a ValidationError instead of letting bad data through.
# ---------------------------------------------------------------------------


# Who is speaking. StrEnum = a fixed set of allowed text values.
class Speaker(StrEnum):
    AGENT = "agent"
    CUSTOMER = "customer"
    UNKNOWN = "unknown"


class Segment(BaseModel):
    """One timestamped piece of the transcript. `id` is what evidence points to."""

    id: int
    start: float = Field(ge=0, description="Seconds from start of call")  # ge=0: not negative
    end: float = Field(ge=0)
    text: str
    speaker: Speaker = Speaker.UNKNOWN

    # Extra rule checked after the fields: a segment can't end before it starts.
    @model_validator(mode="after")
    def end_not_before_start(self) -> "Segment":
        if self.end < self.start:
            raise ValueError("segment end must not be before start")
        return self


# A whole call = its id + the list of segments in order.
class Transcript(BaseModel):
    call_id: str
    segments: list[Segment]


# ---------------------------------------------------------------------------
# Facts: what the extractor pulls out of a transcript, each with its proof.
# ---------------------------------------------------------------------------


class Evidence(BaseModel):
    """Proof for a fact: which segments, and the exact words quoted."""

    segment_ids: list[int] = Field(min_length=1)  # must point to at least one segment
    quote: str


# The 5 kinds of fact a dispute call can contain.
class FactType(StrEnum):
    COMPLAINT = "complaint"  # what the customer says is wrong
    TRANSACTION = "transaction"  # the disputed payment: amount, merchant, date
    COMMITMENT = "commitment"  # a promise made on the call, e.g. "refund in 5 days"
    FOLLOW_UP = "follow_up"  # a next step someone has to take
    UNRESOLVED = "unresolved"  # a question left open at the end of the call


class Fact(BaseModel):
    type: FactType
    summary: str
    # Optional details, filled in only when the fact has them (mostly TRANSACTION facts).
    amount: Decimal | None = None  # Decimal, not float: money must be exact
    currency: str | None = None
    date: Date | None = None
    # Project rule: no evidence -> not a fact. min_length=1 enforces it.
    evidence: list[Evidence] = Field(min_length=1)
    # Set by code, never by the AI: True only if every quote is found in its cited segments.
    # Unverified facts go to human review.
    verified: bool = False


# ---------------------------------------------------------------------------
# Case report: the final output a supervisor reads.
# ---------------------------------------------------------------------------


class CaseReport(BaseModel):
    call_id: str
    summary: str
    facts: list[Fact]
