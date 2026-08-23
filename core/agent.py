"""The growth agent brain. Analyses merchant data and proposes revenue-growth actions.

Each proposed action is passed through guardrails (bounded + gated) and audited.
Uses transparent rules so every recommendation is fully explainable (no black box).
"""
from core.catalog import load_products, load_customers
from core.guardrails import Policy, check_money_action
from core.audit import log_event


def _product_map():
    return {p["id"]: p for p in load_products()}


def generate_recommendations(policy: Policy):
    """Return a list of explainable growth actions with projected revenue impact."""
    products = load_products()
    customers = load_customers()
    pmap = _product_map()
    recs = []

    # STRATEGY 1: Win-back dormant customers (last order > 30 days)
    for c in customers:
        if c["last_order_days_ago"] >= 30:
            last_sku = c["last_items"][0] if c["last_items"] else products[0]["id"]
            prod = pmap.get(last_sku, products[0])
            discount = 15 if c["last_order_days_ago"] < 60 else 20
            recs.append({
                "type": "win_back",
                "customer": c,
                "product": prod,
                "base_amount": prod["price"],
                "discount_pct": discount,
                "reason": (
                    f"{c['name']} last ordered {c['last_order_days_ago']} days ago. "
                    f"A {discount}% win-back offer on their favourite '{prod['name']}' "
                    f"targets re-activation before churn."
                ),
                "projected_revenue": round(prod["price"] * (1 - discount / 100)),
            })

    # STRATEGY 2: Upsell high-LTV customers to premium items
    premium = [p for p in products if "premium" in p["tags"]]
    for c in sorted(customers, key=lambda x: -x["lifetime_value"])[:2]:
        if premium:
            prod = premium[0]
            recs.append({
                "type": "upsell",
                "customer": c,
                "product": prod,
                "base_amount": prod["price"],
                "discount_pct": 0,
                "reason": (
                    f"{c['name']} is a high-LTV customer (₹{c['lifetime_value']}). "
                    f"Upsell premium '{prod['name']}' at full price — high propensity, protects margin."
                ),
                "projected_revenue": prod["price"],
            })

    # STRATEGY 3: Cross-sell cheap add-ons to recent buyers
    addon = next((p for p in products if "cheap" in p["tags"]), None)
    for c in customers:
        if c["last_order_days_ago"] < 15 and addon:
            recs.append({
                "type": "cross_sell",
                "customer": c,
                "product": addon,
                "base_amount": addon["price"],
                "discount_pct": 10,
                "reason": (
                    f"{c['name']} bought recently ({c['last_order_days_ago']}d ago). "
                    f"Attach low-cost '{addon['name']}' with 10% nudge to lift basket size."
                ),
                "projected_revenue": round(addon["price"] * 0.9),
            })

    # Attach a guardrail decision to each recommendation (bounded + gated + explainable)
    for r in recs:
        decision = check_money_action(
            amount_rupees=r["base_amount"],
            discount_pct=r["discount_pct"],
            cost=r["product"]["cost"],
            policy=policy,
        )
        r["decision"] = decision
        r["final_amount"] = decision.adjusted.get("final_amount", r["base_amount"])

    log_event(
        action="generate_recommendations",
        reason="Agent scanned catalog + customers and produced growth actions.",
        details={"count": len(recs)},
    )
    return recs


def execute_action(rec, rzp_client, policy: Policy, approved: bool = False):
    """Execute one growth action -> create a Razorpay payment link, fully audited."""
    d = rec["decision"]
    prod = rec["product"]
    cust = rec["customer"]

    # GATE enforcement
    if not d.allowed:
        log_event("execute_action", rec["reason"],
                  {"customer": cust["id"], "sku": prod["id"]},
                  status="blocked", gated=False)
        return {"ok": False, "status": "blocked", "reasons": d.reasons}

    if d.requires_approval and not approved:
        log_event("execute_action", rec["reason"],
                  {"customer": cust["id"], "sku": prod["id"],
                   "amount": rec["final_amount"]},
                  status="pending_approval", gated=True)
        return {"ok": False, "status": "pending_approval", "reasons": d.reasons}

    # Execute money action
    try:
        link = rzp_client.create_payment_link(
            amount_rupees=rec["final_amount"],
            description=f"{rec['type']} offer: {prod['name']}",
            customer={"name": cust["name"], "email": cust["email"], "contact": cust["contact"]},
            reference_id=f"{rec['type']}-{cust['id']}-{prod['id']}"[:40],
            notes={"strategy": rec["type"], "customer_id": cust["id"]},
        )
        log_event("execute_action", rec["reason"],
                  {"customer": cust["id"], "sku": prod["id"],
                   "amount": rec["final_amount"], "plink": link["id"],
                   "short_url": link["short_url"], "guardrails": d.reasons},
                  status="ok", gated=d.requires_approval)
        return {"ok": True, "status": "ok", "link": link, "reasons": d.reasons}
    except Exception as e:
        # Graceful failure handling (part of 'THE BAR': one failure handled gracefully)
        log_event("execute_action", rec["reason"],
                  {"customer": cust["id"], "sku": prod["id"], "error": str(e)},
                  status="failed", gated=d.requires_approval)
        return {"ok": False, "status": "failed", "error": str(e), "reasons": d.reasons}
