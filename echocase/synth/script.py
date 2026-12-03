"""Turn a Scenario into a call script (what is said) and an answer key (what is true).

Templates mark the exact evidence quote with [square brackets]. The builder strips the
brackets, records the quote, and checks it really appears in the line. Because code writes
both the line and the fact, the answer key cannot drift from the dialogue.
"""

import random
import re
from datetime import date as Date
from decimal import Decimal

from pydantic import BaseModel

from echocase.models import Evidence, Fact, FactType, Speaker
from echocase.synth.scenario import DisputeType, Scenario

BANK = "EchoBank"  # fictional bank

A, C = Speaker.AGENT, Speaker.CUSTOMER  # short names used in generate() below

# ---------------------------------------------------------------------------
# Output shapes: what generate() returns and build.py saves as JSON.
# ---------------------------------------------------------------------------


# One turn of speech. `id` is its position in the call (0, 1, 2, ...).
class ScriptLine(BaseModel):
    id: int
    speaker: Speaker
    text: str


class CallScript(BaseModel):
    """What the extractor is allowed to see (later: what gets turned into audio)."""

    call_id: str
    lines: list[ScriptLine]


class AnswerKey(BaseModel):
    """The ground truth. Evidence segment_ids here are ScriptLine ids."""

    call_id: str
    scenario: Scenario
    facts: list[Fact]


# ---------------------------------------------------------------------------
# Phrase templates.
#   [square brackets] = the exact words saved as the fact's evidence quote
#   {curly braces}    = filled in from the scenario: {amount} {merchant} {date} {days} {last4}
# A list = several wordings; one is picked at random so calls don't all sound the same.
# Dictionaries keyed by DisputeType need one entry per dispute type.
# ---------------------------------------------------------------------------

# Customer's opening line: what went wrong. -> COMPLAINT fact
COMPLAINT = {
    DisputeType.DUPLICATE_CHARGE: [
        "Hi, [I was charged twice for the same purchase] and I need one reversed.",
        "Hello. [I see the same charge two times on my statement].",
    ],
    DisputeType.UNRECOGNIZED_CHARGE: [
        "Hi, [there's a charge on my card that I didn't make].",
        "Hello, [I found a transaction I don't recognize] on my account.",
    ],
    DisputeType.ATM_CASH_NOT_DISPENSED: [
        "Hi, [the ATM didn't give me my cash but my account was still debited].",
        "Hello. [I tried to withdraw cash, the machine gave me nothing], and the money left "
        "my account.",
    ],
    DisputeType.REFUND_NOT_RECEIVED: [
        "Hi, [I returned an order weeks ago and never got my refund].",
        "Hello, [a merchant promised me a refund and it never arrived].",
    ],
    DisputeType.CHARGED_AFTER_CANCEL: [
        "Hi, [I cancelled a subscription but I'm still being charged for it].",
        "Hello. [I keep getting billed for a service I already cancelled].",
    ],
    DisputeType.DECLINED_BUT_CHARGED: [
        "Hi, [my card was declined but the merchant still charged me].",
        "Hello. [I was told my payment didn't go through, but I see a charge on my account].",
    ],
}

# The answer key's one-sentence summary of each complaint (never spoken in the call).
COMPLAINT_SUMMARY = {
    DisputeType.DUPLICATE_CHARGE: "Customer reports being charged twice for one purchase.",
    DisputeType.UNRECOGNIZED_CHARGE: "Customer reports a charge they did not make.",
    DisputeType.ATM_CASH_NOT_DISPENSED: "Customer reports ATM debited account but gave no cash.",
    DisputeType.REFUND_NOT_RECEIVED: "Customer reports a promised refund was never received.",
    DisputeType.CHARGED_AFTER_CANCEL: "Customer reports being charged after cancelling.",
    DisputeType.DECLINED_BUT_CHARGED: "Customer reports being charged despite a declined payment.",
}

# Customer names the disputed payment. Same for all dispute types. -> TRANSACTION fact
TRANSACTION = [
    "[It's {amount} at {merchant} on {date}].",
    "Sure. [The charge is {amount} from {merchant}, dated {date}].",
    "Let me check... [{merchant}, {amount}, on {date}]. That's the one.",
]

