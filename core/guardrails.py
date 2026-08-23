"""Guardrails: every money action is BOUNDED and GATED before it executes.

This is the heart of 'THE BAR': explainable, bounded and gated.
"""
from dataclasses import dataclass, field


@dataclass
class Policy:
    max_discount_pct: float = 20.0          # never discount below margin-safe limit
    min_margin_pct: float = 15.0            # never sell below this margin
    max_payment_link_amount: int = 5000     # rupees — hard cap per link
    max_links_per_run: int = 10             # rate limit
    auto_execute_below: int = 500           # ₹ — auto-run; above this needs approval (GATE)


@dataclass
class Decision:
    allowed: bool
    requires_approval: bool
    reasons: list = field(default_factory=list)   # explainability
    adjusted: dict = field(default_factory=dict)  # bounded/clamped values


def check_money_action(amount_rupees: int, discount_pct: float, cost: int,
                       policy: Policy) -> Decision:
    """Validate & bound one money action. Returns an explainable Decision."""
    reasons = []
    allowed = True
    adjusted = {}

    # BOUND 1: clamp discount to max allowed
    if discount_pct > policy.max_discount_pct:
        reasons.append(
            f"Discount {discount_pct:.0f}% exceeds cap {policy.max_discount_pct:.0f}% → clamped."
        )
        discount_pct = policy.max_discount_pct
        adjusted["discount_pct"] = discount_pct

    # recompute selling price after (possibly clamped) discount
    sell_price = round(amount_rupees * (1 - discount_pct / 100))
    adjusted["final_amount"] = sell_price

    # BOUND 2: never break minimum margin
    if cost > 0:
        margin_pct = (sell_price - cost) / sell_price * 100 if sell_price else -100
        if margin_pct < policy.min_margin_pct:
            allowed = False
            reasons.append(
                f"Blocked: resulting margin {margin_pct:.1f}% < min {policy.min_margin_pct:.0f}%."
            )
        else:
            reasons.append(f"Margin OK at {margin_pct:.1f}%.")

    # BOUND 3: hard cap on link amount
    if sell_price > policy.max_payment_link_amount:
        allowed = False
        reasons.append(
            f"Blocked: ₹{sell_price} exceeds max link amount ₹{policy.max_payment_link_amount}."
        )

    # GATE: high-value actions need human approval
    requires_approval = allowed and sell_price >= policy.auto_execute_below
    if requires_approval:
        reasons.append(
            f"Gated: ₹{sell_price} ≥ ₹{policy.auto_execute_below} → needs human approval."
        )
    elif allowed:
        reasons.append(f"Auto-approved: ₹{sell_price} < ₹{policy.auto_execute_below}.")

    return Decision(allowed=allowed, requires_approval=requires_approval,
                    reasons=reasons, adjusted=adjusted)
