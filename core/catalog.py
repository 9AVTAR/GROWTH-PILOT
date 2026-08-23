"""Agent-readable catalog + AI-buyer checkout (the 'make merchant sellable to AI buyers' half).

Exposes a machine-friendly product feed and a single-call checkout an AI buyer agent
can use end to end. This mirrors emerging agentic-commerce protocols (ACP/AP2 style):
a structured offer + a gated payment intent.
"""
import json
import os

DATA = os.path.join(os.path.dirname(__file__), "..", "data")


def load_products():
    with open(os.path.join(DATA, "products.json"), encoding="utf-8") as f:
        return json.load(f)


def load_customers():
    with open(os.path.join(DATA, "customers.json"), encoding="utf-8") as f:
        return json.load(f)


def agent_readable_feed():
    """Structured feed an AI buyer can parse — think 'catalog for machines'."""
    products = load_products()
    return {
        "schema": "growthpilot.catalog.v1",
        "currency": "INR",
        "merchant": "Demo Coffee Co.",
        "offers": [
            {
                "sku": p["id"],
                "title": p["name"],
                "price": p["price"],
                "available": p["stock"] > 0,
                "category": p["category"],
                "tags": p["tags"],
                "checkout_action": "create_payment_intent",
            }
            for p in products
        ],
    }


def ai_buyer_checkout(sku: str, rzp_client, qty: int = 1):
    """End-to-end call an AI buyer agent invokes: resolve SKU -> create order + payment link."""
    products = {p["id"]: p for p in load_products()}
    if sku not in products:
        return {"ok": False, "error": f"Unknown SKU {sku}"}
    p = products[sku]
    amount = p["price"] * qty
    order = rzp_client.create_order(
        amount, receipt=f"ai-buyer-{sku}",
        notes={"buyer": "ai_agent", "sku": sku, "qty": str(qty)},
    )
    link = rzp_client.create_payment_link(
        amount, description=f"AI-buyer purchase: {p['name']} x{qty}",
        customer={"name": "AI Buyer Agent", "email": "agent@buyer.ai", "contact": "+910000000000"},
        reference_id=f" aib-{order['id'][:20]}".strip(),
        notes={"channel": "ai_buyer"},
    )
    return {
        "ok": True,
        "sku": sku,
        "product": p["name"],
        "qty": qty,
        "amount_inr": amount,
        "order_id": order["id"],
        "pay_url": link["short_url"],
        "protocol": "growthpilot.checkout.v1",
    }