# Agent's promise of what the bank will do and by when. -> COMMITMENT fact
COMMITMENT = {
    DisputeType.DUPLICATE_CHARGE: "[I've filed a dispute for the duplicate charge, and you'll get "
    "a provisional credit within {days} business days].",
    DisputeType.UNRECOGNIZED_CHARGE: "[I've blocked the card ending in {last4} and opened a fraud "
    "claim; a replacement card will arrive within {days} business days].",
    DisputeType.ATM_CASH_NOT_DISPENSED: "[I've opened an ATM claim, and we'll credit you within "
    "{days} business days once the machine is balanced].",
    DisputeType.REFUND_NOT_RECEIVED: "[I've opened a dispute with {merchant}, and you should hear "
    "back within {days} business days].",
    DisputeType.CHARGED_AFTER_CANCEL: "[I've disputed the charge and stopped future payments to "
    "{merchant}; expect a credit within {days} business days].",
    DisputeType.DECLINED_BUT_CHARGED: "[I've opened a dispute with {merchant}, and you should hear "
    "back within {days} business days].",
}

# Agent's next step (for the bank or the customer). -> FOLLOW_UP fact
FOLLOW_UP = {
    DisputeType.DUPLICATE_CHARGE: "[We'll email you a dispute confirmation with a case number "
    "today].",
    DisputeType.UNRECOGNIZED_CHARGE: "[Please review your last 30 days of transactions and call "
    "us if anything else looks wrong].",
    DisputeType.ATM_CASH_NOT_DISPENSED: "[We'll mail you a letter with the outcome of the claim].",
    DisputeType.REFUND_NOT_RECEIVED: "[Please email us your return receipt so we can add it to "
    "the case].",
    DisputeType.CHARGED_AFTER_CANCEL: "[Please send us the cancellation confirmation email from "
    "{merchant}].",
    DisputeType.DECLINED_BUT_CHARGED: "[Please provide any additional information about the"
    " declined payment and the subsequent charge].",
}

# Short openers put before the commitment / follow-up, for variety (not part of the quote).
LEAD_INS = ["Okay, here's what I've done. ", "Alright. ", "Thanks for waiting. "]
FOLLOW_UP_LEAD_INS = ["One more thing. ", "Before you go. ", ""]

# Optional question the agent can't answer (only if scenario.has_unresolved_question).
# -> UNRESOLVED fact, with evidence from both the question and the answer
UNRESOLVED_QUESTION = [
    "[Will I also get back the overdraft fee this caused]?",
    "[Can you waive the late fee I was charged because of this]?",
]
UNRESOLVED_ANSWER = [
    "[I can't confirm that today]; the fee team reviews those separately.",
    "I'm sorry, [I'm not able to promise that on this call]. It's a separate review.",
]

# ---------------------------------------------------------------------------
# Small helpers.
# ---------------------------------------------------------------------------

# Regex (text pattern) that finds "[...]" and captures the words inside.
_QUOTE = re.compile(r"\[(.+?)\]")


def format_amount(amount: Decimal) -> str:
    return f"${amount:,.2f}"  # 1234.5 -> "$1,234.50"


def format_date(d: Date) -> str:
    return f"{d:%B} {d.day}, {d.year}"  # 2026-01-06 -> "January 6, 2026"


# ---------------------------------------------------------------------------
# _Builder: collects the lines and facts of one call while generate() runs.
#   say()  -> adds a line, returns (line id, bracketed quote)
#   fact() -> records a fact, after checking its quote really is in the cited line
# ---------------------------------------------------------------------------


