"""A scenario is the ground truth of one made-up call, chosen before any dialogue is written.

All names, merchants and card digits are fake. No real customer data, ever.
"""

import random
from datetime import date as Date
from datetime import timedelta
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# The kinds of dispute a call can be about.
# Adding one here means adding it to every dictionary keyed by DisputeType:
# MERCHANTS below, and COMPLAINT, COMPLAINT_SUMMARY, COMMITMENT, FOLLOW_UP in script.py.
# ---------------------------------------------------------------------------


class DisputeType(StrEnum):
    DUPLICATE_CHARGE = "duplicate_charge"
    UNRECOGNIZED_CHARGE = "unrecognized_charge"
    ATM_CASH_NOT_DISPENSED = "atm_cash_not_dispensed"
    REFUND_NOT_RECEIVED = "refund_not_received"
    CHARGED_AFTER_CANCEL = "charged_after_cancel"
    DECLINED_BUT_CHARGED = "declined_but_charged"


# ---------------------------------------------------------------------------
# The shape of one scenario: every value the call's dialogue will mention.
# ---------------------------------------------------------------------------


class Scenario(BaseModel):
    call_id: str
    seed: int  # kept so the exact same call can be rebuilt later
    dispute_type: DisputeType
    customer_name: str
    agent_name: str
    card_last4: str = Field(pattern=r"^\d{4}$")  # exactly 4 digits
    merchant: str
    amount: Decimal
    currency: str = "USD"
    transaction_date: Date
    resolution_days: int = Field(gt=0)  # business days promised by the agent
    has_unresolved_question: bool  # does the customer ask something the agent can't answer?


# ---------------------------------------------------------------------------
# Pools of fake values to pick from.
# Names are shared by all dispute types; merchants depend on the dispute type
# (an ATM problem needs an ATM, a subscription problem needs a subscription service).
# ---------------------------------------------------------------------------

CUSTOMER_NAMES = ["Jordan Vale", "Priya Marsh", "Sam Okafor", "Lena Brook", "Theo Quill"]
AGENT_NAMES = ["Alex", "Morgan", "Riley", "Casey", "Jamie"]
MERCHANTS = {
    DisputeType.DUPLICATE_CHARGE: ["FreshMart Grocery", "Corner Bean Cafe", "Pixel Electronics"],
    DisputeType.UNRECOGNIZED_CHARGE: ["Zentro Online", "BlueHarbor Travel", "QuickCart Store"],
    DisputeType.ATM_CASH_NOT_DISPENSED: ["Main Street ATM", "Airport Terminal ATM"],
    DisputeType.REFUND_NOT_RECEIVED: ["Northwind Apparel", "Lumen Home Goods", "SkyTrail Airlines"],
    DisputeType.CHARGED_AFTER_CANCEL: ["StreamBox Plus", "FitLoop Gym", "CloudNote Pro"],
    DisputeType.DECLINED_BUT_CHARGED: ["UrbanEats Delivery", "MetroRide Taxi", "QuickFix Auto"],
}
# Inclusive date range for made-up transactions.
FIRST_DATE = Date(2026, 1, 5)
LAST_DATE = Date(2026, 10, 30)


# ---------------------------------------------------------------------------
# Pick one random scenario.
# All randomness goes through `rng`, a random generator started from `seed`,
# so the same seed always gives the same picks, in the same order.
# Note: changing the order or number of picks (or of DisputeType members)
# changes what every seed produces.
# ---------------------------------------------------------------------------


def random_scenario(call_id: str, seed: int, dispute_type: DisputeType | None = None) -> Scenario:
    """Build one scenario. Same inputs always give the same scenario.

    Pass `dispute_type` to choose it (build.py does, to rotate types evenly);
    leave it out to pick one at random.
    """
    rng = random.Random(seed)

    # 1. Dispute type first, because the amount and merchant depend on it.
    if dispute_type is None:
        dispute_type = rng.choice(list(DisputeType))

    # 2. Amount: ATMs give round notes; everything else is any amount with cents.
    if dispute_type is DisputeType.ATM_CASH_NOT_DISPENSED:
        amount = Decimal(rng.choice([40, 60, 100, 200, 300]))
    else:
        amount = Decimal(rng.randint(500, 50000)) / 100  # $5.00 to $500.00, exact cents
    span_days = (LAST_DATE - FIRST_DATE).days

    # 3. Everything else, packed into a Scenario (Pydantic checks the values).
    return Scenario(
        call_id=call_id,
        seed=seed,
        dispute_type=dispute_type,
        customer_name=rng.choice(CUSTOMER_NAMES),
        agent_name=rng.choice(AGENT_NAMES),
        card_last4=f"{rng.randint(0, 9999):04d}",  # :04d pads with zeros, e.g. 0413
        merchant=rng.choice(MERCHANTS[dispute_type]),
        amount=amount.quantize(Decimal("0.01")),  # always 2 decimal places
        transaction_date=FIRST_DATE + timedelta(days=rng.randint(0, span_days)),
        resolution_days=rng.choice([3, 5, 7, 10]),
        has_unresolved_question=rng.random() < 0.5,  # about half the calls
    )
