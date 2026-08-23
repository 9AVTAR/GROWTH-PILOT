# 🚀 GrowthPilot — Agentic Commerce Growth Copilot

**Razorpay Buildathon · Track 01: AI Growth & Agentic Commerce**

An AI agent that (1) **grows a merchant's revenue** on Razorpay test-mode APIs via
win-back / upsell / cross-sell actions, and (2) **makes the merchant transactable by an
AI buyer end to end** through an agent-readable catalog + one-call checkout.

### ✅ Meets "THE BAR"
- **Explainable** — every action shows its business reasoning + guardrail checks.
- **Bounded** — discounts, margins, and per-link amounts are hard-capped.
- **Gated** — high-value actions require human approval before money moves.
- **Audited** — append-only audit trail of every action, reason and outcome.
- **Graceful failure** — API failures are caught, logged, and surfaced cleanly.

## Run locally
1. `python -m venv venv && source venv/bin/activate`   (Windows: `venv\Scripts\activate`)
2. `pip install -r requirements.txt`
3. Copy `.env.example` → `.env`. Leave `DEMO_MODE=true` to run with **no keys**,
   or add your Razorpay **test-mode** keys to make real test API calls.
4. `streamlit run app.py`
5. Open http://localhost:8501

## Deploy (shareable link)
Use **Streamlit Community Cloud** (free) — see README steps below.