class _Builder:
    def __init__(self) -> None:
        self.lines: list[ScriptLine] = []
        self.facts: list[Fact] = []

    def say(self, speaker: Speaker, template: str, **values: str) -> tuple[int, str | None]:
        """Add a line. Returns its id and the [bracketed] quote, if the template has one."""
        text = template.format(**values)  # fill in the {blanks}
        match = _QUOTE.search(text)
        quote = match.group(1) if match else None  # the words inside [ ]
        clean = _QUOTE.sub(r"\1", text)  # same text with the brackets removed
        line_id = len(self.lines)  # next number: 0, 1, 2, ...
        self.lines.append(ScriptLine(id=line_id, speaker=speaker, text=clean))
        return line_id, quote

    def fact(
        self, fact_type: FactType, summary: str, cited: list[tuple[int, str | None]], **fields
    ) -> None:
        # Safety check: every cited line must contain its quote, or we stop with an error.
        # This is what guarantees the answer key matches the dialogue.
        evidence = []
        for line_id, quote in cited:
            if quote is None or quote not in self.lines[line_id].text:
                raise ValueError(f"line {line_id} has no valid quote for a {fact_type} fact")
            evidence.append(Evidence(segment_ids=[line_id], quote=quote))
        # verified=True: the check above is exactly the code check the field stands for.
        self.facts.append(
            Fact(type=fact_type, summary=summary, evidence=evidence, verified=True, **fields)
        )


# ---------------------------------------------------------------------------
# generate(): the running order of every call, top to bottom.
# To change the conversation flow (add a line, reorder steps), edit here.
# ---------------------------------------------------------------------------


def generate(scenario: Scenario) -> tuple[CallScript, AnswerKey]:
    """Write the dialogue for a scenario and its matching answer key. Deterministic."""
    # --- Setup: seeded random picker + the values that fill the {blanks} ---
    rng = random.Random(scenario.seed)
    s = scenario
    first_name = s.customer_name.split()[0]
    values = {
        "amount": format_amount(s.amount),
        "merchant": s.merchant,
        "date": format_date(s.transaction_date),
        "days": str(s.resolution_days),
        "last4": s.card_last4,
    }
    b = _Builder()

    # --- 1. Greeting + complaint ---
    b.say(A, f"Thank you for calling {BANK}, this is {s.agent_name}. How can I help you today?")
    complaint = b.say(C, rng.choice(COMPLAINT[s.dispute_type]))
    b.fact(FactType.COMPLAINT, COMPLAINT_SUMMARY[s.dispute_type], [complaint])

    # --- 2. Identity check (no fact: it's routine, not part of the dispute) ---
    b.say(
        A,
        "I can help with that. Can you confirm your full name and the last four digits "
        "of your card?",
    )
    b.say(C, f"Sure, it's {s.customer_name}, and the card ends in {s.card_last4}.")

    # --- 3. Which transaction ---
    b.say(
        A, f"Thanks, {first_name}. Which transaction is it? The amount, merchant and date, please."
    )
    transaction = b.say(C, rng.choice(TRANSACTION), **values)
    b.fact(
        FactType.TRANSACTION,
        f"{values['amount']} at {s.merchant} on {values['date']}.",
        [transaction],
        amount=s.amount,
        currency=s.currency,
        date=s.transaction_date,
    )

    # --- 4. Agent's promise ---
    b.say(A, "I can see that on your account.")
    commitment = b.say(A, rng.choice(LEAD_INS) + COMMITMENT[s.dispute_type], **values)
    b.fact(
        FactType.COMMITMENT,
        f"Agent promised resolution within {s.resolution_days} business days.",
        [commitment],
    )

    # --- 5. Next step ---
    follow_up = b.say(A, rng.choice(FOLLOW_UP_LEAD_INS) + FOLLOW_UP[s.dispute_type], **values)
    b.fact(
        FactType.FOLLOW_UP,
        _QUOTE.sub(r"\1", FOLLOW_UP[s.dispute_type].format(**values)),  # summary = the sentence
        [follow_up],
    )

    # --- 6. Optional open question (about half the calls) ---
    if s.has_unresolved_question:
        question = b.say(C, rng.choice(UNRESOLVED_QUESTION))
        answer = b.say(A, rng.choice(UNRESOLVED_ANSWER))
        b.fact(
            FactType.UNRESOLVED,
            "Customer asked about a related fee; agent could not confirm it would be refunded.",
            [question, answer],
        )

    # --- 7. Goodbye ---
    b.say(A, "Is there anything else I can help you with?")
    b.say(C, "No, that's all. Thank you.")
    b.say(A, f"Thanks for calling {BANK}, {first_name}. Have a good day.")

    # --- Return the two halves: what is said / what is true ---
    return (
        CallScript(call_id=s.call_id, lines=b.lines),
        AnswerKey(call_id=s.call_id, scenario=s, facts=b.facts),
    )
