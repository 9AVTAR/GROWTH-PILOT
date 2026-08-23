"""GrowthPilot — Agentic Commerce Growth Copilot (Razorpay Buildathon Track 01)."""
import os
import pandas as pd
import streamlit as st

from core.razorpay_client import RazorpayClient
from core.guardrails import Policy
from core.agent import generate_recommendations, execute_action
from core.catalog import agent_readable_feed, ai_buyer_checkout, load_products, load_customers
from core.audit import read_audit, clear_audit

st.set_page_config(page_title="GrowthPilot · Agentic Commerce", page_icon="🚀", layout="wide")


# ---------- Config loading (env or Streamlit secrets) ----------
def get_conf(key, default=""):
    if key in os.environ and os.environ[key]:
        return os.environ[key]
    try:
        return st.secrets[key]
    except Exception:
        return default


KEY_ID = get_conf("RAZORPAY_KEY_ID")
KEY_SECRET = get_conf("RAZORPAY_KEY_SECRET")
DEMO_MODE = str(get_conf("DEMO_MODE", "true")).lower() == "true"

if "rzp" not in st.session_state:
    st.session_state.rzp = RazorpayClient(KEY_ID, KEY_SECRET, DEMO_MODE)
rzp = st.session_state.rzp


# ---------- Header ----------
st.title("🚀 GrowthPilot")
st.caption("Agentic Commerce Growth Copilot · Every money action is explainable, bounded, gated & audited.")

ok, msg = rzp.ping()
c1, c2 = st.columns([3, 1])
with c1:
    (st.success if ok else st.warning)(f"**Mode:** {rzp.mode} — {msg}")
with c2:
    st.metric("API Mode", "MOCK" if rzp.demo_mode else "TEST")


# ---------- Sidebar: guardrail policy (bounds + gate) ----------
st.sidebar.header("⚙️ Guardrail Policy")
st.sidebar.caption("These bounds constrain the agent on every money action.")
policy = Policy(
    max_discount_pct=st.sidebar.slider("Max discount %", 0, 50, 20),
    min_margin_pct=st.sidebar.slider("Min margin %", 0, 50, 15),
    max_payment_link_amount=st.sidebar.number_input("Max ₹ per link", 100, 100000, 5000, step=100),
    auto_execute_below=st.sidebar.number_input("Auto-run below ₹ (else gated)", 0, 10000, 500, step=50),
)
st.sidebar.divider()
if st.sidebar.button("🗑️ Clear audit log"):
    clear_audit()
    st.sidebar.success("Audit cleared.")


tab1, tab2, tab3, tab4 = st.tabs(
    ["🧠 Growth Agent", "🤖 AI-Buyer Storefront", "📜 Audit Trail", "📊 Merchant Data"]
)


# ================= TAB 1: Growth Agent =================
with tab1:
    st.subheader("Growth Agent — proposes & executes revenue actions")
    st.write("The agent scans your catalog and customers, then proposes bounded, explainable actions.")

    if st.button("🔍 Run growth analysis", type="primary"):
        st.session_state.recs = generate_recommendations(policy)

    recs = st.session_state.get("recs", [])
    if recs:
        total_proj = sum(r["final_amount"] for r in recs if r["decision"].allowed)
        st.metric("Projected pipeline revenue", f"₹{total_proj:,}")

        for i, r in enumerate(recs):
            d = r["decision"]
            badge = {"win_back": "🔄", "upsell": "⬆️", "cross_sell": "➕"}.get(r["type"], "•")
            with st.container(border=True):
                cols = st.columns([3, 1, 1])
                cols[0].markdown(
                    f"**{badge} {r['type'].replace('_',' ').title()} → {r['customer']['name']}**  \n"
                    f"{r['product']['name']} · ₹{r['final_amount']} "
                    f"(from ₹{r['base_amount']}, {r['discount_pct']}% off)"
                )
                if not d.allowed:
                    cols[1].error("Blocked")
                elif d.requires_approval:
                    cols[1].warning("Gated")
                else:
                    cols[1].success("Auto")

                with st.expander("Why this action + guardrail decision (explainability)"):
                    st.write("**Reasoning:** " + r["reason"])
                    st.write("**Guardrail checks:**")
                    for reason in d.reasons:
                        st.write("- " + reason)

                run_col = cols[2]
                if d.allowed:
                    label = "Approve & run" if d.requires_approval else "Execute"
                    if run_col.button(label, key=f"exec-{i}"):
                        res = execute_action(r, rzp, policy, approved=d.requires_approval)
                        if res["ok"]:
                            st.success(f"✅ Payment link created: {res['link']['short_url']}")
                        elif res["status"] == "pending_approval":
                            st.info("Requires approval — click again to approve.")
                        else:
                            st.error(f"❌ {res.get('error', res['status'])} (handled gracefully, logged)")
                else:
                    run_col.button("Blocked", key=f"blk-{i}", disabled=True)
    else:
        st.info("Click **Run growth analysis** to generate recommendations.")


# ================= TAB 2: AI-Buyer Storefront =================
with tab2:
    st.subheader("Agent-readable catalog + AI-buyer checkout")
    st.write("This makes the merchant *transactable by an AI buyer end to end* — a machine-readable "
             "offer feed plus a single checkout call.")

    st.markdown("**Agent-readable feed** (`growthpilot.catalog.v1`)")
    st.json(agent_readable_feed(), expanded=False)

    st.markdown("**Simulate an AI buyer purchase**")
    products = load_products()
    sku = st.selectbox("SKU", [p["id"] + " — " + p["name"] for p in products])
    qty = st.number_input("Quantity", 1, 10, 1)
    if st.button("🤖 AI buyer: checkout", type="primary"):
        sku_id = sku.split(" — ")[0]
        result = ai_buyer_checkout(sku_id, rzp, qty)
        if result["ok"]:
            st.success(f"✅ AI buyer order created — pay at: {result['pay_url']}")
            st.json(result)
        else:
            st.error(result["error"])


# ================= TAB 3: Audit Trail =================
with tab3:
    st.subheader("Audit Trail — every action, reason & outcome")
    rows = read_audit()
    if rows:
        df = pd.DataFrame([{
            "time": r["ts"][11:19],
            "action": r["action"],
            "status": r["status"],
            "gated": "yes" if r.get("gated") else "no",
            "reason": r["reason"][:80] + ("…" if len(r["reason"]) > 80 else ""),
        } for r in rows])
        st.dataframe(df, use_container_width=True, hide_index=True)
        with st.expander("Raw audit records (JSON)"):
            st.json(rows)
    else:
        st.info("No audit records yet. Run the agent to generate an audit trail.")


# ================= TAB 4: Merchant Data =================
with tab4:
    st.subheader("Merchant snapshot")
    colp, colc = st.columns(2)
    with colp:
        st.markdown("**Catalog**")
        st.dataframe(pd.DataFrame(load_products()), use_container_width=True, hide_index=True)
    with colc:
        st.markdown("**Customers**")
        st.dataframe(pd.DataFrame(load_customers()), use_container_width=True, hide_index=True)

st.divider()
st.caption("GrowthPilot · Razorpay Buildathon Track 01 · Built with Streamlit + Razorpay test-mode APIs")
